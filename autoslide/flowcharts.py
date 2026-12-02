"""Graphviz flowcharts for ```flowchart blocks (plain DOT source).

The block only says *what* is connected: nodes with a ``label`` and an
optional colour ``class`` (``blue``, ``orange``, ``red``, ``purple``,
``green``, ``grey``), edges with an optional label and class, clusters
(``subgraph cluster_x``) to group nodes. *How* it looks comes entirely from
``theme.flowcharts``: :func:`gvpr_program` compiles that style table into a
gvpr script which stamps the attributes onto the graph before ``dot`` lays it
out, overriding whatever the source said about shapes, colours, fonts and
line widths. That keeps every flowchart in a deck homogeneous.

Size works like the generated figures: the PDF is drawn in the units of the
figure canvas (font sizes match the plots' axis and tick labels), its page is
dot's bounding box padded by one line width, and it is placed at the same scale as a figure, so text has the same size
in every flowchart regardless of the graph's extent. The canvas of the
context (full width, column, poster) is only an upper bound: a graph larger
than that is shrunk to just fit it, with a warning.

Edges are routed orthogonally; :func:`label_program` then moves each edge
label next to its own edge, which dot's orthogonal router does not do.

Unless the source sets ``rankdir``, both directions are laid out and the one
that fits the canvas unscaled with the least height wins - a short chain
becomes a row even in a column, a long one runs top to bottom.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple

from . import figures
from .theme import Theme, default_theme

#: Bump when the drawing pipeline changes so cached PDFs are regenerated.
_VERSION = "2"

#: PDF big points per inch; dot and the figure canvases use the same unit.
BP_PER_INCH = 72.0

#: Directions tried when the source does not set ``rankdir``.
DIRECTIONS = ("LR", "TB")


@dataclass
class Flowchart:
    #: Filename inside ``assets/generated/flowcharts``.
    filename: str
    #: Size of the generated PDF in inches (including padding).
    width_in: float
    height_in: float
    #: Factor the drawing must be shrunk by to fit the canvas (1 = fits).
    shrink: float


def text_sizes(is_poster: bool) -> Tuple[float, float]:
    """(node label, edge label) font size in pt at canvas scale.

    Node labels match the plots' axis labels, edge labels their tick labels.
    """
    style = figures.PLOT_STYLE
    scale = 1.0 if is_poster else style["slide_text_scale"]
    return style["label_size"] * scale, style["tick_size"] * scale


def placement_reference_height(is_poster: bool) -> float:
    """Canvas height (in) whose figures fill the image height limit.

    Flowcharts are placed at the scale of this canvas everywhere: on slides
    both figure canvases share it, on posters the full-width one is used for
    the time being.
    """
    return figures.canvas_size(has_columns=False, is_poster=is_poster)[1]


def tint(hex_color: str, strength: float) -> str:
    """``hex_color`` mixed with white; ``strength`` 1 is the colour itself."""
    rgb = [int(hex_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    mixed = [round(255 - (255 - c) * strength) for c in rgb]
    return "#" + "".join(f"{c:02X}" for c in mixed)


def _q(value) -> str:
    """A gvpr string literal."""
    return json.dumps(str(value))


def _assignments(target: str, attrs: dict) -> str:
    return " ".join(f"{target}.{key} = {_q(value)};" for key, value in attrs.items())


def _class_dispatch(target: str, styles: dict, default: str) -> str:
    """gvpr if/else chain assigning the attributes of ``target``'s class."""
    branches = []
    for name, attrs in styles.items():
        if name == default:
            continue
        branches.append(f'if ({target}.class == {_q(name)}) {{ {_assignments(target, attrs)} }}')
    branches.append(f"{{ {_assignments(target, styles[default])} }}")
    return "\n    else ".join(branches)


