"""Theme: the single source of truth for every colour, font and dimension.

Nothing in the codebase should contain a hardcoded colour name, length or
scaling factor - templates and layout code read them from here instead. That
makes a restyle a one-file change and keeps the *measurement* document used for
annotation placement dimensionally identical to the document it measures for.

A user can override any of it with an ``autoslide_theme.py`` next to their
markdown (or in ``~/.config/autoslide/``, or passed as ``--theme FILE``) that
defines ``theme = default_theme().replace(...)``; see :func:`load_theme`.
``--primary-color`` / ``--accent-color`` change just the two base colours.
"""

import os
import re
import json
import importlib.util
import hashlib
from dataclasses import dataclass, field, replace, asdict
from typing import Dict, Optional, Tuple


RGB = Tuple[int, int, int]


def parse_color(value) -> RGB:
    """``"#1E5631"``, ``"1E5631"`` or ``(30, 86, 49)`` as an RGB tuple."""
    if isinstance(value, str):
        text = value.strip().lstrip("#")
        if not re.fullmatch(r"[0-9A-Fa-f]{6}", text):
            raise ValueError(f"not a colour: {value!r} (expected #RRGGBB)")
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))
    rgb = tuple(int(c) for c in value)
    if len(rgb) != 3 or not all(0 <= c <= 255 for c in rgb):
        raise ValueError(f"not a colour: {value!r} (expected three values 0-255)")
    return rgb


@dataclass(frozen=True)
class Colors:
    """LaTeX colour names plus the RGB values they are defined with.

    ``definitions`` is what ends up in ``\\definecolor``; the other fields name
    the *role* a colour plays. Every role is derived from the two definitions
    ``primary`` and ``accent`` (tints as xcolor expressions like
    ``primary!15``), so changing those two RGB values restyles everything -
    see :meth:`Theme.with_colors`. ``ncblue`` and ``ncorange`` stay defined as
    aliases for user templates written against the old names.
    """

    definitions: Dict[str, RGB] = field(
        default_factory=lambda: {
            "primary": (10, 45, 100),  # ncblue
            "accent": (221, 150, 51),  # ncorange
        }
    )
    #: Legacy colour names -> the role (field of this class) they stand for;
    #: defined with \\colorlet unless ``definitions`` has them.
    aliases: Dict[str, str] = field(
        default_factory=lambda: {"ncblue": "primary", "ncorange": "accent"}
    )
    primary: str = "primary"
    accent: str = "accent"
    section_title: str = "accent"
    muted: str = "gray"
    on_primary: str = "white"

    node_fill: str = "primary!15"
    table_header_bg: str = "primary!20"
    table_row_bg: str = "primary!10"
    icon_bg: str = "primary!20"
    icon_outline: str = "primary"
    progress: str = ""

    def hex(self, name: str) -> str:
        """``#RRGGBB`` of a colour in ``definitions`` (following aliases)."""
        if name not in self.definitions and name in self.aliases:
            name = getattr(self, self.aliases[name])
        if name not in self.definitions:
            raise ValueError(
                f"colour {name!r} is not in theme.colors.definitions; "
                "graphics outside LaTeX (plots, flowcharts, icons) need its RGB value"
            )
        return "#{:02X}{:02X}{:02X}".format(*self.definitions[name])

    @property
    def primary_hex(self) -> str:
        return self.hex(self.primary)

@dataclass(frozen=True)
class Fonts:
    main: str = "Fira Sans"
    main_options: str = (
        "UprightFont = *-Light,\n"
        "  BoldFont = *,\n"
        "  ItalicFont = *-Light Italic,\n"
        "  BoldItalicFont = * Italic"
    )
    mono: str = "Fira Mono"
    code_size: str = "\\small"
    annotation_size: str = "\\scriptsize"
    poster_title_size: str = "\\fontsize{72}{80}\\selectfont"
    title_size: str = "\\huge"
    section_title_size: str = "\\Huge"


