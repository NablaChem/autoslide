"""Render the documentation examples and assemble docs/index.md.

    python docs/build.py            # render changed examples, write index.md
    python docs/build.py --force    # re-render every example

Every ``examples/NN-name.md`` is rendered with the autoslide of this checkout
(in Docker) and each PDF page is converted to ``img/NN-name-P.png``. In
``index.template.md`` a line ``<!-- example: NN-name -->`` is replaced by the
example's markdown source and its rendered pages, so the source shown on the
page is always exactly what produced the images.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent
REPO = DOCS.parent
EXAMPLES = DOCS / "examples"
IMAGES = DOCS / "img"
MARKER = re.compile(r"^<!-- example: (\S+) -->$")

# Rendered width in pixels: slides are 16:9, posters A0 portrait
SLIDE_WIDTH = 1280
POSTER_WIDTH = 1200


def is_poster(source: str) -> bool:
    return "=|=" in source or "===" in source


def render(example: Path, force: bool) -> list:
    """Render one example, return its page images relative to docs/."""
    stem = example.stem
    pages = sorted(IMAGES.glob(f"{stem}-*.png"), key=lambda p: int(p.stem.rsplit("-", 1)[1]))
    if pages and not force and all(p.stat().st_mtime > example.stat().st_mtime for p in pages):
        return pages

    print(f"Rendering {example.name}", file=sys.stderr)
    env = dict(os.environ, PYTHONPATH=str(REPO))
    subprocess.run(
        [sys.executable, "-m", "autoslide.launcher", example.name],
        cwd=EXAMPLES, env=env, check=True,
    )
    pdf = EXAMPLES / f"{stem}.pdf"
    if not pdf.exists():
        sys.exit(f"{example.name} did not produce a PDF: see the LaTeX log above")
    for old in pages:
        old.unlink()
    width = POSTER_WIDTH if is_poster(example.read_text()) else SLIDE_WIDTH
    IMAGES.mkdir(exist_ok=True)
    subprocess.run(
        ["pdftoppm", "-png", "-scale-to-x", str(width), "-scale-to-y", "-1",
         str(pdf), str(IMAGES / stem)],
        check=True,
    )
    # pdftoppm pads page numbers depending on the page count: normalise to -P
    for image in IMAGES.glob(f"{stem}-*.png"):
        number = int(image.stem.rsplit("-", 1)[1])
        image.rename(IMAGES / f"{stem}-{number}.png")
    pdf.unlink()
    for build_dir in EXAMPLES.glob(f"{stem}-auto*"):
        shutil.rmtree(build_dir)
    return sorted(IMAGES.glob(f"{stem}-*.png"), key=lambda p: int(p.stem.rsplit("-", 1)[1]))


def example_block(stem: str, force: bool) -> str:
    example = EXAMPLES / f"{stem}.md"
    if not example.exists():
        sys.exit(f"index.template.md refers to missing example {example.name}")
    source = example.read_text().rstrip("\n")
    fence = "````"  # examples contain ``` blocks themselves
    pages = render(example, force)
    images = "\n\n".join(
        f"![{stem} page {i}]({page.relative_to(DOCS).as_posix()})"
        for i, page in enumerate(pages, start=1)
    )
    return (
        '=== "Rendered"\n\n'
        + _indent(images)
        + '\n\n=== "Markdown"\n\n'
        + _indent(f"{fence}markdown\n{source}\n{fence}")
    )


def _indent(text: str) -> str:
    return "\n".join(f"    {line}" if line else "" for line in text.splitlines())


def main() -> None:
    force = "--force" in sys.argv[1:]
    template = (DOCS / "index.template.md").read_text()
    out = []
    for line in template.splitlines():
        match = MARKER.match(line.strip())
        out.append(example_block(match.group(1), force) if match else line)
    (DOCS / "index.md").write_text("\n".join(out) + "\n")
    print("Wrote docs/index.md", file=sys.stderr)


if __name__ == "__main__":
    main()