def gvpr_program(theme: Optional[Theme] = None, is_poster: bool = False) -> str:
    """The gvpr script that applies ``theme.flowcharts`` to a graph.

    ``ARGV[0]`` is the ``rankdir`` used when the source sets none.
    """
    theme = theme or default_theme()
    fc = theme.flowcharts
    node_size, edge_size = text_sizes(is_poster)
    text = {"fontname": fc.font, "fontcolor": theme.flowchart_text_color}

    def box(color: str, pen: float, filled: bool) -> dict:
        attrs = {"shape": "box", "color": color, "penwidth": pen, "margin": fc.node_margin}
        if filled:
            attrs.update(style="filled", fillcolor=tint(color, fc.fill_strength))
        else:
            attrs.update(style="solid", fillcolor="none")
        return {**attrs, **text, "fontsize": node_size}

    def cluster(color: str, pen: float) -> dict:
        return {
            "style": "filled",
            "color": color,
            "fillcolor": tint(color, fc.cluster_fill_strength),
            "penwidth": pen,
            "margin": fc.cluster_margin,
            "labeljust": "l",
            "labelloc": "t",
            **text,
            "fontsize": edge_size,
        }

    def edge(color: str) -> dict:
        return {
            "color": color,
            "penwidth": fc.line_width,
            "style": "solid",
            "arrowhead": "normal",
            "arrowtail": "normal",
            "arrowsize": fc.arrow_size,
            **text,
            # Edge labels take their arrow's colour; all other text is
            # text_color.
            "fontcolor": color,
            "fontsize": edge_size,
            "labelfontcolor": color,
            "labelfontname": fc.font,
            "labelfontsize": edge_size,
        }

    colors = {"default": theme.flowchart_default_color, **fc.colors}
    node_styles = {"default": box(theme.flowchart_default_color, fc.line_width, filled=False)}
    edge_styles = {name: edge(color) for name, color in colors.items()}
    cluster_styles = {"default": cluster(fc.grey, fc.grey_line_width)}
    for name, color in fc.colors.items():
        node_styles[name] = box(color, fc.line_width, filled=True)
        cluster_styles[name] = cluster(color, fc.grey_line_width)
    node_styles["grey"] = box(fc.grey, fc.grey_line_width, filled=True)
    cluster_styles["grey"] = cluster_styles["default"]
    edge_styles["grey"] = edge(fc.grey)

    graph_defaults = {
        "nodesep": fc.nodesep,
        "ranksep": fc.ranksep,
    }
    # The page is the bounding box, which ends on the middle of the outermost
    # lines; 1.5 line widths of padding leave one line width of white.
    graph_fixed = {
        "pad": 1.5 * fc.line_width / BP_PER_INCH,
        # The PDF renderer otherwise adds half an inch around the page.
        "margin": 0,
        "bgcolor": "transparent",
        "splines": fc.splines,
    }

    defaults = "\n  ".join(
        f'if (!hasAttr($G, {_q(key)}) || $G.{key} == "") $G.{key} = {_q(value)};'
        for key, value in graph_defaults.items()
    )
    return f"""\
BEGIN {{ int weighted[string]; }}
BEG_G {{
  setDflt($G, "N", "class", "");
  setDflt($G, "E", "class", "");
  setDflt($G, "G", "class", "");
  if (!hasAttr($G, "rankdir") || $G.rankdir == "") $G.rankdir = ARGV[0];
  {defaults}
  {_assignments("$G", graph_fixed)}
  graph_t stack[int];
  int top = 0;
  graph_t g, s;
  stack[top++] = $G;
  while (top > 0) {{
    g = stack[--top];
    for (s = fstsubg(g); s != NULL; s = nxtsubg(s)) {{
      if (index(s.name, "cluster") == 0) {{
    {_class_dispatch("s", cluster_styles, "default")}
      }}
      stack[top++] = s;
    }}
  }}
}}
N {{
    {_class_dispatch("$", node_styles, "default")}
}}
E {{
    {_class_dispatch("$", edge_styles, "default")}
  /* A step and its way back: keep the two boxes in line, so the orthogonal
     router has the full box height to run the two edges side by side. Only
     the first edge of the pair: weighting both cancels out. */
  if (isEdge($.head, $.tail, "") != NULL && !(($.head.name + "->" + $.tail.name) in weighted)) {{
    weight = {_q(fc.two_way_weight)};
    weighted[$.tail.name + "->" + $.head.name] = 1;
  }}
}}
"""


