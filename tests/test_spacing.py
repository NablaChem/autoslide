"""Spacing between blocks: one function, two blocks, one lookup table."""

from dataclasses import replace

from autoslide.models import Block, BlockType
from autoslide.spacing import block_gap
from autoslide.theme import Spacing, default_theme


def _theme(default="1em", **gaps):
    return default_theme().replace(spacing=Spacing(default=default, gaps=gaps))


TEXT = Block(BlockType.TEXT, "x")
LIST = Block(BlockType.LIST, "- x")
IMAGE = Block(BlockType.IMAGE, "x.png")


def test_falls_back_to_default():
    assert block_gap(TEXT, LIST, _theme("7pt")) == "7pt"


def test_exact_pair_wins_over_wildcards():
    theme = _theme(text={"list": "1pt", "*": "2pt"}, **{"*": {"list": "3pt"}})
    assert block_gap(TEXT, LIST, theme) == "1pt"


def test_before_wildcard_wins_over_after_wildcard():
    theme = _theme(text={"*": "2pt"}, **{"*": {"list": "3pt"}})
    assert block_gap(TEXT, LIST, theme) == "2pt"


def test_after_wildcard():
    theme = _theme(**{"*": {"list": "3pt"}})
    assert block_gap(TEXT, LIST, theme) == "3pt"
    assert block_gap(LIST, TEXT, theme) == "1em"


def test_is_directional():
    theme = _theme(image={"text": "4pt"})
    assert block_gap(IMAGE, TEXT, theme) == "4pt"
    assert block_gap(TEXT, IMAGE, theme) == "1em"


def test_gap_appears_between_blocks_only(render):
    theme = _theme("13.5pt")
    latex = render("### Slide ###\nfirst\n\nsecond\n\nthird", theme=theme)
    assert latex.count("\\nointerlineskip\\vspace{13.5pt}") == 2


def test_each_column_is_spaced_on_its_own(render):
    theme = _theme("13.5pt")
    latex = render("### Slide ###\na\n\nb\n-|-\nc", theme=theme)
    assert latex.count("\\vspace{13.5pt}") == 1


def test_spacing_change_invalidates_the_cache():
    a = default_theme()
    b = a.replace(spacing=replace(a.spacing, default="9pt"))
    assert a.fingerprint() != b.fingerprint()
