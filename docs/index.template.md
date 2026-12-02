---
hide:
  - footer
---

<!-- Generated from docs/index.template.md by docs/build.py - edit the template, not index.md -->

# AutoSlide

Presentation slides in markdown, converted to LaTeX Beamer and then PDF. Layout, spacing and
annotations are computed for you: all the fun and none of the work. The input is plain text, so it is easy
to version, diff, and process.

## Installation

=== "With Docker (recommended)"

    The `autoslide` command runs the whole toolchain (TeX Live, Graphviz, RDKit, matplotlib, fonts and
    icons) inside a Docker image. You only need
    [Docker Desktop](https://www.docker.com/products/docker-desktop/) (macOS, Windows) or Docker Engine
    (Linux) and Python:

    ```bash
    pip install autoslide        # or: uv tool install autoslide / pipx install autoslide
    ```

    The first run builds the image locally, which takes a few minutes. Afterwards a deck renders in a
    second or two. After an upgrade the image is rebuilt automatically on next use; `autoslide --rebuild
    talk.md` forces a rebuild.

    The current directory is mounted into the container, so everything the deck uses (images, includes,
    a local theme) must lie in or below the directory you run `autoslide` from.

=== "Without Docker"

    If you have XeLaTeX, latexmk, pdfcrop, Ghostscript, Poppler, Graphviz and the Fira fonts installed,
    autoslide can run directly on your machine:

    ```bash
    pip install "autoslide[native]"
    autoslide --nodocker talk.md
    ```

    Icons are read from `icons/` in a source checkout or from `$AUTOSLIDE_ICONS`. Packages requested with
    `:requires:` are not installed automatically in this mode, only reported if missing.

## Getting started

Save this as `talk.md`:

<!-- example: 00-quickstart -->

and run

```console
$ autoslide talk.md
Parsed 2 slides (slides mode)
Generated talk-autoslide/talk.tex
Compiling LaTeX to PDF...
LaTeX compilation successful
PDF copied to /work/talk.pdf
```

The PDF lands next to the markdown file. Intermediate files and a cache for figures live in
`talk-autoslide/`, so re-running after a small edit is fast. `autoslide --help-cli` lists further
options such as `--no-cache` and `--tracing` (draws a frame around every block to debug
layouts).

## Features

### Title page

A level-five heading starts the title page. Lines of the form `:key: value` below it fill in the metadata.

<!-- example: 01-titlepage -->

### Section slides

A level-two heading produces a full-bleed divider slide.

<!-- example: 02-section -->

### Text and lists

A level-three heading starts a regular slide. Paragraphs, lists, inline math `$...$` and `*italic*` text work
as in markdown; other inline markup such as bold or inline code is not converted.

<!-- example: 03-lists -->

### Columns and icons

`-|-` on a line of its own starts a new column. A line `:icon-name: Heading` adds a
[Phosphor icon](https://phosphoricons.com/) in front of a heading.

<!-- example: 04-columns -->

### Sections within a slide

`---` splits a slide vertically into sections, each of which can have its own columns.

<!-- example: 05-sectionbreaks -->

### Tables and footnotes

Markdown tables are typeset with consistent rules. `[1] Text` defines a numbered footnote, referenced as
`[^1]`; `[*] Text` adds an unnumbered note at the bottom of the slide.

<!-- example: 06-tables -->

### Annotated equations

Each `[[ term ]] explanation` line below a `$$` equation attaches a label to that term. The term is found in
the typeset equation and the labels are placed around it without overlapping.

<!-- example: 07-equations -->

### Plots

A `plot` block is matplotlib code, executed with `np` and `plt` already imported and styled to match the
slides. Text after `plot:` becomes the caption.

<!-- example: 08-plot -->

### Schematics

`schematic` works like `plot`, but draws without axes ticks: useful for sketches and qualitative diagrams.

<!-- example: 09-schematic -->

### Code

Any other fenced block with a language is syntax highlighted.

<!-- example: 10-code -->

### Chemical structures

A `structure` block takes one SMILES per line. All molecules are drawn at the same scale, so sizes are
comparable across slides; in a column they stack vertically.

<!-- example: 11-structures -->

### Flowcharts

A `flowchart` block takes Graphviz DOT. Nodes and edges take a colour `class` (`blue`, `orange`, `red`,
`purple`, `green`, `grey`), clusters group nodes, and the direction is chosen automatically so that the chart
fits without shrinking the text, unless you set `rankdir`.

<!-- example: 12-flowcharts -->

### Images

`::: file: Caption` includes an image from the `assets/` directory next to the markdown file. A trailing
`*factor` on the file name scales it, e.g. `::: kernels.png*0.5:`.

<!-- example: 13-images -->

### Highlight boxes

`!!! Title` starts a box that stresses one statement: the title sits in a filled row, the lines below it
form the statement, and a thin bar runs down the left edge. The box spans the full width of the slide or
column it sits in. The statement ends at the next blank line and holds plain text and inline math only -
no lists, tables or `$$` equations. An icon in the title (`!!! :lightbulb: Title`) is drawn with a thin
ring instead of the usual filled disc. Colours and paddings come from `theme.highlight`.

<!-- example: 17-highlight -->

### Summary slides

A `?` before the title marks a summary slide with a highlighted header. The trailing `#` characters are
required for this marker.

<!-- example: 14-summary -->

### Progress bar

Every content slide carries a progress bar along its bottom edge, one segment per slide reached in the
current chapter (the slides after a `##` section heading). Title pages, section slides and hidden slides are
not counted. Its colour follows the theme's primary colour unless `colors.progress` is set in the theme.

<!-- example: 16-progress -->

## More syntax

| Syntax | Effect |
| --- | --- |
| `### ! Title ###` | Hidden slide, left out of the PDF |
| `// comment` | Ignored line |
| `># other.md` | Includes another markdown file at this position |
| `:requires: pyscf, ase>=3.22` | On the title page: extra pip packages for plot code, installed on first use into the Docker volume `autoslide-pkgs` |

## Customising the output

All LaTeX comes from Jinja2 templates in `autoslide/templates/` and every colour, font and length from the
`Theme` in `autoslide/theme.py`. A template is overridden by placing a file with the same relative name in
`autoslide-templates/` next to the markdown file, in `~/.config/autoslide/templates/`, or in a directory
listed in `$AUTOSLIDE_TEMPLATES`. A local `autoslide_theme.py` adjusts the theme, for example the spacing
between blocks:

```python
# autoslide_theme.py
from autoslide.theme import Spacing, default_theme

theme = default_theme().replace(spacing=Spacing(
    default="0.8em",
    gaps={"text": {"annotated_equation": "1.2em"}, "*": {"image": "0.5em"}},
))
```

See the [README](https://github.com/NablaChem/autoslide#customising-the-output) for the full list of
templates and their blocks.