_LABEL_PROGRAM = r"""
BEGIN {
  /* Boxes a label must stay clear of: nodes, edge pieces, placed labels. */
  double ox0[int], oy0[int], ox1[int], oy1[int];
  int nobs = 0;
  /* Axis-parallel pieces of one edge, filled by read_segments. */
  double sx0[int], sy0[int], sx1[int], sy1[int];
  int nseg = 0;
  string tok[int];
  int tried[int];

  void add_obstacle(double a, double b, double c, double d) {
    ox0[nobs] = a; oy0[nobs] = b; ox1[nobs] = c; oy1[nobs] = d; nobs++;
  }
  int is_free(double a, double b, double c, double d) {
    int i;
    for (i = 0; i < nobs; i++)
      if (a < ox1[i] && ox0[i] < c && b < oy1[i] && oy0[i] < d) return 0;
    return 1;
  }
  int read_segments(string p) {
    int n, i, k;
    double x0, y0, x1, y1;
    n = tokens(p, tok, " ");
    nseg = 0; k = 0;
    for (i = 0; i < n; i++) {
      if (substr(tok[i], 0, 2) == "e," || substr(tok[i], 0, 2) == "s,") continue;
      sscanf(tok[i], "%f,%f", &x1, &y1);
      if (k > 0 && ((x1 == x0 && y1 != y0) || (y1 == y0 && x1 != x0))) {
        sx0[nseg] = MIN(x0, x1); sy0[nseg] = MIN(y0, y1);
        sx1[nseg] = MAX(x0, x1); sy1[nseg] = MAX(y0, y1);
        nseg++;
      }
      x0 = x1; y0 = y1; k++;
    }
    return nseg;
  }
}
BEG_G {
  node_t n;
  edge_t e;
  double x, y, hw, hh;
  int i;
  setDflt($G, "E", "label", "");
  for (n = fstnode($G); n != NULL; n = nxtnode(n)) {
    sscanf(n.pos, "%f,%f", &x, &y);
    hw = 36.0 * (double)n.width; hh = 36.0 * (double)n.height;
    add_obstacle(x - hw, y - hh, x + hw, y + hh);
    for (e = fstout(n); e != NULL; e = nxtout(e)) {
      read_segments(e.pos);
      for (i = 0; i < nseg; i++) add_obstacle(sx0[i], sy0[i], sx1[i], sy1[i]);
    }
  }
}
E [label != ""] {
  int cnt, k, j, round, side, placed, vertical;
  double w, h, v, ytop, ybot, len, best, mx, my, cx, cy, sgn, c;
  c = @CLEAR@;
  /* Label extent from the xdot text operations: T x y align width n -text */
  cnt = tokens(_ldraw_, tok, " ");
  w = 0.0; ytop = -1e9; ybot = 1e9;
  for (k = 0; k + 4 < cnt; k++) {
    if (tok[k] == "T") {
      v = (double)tok[k + 4]; if (v > w) w = v;
      v = (double)tok[k + 2]; if (v > ytop) ytop = v; if (v < ybot) ybot = v;
    }
  }
  h = ytop - ybot + 1.2 * (double)fontsize;
  read_segments(pos);
  for (k = 0; k < nseg; k++) tried[k] = 0;
  placed = 0;
  /* Longest piece first; right of / above it, then left of / below it. */
  for (round = 0; round < nseg && !placed; round++) {
    best = -1.0; j = 0;
    for (k = 0; k < nseg; k++) {
      len = (sx1[k] - sx0[k]) + (sy1[k] - sy0[k]);
      if (!tried[k] && len > best) { best = len; j = k; }
    }
    tried[j] = 1;
    vertical = (sx0[j] == sx1[j]);
    mx = (sx0[j] + sx1[j]) / 2; my = (sy0[j] + sy1[j]) / 2;
    for (side = 0; side < 2 && !placed; side++) {
      if (side == 0) sgn = 1.0; else sgn = -1.0;
      if (vertical) { cx = mx + sgn * (@GAP@ + w / 2); cy = my; }
      else { cx = mx; cy = my + sgn * (@GAP@ + h / 2); }
      if (is_free(cx - w / 2 - c, cy - h / 2 - c, cx + w / 2 + c, cy + h / 2 + c)) {
        lp = sprintf("%.2f,%.2f", cx, cy);
        add_obstacle(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2);
        placed = 1;
      }
    }
  }
  if (!placed && nseg > 0) {
    printf(2, "Warning: no free spot for the label of edge %s -> %s\n", $.tail.name, $.head.name);
  }
}
/* Forget dot's extent, which still holds the space it reserved for labels
   where they were before; neato -n2 then measures the graph afresh. */
END_G { $G.bb = ""; $G._draw_ = ""; }
"""


