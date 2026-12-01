import os

import pytest
from pypdf import PdfReader

from autoslide import structures
from autoslide.layout import LayoutItem
from autoslide.models import Block, BlockType
from autoslide.parser import MarkdownBeamerParser
from autoslide.renderer import PosterRenderer, SlideRenderer
from autoslide.spacing import block_gap
from autoslide.theme import default_theme

BENZENE = "c1ccccc1"
CAFFEINE = "Cn1cnc2c1c(=O)n(C)c(=O)n2C"


@pytest.fixture
def deck_dir(tmp_path):
    """Output dir of a deck; generated assets land in ``tmp_path/assets``."""
    path = tmp_path / "deck"
    path.mkdir()
    return path


@pytest.fixture
def structures_dir(deck_dir):
    return deck_dir.parent / "assets" / "generated" / "structures"


@pytest.fixture
def fake_drawing(monkeypatch):
    """Replace RDKit drawing with an empty file; records drawn SMILES."""
    drawn = []

    def _draw(smiles, pdf_path, origin=""):
        drawn.append(smiles)
        open(pdf_path, "w").close()

    monkeypatch.setattr(structures, "draw_structure", _draw)
    return drawn


@pytest.fixture
def parse_deck(deck_dir):
    def _parse(text):
        return MarkdownBeamerParser("deck.md", str(deck_dir)).parse(text)

    return _parse


@pytest.fixture
def render_deck(parse_deck, deck_dir):
    def _render(text, poster=False):
        renderer_class = PosterRenderer if poster else SlideRenderer
        renderer = renderer_class(output_dir=str(deck_dir), no_cache=True)
        return renderer.render_document(parse_deck(text), "test")

    return _render


def pdf_size_pt(path):
    box = PdfReader(str(path)).pages[0].mediabox
    return float(box.width), float(box.height)


# -- parsing ----------------------------------------------------------------


def test_structure_block_type(parse_deck, fake_drawing):
    slides = parse_deck(f"```structure\n{BENZENE}\n```")
    assert slides[0][0].type == BlockType.STRUCTURE


def test_one_file_per_smiles_blank_lines_skipped(parse_deck, fake_drawing):
    slides = parse_deck(f"```structure\n  {BENZENE}  \n\n{CAFFEINE}\n```")
    block = slides[0][0]
    assert block.content == f"{BENZENE}\n{CAFFEINE}"
    assert len(block.metadata["files"]) == 2
    assert fake_drawing == [BENZENE, CAFFEINE]


def test_same_smiles_shares_file_and_is_drawn_once(parse_deck, fake_drawing):
    slides = parse_deck(
        f"### A\n\n```structure\n{BENZENE}\n```\n\n### B\n\n```structure\n{BENZENE}\n```"
    )
    assert slides[0][1].metadata["files"] == slides[1][1].metadata["files"]
    assert fake_drawing == [BENZENE]


def test_structure_between_list_items(parse_deck, fake_drawing):
    slides = parse_deck(f"- first\n```structure\n{BENZENE}\n```\n- second")
    assert [b.type for b in slides[0]] == [
        BlockType.LIST,
        BlockType.STRUCTURE,
        BlockType.LIST,
    ]


def test_unclosed_structure_block_raises(parse_deck, fake_drawing):
    with pytest.raises(ValueError, match="Unclosed structure block"):
        parse_deck(f"```structure\n{BENZENE}\n")


def test_empty_structure_block_raises(parse_deck, fake_drawing):
    with pytest.raises(ValueError, match="Empty structure block"):
        parse_deck("```structure\n\n```")


def test_invalid_smiles_raises_with_location(parse_deck):
    with pytest.raises(ValueError, match=r"deck\.md:3: Invalid SMILES.*C1CC"):
        parse_deck("### Slide\n\n```structure\nC1CC\n```")


def test_stale_structures_removed(parse_deck, fake_drawing, structures_dir):
    structures_dir.mkdir(parents=True)
    (structures_dir / "stale.pdf").write_text("")
    slides = parse_deck(f"```structure\n{BENZENE}\n```")
    assert os.listdir(structures_dir) == slides[0][0].metadata["files"]


# -- rendering --------------------------------------------------------------


