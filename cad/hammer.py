"""The moving hammer as CAD solids (#431): the shank (part 46) with its forked end, its two bushings (46A), the
knuckle under it (47), the head on its tenon (48) with the pin across them (48B), and the felt round the head's end
(48A). One fit, built from one Inputs: each hole, slot, mortise and groove is cut from the numbers of the part that sits
in it, so mating faces are the same exact surface. The owner's design (.claude/rules/string-path.md).

Each solid is built in the hammer's own frame, model/string_path.py's (u, n) at the strike with z across: u from the
centre pin along the shank towards the head, n square to it towards the string, millimetres. Then it's placed in its
geometry in the piano, at rest (`place`). "Front" is towards the keyboard (the shank's side of the head), "rear" towards
the tail, "bass" and "treble" across.

- **The shank:** a bar as high as shankThickness, SHANK_WIDTH across. Its front end is half-round about the centre pin
  and slotted into a fork's two arms, each bored for its bushing; the flange's tongue (#433) turns between them. Its
  long edges are rounded EDGE_ROUND, round the fork's ends too; its tenon, MORTISE_WIDTH across and as high as the
  shank, is sharp, and runs through the head to its rear face.
- **The bushings:** one tube of cloth and its mirror image.
- **The knuckle:** a cylinder across the shank, sunk in a round groove; its side is split at the shank's underside.
- **The head:** a block, half-round at its striking end. Below the felt its edges are rounded EDGE_ROUND; under the felt
  they're sharp, so the felt beds on its whole width, and the rounds stop square at the felt's edge.
- **The felt:** a U whose inside is the head's end, exactly."""

import math
from collections.abc import Callable
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Edge, Face, Location, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from cad.solids import Body, Placement, copies, faces_of, transformed
from model import string_path

SHANK, BUSHING, KNUCKLE, HEAD, FELT, PIN = "46", "46A", "47", "48", "48A", "48B"
NUMBERS = (SHANK, BUSHING, KNUCKLE, HEAD, FELT, PIN)
NAMES = {n: string_path.NAMES[n][0] for n in NUMBERS}
PAST = 1.0  # mm: how far a cutting tool runs past what it cuts, so no cut ends on a shared face
NEAR = 1e-6  # mm: a face on a design's plane or axis


@dataclass(frozen=True)
class Inputs:
    """Everything the hammer is built from (mm, radians), in its own frame but for its place."""

    pivot: tuple[float, float]  # the centre pin, in the section
    angle: float  # the shank's turn from level at rest, up towards the tail
    out: float  # the head's axis, out along the shank (hammerDistance)
    shank: float  # the shank's height
    knuckle_at: tuple[float, float]
    slot: float  # the slot's floor, behind the centre pin
    half: float  # half the head's thickness: its end's radius
    centre: float  # the half-round's centre
    rear: float  # the head's rear end, in n
    seat: float  # the felt's legs' ends, in n
    felt: float  # the felt's thickness
    width: float = string_path.SHANK_WIDTH
    gap: float = string_path.FORK_SLOT
    bushing: float = string_path.BUSHING / 2
    pin: float = string_path.CENTRE_PIN / 2
    knuckle: float = string_path.KNUCKLE
    head_width: float = string_path.HEAD_WIDTH
    mortise: float = string_path.MORTISE_WIDTH
    cross_pin: float = string_path.CROSS_PIN / 2
    round: float = string_path.EDGE_ROUND

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    """The hammer's inputs at the string path's parameters v, at rest."""
    g, hp = string_path.geometry(v), string_path.hammer_profile(v)
    return Inputs(g.pivot, g.slope - math.radians(g.swing), v["hammerDistance"], v["shankThickness"],
                  string_path.knuckle_at(v["shankThickness"]), string_path.slot_floor(), hp.radius, hp.centre, hp.rear,
                  hp.centre - hp.leg, hp.felt)  # fmt: skip