def label_program(theme: Optional[Theme] = None) -> str:
    """gvpr script moving each edge label next to its own routed edge.

    dot's orthogonal router ignores edge labels: it reserves space for them
    but routes the edge elsewhere, so a label can end up on another edge or
    far from its own. Run on ``dot -Txdot`` output, this puts each label
    ``edge_label_gap`` beside the middle of one of its edge's straight
    pieces - the longest first, right of a vertical / above a horizontal one
    first - at the first spot clear of boxes, edges and earlier labels.
    ``neato -n2`` then draws the graph with these positions.
    """
    fc = (theme or default_theme()).flowcharts
    return (
        _LABEL_PROGRAM.replace("@GAP@", repr(float(fc.edge_label_gap)))
        .replace("@CLEAR@", repr(float(fc.label_clearance)))
    )


#: dot's warning that ortho routing ignores labels; label_program handles them.
_ORTHO_LABEL_WARNING = "Orthogonal edges do not currently handle edge labels"


def known_classes(theme: Optional[Theme] = None) -> List[str]:
    fc = (theme or default_theme()).flowcharts
    return list(fc.colors) + ["grey"]


_CLASS_RE = re.compile(r'\bclass\s*=\s*"?([A-Za-z0-9_]+)"?')
_RANKDIR_RE = re.compile(r'\brankdir\s*=\s*"?([A-Za-z]+)"?')


def unknown_classes(source: str, theme: Optional[Theme] = None) -> List[str]:
    known = set(known_classes(theme))
    return sorted({c for c in _CLASS_RE.findall(source) if c not in known})


def explicit_rankdir(source: str) -> Optional[str]:
    match = _RANKDIR_RE.search(source)
    return match.group(1).upper() if match else None


def flowchart_hash(source: str, program: str, canvas: Tuple[float, float]) -> str:
    data = json.dumps(
        {"v": _VERSION, "source": source, "program": program, "canvas": list(canvas)},
        sort_keys=True,
    )
    return hashlib.sha256(data.encode()).hexdigest()[:16]


def pdf_size_in(path: str) -> Tuple[float, float]:
    """Width and height of the first page of a PDF, in inches."""
    from pypdf import PdfReader

    box = PdfReader(path).pages[0].mediabox
    return float(box.width) / BP_PER_INCH, float(box.height) / BP_PER_INCH


def shrink_factor(size: Tuple[float, float], canvas: Tuple[float, float]) -> float:
    """How much ``size`` must shrink to fit ``canvas`` (1 if it fits)."""
    return min(1.0, canvas[0] / size[0], canvas[1] / size[1])


