# AutoSlide

Presentation slides in markdown, converted to LaTeX Beamer and then PDF with automatic annotations for equations: all the fun and none of the work! LLM-friendly.

![Annotated equations](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-04-equations.png)

is generated from this:

```markdown
### Kernel Ridge Regression (KRR)

$$\mathbf{K}_{ij} = {k}(\mathbf{x}_i, \mathbf{x}_j)$$
[[ {k} ]] Kernel function
[[ \mathbf{x}_i, \mathbf{x}_j ]] Features of training points
[[ \mathbf{K}_{ij} ]] Kernel matrix element

$$\mathbf{w} = (\mathbf{K} + \lambda\, \mathbf{I}_N)^{-1}\mathbf{y}$$
[[ \mathbf{K} ]] Kernel matrix ($N\times N$)
[[ \mathbf{w} ]] Model weights
[[ \lambda ]] Regularization
[[ \mathbf{I}_N ]] Identity matrix ($N\times N$)
[[ \mathbf{y} ]] Training labels

$$\hat y(\mathbf{x}_q) = \sum_{i=1}^{ N } w_i {k}(\mathbf{x}_i, \mathbf{x}_q)$$
[[ \hat y ]] Prediction
[[ \mathbf{x}_q ]] Query
[[ w_i ]] Weight of $i$-th training point
[[ \mathbf{x}_i ]] Training point features
```


## Examples

### Title Page

![Title page](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-01-titlepage.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-01-titlepage.md)

### Section Slide

![Section slide](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-02-section.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-02-section.md)

### Two-Column Layout with Icons and Table

![Two-column layout](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-03-twocolumns.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-03-twocolumns.md)

### Annotated Equations

![Annotated equations](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-04-equations.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-04-equations.md)

### Matplotlib Plots

![Matplotlib plot](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-05-plot.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-05-plot.md)

### Code Blocks

![Code block](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-06-code.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-06-code.md)

### Section Breaks

![Section breaks](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-07-sectionbreaks.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-07-sectionbreaks.md)

### Summary Slide

