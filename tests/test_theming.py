"""Regression tests: the theme's colours must reach *every* output.

Theming broke silently before: ``autoslide_theme.py`` was never loaded, tints
named ``ncblue`` directly, and flowcharts, icons and plots each kept their own
copy of ``#0A2D64``. These tests change the primary colour and look for any
trace of the default one, and check that no colour is used without being
defined.
"""

import re
from dataclasses import fields
from pathlib import Path

import pytest
from click.testing import CliRunner

from autoslide import cli, figures, flowcharts, icons, launcher
from autoslide.models import BlockType
from autoslide.renderer import PosterRenderer, SlideRenderer
from autoslide.theme import Colors, Highlight, default_theme, load_theme

PACKAGE = Path(cli.__file__).resolve().parent

GREEN = "#1E5631"
GREEN_RGB = "30,86,49"
DEFAULT_HEX = default_theme().primary_hex

#: Every way the default primary colour has ever been spelled in the source.
DEFAULT_SPELLINGS = re.compile(
    r"0A2D64|10,\s*45,\s*100|\bncblue\b|\bncorange\b|\bnavyblue\b", re.IGNORECASE
)

#: Colours xcolor/beamer define themselves.
BUILTIN_COLORS = {
    "black", "white", "gray", "lightgray", "darkgray", "red", "green", "blue",
    "cyan", "magenta", "yellow", "orange", "brown", "lime", "olive", "pink",
    "purple", "teal", "violet", "fg", "bg", "none",
}

DECK = """\
# A themed talk
Some Author
some@example.org

### Slide one ###
Heading
- first[^1]
- second

| a | b |
|---|---|
| 1 | 2 |
| 3 | 4 |
| 5 | 6 |

!!! Note
Highlighted statement.

[^1]: A footnote.

## A section

### Slide two ###
Plain text.
"""

POSTER = """\
# A themed poster
Some Author

=|=

### Box one ###
Heading
- item

| a | b |
|---|---|
| 1 | 2 |

!!! Note
Highlighted statement.
"""


def render(text, theme, tmp_path, poster=False):
    from autoslide.parser import MarkdownBeamerParser

    # Generated assets go to <output_dir>/../assets: keep them inside tmp_path.
    output_dir = str(tmp_path / "out")
    slides = MarkdownBeamerParser(output_dir=output_dir, theme=theme).parse(text)
    renderer_class = PosterRenderer if poster else SlideRenderer
    return renderer_class(
        output_dir=output_dir, no_cache=True, theme=theme
    ).render_document(slides, "test")


def defined_colors(latex):
    return set(re.findall(r"\\(?:definecolor|colorlet)\{([^}]+)\}", latex))


def used_colors(latex):
    """Base names of every colour the LaTeX refers to (``primary!15`` -> ``primary``)."""
    patterns = [
        r"\\(?:textcolor|color|rowcolor|arrayrulecolor|pagecolor)\{([^}]+)\}",
        r"\b(?:fill|draw|bg|fg|colback|colframe|colbacktitle|coltitle)=([A-Za-z][\w!.]*)",
    ]
    names = set()
    for pattern in patterns:
        for expression in re.findall(pattern, latex):
            names.update(part for part in expression.split("!") if not part.isdigit())
    return names


def default_trace_lines(latex):
    """Lines carrying the default colour, apart from the legacy alias definitions."""
    return [
        line
        for line in latex.splitlines()
        if DEFAULT_SPELLINGS.search(line) and not line.startswith("\\colorlet{")
    ]


# -- source guard --------------------------------------------------------------


def test_no_colour_is_hardcoded_outside_the_theme():
    """Colours belong in theme.py; anywhere else they escape restyling."""
    offenders = []
    for path in sorted(PACKAGE.rglob("*")):
        if path.suffix not in (".py", ".j2") or path.name == "theme.py":
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if DEFAULT_SPELLINGS.search(line):
                offenders.append(f"{path.relative_to(PACKAGE)}:{number}: {line.strip()}")
    assert not offenders, "hardcoded default colour:\n" + "\n".join(offenders)


