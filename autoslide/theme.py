"""Theme: the single source of truth for every colour, font and dimension.

Nothing in the codebase should contain a hardcoded colour name, length or
scaling factor - templates and layout code read them from here instead. That
makes a restyle a one-file change and keeps the *measurement* document used for
annotation placement dimensionally identical to the document it measures for.

A user can override any of it by dropping an ``autoslide_theme.py`` next to
their markdown that defines ``theme = default_theme().replace(...)``; see
``templating.user_template_dirs`` for where that file is looked up.
"""

import json
import hashlib
from dataclasses import dataclass, field, replace, asdict
from typing import Dict, Tuple


@dataclass(frozen=True)
class Colors:
    """LaTeX colour names plus the RGB values they are defined with.

    ``definitions`` is what ends up in ``\\definecolor``; the other fields name
    the *role* a colour plays so templates never hardcode ``ncblue``.
    """

    definitions: Dict[str, Tuple[int, int, int]] = field(
        default_factory=lambda: {
            "ncblue": (10, 45, 100),
            "ncorange": (221, 150, 51),
            "navyblue": (221, 150, 51),
        }
    )
    primary: str = "ncblue"
    accent: str = "ncorange"
    section_title: str = "navyblue"
    muted: str = "gray"
    on_primary: str = "white"

    # Tints derived from ``primary``. Kept as explicit strings so a theme can
    # point them at an entirely different colour if it wants to.
    node_fill: str = "ncblue!15"
    table_header_bg: str = "ncblue!20"
    table_row_bg: str = "ncblue!10"
    icon_bg: str = "ncblue!20"
    #: Ring around icons drawn in outline style (highlight-box titles).
    icon_outline: str = "ncblue"
    #: Chapter progress bar along the bottom edge of content slides; empty
    #: means it follows ``primary``.
    progress: str = ""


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
    text_color: str = "#0A2D64"
    default_color: str = "#0A2D64"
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

    bar: str = "ncorange"
    title_bg: str = "ncorange!35"
    title_fg: str = "ncblue"
    body_bg: str = "ncorange!8"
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
    color: str = "#0A2D64"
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

    def fingerprint(self) -> str:
        """Stable hash of every theme value - feeds the output cache key."""
        return hashlib.sha256(
            json.dumps(asdict(self), sort_keys=True, default=str).encode()
        ).hexdigest()


_DEFAULT = Theme()


def default_theme() -> Theme:
    return _DEFAULT
