import pytest

from autoslide.models import BlockType

MD = "!!! Central result\nThe cost scales as $\\mathcal{O}(N^3)$\nwith *system size*."


def test_highlight_block_type(parse):
    block = parse(MD)[0][0]
    assert block.type == BlockType.HIGHLIGHT
    assert block.metadata["title"] == "Central result"
    assert block.content == "The cost scales as $\\mathcal{O}(N^3)$\nwith *system size*."


def test_highlight_ends_at_blank_line(parse):
    blocks = parse(MD + "\n\nAfter the box.")[0]
    assert [b.type for b in blocks] == [BlockType.HIGHLIGHT, BlockType.TEXT]


def test_highlight_renders_box_with_title_and_inline_markup(render):
    latex = render("### Slide ###\n\n" + MD)
    assert "\\begin{tcolorbox}" in latex
    assert "title={\\mbox{Central result}}" in latex
    assert "\\textit{system size}" in latex
    assert "$\\mathcal{O}(N^3)$" in latex


def test_highlight_spans_column_width(render):
    latex = render("### Slide ###\n\n" + MD + "\n\n-|-\n\nRight column")
    assert "width=\\linewidth" in latex
    assert "\\begin{column}[t]{0.484\\textwidth}" in latex


def test_highlight_in_poster(render):
    latex = render("### Box\n\n" + MD + "\n\n=|=\n\n### Other\n\nText", poster=True)
    assert "\\begin{tcolorbox}" in latex


@pytest.mark.parametrize(
    "md, message",
    [
        ("!!!\nStatement", "needs a title"),
        ("!!! Title", "needs a statement"),
        ("!!! Title\n$$x = 1$$", "inline math only"),
        ("!!! Title\n- item", "cannot contain lists"),
        ("!!! Title\n| a | b |\n|---|---|", "cannot contain tables"),
        ("!!! Title\ntext\n!!! Other", "cannot be nested"),
    ],
)
def test_highlight_rejects_non_plain_content(parse, md, message):
    with pytest.raises(ValueError, match=message):
        parse(md, input_filename="talk.md")


def test_highlight_error_names_source_line(parse):
    with pytest.raises(ValueError, match=r"talk\.md:4:"):
        parse("### Slide ###\n\n!!! Title\n$$x$$", input_filename="talk.md")


def test_highlight_loads_tcolorbox_package(render):
    assert r"\usepackage{tcolorbox}" in render("### Slide ###\n\n" + MD)