@pytest.mark.parametrize("group", [Colors(), Highlight()], ids=["colors", "highlight"])
def test_every_colour_role_derives_from_a_definition(group):
    """A role naming a colour directly (``ncblue!15``) would not follow with_colors."""
    defined = set(default_theme().colors.definitions)
    for f in fields(group):
        value = getattr(group, f.name)
        if f.type is not str or not value or "width" in f.name or "padding" in f.name:
            continue
        base = value.split("!")[0]
        assert base in defined | BUILTIN_COLORS, f"{f.name}={value!r}"


# -- rendered documents ------------------------------------------------------------


@pytest.mark.parametrize("poster", [False, True], ids=["slides", "poster"])
def test_new_primary_leaves_no_trace_of_the_default(tmp_path, poster):
    theme = default_theme().with_colors(primary=GREEN)
    latex = render(POSTER if poster else DECK, theme, tmp_path, poster=poster)
    assert f"\\definecolor{{primary}}{{RGB}}{{{GREEN_RGB}}}" in latex
    assert not default_trace_lines(latex)


@pytest.mark.parametrize("poster", [False, True], ids=["slides", "poster"])
@pytest.mark.parametrize(
    "theme",
    [default_theme(), default_theme().with_colors(primary=GREEN, accent="#C8A000")],
    ids=["default", "recoloured"],
)
def test_every_colour_used_is_defined(tmp_path, poster, theme):
    """An undefined colour is a LaTeX error - the symptom of a half-applied theme."""
    latex = render(POSTER if poster else DECK, theme, tmp_path, poster=poster)
    undefined = used_colors(latex) - defined_colors(latex) - BUILTIN_COLORS
    assert not undefined


def test_legacy_colour_names_follow_the_new_primary(tmp_path):
    """User templates written against ``ncblue`` must restyle too."""
    latex = render(DECK, default_theme().with_colors(primary=GREEN), tmp_path)
    assert "\\colorlet{ncblue}{primary}" in latex
    assert "\\colorlet{ncorange}{accent}" in latex


# -- graphics made outside LaTeX ---------------------------------------------------


def test_flowchart_style_follows_primary():
    program = flowcharts.gvpr_program(default_theme().with_colors(primary=GREEN))
    assert GREEN in program
    # The named class "blue" keeps its colour; nothing else may be the old primary.
    remaining = program.replace(default_theme().flowcharts.colors["blue"], "")
    assert DEFAULT_HEX not in remaining


def test_parser_draws_flowcharts_with_the_theme(tmp_path, monkeypatch):
    from autoslide.parser import MarkdownBeamerParser

    seen = {}

    def fake(source, output_dir, theme=None, **kwargs):
        seen["theme"] = theme
        return flowcharts.Flowchart(filename="x.pdf", width_in=1.0, height_in=1.0, shrink=1.0)

    monkeypatch.setattr(flowcharts, "generate_flowchart", fake)
    monkeypatch.setattr(flowcharts, "remove_stale", lambda *a: None)
    theme = default_theme().with_colors(primary=GREEN)
    MarkdownBeamerParser(output_dir=str(tmp_path / "out"), theme=theme).parse(
        "### S ###\n```flowchart\ndigraph { a -> b }\n```"
    )
    assert seen["theme"].primary_hex == GREEN


def test_parser_draws_plots_with_the_theme(tmp_path, monkeypatch):
    from autoslide.parser import MarkdownBeamerParser

    seen = {}

    def fake(*args, axis_color=None, **kwargs):
        seen["axis_color"] = axis_color

    monkeypatch.setattr(figures, "generate_figure_file", fake)
    monkeypatch.setattr(figures, "height_fraction", lambda *a, **kw: 1.0)
    theme = default_theme().with_colors(primary=GREEN)
    MarkdownBeamerParser(output_dir=str(tmp_path / "out"), theme=theme).parse(
        "### S ###\n```plot:\nplt.plot([1, 2])\n```"
    )
    assert seen["axis_color"] == GREEN


def test_plot_script_and_cache_key_follow_axis_colour():
    script = figures.create_matplotlib_script(
        "plt.plot([1])", BlockType.PLOT, "x.pdf", axis_color=GREEN
    )
    assert f"'{GREEN}'" in script and DEFAULT_HEX not in script
    green = figures.compute_figure_hash("c", BlockType.PLOT, False, axis_color=GREEN)
    assert green != figures.compute_figure_hash("c", BlockType.PLOT, False)