![Summary slide](https://raw.githubusercontent.com/NablaChem/autoslide/main/examples/example-08-summary.png)

[→ Source](https://github.com/NablaChem/autoslide/blob/main/examples/example-08-summary.md)

## Syntax Reference

### Slide Types

- `##### Title #####` - Title page
- `## Section` - Section slide
- `### Slide Title` - Regular slide
- `### !Hidden` - Hidden slide
- `### ?Summary` - Summary slide with orange header

### Layout

- `-|-` - Column break
- `---` - Section break within columns

### Content

- `$$ equation $$` with `[[ term ]] explanation` - Annotated equations
- `:::image.pdf: Caption` - Images
- ````plot: Caption` - Matplotlib plots with axes
- ````schematic: Caption` - Matplotlib diagrams without tick marks
- ````structure` - Chemical structures, one SMILES per line, drawn at a fixed scale (a row on full-width slides, stacked in columns)
- ````flowchart[:caption]` - Graphviz DOT flowcharts styled by the theme: nodes and edges take a colour `class` (blue, orange, red, purple, green, grey), clusters group; edges are routed orthogonally, text matches plot axis labels, direction is chosen automatically unless `rankdir` is set
- ````language` - Syntax-highlighted code
- `| Header |` - Tables
- `!!! Title` followed by a statement - Highlight box (plain text and inline math only)
- `[1] Text` - Numbered footnote
- `[*] Text` - Unnumbered footnote
- `// Comment` - Ignored
- `># file.md` - Include file
- `:icon:` - Icons in headings, https://phosphoricons.com/


## Customising the output

All LaTeX comes from Jinja2 templates in `autoslide/templates/`, and every
colour, font and length from the `Theme` in `autoslide/theme.py`. Templates use
LaTeX-safe delimiters: `<% ... %>` for statements, `<< ... >>` for expressions,
`<# ... #>` for comments.

### Theme file and colours

autoslide uses the first theme it finds: `--theme FILE`, then
`autoslide_theme.py` next to the markdown, then
`~/.config/autoslide/autoslide_theme.py` (with `--nodocker` only, since Docker
can't see your home directory). The file is plain Python that sets `theme`:

```python
# autoslide_theme.py
from autoslide.theme import default_theme

theme = default_theme().with_colors(primary="#1E5631")  # dark green
```

Every colour comes from two base colours: `primary` (frame titles, headings,
tables, icons, plot axes, flowcharts) and `accent` (section titles, highlight
boxes). Tints are xcolor expressions such as `primary!15`, so they change
along with the base colour. To change the colours for a single run without
editing any file, use:

```bash
autoslide talk.md --primary-color '#1E5631' --accent-color '#C8A000'
```

### Overriding a template

Drop a file with the same relative name into a template directory - searched in
this order:

1. `$AUTOSLIDE_TEMPLATES` (`:`-separated list of directories)
2. `autoslide-templates/` next to your markdown file
3. `~/.config/autoslide/templates/`

The built-in versions stay reachable under the `autoslide/` prefix, so an
override usually replaces just one named block:

```jinja
<# my-talk/autoslide-templates/slides/frame.tex.j2 #>
<% extends "autoslide/slides/frame.tex.j2" %>
<% block footnotes %>
\parbox[t]{\textwidth}{\tiny <% include "blocks/footnotes.tex.j2" %>}
<% endblock %>
```

Editing a template invalidates the output cache automatically.

### Spacing between blocks

Every block renders as a tight box with no space of its own above or below.
The gap between two consecutive blocks in a column comes from one function,
`spacing.block_gap(before, after)`, which sees only those two blocks. By
default it looks the pair up in `theme.spacing`, keyed by block type with `*`
as a wildcard:

```python
# autoslide_theme.py
from autoslide.theme import Spacing, default_theme

theme = default_theme().replace(spacing=Spacing(
    default="0.8em",
    gaps={"text": {"annotated_equation": "1.2em"}, "*": {"image": "0.5em"}},
))
```

### What each template does

| Template | Renders |
| --- | --- |
| `preamble.tex.j2` | Shared preamble for slides, posters and the annotation-measurement pass. Blocks: `documentclass`, `fonts`, `colors`, `geometry`, `frame_furniture`, `lists`, `footnotes`, `math`, `packages`, `code_styles`, `spacing`, `extra` |
| `slides/document.tex.j2` | The presentation as a whole |
| `slides/frame.tex.j2` | A content slide, including the `?summary` variant |
| `slides/layout.tex.j2` | Sections (`---`) and columns (`-\|-`) |
| `slides/title_page.tex.j2` | Cover slide |
| `slides/section_slide.tex.j2` | Full-bleed divider slide |
| `poster/document.tex.j2`, `poster/layout.tex.j2`, `poster/box.tex.j2` | Poster, its column bands, and one `###` box |
| `blocks/*.tex.j2` | One block each: `list`, `table`, `image`, `equation`, `footnotes`, `icon`, `tracing` |
| `measure/document.tex.j2` | Throwaway document whose log reports annotation geometry |

## Installation

The `autoslide` command runs everything in Docker, so the only requirements are
[Docker Desktop](https://www.docker.com/products/docker-desktop/) (macOS,
Windows) or Docker Engine (Linux), plus Python to install the command. The same steps
work on macOS, Linux and Windows:

```bash
pip install autoslide        # or: uv tool install autoslide / pipx install autoslide
```

The first run builds the Docker image locally (a few minutes: it downloads a
minimal TeX Live, Graphviz, RDKit, matplotlib, the Fira fonts and the Phosphor
icons). After that a deck starts in a second or two. After `pip install -U
autoslide` the image is rebuilt on next use; `autoslide --rebuild talk.md`
forces it.

## Usage

Run `autoslide` in the directory containing your markdown:

```bash
$ autoslide lecture.md
Parsed 15 slides
Generating 8 figures...
Generated lecture-autoslide/lecture.tex
Compiling LaTeX to PDF...
LaTeX compilation successful
PDF copied to /work/lecture.pdf
```

AutoSlide creates an output directory, generates LaTeX, compiles to PDF, and
copies the result back. The current directory is mounted into the container
(as `/work`), so the output directory, its cache, `assets/`, a local
`autoslide_theme.py` and `autoslide-templates/` all live on your machine just
as with a local install. Everything the deck uses - images, `># includes` -
must therefore lie in or below the directory you run `autoslide` from.
`autoslide --help-cli` lists autoslide's own options (`--no-cache`,
`--poster`, ...), which are passed through.

### Extra Python packages for plots

Plot code that needs more than numpy, scipy and matplotlib declares it on the
title slide, one or more comma-separated pip requirements per line:

```markdown
##### Electronic Structure
:author: A. Author
:requires: pyscf, ase>=3.22
```

Missing packages are installed on first use into the Docker volume
`autoslide-pkgs` and stay there for every later run and every deck. Packages
autoslide itself relies on keep the versions of the image. `docker volume rm
autoslide-pkgs` starts over.

### Without Docker

With XeLaTeX, latexmk, pdfcrop, Ghostscript, Poppler, Graphviz and the Fira
fonts installed locally, `--nodocker` runs autoslide directly on your machine:

```bash
pip install "autoslide[native]"
autoslide --nodocker lecture.md
```

Icons are read from `icons/` in a source checkout or from `$AUTOSLIDE_ICONS`;
`:requires:` packages are not installed, only reported if missing.
