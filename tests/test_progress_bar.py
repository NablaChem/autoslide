import re

from autoslide.layout import chapter_progress

DECK = """##### Talk #####

### Intro ###
Before any chapter

## Chapter A

### A1 ###
text

### A2 ###
text

## Chapter B

### B1 ###
text

### ! Hidden ###
text

### ? Summary ###
text
"""


def test_two_slides_reach_one_then_two_of_two(parse):
    slides = parse("## A\n\n### One ###\nx\n\n### Two ###\ny")
    assert chapter_progress(slides) == [None, (1, 2), (2, 2)]


def test_progress_across_chapters(parse):
    # cover, intro, divider A, A1, A2, divider B, B1, hidden, summary
    assert chapter_progress(parse(DECK)) == [
        None, (1, 1), None, (1, 2), (2, 2), None, (1, 2), None, (2, 2),
    ]


SEGMENT = re.compile(
    r"\[xshift=([\d.]+)\\paperwidth\]current page.south west\) "
    r"rectangle \+\+\(\{?([\d.]+)\\paperwidth(-1pt)?\}?,1pt\)"
)


def _bars(latex):
    """Segments of each slide's bar as (start, width, gap) tuples."""
    frames = latex.split("\\begin{frame}")[1:]
    return [SEGMENT.findall(frame) for frame in frames]


def test_bar_has_one_segment_per_slide_reached(render):
    latex = render("## A\n\n### One ###\nx\n\n### Two ###\ny\n\n### Three ###\nz")
    first = ("0.0000", "0.3333", "-1pt")
    second = ("0.3333", "0.3333", "-1pt")
    assert _bars(latex)[-3:] == [
        [first],
        [first, second],
        # The chapter's last segment runs to the page edge
        [first, second, ("0.6667", "0.3333", "")],
    ]


def test_no_bar_on_cover_or_divider(render):
    latex = render("##### Talk #####\n\n## A")
    assert "rectangle ++(" not in latex


def test_no_bar_on_poster(render):
    latex = render("##### Poster #####\n\n### Box ###\ntext", poster=True)
    assert "rectangle ++(" not in latex