def place(i: Inputs) -> gp_Trsf:
    """From the hammer's own frame to its place in the piano, at rest."""
    turn, move = gp_Trsf(), gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), i.angle)
    move.SetTranslation(gp_Vec(*i.pivot, 0.0))
    return move.Multiplied(turn)


# Building: OpenCascade's own booleans, without build123d's clean, which would merge the faces a part's features split
# (a shank's top and its tenon's, a knuckle's seated and free sides).


def only(shape: Shape, what: str) -> Solid:
    """A boolean's result, which must be one solid: never a piece of a body that split."""
    solids = shape.solids()
    if len(solids) != 1:
        raise ValueError(f"the hammer: {len(solids)} solids after {what}, not 1")
    return solids[0]


def fuse(a: Solid, b: Solid, what: str) -> Solid:
    return only(Shape.cast(BRepAlgoAPI_Fuse(a.wrapped, b.wrapped).Shape()), what)


def cut(a: Solid, b: Solid, what: str) -> Solid:
    return only(Shape.cast(BRepAlgoAPI_Cut(a.wrapped, b.wrapped).Shape()), what)


def box(u0: float, u1: float, n0: float, n1: float, half: float) -> Solid:
    """A block from u0 to u1 and n0 to n1, `half` either side of the hammer's middle plane."""
    return Solid.make_box(u1 - u0, n1 - n0, 2 * half, Plane(origin=(u0, n0, -half)))


def rod(u: float, n: float, r: float, z0: float, z1: float) -> Solid:
    """A cylinder across the hammer."""
    return Solid.make_cylinder(r, z1 - z0, Plane(origin=(u, n, z0)))


def prism(edges: list[Edge], half: float) -> Solid:
    """A closed profile in (u, n), extruded across, `half` either side."""
    return Solid.extrude(Face(Wire(edges)).moved(Location((0, 0, -half))), Vector(0, 0, 2 * half))


def path(*points: tuple[float, float]) -> list[Edge]:
    """Straight edges through points, in (u, n)."""
    return [Edge.make_line((*a, 0), (*b, 0)) for a, b in pairwise(points)]


def dome(u: float, n: float, r: float) -> Edge:
    """The half circle over (u, n), from its front to its rear."""
    return Edge.make_three_point_arc((u - r, n, 0), (u, n + r, 0), (u + r, n, 0))


def shank(i: Inputs) -> Solid:
    s, w, end = i.shank / 2, i.width / 2, i.out - i.half
    tip = Edge.make_three_point_arc((0, s, 0), (-s, 0, 0), (0, -s, 0))
    bar = prism([*path((0, -s), (end, -s), (end, s), (0, s)), tip], w)
    # The long edges, and round the fork's ends: every edge on the bass and treble sides but the shoulder's.
    long = [e for e in bar.edges() if abs(abs(e.center().Z) - w) < NEAR and abs(e.center().X - end) > NEAR]
    bar = only(bar.fillet(i.round, long), "its edges rounded")
    bar = cut(bar, box(-s - PAST, i.slot, -s - PAST, s + PAST, i.gap / 2), "the slot")
    bar = cut(bar, rod(0, 0, i.bushing, -w - PAST, w + PAST), "the bushings' holes")
    bar = cut(bar, rod(*i.knuckle_at, i.knuckle, -w - PAST, w + PAST), "the knuckle's groove")
    bar = fuse(bar, box(end, i.out + i.half, -s, s, i.mortise / 2), "the tenon")
    return cut(bar, rod(i.out, 0, i.cross_pin, -w - PAST, w + PAST), "the tenon's pin hole")


def bushing(i: Inputs) -> Solid:
    """The bass arm's bushing; the treble's is its mirror image."""
    z0, z1 = -i.width / 2, -i.gap / 2
    return cut(rod(0, 0, i.bushing, z0, z1), rod(0, 0, i.pin, z0 - PAST, z1 + PAST), "the bushing's bore")