@dataclass(frozen=True)
class Layout:
    """Lengths shared by the real documents and the measurement document."""

    aspect_ratio: str = "169"
    text_margin: str = "0.48cm"
    #: Width of one half of a two-column section, as a fraction of \textwidth.
    column_width: float = 0.484
    #: Height of the content minipage, as a fraction of \textheight.
    content_height: float = 0.88
    #: Pulls content up under the frame title bar.
    content_raise: str = "-1.5em"
    summary_content_shift: str = "-0.3em"
    title_content_raise: str = "-2.5em"
    title_content_indent: str = "2em"
    section_gap: str = "1em"
    contact_gap: str = "2em"
    parskip: str = "1.5em"
    itemize_margins: Tuple[str, str, str] = ("1em", "2em", "3em")
    #: Pulls an image caption up into the image's own bottom margin.
    image_caption_raise: str = "-1em"
    footnote_width: str = "0.95\\paperwidth"
    table_rule_width: str = "1.33pt"
    table_column_spec: str = "l"
    #: Number of data rows per shading cycle, and how many of them are shaded.
    table_shade_cycle: int = 4
    table_shade_from: int = 2
    frame_title_height: str = "2.5ex"
    frame_title_depth: str = "1ex"
    frame_title_padding: str = "1em"
    progress_height: str = "1pt"
    #: Gap closing each slide's segment of the progress bar, except the
    #: chapter's last, so the segment width shows how many slides remain.
    progress_gap: str = "1pt"


@dataclass(frozen=True)
class Spacing:
    """Gap between two consecutive blocks; see ``spacing.block_gap``.

    ``gaps[before][after]`` is keyed by ``BlockType`` value (``"text"``,
    ``"list"``, ``"annotated_equation"``, ...) with ``"*"`` matching any type.
    Gaps are measured between the blocks' tight boxes - nothing else adds
    space between blocks. Use em so posters scale with their type size.
    """

    default: str = "0.8em"
    gaps: Dict[str, Dict[str, str]] = field(
        default_factory=lambda: {
            # A caption-less image (generated figures especially) already
            # carries white margin of its own.
            "image": {"*": "0.2em"},
            # Structures and flowcharts sit between list items like an
            # inline element. (One "*" entry: a dict literal keeps only the
            # last of repeated keys.)
            "*": {"image": "0.5em", "structure": "0.5em", "flowchart": "0.5em"},
            # Consecutive one-line lists read as one group.
            "list": {"list": "0.5em"},
            "structure": {"*": "0.5em"},
            "flowchart": {"*": "0.5em"},
        }
    )


@dataclass(frozen=True)
class PosterLayout:
    paper_size: str = "a0"
    orientation: str = "portrait"
    scale: str = "1.4"
    margin: str = "1cm"
    block_title_padding: str = "1em"
    block_title_depth: str = "0.5em"
    block_title_strut: str = "1.5em"
    box_gap: str = "0.5em"
    footnote_gap: str = "0.3em"
    title_rule_gap: str = "0.5em"
    #: LaTeX's default \hrule height (0.4pt) is barely visible at A0 size.
    title_rule_width: str = "1mm"
    #: Section headings measured ~1.2x smaller than desired relative to page
    #: width when compared against a reference underline+icon poster style;
    #: this scales the block title font up to match.
    heading_scale: str = "0.56"
    heading_rule_width: str = "1pt"
    heading_rule_gap: str = "0.3em"
    #: beamerposter's "scale" grows \normalsize faster than \scriptsize (LaTeX's
    #: size table isn't linear), so annotation labels end up smaller relative to
    #: body text than on slides. This restores the slide's label:body ratio.
    annotation_scale: str = "1.4"


@dataclass(frozen=True)
class ImageScaling:
    """(width x \\linewidth, height x \\textheight)."""

    slide: Tuple[float, float] = (1.5, 0.76)
    column: Tuple[float, float] = (1.0, 0.76)
    poster: Tuple[float, float] = (0.95, 0.55)


@dataclass(frozen=True)
class Structures:
    """Chemical structure drawings (```structure blocks); see ``structures.py``.

    Every molecule is drawn at the same absolute scale so a six-ring has the
    same size everywhere. Absolute lengths on purpose: a column's \\textwidth
    differs from the slide's.
    """

    #: Length of one bond on slides; caffeine is then about 0.4 of a column wide.
    bond_length: str = "0.6cm"
    #: Length of one bond on posters. Provisional.
    poster_bond_length: str = "2cm"
    #: Vertical gap between molecules stacked inside a column.
    stack_gap: str = "0.5em"