def _run(args, stdin: str, where: str, what: str) -> str:
    result = subprocess.run(args, input=stdin, capture_output=True, text=True)
    if result.returncode != 0 or not result.stdout.strip():
        raise ValueError(f"{where}{what}:\n{result.stderr.strip()}")
    messages = [
        line for line in result.stderr.splitlines()
        if line.strip() and _ORTHO_LABEL_WARNING not in line
    ]
    if messages:
        print(f"{where}" + "\n".join(messages), file=sys.stderr)
    return result.stdout


def draw(
    source: str, program: str, labels: str, rankdir: str, pdf_path: str, origin: str = ""
) -> dict:
    """Style ``source``, lay it out with dot, place the edge labels, draw.

    Writes the PDF and returns the final layout (Graphviz JSON), which the
    layout checks below read.
    """
    where = f"{origin}: " if origin else ""
    styled = _run(["gvpr", "-c", "-a", rankdir, program], source, where, "Invalid flowchart")
    laid_out = _run(["dot", "-Txdot"], styled, where, "Graphviz failed")
    placed = _run(["gvpr", "-c", labels], laid_out, where, "Placing edge labels failed")
    layout = _run(["neato", "-n2", "-Tpdf", "-o", pdf_path, "-Tjson"], placed, where, "Graphviz failed")
    return json.loads(layout)


# -- layout geometry (Graphviz JSON, in bp) ------------------------------------

Box = Tuple[float, float, float, float]  # x0, y0, x1, y1


def edge_name(layout: dict, edge: dict) -> str:
    names = {obj["_gvid"]: obj["name"] for obj in layout.get("objects", [])}
    return f"{names[edge['tail']]}->{names[edge['head']]}"


def edge_segments(edge: dict) -> List[Box]:
    """The axis-parallel straight pieces of a routed edge, ordered (x0<=x1, y0<=y1)."""
    points = [
        tuple(float(v) for v in token.split(","))
        for token in edge.get("pos", "").split()
        if not token.startswith(("e,", "s,"))
    ]
    segments = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if (x0, y0) != (x1, y1) and (x0 == x1 or y0 == y1):
            segments.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    return segments


def node_boxes(layout: dict) -> List[Box]:
    boxes = []
    for obj in layout.get("objects", []):
        if "pos" not in obj or "width" not in obj:
            continue  # a cluster
        x, y = (float(v) for v in obj["pos"].split(","))
        w, h = float(obj["width"]) * BP_PER_INCH / 2, float(obj["height"]) * BP_PER_INCH / 2
        boxes.append((x - w, y - h, x + w, y + h))
    return boxes


def label_box(edge: dict) -> Optional[Box]:
    """Extent of an edge label from its text operations."""
    texts = [op for op in edge.get("_ldraw_", []) if op["op"] == "T"]
    if not texts:
        return None
    size = next(op["size"] for op in edge["_ldraw_"] if op["op"] == "F")
    x, y = (float(v) for v in edge["lp"].split(","))
    width = max(op["width"] for op in texts)
    ys = [op["pt"][1] for op in texts]
    height = max(ys) - min(ys) + 1.2 * size  # Graphviz line height
    return (x - width / 2, y - height / 2, x + width / 2, y + height / 2)


def box_distance(a: Box, b: Box) -> float:
    """Gap between two boxes (0 when they touch or overlap)."""
    dx = max(0.0, b[0] - a[2], a[0] - b[2])
    dy = max(0.0, b[1] - a[3], a[1] - b[3])
    return (dx * dx + dy * dy) ** 0.5


def overlapping_edges(layout: dict, min_gap: float) -> List[Tuple[str, str]]:
    """Pairs of edges with parallel pieces closer than ``min_gap`` side by side.

    dot's orthogonal router squeezes edges into the strip where two boxes face
    each other; when that strip is narrow, two edges (typically a step and
    its way back) end up drawn on top of each other.
    """
    edges = layout.get("edges", [])
    segments = [edge_segments(edge) for edge in edges]
    pairs = []
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            if _parallel_overlap(segments[i], segments[j], min_gap):
                pairs.append((edge_name(layout, edges[i]), edge_name(layout, edges[j])))
    return pairs


