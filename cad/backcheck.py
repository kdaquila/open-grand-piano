"""The backcheck (part 22) and its wire (part 23) as CAD solids (#432), riding the key: the block that catches the
hammer's tail, on a bent steel wire standing in the key. Every number is model/action.py's (`backcheck` and the
BACKCHECK_ constants); axes and units are the model's (mm, x towards the tail, y up, z across towards the treble), in
the keyboard anchor's frame as drawn, the key at rest.

- **Backcheck:** two solids, front first: its covering (leather over felt, one piece), whose catching face stands
  BACKCHECK_CLEAR behind the hammer's tail at let-off and leans to catch it, and the maple block it's glued
  to, bored up its middle from below for the wire. Both are slabs across one note's share, every edge sharp.
- **Backcheck wire:** one solid, a round wire swept along its path (cad/string.py's `swept`): up from its end in the
  key, bent back at its knee under the hammer's head, bent again into line with the block, and up into it. Its end and
  its side share the hole's bottom and bore."""

from dataclasses import asdict, dataclass

from build123d import Face, GeomType, Plane, Polyline, Solid, Vector, Wire, extrude

from cad import string
from cad.solids import Body, own
from model import action, section
from model.placement import ONE_NOTE
from model.shapes import Band, Point
from model.wire_path import Bend, Run

NUMBER, NAME = "22", "Backcheck"
WIRE, WIRE_NAME = "23", "Backcheck wire"
MATERIALS = ("leather", "maple")  # the covering's and the block's
Corners = tuple[Point, Point, Point, Point]


@dataclass(frozen=True)
class Inputs:
    """What the backcheck and its wire are built from (mm): the covering's and the block's corners in the section,
    their band across the keyboard, the wire's radius and its path. One fit, so one Inputs; its hash is the
    artifacts' staleness key (cad/artifacts.py)."""

    cover: Corners
    block: Corners
    path: tuple[Run | Bend, ...]
    band: Band = ONE_NOTE
    r: float = action.BACKCHECK_WIRE / 2

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    """The inputs at the model's values v (the string path's parameters and the anchors; any missing at their
    defaults), the key at rest."""
    b = action.backcheck(section.posed_rig(v)[0])
    return Inputs(b.cover, b.block, b.path)


def slab(corners: Corners, band: Band) -> Solid:
    """A slab: its corners in the section, extruded across the band."""
    face = Face(Wire(Polyline(*(Vector(x, y, band[0]) for x, y in corners), close=True).edges()))
    return extrude(face, amount=band[1] - band[0], dir=(0, 0, 1)).solids()[0]


def cover(i: Inputs) -> Solid:
    return slab(i.cover, i.band)


def block(i: Inputs) -> Solid:
    """The maple block, its hole the wire's own cylinder, as deep as the wire runs in."""
    seat = i.path[-1]
    hole = Solid.make_cylinder(i.r, seat.length, Plane(origin=Vector(*seat.at(0)), z_dir=Vector(*seat.along(0))))
    bored = slab(i.block, i.band).cut(hole).solids()
    if len(bored) != 1:
        raise ValueError(f"the backcheck's block is {len(bored)} solids, not 1")
    return bored[0]


def wire(i: Inputs) -> Solid:
    return string.swept(i.path, i.r, "the backcheck's wire")


def slab_feature(f: Face, corners: Corners, sides: tuple[str, str, str, str]) -> str:
    """A slab's flat face's name: `sides` for its four edges in the section, in the corners' order, else its side."""
    c = f.center()
    if abs(f.normal_at(c).Z) > 0.5:
        return "treble side" if c.Z > 0 else "bass side"

    def off(k: int) -> float:
        """How far the face's plane lies from side k's edge: its two corners' distances from it."""
        n = f.normal_at(c)
        return max(abs((Vector(*corners[j % 4], c.Z) - c).dot(n)) for j in (k, k + 1))

    return sides[min(range(4), key=off)]


def cover_feature(f: Face, i: Inputs) -> str:
    """A face of the covering: "catching face", "glued face", "top", "bottom", "bass side", "treble side"."""
    return slab_feature(f, i.cover, ("catching face", "top", "glued face", "bottom"))


def block_feature(f: Face, i: Inputs) -> str:
    """A face of the block: "glued face" (under the covering), "back", "top", "bottom", "bass side", "treble side",
    and its hole's "wire hole" and "wire hole end"."""
    if f.geom_type == GeomType.CYLINDER:
        return "wire hole"
    if (f.center() - Vector(*i.path[-1].at(1))).length < i.r / 2:
        return "wire hole end"
    return slab_feature(f, i.block, ("glued face", "top", "back", "bottom"))


def wire_feature(f: Face, i: Inputs) -> str:
    """A face of the wire: its segment's name, or its cut end's: "end in the key", "end in the block"."""
    c = f.center()
    if f.geom_type == GeomType.PLANE:
        low = (c - Vector(*i.path[0].at(0))).length < i.r
        return "end in the key" if low else "end in the block"
    p = f.position_at(0.5, 0.5)
    return min(i.path, key=lambda s: (p - Vector(*s.at(0.5))).length).name


def build_backcheck(v: dict[str, float]) -> list[Body]:
    """The covering, then the block: front first."""
    i = inputs(v)
    return [own(cover(i), lambda f: cover_feature(f, i)), own(block(i), lambda f: block_feature(f, i))]


def build_wire(v: dict[str, float]) -> list[Body]:
    i = inputs(v)
    return [own(wire(i), lambda f: wire_feature(f, i))]