def knuckle(i: Inputs) -> Solid:
    """The knuckle, in two lengths of its round either side of the shank's underside, fused so its side stays split."""
    (u, n), r, under = i.knuckle_at, i.knuckle, -i.shank / 2
    c = math.sqrt(r**2 - (under - n) ** 2)
    a, b = (u - c, under, 0), (u + c, under, 0)
    seated = prism([Edge.make_three_point_arc(a, (u, n + r, 0), b), Edge.make_line(b, a)], i.head_width / 2)
    free = prism([Edge.make_three_point_arc(b, (u, n - r, 0), a), Edge.make_line(a, b)], i.head_width / 2)
    return fuse(seated, free, "the knuckle's split side")


def head(i: Inputs) -> Solid:
    d, r, w, s = i.out, i.half, i.head_width / 2, i.shank / 2
    block = box(d - r, d + r, i.rear, i.seat, w)
    low = [e for e in block.edges() if i.seat - NEAR > e.center().Y]  # all but its top's, at the felt's edge
    block = only(block.fillet(i.round, low), "its edges rounded")
    end = prism(
        [*path((d + r, i.centre), (d + r, i.seat), (d - r, i.seat), (d - r, i.centre)), dome(d, i.centre, r)], w
    )
    whole = fuse(block, end, "its half-round end")
    whole = cut(whole, box(d - r - PAST, d + r + PAST, -s, s, i.mortise / 2), "the mortise")
    return cut(whole, rod(d, 0, i.cross_pin, -w - PAST, w + PAST), "its pin hole")


def felt(i: Inputs) -> Solid:
    d, r, o = i.out, i.half, i.half + i.felt
    return prism([dome(d, i.centre, o), *path((d + o, i.centre), (d + o, i.seat), (d + r, i.seat), (d + r, i.centre)),
                  dome(d, i.centre, r), *path((d - r, i.centre), (d - r, i.seat), (d - o, i.seat), (d - o, i.centre))],
                 i.head_width / 2)  # fmt: skip


def pin(i: Inputs) -> Solid:
    return rod(i.out, 0, i.cross_pin, -i.head_width / 2, i.head_width / 2)


# Naming: each face for its feature, by where it lies in the hammer's own frame.


def side(z: float) -> str:
    return "bass" if z < 0 else "treble"


def surface(f: Face) -> tuple[str, Vector, Vector]:
    """A face's kind ("plane", "cylinder" or "round", a fillet's corner), its normal (a plane's, outwards) or its axis's
    direction (a cylinder's), and a point on it (the middle of its parameters)."""
    a = BRepAdaptor_Surface(f.wrapped)
    p = f.position_at(0.5, 0.5)
    if a.GetType() == GeomAbs_Plane:
        return "plane", f.normal_at(p), f.center()
    if a.GetType() == GeomAbs_Cylinder:
        return "cylinder", Vector(a.Cylinder().Axis().Direction()), p
    return "round", Vector(), p


def feature(number: str, f: Face, i: Inputs) -> str:
    """A face's feature name, for a face of part `number` in the hammer's own frame."""
    return FEATURE[number](f, i)


def radius(f: Face) -> float:
    return float(BRepAdaptor_Surface(f.wrapped).Cylinder().Radius())