def render_structure(deck_dir, has_columns):
    block = Block(BlockType.STRUCTURE, "", {"files": ["a.pdf", "b.pdf"]})
    renderer = SlideRenderer(output_dir=str(deck_dir), no_cache=True)
    return renderer.render_block(LayoutItem(block), has_columns)


def test_full_width_is_one_centred_row(deck_dir):
    latex = render_structure(deck_dir, has_columns=False)
    assert "\\makebox[\\linewidth]" in latex
    assert latex.count("\\vcenter") == 2
    assert latex.count("\\hfill") == 3  # before, between and after


def test_two_columns_are_stacked(deck_dir):
    latex = render_structure(deck_dir, has_columns=True)
    assert "\\makebox" not in latex
    assert "\\vcenter" not in latex
    assert "\\centering" in latex
    assert latex.count("generated/structures/") == 2
    assert f"\\vspace{{{default_theme().structures.stack_gap}}}" in latex


def test_two_column_slide_stacks_structures(render_deck, fake_drawing):
    latex = render_deck(f"- a\n```structure\n{BENZENE}\n{CAFFEINE}\n```\n-|-\n- b")
    assert "\\vcenter" not in latex
    assert latex.count("generated/structures/") == 2


def test_slide_scale_follows_bond_length(render_deck, fake_drawing):
    latex = render_deck(f"```structure\n{BENZENE}\n```")
    scale = structures.graphics_scale(default_theme().structures.bond_length)
    assert f"scale={scale}]" in latex


def test_poster_uses_poster_bond_length(render_deck, fake_drawing):
    latex = render_deck(f"### Box\n\n```structure\n{BENZENE}\n```", poster=True)
    scale = structures.graphics_scale(default_theme().structures.poster_bond_length)
    assert f"scale={scale}]" in latex


def test_gap_around_structure():
    structure = Block(BlockType.STRUCTURE, BENZENE)
    listing = Block(BlockType.LIST, "- a")
    assert block_gap(listing, structure) == "0.5em"
    assert block_gap(structure, listing) == "0.5em"


# -- scale ------------------------------------------------------------------


def test_graphics_scale_is_linear_in_bond_length():
    assert structures.graphics_scale("1.2cm") == pytest.approx(
        2 * structures.graphics_scale("0.6cm"), abs=1e-3
    )
    assert structures.graphics_scale("10mm") == structures.graphics_scale("1cm")


def test_graphics_scale_gives_bond_length():
    # 1 bond at scale s is BOND_PT * s big points; 1cm = 72/2.54 bp
    scale = structures.graphics_scale("1cm")
    assert structures.BOND_PT * scale == pytest.approx(72 / 2.54, rel=1e-3)


@pytest.mark.parametrize("length", ["1em", "0.5\\textwidth", "big"])
def test_graphics_scale_rejects_relative_lengths(length):
    with pytest.raises(ValueError, match="absolute length"):
        structures.graphics_scale(length)


# -- drawing ----------------------------------------------------------------


def test_drawing_is_cropped_and_at_fixed_scale(tmp_path):
    drawn = structures.generate_structures([BENZENE, CAFFEINE], str(tmp_path))
    benzene_w, benzene_h = pdf_size_pt(tmp_path / drawn[0].filename)
    caffeine_w, _ = pdf_size_pt(tmp_path / drawn[1].filename)
    bond = structures.BOND_PT
    # A hexagon is sqrt(3) bonds wide and 2 bonds tall (vertex up), plus
    # the line width; no canvas margin survives the crop.
    assert benzene_w / bond == pytest.approx(3**0.5, abs=0.4)
    assert benzene_h / bond == pytest.approx(2, abs=0.4)
    assert caffeine_w / bond == pytest.approx(4.76, abs=0.3)


def test_ring_size_independent_of_companions(tmp_path):
    """The same molecule drawn alone or next to a big one has the same size."""
    alone = structures.generate_structures([BENZENE], str(tmp_path / "a"))
    together = structures.generate_structures(
        [CAFFEINE, BENZENE], str(tmp_path / "b")
    )
    assert pdf_size_pt(tmp_path / "a" / alone[0].filename) == pytest.approx(
        pdf_size_pt(tmp_path / "b" / together[1].filename)
    )