def _parallel_overlap(first: List[Box], second: List[Box], min_gap: float) -> bool:
    for a in first:
        for b in second:
            horizontal = a[1] == a[3] and b[1] == b[3]
            vertical = a[0] == a[2] and b[0] == b[2]
            if horizontal:
                side, run = abs(a[1] - b[1]), min(a[2], b[2]) - max(a[0], b[0])
            elif vertical:
                side, run = abs(a[0] - b[0]), min(a[3], b[3]) - max(a[1], b[1])
            else:
                continue
            if side < min_gap and run > min_gap:
                return True
    return False


def generate_flowchart(
    source: str,
    output_dir: str,
    has_columns: bool = False,
    is_poster: bool = False,
    origin: str = "",
    theme: Optional[Theme] = None,
) -> Flowchart:
    """Draw ``source`` into ``output_dir`` (reusing a cached PDF) and size it."""
    theme = theme or default_theme()
    fc = theme.flowcharts
    where = f"{origin}: " if origin else ""
    for name in unknown_classes(source, theme):
        print(
            f"{where}Warning: unknown flowchart class {name!r}; known classes are "
            f"{', '.join(known_classes(theme))}. Drawn in the default style.",
            file=sys.stderr,
        )

    program = gvpr_program(theme, is_poster)
    labels = label_program(theme)
    canvas = figures.canvas_size(has_columns, is_poster)
    filename = f"{flowchart_hash(source, program + labels, canvas)}.pdf"
    path = os.path.join(output_dir, filename)
    os.makedirs(output_dir, exist_ok=True)

    if not os.path.exists(path):
        explicit = explicit_rankdir(source)
        directions = (explicit,) if explicit else DIRECTIONS
        with tempfile.TemporaryDirectory() as tmp:
            candidates = []
            for rankdir in directions:
                candidate = os.path.join(tmp, f"{rankdir}.pdf")
                layout = draw(source, program, labels, rankdir, candidate, origin)
                overlaps = overlapping_edges(layout, fc.min_edge_gap)
                width, height = pdf_size_in(candidate)
                shrink = shrink_factor((width, height), canvas)
                # Fitting unscaled first, then no edges drawn on top of each
                # other, then least height, then least width; if nothing
                # fits, the one that has to shrink least.
                key = (shrink < 1, bool(overlaps), -shrink, height, width)
                candidates.append((key, candidate, overlaps))
            _, best, overlaps = min(candidates, key=lambda c: c[0])
            shutil.move(best, path)
        for first, second in overlaps:
            print(
                f"{where}Warning: flowchart edges {first} and {second} are drawn on "
                "top of each other; reordering nodes or setting rankdir may help.",
                file=sys.stderr,
            )

    width, height = pdf_size_in(path)
    shrink = shrink_factor((width, height), canvas)
    if shrink < 1:
        print(
            f"{where}Warning: flowchart is larger than the "
            f"{canvas[0]:g}x{canvas[1]:g} in canvas; shrunk to {shrink:.0%}, "
            "so its labels are smaller than in other flowcharts.",
            file=sys.stderr,
        )
    return Flowchart(filename, width, height, shrink)


def placed_height(chart_height_in: float, shrink: float, height_limit: float, is_poster: bool) -> str:
    """``\\includegraphics`` height putting the chart at the figure scale."""
    fraction = chart_height_in * shrink / placement_reference_height(is_poster) * height_limit
    return f"{fraction:.4f}\\textheight"


def remove_stale(output_dir: str, used: Iterable[str]) -> None:
    """Delete generated flowchart PDFs that no block of this run uses."""
    if not os.path.isdir(output_dir):
        return
    used = set(used)
    for name in os.listdir(output_dir):
        if name.endswith(".pdf") and name not in used:
            os.unlink(os.path.join(output_dir, name))
