"""The CAD solids' bounding boxes, kept beside the exports in artifacts/boxes.json so a drawing (cad/drawing/draw.py)
can tell which solids it needs without building the others: per part, the input hash its solids were built from
(cad/artifacts.py's input_hash) and each solid's box as built, in its anchor's drawn frame, at rest (mm).

A box is used only if its part's input hash is still the current one. The file is a cache, made locally: whoever
builds a part (`piano export`, or a drawing that found no current box) stores its boxes, and a missing, broken or
stale entry only means building the part again. It's a file of its own, not part of manifest.json, because the manifest
vouches for the STEP and glTF files, and a drawing, which writes neither, must not touch it."""

import contextlib
import json
import math
import os
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from build123d import BoundBox, Solid
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Pnt

FILE = "boxes.json"
Box = tuple[float, float, float, float, float, float]  # the least x, y, z, then the greatest


def box_of(solid: Solid) -> Box:
    """A solid's bounding box, on its exact surfaces (any mesh on it is dropped first, by build123d)."""
    bb = solid.bounding_box()
    return (bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z)


def raised(box: Box, up: float) -> Box:
    """The box moved up (along y)."""
    x0, y0, z0, x1, y1, z1 = box
    return (x0, y0 + up, z0, x1, y1 + up, z1)


def bound_box(box: Box) -> BoundBox:
    """The box as build123d's, to turn into a plane's frame."""
    return BoundBox(Bnd_Box(gp_Pnt(*box[:3]), gp_Pnt(*box[3:])))


def entries(folder: Path) -> dict[str, object]:
    """The file's entries by part number; none if it's missing or can't be read."""
    try:
        data = json.loads((folder / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def current(entry: object, inputs: str, solids: int) -> list[Box] | None:
    """An entry's boxes, if they're of these inputs and there's a sound one for each of the part's solids."""
    if not isinstance(entry, dict) or entry.get("inputs") != inputs:
        return None
    found = entry.get("boxes")
    if not isinstance(found, list) or len(found) != solids:
        return None
    if not all(isinstance(b, list) and len(b) == 6 and all(sound(c) for c in b) for b in found):
        return None
    return [(b[0], b[1], b[2], b[3], b[4], b[5]) for b in found]


def sound(c: object) -> bool:
    return isinstance(c, float) and math.isfinite(c)


def store(folder: Path, new: Mapping[str, tuple[str, Sequence[Box]]]) -> bool:
    """Adds parts' boxes (by number: the input hash they were built from, and each solid's box) to the file; False if
    it couldn't be written. The file is replaced whole, so a reader never sees half of one; of two writers at once
    the later wins, and what the other had stored is only built again."""
    kept = entries(folder) | {n: {"inputs": inputs, "boxes": [list(b) for b in found]}
                              for n, (inputs, found) in new.items()}  # fmt: skip
    scratch: Path | None = None
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=folder, suffix=".tmp",
                                         delete=False) as f:  # fmt: skip
            scratch = Path(f.name)
            json.dump(kept, f, indent=1)
        os.replace(scratch, folder / FILE)  # Windows refuses while another process has it open
    except OSError:
        if scratch is not None:
            with contextlib.suppress(OSError):
                scratch.unlink()
        return False
    return True
