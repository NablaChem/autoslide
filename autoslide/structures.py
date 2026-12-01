"""Chemical structure drawings for ```structure blocks (one SMILES per line).

Every molecule is drawn at the same absolute scale, so a six-ring has the
same size wherever it appears - between list items, in one or two columns.
To that end each molecule becomes its own content-addressed PDF drawn at a
fixed pixels-per-coordinate scale and cropped to its ink; the PDF knows
nothing about the theme. ``templates/blocks/structure.tex.j2`` then scales
it so one bond is ``theme.structures.bond_length`` long, and arranges the
molecules of a block (side by side on a full-width slide, stacked in a
column).
"""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Iterable, List

#: RDKit draws at this many pixels per 2D coordinate unit.
PIXELS_PER_UNIT = 40
#: Length of one bond in RDKit's 2D coordinate system.
BOND_UNITS = 1.5
#: cairosvg converts SVG px to PDF big points (bp) at 96 dpi.
PT_PER_PX = 0.75
#: Natural length of one bond in the generated PDF, in bp.
BOND_PT = BOND_UNITS * PIXELS_PER_UNIT * PT_PER_PX
#: Canvas margin around the atom positions, in coordinate units; leaves
#: room for atom labels, which pdfcrop trims away again afterwards.
CANVAS_MARGIN_UNITS = 2.0

#: Bump when the drawing code changes so cached PDFs are regenerated.
_VERSION = "1"


@dataclass
class Structure:
    smiles: str
    #: Filename inside ``assets/generated/structures``.
    filename: str


def structure_hash(smiles: str) -> str:
    return hashlib.sha256(f"{_VERSION}:{smiles}".encode()).hexdigest()[:16]


def parse_smiles_lines(code: str) -> List[str]:
    """Non-empty lines of a structure block, stripped."""
    return [line.strip() for line in code.splitlines() if line.strip()]


def generate_structures(
    smiles_list: Iterable[str], output_dir: str, origin: str = ""
) -> List[Structure]:
    """Draw every SMILES into ``output_dir`` (skipping ones that exist)."""
    os.makedirs(output_dir, exist_ok=True)
    structures = []
    for smiles in smiles_list:
        filename = f"{structure_hash(smiles)}.pdf"
        path = os.path.join(output_dir, filename)
        if not os.path.exists(path):
            draw_structure(smiles, path, origin)
        structures.append(Structure(smiles, filename))
    return structures


def draw_structure(smiles: str, pdf_path: str, origin: str = "") -> None:
    """Draw one molecule with RDKit defaults at the fixed scale and crop it."""
    import cairosvg
    from rdkit import Chem
    from rdkit.Chem import rdDepictor
    from rdkit.Chem.Draw import rdMolDraw2D

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        where = f"{origin}: " if origin else ""
        raise ValueError(f"{where}Invalid SMILES in structure block: {smiles!r}")
    rdDepictor.Compute2DCoords(mol)

    positions = mol.GetConformer().GetPositions()[:, :2]
    extent = positions.max(axis=0) - positions.min(axis=0)
    width, height = (
        int((size + 2 * CANVAS_MARGIN_UNITS) * PIXELS_PER_UNIT) for size in extent
    )

    # On a canvas larger than the molecule needs, fixedBondLength caps the
    # scale, so every molecule ends up at exactly PIXELS_PER_UNIT.
    drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
    options = drawer.drawOptions()
    options.fixedBondLength = PIXELS_PER_UNIT
    options.clearBackground = False
    drawer.DrawMolecule(mol)
    drawer.FinishDrawing()

    with tempfile.TemporaryDirectory() as tmp:
        raw = os.path.join(tmp, "raw.pdf")
        cropped = os.path.join(tmp, "cropped.pdf")
        cairosvg.svg2pdf(bytestring=drawer.GetDrawingText().encode(), write_to=raw)
        subprocess.run(
            ["pdfcrop", "--margins", "0", raw, cropped],
            check=True,
            capture_output=True,
        )
        shutil.move(cropped, pdf_path)


_PT_PER_UNIT = {"pt": 1.0, "bp": 72.27 / 72, "in": 72.27, "cm": 72.27 / 2.54, "mm": 72.27 / 25.4}


def graphics_scale(bond_length: str) -> float:
    """``\\includegraphics`` scale that makes one bond ``bond_length`` long.

    ``bond_length`` is an absolute TeX length (pt, bp, in, cm, mm); font
    relative units would defeat the point of a fixed size.
    """
    match = re.fullmatch(r"\s*([\d.]+)\s*([a-z]+)\s*", bond_length)
    if not match or match.group(2) not in _PT_PER_UNIT:
        raise ValueError(f"Bond length must be an absolute length, got {bond_length!r}")
    tex_pt = float(match.group(1)) * _PT_PER_UNIT[match.group(2)]
    # The PDF is measured in big points (bp); \includegraphics scales those.
    return round(tex_pt * 72 / 72.27 / BOND_PT, 4)


def remove_stale(output_dir: str, used: Iterable[str]) -> None:
    """Delete generated structure PDFs that no block of this run uses."""
    if not os.path.isdir(output_dir):
        return
    used = set(used)
    for name in os.listdir(output_dir):
        if name.endswith(".pdf") and name not in used:
            os.unlink(os.path.join(output_dir, name))