@dataclass(frozen=True)
class Flowcharts:
    """Style table of ```flowchart blocks; see ``flowcharts.py``.

    Classes are colours, not meanings: a node or edge without ``class`` is
    drawn in ``default_color`` with an unfilled box, ``class=<colour>`` gives
    a box bordered in that colour and filled with a light tint of it (or an
    arrow in that colour). ``grey`` - the default for clusters - has a thin
    border, for grouping. Edge labels take their arrow's colour; all other
    text is ``text_color`` regardless of class.
    Lengths are in canvas units (pt or inch, as dot expects) and scale with
    the flowchart like a figure's.
    """

    #: Light, like the slide body text.
    font: str = "Fira Sans Light"
    #: Empty means the theme's primary colour.
    text_color: str = ""
    default_color: str = ""
    colors: Dict[str, str] = field(
        default_factory=lambda: {
            "blue": "#0A2D64",  # ncblue
            "orange": "#DD9633",  # ncorange
            "red": "#D62728",  # matplotlib tab:red
            "purple": "#9467BD",  # matplotlib tab:purple
            "green": "#2CA02C",  # matplotlib tab:green
        }
    )
    grey: str = "#7F7F7F"  # matplotlib tab:gray
    #: Share of the colour in a box fill; the rest is white.
    fill_strength: float = 0.15
    #: The same for cluster backgrounds, lighter so boxes stand out on them.
    cluster_fill_strength: float = 0.07
    #: Box borders and arrows, in pt.
    line_width: float = 1.0
    #: Grey boxes and cluster borders, in pt.
    grey_line_width: float = 0.5
    arrow_size: float = 1.0
    #: Gap between an edge label and its arrow, in pt.
    edge_label_gap: float = 6.0
    #: Least space between an edge label and other boxes, edges, labels (pt).
    label_clearance: float = 3.0
    #: dot weight of edges running both ways between two boxes; keeps the
    #: boxes in line so the two edges get separate tracks.
    two_way_weight: int = 10
    #: Parallel edges closer than this (pt) count as drawn on top of each other.
    min_edge_gap: float = 4.0
    #: Space between label and box border, "x,y" in inches.
    node_margin: str = "0.2,0.1"
    #: Space between a cluster's border and its nodes, in pt.
    cluster_margin: float = 12
    #: Defaults the source can override (inches).
    nodesep: float = 0.3
    ranksep: float = 0.45
    #: Edges run horizontally and vertically only.
    splines: str = "ortho"
    #: Gap between a flowchart and its caption (the PDF has no margin).
    caption_gap: str = "0.3em"


@dataclass(frozen=True)
class Highlight:
    """``!!! Title`` highlight boxes; see ``templates/blocks/highlight.tex.j2``.

    A thin bar runs down the left edge, a filled title row sits on top and the
    statement below it on a lighter tint. Lengths in em so posters scale.
    """

    bar: str = "accent"
    title_bg: str = "accent!35"
    title_fg: str = "primary"
    body_bg: str = "accent!8"
    bar_width: str = "0.2em"
    #: Space between the box edges and the text, left/right of title and body.
    padding: str = "0.5em"
    #: Space above and below the title text.
    title_padding: str = "0.25em"
    #: Space above and below the statement.
    body_padding: str = "0.4em"


@dataclass(frozen=True)
class Icons:
    circle_radius: str = "0.72em"
    glyph_size: str = "1.08em"
    #: Shifts the icon left by half the circle diameter.
    lead_shift: str = "-0.36em"
    #: Ring width for outline-style icons (highlight-box titles).
    outline_width: str = "0.06em"
    #: Empty means the theme's primary colour.
    color: str = ""
    aliases: Dict[str, str] = field(
        default_factory=lambda: {"email": "envelope", "web": "globe"}
    )


@dataclass(frozen=True)
class Annotations:
    """Geometry of the equation-annotation placement search and its output."""

    ink_dpi: int = 300
    #: Caps the ink raster so an A0 poster page doesn't blow up memory; the
    #: effective dpi is lowered to fit (poster text is proportionally larger).
    ink_max_megapixels: float = 12.0
    clearance_pt: float = 2.0
    leader_half_width_pt: float = 2.0
    leader_clearance_pt: float = 1.5
    first_level_below_pt: float = 13.0
    first_level_above_pt: float = 12.0
    level_step_pt: float = 5.0
    max_level_tiers: int = 8
    #: Safety valve against pathological inputs in the placement search.
    max_backtrack_visits: int = 500_000

    # How much of the container a label may occupy. The container's own edges
    # are measured, not assumed - see templates/measure/document.tex.j2.
    #: Breathing room between a label and the edge of its container.
    container_padding_pt: float = 3.0
    #: Slack added to a label's own width before the fit check.
    horizontal_padding_pt: float = 10.0

    #: Label height these pt values were chosen against. The whole vertical
    #: grid is scaled by (measured label height / this), so an A0 poster - where
    #: the same \scriptsize label is 2.5x taller - gets proportional spacing.
    reference_label_height_pt: float = 6.0

    #: Gap between the marked symbol and where the leader line starts.
    stem_above_pt: float = 12.0
    stem_below_pt: float = 5.0
    #: Shortest leader line drawn from the stem bar out to a label; levels
    #: closer to the symbol than stem + this are never offered.
    min_leader_pt: float = 5.0
    #: The label sits this much closer to the equation than its leader line ends.
    above_label_offset_pt: float = -5.0
    label_nudge_pt: float = 3.0
    label_xshift_above: str = "0.2em"
    label_xshift_below: str = "2pt"
    line_width: str = "0.4mm"
    node_inner_sep: str = "1pt"


