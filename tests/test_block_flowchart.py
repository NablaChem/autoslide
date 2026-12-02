import re
import subprocess

import pytest

from autoslide import figures, flowcharts
from autoslide.models import Block, BlockType
from autoslide.parser import MarkdownBeamerParser
from autoslide.renderer import SlideRenderer
from autoslide.spacing import block_gap
from autoslide.theme import default_theme

SHORT = 'digraph { a [label="A"]; b [label="B"]; a -> b; }'
LONG = (
    "digraph { "
    + " -> ".join(f'n{i}' for i in range(5))
    + "; "
    + " ".join(f'n{i} [label="Long step label {i}"];' for i in range(5))
    + " }"
)


def styled(source, rankdir="TB"):
    """The DOT the gvpr theme pass produces."""
    return subprocess.run(
        ["gvpr", "-c", "-a", rankdir, flowcharts.gvpr_program()],
        input=source, capture_output=True, text=True, check=True,
    ).stdout


@pytest.fixture
def deck_dir(tmp_path):
    path = tmp_path / "deck"
    path.mkdir()
    return path


@pytest.fixture
def charts_dir(deck_dir):
    return deck_dir.parent / "assets" / "generated" / "flowcharts"


def parse(deck_dir, text):
    return MarkdownBeamerParser("deck.md", str(deck_dir)).parse(text)


# -- styling -----------------------------------------------------------------


def test_theme_pass_sets_class_style_and_ncblue_text():
    out = styled('digraph { a [class=orange, shape=ellipse]; b; a -> b [class=red, style=dashed]; }')
    fc = default_theme().flowcharts
    assert fc.colors["orange"] in out
    assert flowcharts.tint(fc.colors["orange"], fc.fill_strength) in out
    assert "ellipse" not in out and "dashed" not in out
    assert fc.colors["red"] in out
    # Box text is ncblue, the edge label takes the red of its arrow.
    text_color = default_theme().flowchart_text_color
    assert text_color == "#0A2D64"
    assert len(re.findall(rf'\bfontcolor="{text_color}"', out)) == 2
    assert f'fontcolor="{fc.colors["red"]}"' in out


def test_unclassed_edge_label_is_default_colour():
    out = styled('digraph { a -> b [label="x"]; }')
    color = default_theme().flowchart_default_color
    assert len(re.findall(rf'\bfontcolor="{color}"', out)) == 3


def test_clusters_default_to_light_grey_also_nested():
    out = styled("digraph { subgraph cluster_a { subgraph cluster_b { x; } y; } }")
    fc = default_theme().flowcharts
    assert fc.cluster_fill_strength < fc.fill_strength
    assert out.count(flowcharts.tint(fc.grey, fc.cluster_fill_strength)) == 2


def test_cluster_label_top_left_in_edge_label_size():
    out = styled('digraph { subgraph cluster_a { label="Group"; x; } }')
    node_size, edge_size = flowcharts.text_sizes(is_poster=False)
    assert "labeljust=l" in out and "labelloc=t" in out
    assert f"fontsize={edge_size:g}" in out


def test_orthogonal_edges_light_font():
    out = styled("digraph { a -> b; }")
    assert "splines=ortho" in out
    assert 'fontname="Fira Sans Light"' in out


def test_explicit_rankdir_is_kept():
    assert "rankdir=TB" in styled("digraph { rankdir=TB; a -> b; }", "LR")
    assert "rankdir=LR" in styled("digraph { a -> b; }", "LR")


def test_tint():
    assert flowcharts.tint("#000000", 0.25) == "#BFBFBF"
    assert flowcharts.tint("#0A2D64", 1.0) == "#0A2D64"


def test_unknown_class_warns(tmp_path, capsys):
    flowcharts.generate_flowchart('digraph { a [class=magenta]; }', str(tmp_path), origin="d.md:3")
    assert "d.md:3" in capsys.readouterr().err


# -- direction and size ------------------------------------------------------


def test_short_chain_is_a_row_even_in_a_column(tmp_path):
    chart = flowcharts.generate_flowchart(SHORT, str(tmp_path), has_columns=True)
    assert chart.width_in > chart.height_in
    assert chart.shrink == 1


def test_long_chain_runs_down_in_a_column(tmp_path, capsys):
    chart = flowcharts.generate_flowchart(LONG, str(tmp_path), has_columns=True)
    assert chart.height_in > chart.width_in
    assert "Warning" not in capsys.readouterr().err


