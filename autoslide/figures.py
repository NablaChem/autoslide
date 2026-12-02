import os
import re
import sys
import hashlib
import json
import tempfile
import subprocess
from typing import Optional

from .models import BlockType


def compute_figure_hash(
    code: str,
    block_type: BlockType,
    has_columns: bool,
    is_poster: bool = False,
    axis_color: Optional[str] = None,
) -> str:
    """Hash all inputs that determine the figure's visual output."""
    data = json.dumps(
        {
            "code": code,
            "block_type": block_type.value,
            "has_columns": has_columns,
            "is_poster": is_poster,
            "style": {k: list(v) if isinstance(v, tuple) else v for k, v in PLOT_STYLE.items()},
            "axis_color": axis_color or _default_axis_color(),
        },
        sort_keys=True,
    )
    return hashlib.sha256(data.encode()).hexdigest()


def generate_figure_file(
    code: str,
    block_type: BlockType,
    filename: str,
    has_columns: bool = False,
    output_dir: str = ".",
    is_poster: bool = False,
    axis_color: Optional[str] = None,
):
    """Generate a single figure file with the specified parameters."""
    if "figsize" in code:
        print(
            f"{filename}: Warning: plot code passes its own figsize, overriding the "
            "canvas size autoslide otherwise keeps consistent across figures - this "
            "may lead to inconsistent layout.",
            file=sys.stderr,
        )
    if "fontsize" in code:
        print(
            f"{filename}: Warning: plot code passes its own fontsize, overriding the "
            "font sizes autoslide otherwise keeps consistent across figures - this "
            "may lead to inconsistent text sizes.",
            file=sys.stderr,
        )

    # Create Python script for subplot execution (filename relative to output_dir)
    python_script = create_matplotlib_script(
        code, block_type, filename, has_columns, is_poster, axis_color=axis_color
    )

    # Write script to temporary file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as temp_file:
        temp_file.write(python_script)
        temp_script_path = temp_file.name

    try:
        # Execute Python script using subprocess
        result = subprocess.run(
            [sys.executable, temp_script_path],
            capture_output=True,
            text=True,
            cwd=output_dir,
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Error generating figure {filename} ({block_type.value}):\n"
                f"Code:\n{code}\n\n"
                f"Error output:\n{result.stderr}"
            )
        elif result.stderr:
            print(f"{filename}: {result.stderr.strip()}", file=sys.stderr)

    finally:
        # Clean up temporary script
        try:
            os.unlink(temp_script_path)
        except OSError:
            pass


# Centralized plot styling configuration
PLOT_STYLE = {
    # Figure sizes
    "figsize_single_column": (11, 5.625),  # widened from 16:9 to fill more of the slide width
    "figsize_two_column": (5.8, 5.625),  # same height as figsize_single_column, so tick/label/legend
    # sizes (set as absolute point sizes below) come out at the same size relative to the plot on
    # both single- and two-column slides - the two are scaled to the same final on-slide height
    # (both bound by the same height_limit fraction in theme.ImageScaling), so equal source heights
    # give equal effective font sizes. Width is chosen to fill the column width without becoming the
    # binding constraint itself (which would break that equality).
    "figsize_poster_single": (14, 10),  # A0 half-column, no sub-columns
    "figsize_poster_columns": (8, 8),  # A0 half-column with -|- sub-columns
    # Font sizes (doubled for better readability)
    "font_size": 20,  # General font size
    "label_size": 25,  # Axis labels
    "tick_size": 25,  # Tick labels
    "legend_size": 25,  # Legend font size
    "slide_text_scale": 0.8,  # Axis label, tick label and legend scale on slides (not posters)
    # Bumped when the generation script changes in a way that alters the output
    "script_version": 2,
    # Line and marker sizes
    "line_width": 2,
    "marker_size": 12,
    "spine_width": 1,
    # Legend styling
    "legend_frame": False,  # No frame around legend
    "legend_framealpha": 0.0,  # Transparent background
}


def _default_axis_color() -> str:
    from .theme import default_theme

    return default_theme().primary_hex