def shank_feature(f: Face, i: Inputs) -> str:
    kind, d, p = surface(f)
    across = abs(d.Z) > 0.99
    in_head = i.out - i.half + NEAR < p.X
    if kind == "round" or (kind == "cylinder" and not across):
        name = "edge round"
    elif kind == "cylinder":
        axis = BRepAdaptor_Surface(f.wrapped).Cylinder().Location()
        if in_head:
            name = "tenon pin hole"
        elif math.hypot(axis.X(), axis.Y()) > NEAR:
            name = "knuckle groove"
        else:
            name = f"{'bushing hole' if abs(radius(f) - i.bushing) < NEAR else 'fork end'} {side(p.Z)}"
    elif across:
        inside = abs(p.Z) < i.width / 2 - NEAR
        name = f"tenon {side(p.Z)} side" if in_head else f"slot {side(p.Z)}" if inside else f"{side(p.Z)} side"
    elif abs(d.Y) > 0.99:
        name = ("tenon " if in_head else "") + ("top" if d.Y > 0 else "underside")
    elif in_head:
        name = "tenon end"
    else:
        name = "slot floor" if abs(p.X - i.slot) < NEAR else f"shoulder {side(p.Z)}"
    return name


def bushing_feature(f: Face, i: Inputs) -> str:
    kind, _, p = surface(f)
    if kind == "plane":
        return "inner end" if abs(abs(p.Z) - i.gap / 2) < NEAR else "outer end"
    return "bore" if radius(f) < i.bushing - NEAR else "outside"


def knuckle_feature(f: Face, i: Inputs) -> str:
    kind, _, p = surface(f)
    if kind == "plane":
        return f"{side(p.Z)} end"
    return "side, seated" if -i.shank / 2 < p.Y else "side, free"


def pin_feature(f: Face, _i: Inputs) -> str:
    kind, _, p = surface(f)
    return "side" if kind == "cylinder" else f"{side(p.Z)} end"


def head_feature(f: Face, i: Inputs) -> str:
    kind, d, p = surface(f)
    across, end = abs(d.Z) > 0.99, "front" if i.out > p.X else "rear"
    if kind == "cylinder" and across and i.centre < p.Y:
        name = "end round"
    elif kind == "cylinder" and across and abs(p.Y) < i.shank / 2:
        name = f"pin hole {side(p.Z)}"
    elif kind != "plane":
        name = "edge round"
    elif across:
        name = f"mortise {side(p.Z)} side" if abs(p.Z) < i.head_width / 2 - NEAR else f"{side(p.Z)} side"
    elif abs(d.X) > 0.99:
        name = f"felt seat {end}" if i.seat < p.Y else end
    elif abs(p.Y - i.seat) < NEAR:
        name = "felt seat edge"  # the little corners where the edge rounds stop, against the felt's legs' line
    elif abs(p.Y - i.rear) < NEAR:
        name = "tail"
    else:
        name = "mortise top" if d.Y < 0 else "mortise bottom"
    return name


def felt_feature(f: Face, i: Inputs) -> str:
    kind, d, p = surface(f)
    end = "front" if i.out > p.X else "rear"
    outer = math.hypot(p.X - i.out, max(p.Y - i.centre, 0.0)) > i.half + i.felt / 2
    if kind == "cylinder":
        return "crown" if outer else "inside round"
    if abs(d.Z) > 0.99:
        return f"{side(p.Z)} side"
    if abs(d.Y) > 0.99:
        return f"leg end {end}"
    return f"{'outside' if outer else 'inside'} {end}"


FEATURE: dict[str, Callable[[Face, Inputs], str]] = {
    SHANK: shank_feature, BUSHING: bushing_feature, KNUCKLE: knuckle_feature,
    HEAD: head_feature, FELT: felt_feature, PIN: pin_feature,
}  # fmt: skip
BUILD = {SHANK: shank, KNUCKLE: knuckle, HEAD: head, FELT: felt, PIN: pin}


def bodies(number: str, i: Inputs) -> list[Body]:
    """Part `number`'s solids, in place at rest, bass first."""
    if number == BUSHING:
        at = Location(place(i))
        return copies("bushing", bushing(i), lambda f: feature(BUSHING, f, i),
                      [Placement(at), Placement(at, Plane.XY)])  # fmt: skip
    solid = BUILD[number](i)
    return [Body(transformed(solid, place(i)), tuple(feature(number, f, i) for f in faces_of(solid)))]
