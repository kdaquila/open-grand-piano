"""The backcheck (part 22) and its wire (part 23) as CAD solids (#432), riding the key: the block that catches the
hammer's tail, on a straight steel wire standing in the key. Every number is model/action.py's (`backcheck` and the
BACKCHECK_ constants); axes and units are the model's (mm, x towards the tail, y up, z across towards the treble), in
the keyboard anchor's frame as drawn, the key at rest.

- **Backcheck:** three solids, each its outline in the section (`action.backcheck_layers`) extruded across one note's
  share: its leather, one strip up the catching face, over the round top and a little way down the back; the felt
  cushion under it; and the maple block, round on top, its front sloping back to make room for the cushion, bored up
  its middle from below for the wire. The catching face stands BACKCHECK_CLEAR behind the hammer's tail at let-off and
  leans to catch it.
- **Backcheck wire:** one solid, a round wire swept along its path (cad/string.py's `swept`), one straight line up
  from its end in the key and into the block's square bottom. Its end and its side share the hole's bottom and bore."""

from dataclasses import asdict, dataclass

from build123d import Edge, Face, GeomType, Plane, Solid, Vector, Wire, extrude

from cad import string
from cad.solids import Body, own
from model import action, section
from model.placement import ONE_NOTE
from model.shapes import Band
from model.wire_path import Run

NUMBER, NAME = "22", "Backcheck"
WIRE, WIRE_NAME = "23", "Backcheck wire"
MATERIALS = ("felt_red", "maple", "leather")  # the cushion's, the block's and the leather's


@dataclass(frozen=True)
class Inputs:
    """What the backcheck and its wire are built from (mm): the leather's, the cushion's and the wood's outlines in the
    section, the wire's path, their band across the keyboard and the wire's radius. One fit, so one Inputs; its hash is
    the artifacts' staleness key (cad/artifacts.py)."""

    leather: action.Outline
    felt: action.Outline
    wood: action.Outline
    path: tuple[Run, ...]
    band: Band = ONE_NOTE
    r: float = action.BACKCHECK_WIRE / 2

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    """The inputs at the model's values v (the string path's parameters and the anchors; any missing at their
    defaults), the key at rest."""
    b = action.backcheck(section.posed_rig(v)[0])
    return Inputs(b.leather, b.felt, b.wood, b.path)


def slab(outline: action.Outline, band: Band) -> Solid:
    """An outline in the section, extruded across the band: one face a side, a round an exact cylinder."""

    def to3(p: tuple[float, float]) -> Vector:
        return Vector(p[0], p[1], band[0])

    edges = [Edge.make_line(to3(s.a), to3(s.b)) if s.mid is None
             else Edge.make_three_point_arc(to3(s.a), to3(s.mid), to3(s.b)) for s in outline]  # fmt: skip
    return extrude(Face(Wire(edges)), amount=band[1] - band[0], dir=(0, 0, 1)).solids()[0]


def leather(i: Inputs) -> Solid:
    return slab(i.leather, i.band)


def cushion(i: Inputs) -> Solid:
    return slab(i.felt, i.band)


def block(i: Inputs) -> Solid:
    """The maple block, its hole the wire's own cylinder, as deep as the wire runs in; cut from a little below the
    block, as the wire comes in at a slant to its bottom."""
    seat = i.path[-1]
    up, below = Vector(*seat.along(0)), 2 * i.r
    hole = Solid.make_cylinder(i.r, seat.length + below, Plane(origin=Vector(*seat.at(0)) - up * below, z_dir=up))
    bored = slab(i.wood, i.band).cut(hole).solids()
    if len(bored) != 1:
        raise ValueError(f"the backcheck's block is {len(bored)} solids, not 1")
    return bored[0]


def wire(i: Inputs) -> Solid:
    return string.swept(i.path, i.r, "the backcheck's wire")


def slab_feature(f: Face, outline: action.Outline) -> str:
    """A slab's face's name: "bass side" or "treble side", else its outline's side's (action.backcheck_layers)."""
    c = f.center()
    if f.geom_type == GeomType.PLANE and abs(f.normal_at(c).Z) > 0.5:
        return "treble side" if c.Z > 0 else "bass side"

    def off(s: action.Stretch) -> float:
        """How far the side's two ends and its middle lie from the face, at most."""
        mid = s.mid or ((s.a[0] + s.b[0]) / 2, (s.a[1] + s.b[1]) / 2)
        return max(f.distance_to(Vector(x, y, c.Z)) for x, y in (s.a, mid, s.b))

    return min(outline, key=off).name


def leather_feature(f: Face, i: Inputs) -> str:
    """A face of the leather: "catching face", "top round", "back", "back end" (its cut end), "inside back", "inside
    round", "inside face", "bottom", "bass side", "treble side"."""
    return slab_feature(f, i.leather)


def cushion_feature(f: Face, i: Inputs) -> str:
    """A face of the cushion: "front", "top round", "rear", "lower end", "bass side", "treble side"."""
    return slab_feature(f, i.felt)


def block_feature(f: Face, i: Inputs) -> str:
    """A face of the block: "front" (under the leather), "step" (at the cushion's lower end), "slope" (behind the
    cushion), "top round", "back", "bottom", "bass side", "treble side", and its hole's "wire hole" and "wire hole
    end"."""
    axis = f.axis_of_rotation
    if f.geom_type == GeomType.CYLINDER and axis is not None and abs(axis.direction.Z) < 0.5:  # not the top's round
        return "wire hole"
    if (f.center() - Vector(*i.path[-1].at(1))).length < i.r / 2:
        return "wire hole end"
    return slab_feature(f, i.wood)


def wire_feature(f: Face, i: Inputs) -> str:
    """A face of the wire: its segment's name, or its cut end's: "end in the key", "end in the block"."""
    c = f.center()
    if f.geom_type == GeomType.PLANE:
        low = (c - Vector(*i.path[0].at(0))).length < i.r
        return "end in the key" if low else "end in the block"
    p = f.position_at(0.5, 0.5)
    return min(i.path, key=lambda s: (p - Vector(*s.at(0.5))).length).name


def build_backcheck(v: dict[str, float]) -> list[Body]:
    """The cushion, the block, then the leather: front first, by their middles (cad/check.py's order; the leather's is
    the furthest back, as it wraps over)."""
    i = inputs(v)
    return [
        own(cushion(i), lambda f: cushion_feature(f, i)),
        own(block(i), lambda f: block_feature(f, i)),
        own(leather(i), lambda f: leather_feature(f, i)),
    ]


def build_wire(v: dict[str, float]) -> list[Body]:
    i = inputs(v)
    return [own(wire(i), lambda f: wire_feature(f, i))]