def test_too_large_is_shrunk_to_canvas_with_warning(tmp_path, capsys):
    source = "digraph { rankdir=LR; " + LONG[len("digraph {"):]
    chart = flowcharts.generate_flowchart(source, str(tmp_path), has_columns=True)
    canvas = figures.canvas_size(has_columns=True)
    assert chart.shrink < 1
    assert chart.width_in * chart.shrink == pytest.approx(canvas[0])
    assert "shrunk" in capsys.readouterr().err


def test_placement_uses_figure_scale():
    # A chart as tall as the figure canvas gets the figure height limit.
    assert flowcharts.placed_height(5.625, 1.0, 0.76, False) == "0.7600\\textheight"
    assert flowcharts.placed_height(5.625, 0.5, 0.76, False) == "0.3800\\textheight"


def test_cached_pdf_is_reused(tmp_path, monkeypatch):
    flowcharts.generate_flowchart(SHORT, str(tmp_path))
    monkeypatch.setattr(flowcharts, "draw", lambda *a, **k: pytest.fail("redrawn"))
    flowcharts.generate_flowchart(SHORT, str(tmp_path))


def test_canvas_is_part_of_the_cache_key(tmp_path):
    full = flowcharts.generate_flowchart(SHORT, str(tmp_path), has_columns=False)
    column = flowcharts.generate_flowchart(SHORT, str(tmp_path), has_columns=True)
    assert full.filename != column.filename


def test_graphviz_error_names_origin(tmp_path):
    with pytest.raises(ValueError, match="d.md:7"):
        flowcharts.generate_flowchart("digraph { a -> ", str(tmp_path), origin="d.md:7")


# -- parsing and rendering ---------------------------------------------------


def test_parse_block_with_caption(deck_dir, charts_dir):
    slides = parse(deck_dir, f"### S\n\n```flowchart:Data flow\n{SHORT}\n```")
    block = slides[0][-1]
    assert block.type == BlockType.FLOWCHART
    assert block.metadata["caption"] == "Data flow"
    assert (charts_dir / block.metadata["file"]).exists()


def test_stale_flowcharts_removed(deck_dir, charts_dir):
    parse(deck_dir, f"```flowchart\n{SHORT}\n```")
    parse(deck_dir, f"```flowchart\n{LONG}\n```")
    assert len(list(charts_dir.iterdir())) == 1


def test_unclosed_and_empty_blocks(deck_dir):
    with pytest.raises(ValueError, match="Unclosed"):
        parse(deck_dir, "```flowchart\ndigraph { a }")
    with pytest.raises(ValueError, match="Empty"):
        parse(deck_dir, "```flowchart\n\n```")


def test_render(deck_dir):
    slides = parse(deck_dir, f"### S\n\n```flowchart:Data flow\n{SHORT}\n```")
    latex = SlideRenderer(output_dir=str(deck_dir), no_cache=True).render_document(slides, "t")
    assert "../assets/generated/flowcharts/" in latex
    assert "\\makebox[\\linewidth]{\\includegraphics[height=" in latex
    assert "Data flow" in latex


def test_spacing_like_structures():
    chart = Block(BlockType.FLOWCHART, "")
    text = Block(BlockType.TEXT, "x")
    image = Block(BlockType.IMAGE, "x")
    assert block_gap(text, chart) == "0.5em"
    assert block_gap(chart, text) == "0.5em"
    # Merging the duplicated "*" key restored the text -> image gap.
    assert block_gap(text, image) == "0.5em"


# -- layout geometry ---------------------------------------------------------

LOOP = """digraph {
  measure [label="Measure"]; check [label="Converged?"]; model [label="Model"];
  report [label="Report"];
  measure -> check; check -> measure [label="no"];
  model -> check; check -> report [label="yes"];
}"""

LABELLED_CHAIN = """digraph {
  a [label="Ethanol"]; b [label="Acetaldehyde"]; c [label="Acetic acid"];
  a -> b [label="[O]"]; b -> c [label="[O]"]; c -> a [label="back"];
}"""


def layout_of(source, rankdir, tmp_path):
    return flowcharts.draw(
        source, flowcharts.gvpr_program(), flowcharts.label_program(), rankdir,
        str(tmp_path / f"{rankdir}.pdf"),
    )


def ink_margins_bp(pdf_path, dpi=600):
    """Blank space between the ink and each page edge (top, bottom, left, right)."""
    import numpy as np
    from autoslide.ink import binary_ink_mask, rasterize_pdf_page

    mask = binary_ink_mask(rasterize_pdf_page(str(pdf_path), dpi=dpi))
    rows, cols = np.where(mask.any(1))[0], np.where(mask.any(0))[0]
    px = 72 / dpi
    return (
        rows[0] * px, (mask.shape[0] - 1 - rows[-1]) * px,
        cols[0] * px, (mask.shape[1] - 1 - cols[-1]) * px,
    )