@dataclass(frozen=True)
class Theme:
    colors: Colors = field(default_factory=Colors)
    fonts: Fonts = field(default_factory=Fonts)
    layout: Layout = field(default_factory=Layout)
    spacing: Spacing = field(default_factory=Spacing)
    poster:PosterLayout = field(default_factory=PosterLayout)
    images: ImageScaling = field(default_factory=ImageScaling)
    icons: Icons = field(default_factory=Icons)
    structures: Structures = field(default_factory=Structures)
    flowcharts: Flowcharts = field(default_factory=Flowcharts)
    highlight: Highlight = field(default_factory=Highlight)
    annotations: Annotations = field(default_factory=Annotations)

    def replace(self, **groups) -> "Theme":
        """Return a copy with whole groups swapped, e.g. ``replace(colors=...)``."""
        return replace(self, **groups)

    def with_colors(self, primary=None, accent=None) -> "Theme":
        """Copy with the primary and/or accent colour changed.

        Takes ``"#RRGGBB"`` or an ``(r, g, b)`` tuple; every tint, the frame
        title bar, tables, highlight boxes, flowcharts, icons and plot axes
        follow. ``default_theme().with_colors(primary="#1E5631")`` gives a
        dark green deck.
        """
        definitions = dict(self.colors.definitions)
        if primary is not None:
            definitions[self.colors.primary] = parse_color(primary)
        if accent is not None:
            definitions[self.colors.accent] = parse_color(accent)
        return replace(self, colors=replace(self.colors, definitions=definitions))

    @property
    def primary_hex(self) -> str:
        return self.colors.primary_hex

    @property
    def flowchart_text_color(self) -> str:
        return self.flowcharts.text_color or self.primary_hex

    @property
    def flowchart_default_color(self) -> str:
        return self.flowcharts.default_color or self.primary_hex

    @property
    def icon_color(self) -> str:
        return self.icons.color or self.primary_hex

    def fingerprint(self) -> str:
        """Stable hash of every theme value - feeds the output cache key."""
        return hashlib.sha256(
            json.dumps(asdict(self), sort_keys=True, default=str).encode()
        ).hexdigest()


_DEFAULT = Theme()


def default_theme() -> Theme:
    return _DEFAULT


THEME_FILENAME = "autoslide_theme.py"


def theme_file(source_dir: Optional[str] = None) -> Optional[str]:
    """The theme file used when none is given explicitly, if any.

    ``<directory of the markdown file>/autoslide_theme.py``, else
    ``~/.config/autoslide/autoslide_theme.py``.
    """
    candidates = []
    if source_dir:
        candidates.append(os.path.join(source_dir, THEME_FILENAME))
    candidates.append(os.path.expanduser(os.path.join("~/.config/autoslide", THEME_FILENAME)))
    return next((path for path in candidates if os.path.isfile(path)), None)


def load_theme(path: Optional[str] = None, source_dir: Optional[str] = None) -> Theme:
    """Theme from ``path`` (or the file :func:`theme_file` finds), else the default.

    The file is plain Python that binds ``theme`` to a :class:`Theme`, e.g.::

        from autoslide.theme import default_theme
        theme = default_theme().with_colors(primary="#1E5631")
    """
    path = path or theme_file(source_dir)
    if path is None:
        return default_theme()
    spec = importlib.util.spec_from_file_location("autoslide_user_theme", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    theme = getattr(module, "theme", None)
    if not isinstance(theme, Theme):
        raise ValueError(f"{path} must define `theme` as an autoslide.theme.Theme")
    return theme
