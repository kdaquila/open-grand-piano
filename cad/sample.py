"""A test-only part of several solids (#412), not a piano part: it proves the pipeline builds, names, checks,
exports and dresses a part made of several solids. Never in cad/artifacts.py's PARTS; its files go to
artifacts/test/, and `piano render --selftest` dresses it beside the real parts.

Four solids, bass first: a block built from its own numbers, then one pin built once and placed three times
as copies, the last mirrored (as an end block's mirror would be). The pin has a flat on its treble side, so
its mirror is a different placement of the same shape, its flat towards the bass. Its numbers are its own,
for the test, not dimensions of the piano."""

from build123d import Align, Box, Cylinder, Face, GeomType, Location, Plane, Solid

from cad.solids import Body, Placement, copies, own
from model.section import Values

NUMBER, NAME = "T1", "Sample"
SOLIDS = 4  # the block and three pins
PIN_R, PIN_H, FLAT = 2.0, 12.0, 1.2  # mm: the pin's radius, its height, its flat's distance from its axis
PITCH = 8.0  # mm between the pins, across
BLOCK = (10.0, 4.0, 6.0)  # mm: the block along, up and across
BLOCK_Z = -10.0  # mm: the block's middle, across: the bass side of the pins


def pin() -> Solid:
    """The pin, upright on the origin (y up), its flat towards the treble (+z)."""
    body = Cylinder(PIN_R, PIN_H, rotation=(-90, 0, 0), align=(Align.CENTER, Align.CENTER, Align.MIN)).solid()
    cut = Box(2 * PIN_R, PIN_H, PIN_R, align=Align.MIN).solid().moved(Location((-PIN_R, 0, FLAT)))
    out = body - cut
    assert isinstance(out, Solid)
    return out


def pin_feature(f: Face) -> str:
    if f.geom_type == GeomType.CYLINDER:
        return "side"
    n = f.normal_at()
    if abs(n.Z) > 0.5:
        return "flat"
    return "top" if n.Y > 0 else "bottom"


def block() -> Solid:
    x, y, z = BLOCK
    return Box(x, y, z).solid().moved(Location((0, y / 2, BLOCK_Z)))


def block_feature(f: Face) -> str:
    n = f.normal_at()
    if abs(n.Y) > 0.5:
        return "top" if n.Y > 0 else "bottom"
    return "side"


def build(_values: Values) -> list[Body]:
    """The four solids, bass first: the same at any of the model's values."""
    places = [Placement(Location((0, 0, k * PITCH))) for k in range(2)]
    # The third pin mirrored across its own middle plane (z = 0), then placed: its flat faces the bass.
    places.append(Placement(Location((0, 0, 2 * PITCH)), mirror=Plane.XY))
    return [own(block(), block_feature), *copies("pin", pin(), pin_feature, places)]