BOXED = """digraph {
  subgraph cluster_g { label="Group"; a [label="Input", class=green]; b [label="Step"]; }
  c [label="Output"]; a -> b -> c; c -> b;
}"""


@pytest.mark.parametrize("source", [SHORT, BOXED], ids=["boxes", "cluster"])
@pytest.mark.parametrize("rankdir", ["LR", "TB"])
def test_padding_is_one_line_width_on_every_side(tmp_path, rankdir, source):
    layout_of(source, rankdir, tmp_path)
    line = default_theme().flowcharts.line_width
    margins = ink_margins_bp(tmp_path / f"{rankdir}.pdf")
    # Raster resolution is 0.12 bp; grey cluster borders are half as thick.
    for margin in margins:
        assert line - 0.4 <= margin <= line + 0.4


def test_page_is_tight_around_moved_labels(tmp_path):
    """dot reserves room for labels elsewhere; the page must not keep it."""
    layout = layout_of(LABELLED_CHAIN, "TB", tmp_path)
    x0, y0, x1, y1 = (float(v) for v in layout["bb"].split(","))
    ink = [flowcharts.label_box(e) for e in layout["edges"]] + flowcharts.node_boxes(layout)
    ink += [s for e in layout["edges"] for s in flowcharts.edge_segments(e)]
    assert max(box[2] for box in ink) == pytest.approx(x1, abs=1.0)
    assert min(box[0] for box in ink) == pytest.approx(x0, abs=1.0)
    assert max(box[3] for box in ink) == pytest.approx(y1, abs=1.0)
    assert min(box[1] for box in ink) == pytest.approx(y0, abs=1.0)


@pytest.mark.parametrize("rankdir", ["LR", "TB"])
def test_edge_labels_keep_their_gap_to_their_own_edge(tmp_path, rankdir):
    layout = layout_of(LABELLED_CHAIN, rankdir, tmp_path)
    gap = default_theme().flowcharts.edge_label_gap
    labelled = [e for e in layout["edges"] if flowcharts.label_box(e)]
    assert len(labelled) == 3
    for edge in labelled:
        box = flowcharts.label_box(edge)
        own = min(flowcharts.box_distance(box, s) for s in flowcharts.edge_segments(edge))
        assert own == pytest.approx(gap, abs=1.0), flowcharts.edge_name(layout, edge)
        for other in layout["edges"]:
            for segment in flowcharts.edge_segments(other):
                assert flowcharts.box_distance(box, segment) > 0
        for node in flowcharts.node_boxes(layout):
            assert flowcharts.box_distance(box, node) > 0
        for other in labelled:
            if other is not edge:
                assert flowcharts.box_distance(box, flowcharts.label_box(other)) > 0


def test_moved_labels_stay_on_the_page(tmp_path):
    layout = layout_of(LABELLED_CHAIN, "TB", tmp_path)
    x0, y0, x1, y1 = (float(v) for v in layout["bb"].split(","))
    for edge in layout["edges"]:
        box = flowcharts.label_box(edge)
        assert x0 <= box[0] and box[2] <= x1 and y0 <= box[1] and box[3] <= y1


@pytest.mark.parametrize("rankdir", ["LR", "TB"])
def test_step_and_way_back_are_not_drawn_on_top_of_each_other(tmp_path, rankdir):
    layout = layout_of(LOOP, rankdir, tmp_path)
    assert flowcharts.overlapping_edges(layout, default_theme().flowcharts.min_edge_gap) == []


def test_only_one_edge_of_a_two_way_pair_is_weighted():
    out = styled("digraph { a -> b; b -> a; b -> c; }")
    assert out.count("weight=10") == 1


def test_overlap_detection():
    layout = {
        "objects": [{"_gvid": 0, "name": "a"}, {"_gvid": 1, "name": "b"}],
        "edges": [
            {"tail": 0, "head": 1, "pos": "e,100,10 0,10 0,10 90,10 90,10"},
            {"tail": 1, "head": 0, "pos": "e,0,11.5 100,11.5 100,11.5 10,11.5 10,11.5"},
        ],
    }
    assert flowcharts.overlapping_edges(layout, 4.0) == [("a->b", "b->a")]
    layout["edges"][1]["pos"] = "e,0,20 100,20 100,20 10,20 10,20"
    assert flowcharts.overlapping_edges(layout, 4.0) == []


def test_overlap_warning(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(flowcharts, "overlapping_edges", lambda layout, gap: [("a->b", "b->a")])
    flowcharts.generate_flowchart(SHORT, str(tmp_path), origin="d.md:9")
    assert "d.md:9: Warning: flowchart edges a->b and b->a" in capsys.readouterr().err
