from autoslide.figures import generate_figure_file, height_fraction
from autoslide.models import BlockType


def test_figsize_in_code_triggers_warning(tmp_path, capsys):
    code = """
fig, ax = plt.subplots(figsize=(4, 3))
ax.plot([1, 2, 3], [1, 4, 9])
"""
    generate_figure_file(code, BlockType.PLOT, "figure.pdf", output_dir=str(tmp_path))

    captured = capsys.readouterr()
    assert "figsize" in captured.err
    assert "figure.pdf" in captured.err


def test_no_figsize_in_code_does_not_warn(tmp_path, capsys):
    code = """
plt.plot([1, 2, 3], [1, 4, 9])
"""
    generate_figure_file(code, BlockType.PLOT, "figure.pdf", output_dir=str(tmp_path))

    captured = capsys.readouterr()
    assert "figsize" not in captured.err
    assert "fontsize" not in captured.err


def test_fontsize_in_code_triggers_warning(tmp_path, capsys):
    code = """
plt.plot([1, 2, 3], [1, 4, 9])
plt.title("Title", fontsize=13)
"""
    generate_figure_file(code, BlockType.PLOT, "figure.pdf", output_dir=str(tmp_path))

    captured = capsys.readouterr()
    assert "fontsize" in captured.err
    assert "figure.pdf" in captured.err


def test_empty_bands_around_equal_aspect_panels_are_cropped(tmp_path):
    code = """
fig, axes = plt.subplots(1, 4)
for ax in axes:
    ax.plot([0, 1], [0, 1])
    ax.set_aspect('equal')
"""
    generate_figure_file(code, BlockType.PLOT, "figure.pdf", output_dir=str(tmp_path))
    assert height_fraction(str(tmp_path / "figure.pdf")) < 0.8


def test_plot_filling_canvas_is_not_cropped(tmp_path):
    code = """
plt.plot([1, 2, 3], [1, 4, 9])
"""
    generate_figure_file(code, BlockType.PLOT, "figure.pdf", output_dir=str(tmp_path))
    assert height_fraction(str(tmp_path / "figure.pdf")) > 0.98


def test_custom_figsize_keeps_full_height_limit(tmp_path):
    code = """
fig, ax = plt.subplots(figsize=(4, 3))
ax.plot([1, 2, 3], [1, 4, 9])
"""
    generate_figure_file(code, BlockType.PLOT, "figure.pdf", output_dir=str(tmp_path))
    assert height_fraction(str(tmp_path / "figure.pdf")) == 1.0