def canvas_size(has_columns: bool = False, is_poster: bool = False):
    """Configured figsize (width, height) in inches for a layout."""
    if is_poster:
        return PLOT_STYLE["figsize_poster_columns" if has_columns else "figsize_poster_single"]
    if has_columns:
        return PLOT_STYLE["figsize_two_column"]
    return PLOT_STYLE["figsize_single_column"]


def height_fraction(path: str, has_columns: bool = False, is_poster: bool = False) -> float:
    """Fraction of the configured canvas height a generated figure kept.

    Saving crops empty bands above and below the plot (e.g. a row of
    equal-aspect panels on a wide canvas) but keeps the canvas width. Scaling
    the image's height limit by this fraction keeps it at the same on-slide
    scale as an uncropped figure. Returns 1 if the plot code set its own
    figsize (the width no longer matches) or the size can't be read.
    """
    try:
        with open(path, "rb") as f:
            match = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", f.read())
    except OSError:
        return 1.0
    if not match:
        return 1.0
    width, height = (float(v) / 72 for v in match.groups())
    canvas_width, canvas_height = canvas_size(has_columns, is_poster)
    if abs(width - canvas_width) > 0.01:
        return 1.0
    return min(1.0, height / canvas_height)


def create_matplotlib_script(
    user_code: str,
    block_type: BlockType,
    output_filename: str,
    has_columns: bool = False,
    is_poster: bool = False,
    axis_color: Optional[str] = None,
) -> str:
    """Create complete Python script for matplotlib figure generation."""

    figsize = str(canvas_size(has_columns, is_poster))

    # Extract style parameters
    font_size = str(PLOT_STYLE["font_size"])
    label_size = PLOT_STYLE["label_size"]
    tick_size = PLOT_STYLE["tick_size"]
    legend_size = PLOT_STYLE["legend_size"]
    if not is_poster:
        label_size *= PLOT_STYLE["slide_text_scale"]
        tick_size *= PLOT_STYLE["slide_text_scale"]
        legend_size *= PLOT_STYLE["slide_text_scale"]
    label_size = str(label_size)
    tick_size = str(tick_size)
    legend_size = str(legend_size)
    line_width = str(PLOT_STYLE["line_width"])
    marker_size = str(PLOT_STYLE["marker_size"])
    spine_width = str(PLOT_STYLE["spine_width"])
    axis_color = axis_color or _default_axis_color()
    # Configure schematic vs plot styling
    if block_type == BlockType.SCHEMATIC:
        style_config = f"""
# Configure for schematic (no tick marks, thick axes in the theme's primary colour)
# Applied to every panel, so multi-panel figures (e.g. from plt.subplots) stay consistent
axis_color = '{axis_color}'
for ax in plt.gcf().get_axes():
    ax.spines['left'].set_linewidth({spine_width})
    ax.spines['left'].set_color(axis_color)
    ax.spines['bottom'].set_linewidth({spine_width})
    ax.spines['bottom'].set_color(axis_color)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    # Set axis label colors to the theme's primary colour
    ax.xaxis.label.set_color(axis_color)
    ax.yaxis.label.set_color(axis_color)

    # Remove all ticks
    ax.set_xticks([])
    ax.set_yticks([])
"""
    else:  # PLOT
        style_config = f"""
# Configure for plot (with tick marks, thick axes in the theme's primary colour)
# Applied to every panel, so multi-panel figures (e.g. from plt.subplots) stay consistent
axis_color = '{axis_color}'
for ax in plt.gcf().get_axes():
    ax.spines['left'].set_linewidth({spine_width})
    ax.spines['left'].set_color(axis_color)
    ax.spines['bottom'].set_linewidth({spine_width})
    ax.spines['bottom'].set_color(axis_color)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    # Set axis label colors to the theme's primary colour
    ax.xaxis.label.set_color(axis_color)
    ax.yaxis.label.set_color(axis_color)

    # Keep tick marks for plots in the theme's primary colour, as thick as the axis lines
    ax.tick_params(axis='both', which='major', direction='out', width={spine_width}, length=6, colors=axis_color)
"""

    script = f"""
import sys
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend

# Configure matplotlib with layout-specific parameters.
# Set as the default figure size (rather than calling plt.figure() here) so
# that the canvas stays consistent no matter how the user creates the figure -
# plt.plot(...), or plt.subplots(rows, cols) for a multi-panel figure - as
# long as they don't pass their own figsize.
plt.rcParams['figure.figsize'] = {figsize}

# Note: deliberately not using constrained_layout - it reserves per-axes
# padding for in-axes legends, which can shrink the plotted area a lot more
# on a multi-panel figure (one reservation per panel) than on a single-panel
# one. plt.tight_layout() below plus a savefig() with no bbox_inches='tight'
# keeps this predictable: the saved canvas always comes out at the declared
# figsize, so a plot with one panel and a plot with several panels (e.g. via
# plt.subplots(1, 3)) end up with the same aspect ratio and the same fraction
# of the canvas actually used for plotting.

# Set font to match beamer (Fira Sans Extra Condensed if available, fallback to sans-serif)
try:
    plt.rcParams['font.family'] = ['Fira Sans Extra Condensed', 'DejaVu Sans', 'sans-serif']
except:
    plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['mathtext.fontset'] = 'custom'
# A custom fontset resolves every slot on first use; left unset, mathtext.cal
# falls back to 'cursive' (Apple Chancery on macOS, which reports weight 0 and
# triggers a findfont warning). Pin them all to Fira.
plt.rcParams['mathtext.rm'] = 'Fira Sans Extra Condensed'
plt.rcParams['mathtext.it'] = 'Fira Sans Extra Condensed:italic'
plt.rcParams['mathtext.bf'] = 'Fira Sans Extra Condensed:bold'
plt.rcParams['mathtext.sf'] = 'Fira Sans Extra Condensed'
plt.rcParams['mathtext.cal'] = 'Fira Sans Extra Condensed:italic'
plt.rcParams['mathtext.default'] = 'regular'

plt.rcParams['font.size'] = {font_size}
plt.rcParams['axes.labelsize'] = {label_size}
plt.rcParams['xtick.labelsize'] = {tick_size}
plt.rcParams['ytick.labelsize'] = {tick_size}
plt.rcParams['legend.fontsize'] = {legend_size}
plt.rcParams['lines.linewidth'] = {line_width}
plt.rcParams['lines.markersize'] = {marker_size}

# Set default label positions to axis ends
plt.rcParams['xaxis.labellocation'] = 'right'
plt.rcParams['yaxis.labellocation'] = 'top'

# Configure legend styling (no frame by default)
plt.rcParams['legend.frameon'] = False
plt.rcParams['legend.framealpha'] = 0.0
plt.rcParams['legend.handletextpad'] = 0.1
plt.rcParams['legend.handlelength'] = 1.0

# Tick direction and size, matching plotstyle.py
plt.rcParams['xtick.direction'] = 'out'
plt.rcParams['ytick.direction'] = 'out'
plt.rcParams['xtick.major.size'] = 4
plt.rcParams['ytick.major.size'] = 4
plt.rcParams['xtick.minor.size'] = 2
plt.rcParams['ytick.minor.size'] = 2

# User code
{user_code}

{style_config}

# A figure/subplots call in the user code above starts a fresh figure; only
# the last one created gets saved below, so anything drawn on an earlier one
# is silently dropped. Warn (but don't fail) so the user notices.
if len(plt.get_fignums()) > 1:
    print(
        "Warning: plot code created more than one matplotlib figure; "
        "only the last one is saved, which may lead to inconsistent layout.",
        file=sys.stderr,
    )

# Save figure at the configured width (see note above - no bbox_inches='tight').
# Only empty bands above and below the content are cropped, e.g. when
# equal-aspect panels can't fill the canvas height; the height limit on the
# slide is scaled down by the same fraction (see height_fraction()), so the
# plot keeps the same on-slide scale as an uncropped one. The kept margin
# matches tight_layout's padding, so plots that fill the canvas are unchanged.
plt.tight_layout()
from matplotlib.transforms import Bbox
fig = plt.gcf()
width, height = fig.get_size_inches()
content = fig.get_tightbbox(fig.canvas.get_renderer())
pad = 1.08 * plt.rcParams['font.size'] / 72
bottom = max(0.0, content.y0 - pad)
top = min(height, content.y1 + pad)
plt.savefig('{output_filename}', format='pdf', dpi=300,
            bbox_inches=Bbox([[0, bottom], [width, top]]))
plt.close()
"""
    return script