def test_icons_are_recoloured_not_reused(tmp_path, monkeypatch):
    """A cached icon PDF of the old colour must not be picked up after a restyle."""
    if not (Path(icons.ICONS_DIR) / "light" / "lightbulb-light.svg").exists():
        pytest.skip("Phosphor icons not installed")
    colours = []

    def fake_convert(source, pdf_path, color):
        colours.append(color)
        Path(pdf_path).write_bytes(b"%PDF")

    monkeypatch.setattr(icons, "convert_svg_to_pdf", fake_convert)
    default = icons.render_icon("lightbulb", str(tmp_path), default_theme())
    green = icons.render_icon(
        "lightbulb", str(tmp_path), default_theme().with_colors(primary=GREEN)
    )
    assert colours == [DEFAULT_HEX, GREEN]
    assert default != green


# -- loading the theme -------------------------------------------------------------


THEME_FILE = (
    "from autoslide.theme import default_theme\n"
    f"theme = default_theme().with_colors(primary='{GREEN}')\n"
)


@pytest.fixture
def run_cli(tmp_path, monkeypatch):
    """Run the CLI in tmp_path up to the .tex file (no LaTeX run); return its text."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "_compile", lambda *a: False)
    (tmp_path / "talk.md").write_text("### Slide ###\nHeading\n- a\n- b\n")

    def _run(*args):
        result = CliRunner().invoke(cli.main, ["talk.md", *args])
        tex = tmp_path / "talk-autoslide" / "talk.tex"
        return result, tex.read_text() if tex.exists() else ""

    return _run


def test_cli_loads_theme_file_next_to_markdown(tmp_path, run_cli):
    (tmp_path / "autoslide_theme.py").write_text(THEME_FILE)
    result, tex = run_cli()
    assert result.exit_code == 0, result.output
    assert f"\\definecolor{{primary}}{{RGB}}{{{GREEN_RGB}}}" in tex


def test_cli_loads_explicit_theme_file(tmp_path, run_cli):
    (tmp_path / "green.py").write_text(THEME_FILE)
    result, tex = run_cli("--theme", "green.py")
    assert result.exit_code == 0, result.output
    assert f"\\definecolor{{primary}}{{RGB}}{{{GREEN_RGB}}}" in tex


def test_cli_colour_flags_apply_to_one_run_only(tmp_path, run_cli):
    result, tex = run_cli("--primary-color", GREEN, "--accent-color", "#C8A000")
    assert result.exit_code == 0, result.output
    assert f"\\definecolor{{primary}}{{RGB}}{{{GREEN_RGB}}}" in tex
    assert "\\definecolor{accent}{RGB}{200,160,0}" in tex
    _, tex = run_cli()
    assert "\\definecolor{primary}{RGB}{10,45,100}" in tex


def test_cli_rejects_invalid_colour(run_cli):
    result, _ = run_cli("--primary-color", "darkgreen")
    assert result.exit_code != 0
    assert "#RRGGBB" in result.output


def test_theme_file_without_theme_is_an_error(tmp_path):
    (tmp_path / "autoslide_theme.py").write_text("x = 1\n")
    with pytest.raises(ValueError, match="must define `theme`"):
        load_theme(source_dir=str(tmp_path))


def test_launcher_maps_theme_path_into_the_container(tmp_path):
    (tmp_path / "talk.md").touch()
    (tmp_path / "green.py").touch()
    args = launcher.container_args(
        ["--primary-color", "#1E5631", "--theme", str(tmp_path / "green.py"),
         str(tmp_path / "talk.md")],
        tmp_path.resolve(),
    )
    assert args == ["--primary-color", "#1E5631", "--theme", "green.py", "talk.md"]
    args = launcher.container_args(
        [str(tmp_path / "talk.md"), f"--theme={tmp_path / 'green.py'}"],
        tmp_path.resolve(),
    )
    assert args == ["talk.md", "--theme=green.py"]
