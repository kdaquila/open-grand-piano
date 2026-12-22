"""The moving hammer as CAD solids (#431): the shank (part 46) with its forked yoke, its two bushings (46A), the
knuckle under it (its core 47A, covering 47B and strip 47C), the head on its tenon (48) with the pin across them (48B),
and the felt round the head's point (48A). One fit, built from one Inputs: each hole, slot, bore and groove is cut from
the numbers of the part that sits in it, so mating faces are the same exact surface. The owner's design
(.claude/rules/string-path.md).

Each solid is built in the hammer's own frame, model/string_path.py's (u, n) at the strike with z across: u from the
centre pin along the shank towards the head, n square to it towards the string, millimetres. Then it's placed in its
geometry in the piano, at rest (`place`). "Front" is towards the keyboard (the shank's side of the head), "rear" towards
the tail, "bass" and "treble" across.

- **The shank:** a bar as thick as shankThickness all along. From above it's YOKE_WIDTH across at its yoke and narrows
  by two arcs to a square section. The yoke's front end is half-round about the centre pin and slotted into a fork's two
  arms, each bored for its bushing; the flange's tongue (#433) turns between them. Its long edges are rounded
  SHANK_ROUND, round the fork's ends too; its tenon is round and runs through the head to its rear face.
- **The bushings:** one tube of cloth and its mirror image.
- **The knuckle:** the strip, a flat slip across the hammer from the core's centre up into the shank's groove; the core,
  a cylinder with a slot for the strip; the covering, a tube the strip passes through, open there.
- **The head:** the core's outline (model/hammer_shape.py), sawn square across, so its edges are sharp.
- **The felt:** the owner's outline, its inside the core's upper part exactly."""

import math
from collections.abc import Callable
from dataclasses import asdict, dataclass

from build123d import Axis, Edge, Face, GeomType, Location, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from cad.solids import Body, Placement, copies, faces_of, transformed
from model import hammer_shape, string_path

SHANK, BUSHING, CORE, COVERING, STRIP = "46", "46A", "47A", "47B", "47C"
HEAD, FELT, PIN = "48", "48A", "48B"
NUMBERS = (SHANK, BUSHING, CORE, COVERING, STRIP, HEAD, FELT, PIN)
NAMES = {n: string_path.NAMES[n][0] for n in NUMBERS}
PAST = 1.0  # mm: how far a cutting tool runs past what it cuts, so no cut ends on a shared face
NEAR = 1e-6  # mm: a face on a design's plane or axis


@dataclass(frozen=True)
class Inputs:
    """Everything the hammer is built from (mm, radians), in its own frame but for its place."""

    pivot: tuple[float, float]  # the centre pin, in the section
    angle: float  # the shank's turn from level at rest, up towards the tail
    out: float  # the head's axis, out along the shank (hammerDistance)
    shank: float  # the shank's thickness
    knuckle_at: tuple[float, float]
    neck: tuple[float, float]  # where the yoke narrows to the shank, behind the centre pin
    slot: float  # the slot's floor, behind the centre pin
    core: hammer_shape.Core
    bore: float  # the crown
    felt_width: float
    felt_height: float
    yoke: float = string_path.YOKE_WIDTH
    gap: float = string_path.FORK_SLOT
    bushing: float = string_path.BUSHING / 2
    pin: float = string_path.CENTRE_PIN / 2
    covering: float = string_path.KNUCKLE
    knuckle_core: float = string_path.KNUCKLE_CORE
    strip: float = string_path.STRIP_THICK
    strip_deep: float = string_path.STRIP_DEEP
    head_width: float = string_path.HEAD_WIDTH
    tenon_step: float = string_path.TENON_STEP
    cross_pin: float = string_path.CROSS_PIN / 2
    round: float = string_path.SHANK_ROUND

    @property
    def tenon(self) -> float:
        """The tenon's radius."""
        return self.shank / 2 - self.tenon_step

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    """The hammer's inputs at the string path's parameters v, at rest."""
    g, s = string_path.geometry(v), v["shankThickness"]
    return Inputs(g.pivot, g.slope - math.radians(g.swing), v["hammerDistance"], s, string_path.knuckle_at(s),
                  string_path.neck(s), string_path.slot_floor(), string_path.hammer_core(v), v["bore"], v["feltWidth"],
                  v["feltHeight"])  # fmt: skip


def place(i: Inputs) -> gp_Trsf:
    """From the hammer's own frame to its place in the piano, at rest."""
    turn, move = gp_Trsf(), gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), i.angle)
    move.SetTranslation(gp_Vec(*i.pivot, 0.0))
    return move.Multiplied(turn)


# Building: OpenCascade's own booleans, without build123d's clean, which would merge the faces a part's features split.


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


def common(a: Solid, b: Solid, what: str) -> Solid:
    return only(Shape.cast(BRepAlgoAPI_Common(a.wrapped, b.wrapped).Shape()), what)


def box(u0: float, u1: float, n0: float, n1: float, half: float) -> Solid:
    """A block from u0 to u1 and n0 to n1, `half` either side of the hammer's middle plane."""
    return Solid.make_box(u1 - u0, n1 - n0, 2 * half, Plane(origin=(u0, n0, -half)))


def rod(u: float, n: float, r: float, z0: float, z1: float) -> Solid:
    """A cylinder across the hammer."""
    return Solid.make_cylinder(r, z1 - z0, Plane(origin=(u, n, z0)))


def edge(s: hammer_shape.Segment, out: float = 0.0) -> Edge:
    """A segment of an outline as an exact edge, its x measured from `out` along the shank."""

    def at(p: hammer_shape.Point) -> tuple[float, float, float]:
        return out + p[0], p[1], 0.0

    match s:
        case hammer_shape.Line():
            return Edge.make_line(at(s.a), at(s.b))
        case hammer_shape.Arc():
            return Edge.make_three_point_arc(at(s.at(0)), at(s.at(0.5)), at(s.at(1)))
        case hammer_shape.Cubic():
            return Edge.make_bezier(*(at(p) for p in s.p))


def prism(edges: list[Edge], half: float) -> Solid:
    """A closed profile in (u, n), extruded across, `half` either side."""
    return Solid.extrude(Face(Wire(edges)).moved(Location((0, 0, -half))), Vector(0, 0, 2 * half))


def upright(e: Edge) -> bool:
    """Whether an edge runs along n: a seam where the shank's side passes from one face to the next."""
    a, b = e @ 0, e @ 1
    return math.hypot(a.X - b.X, a.Z - b.Z) < NEAR < abs(a.Y - b.Y) and e.geom_type == GeomType.LINE


def shank(i: Inputs) -> Solid:
    s, w, end = i.shank / 2, i.yoke / 2, i.out - i.core.tail_half
    treble = hammer_shape.shank_side(-s - PAST, i.neck, end, w, s)
    bass = hammer_shape.reversed_(hammer_shape.shank_side(-s - PAST, i.neck, end, -w, -s))
    a, b = treble[0].at(0), treble[-1].at(1)
    plan = (*treble, hammer_shape.Line("", b, (b[0], -b[1])), *bass, hammer_shape.Line("", (a[0], -a[1]), a))
    # Drawn in (u, n), then turned about u to lie across.
    flat = prism([edge(x) for x in plan], s).rotate(Axis.X, 90)
    ends = Edge.make_three_point_arc((0, s, 0), (-s, 0, 0), (0, -s, 0))
    side_view = [Edge.make_line((0, -s, 0), (end, -s, 0)), Edge.make_line((end, -s, 0), (end, s, 0)),
                 Edge.make_line((end, s, 0), (0, s, 0)), ends]  # fmt: skip
    bar = common(prism(side_view, w), flat, "its plan and its side view meet")
    # The long edges, and round the fork's ends: every edge of its sides but the uprights where faces run on smoothly
    # and those at the shoulder.
    long = [e for e in bar.edges() if end - NEAR > e.center().X and not upright(e)]
    bar = only(bar.fillet(i.round, long), "its edges rounded")
    bar = cut(bar, box(-s - PAST, i.slot, -s - PAST, s + PAST, i.gap / 2), "the slot")
    bar = cut(bar, rod(0, 0, i.bushing, -w - PAST, w + PAST), "the bushings' holes")
    u, b_ = i.knuckle_at[0], i.strip / 2
    bar = cut(bar, box(u - b_, u + b_, -s - PAST, -s + i.strip_deep, w + PAST), "the strip's groove")
    tenon = Solid.make_cylinder(i.tenon, 2 * i.core.tail_half, Plane(origin=(end, 0, 0), z_dir=(1, 0, 0)))
    bar = fuse(bar, tenon, "the tenon")
    return cut(bar, rod(i.out, 0, i.cross_pin, -w - PAST, w + PAST), "the tenon's pin hole")


def bushing(i: Inputs) -> Solid:
    """The bass arm's bushing; the treble's is its mirror image."""
    z0, z1 = -i.yoke / 2, -i.gap / 2
    return cut(rod(0, 0, i.bushing, z0, z1), rod(0, 0, i.pin, z0 - PAST, z1 + PAST), "the bushing's bore")


def strip(i: Inputs) -> Solid:
    (u, n), b = i.knuckle_at, i.strip / 2
    return box(u - b, u + b, n, i.strip_deep - i.shank / 2, i.yoke / 2)


def slotted(i: Inputs, whole: Solid, what: str) -> Solid:
    """A round of the knuckle with the strip's way cut from the core's centre up."""
    (u, n), b = i.knuckle_at, i.strip / 2
    return cut(whole, box(u - b, u + b, n, n + i.covering + PAST, i.yoke / 2 + PAST), what)


def knuckle_core(i: Inputs) -> Solid:
    w = i.yoke / 2
    return slotted(i, rod(*i.knuckle_at, i.knuckle_core, -w, w), "the strip's slot in the knuckle's core")


def covering(i: Inputs) -> Solid:
    w = i.yoke / 2
    tube = cut(rod(*i.knuckle_at, i.covering, -w, w), rod(*i.knuckle_at, i.knuckle_core, -w - PAST, w + PAST),
               "the core's place in the covering")  # fmt: skip
    return slotted(i, tube, "the strip's way through the covering")


def head(i: Inputs) -> Solid:
    d, r, w = i.out, i.core.tail_half, i.head_width / 2
    whole = prism([edge(s, d) for s in i.core.outline()], w)
    through = Solid.make_cylinder(i.tenon, 2 * (r + PAST), Plane(origin=(d - r - PAST, 0, 0), z_dir=(1, 0, 0)))
    whole = cut(whole, through, "the tenon's bore")
    return cut(whole, rod(d, 0, i.cross_pin, -w - PAST, w + PAST), "its pin hole")


def felt_outline(i: Inputs) -> hammer_shape.Outline:
    return hammer_shape.felt(i.core, i.bore, i.felt_width, i.felt_height)


def felt(i: Inputs) -> Solid:
    return prism([edge(s, i.out) for s in felt_outline(i)], i.head_width / 2)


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


def of_outline(f: Face, outline: hammer_shape.Outline, out: float) -> str:
    """The name of the segment a prism's side face was drawn from: the one whose middle is the face's."""
    p = f.position_at(0.5, 0.5)
    middle, name = min((math.dist(s.at(0.5), (p.X - out, p.Y)), s.name) for s in outline)
    if middle > 1e-5:
        raise ValueError(f"the hammer: a face {middle:.3g} mm from every segment of its outline")
    return name


def shank_feature(f: Face, i: Inputs) -> str:
    kind, d, p = surface(f)
    in_head = i.out - i.core.tail_half + NEAR < p.X
    off_strip = p.X - i.knuckle_at[0]
    if kind == "round" or (kind == "cylinder" and abs(d.X) > 0.99 and not in_head):
        name = "edge round"
    elif kind == "cylinder" and abs(d.X) > 0.99:
        name = "tenon"
    elif kind == "cylinder" and abs(d.Y) > 0.99:
        name = f"neck {side(p.Z)}"
    elif kind == "cylinder" and in_head:
        name = "tenon pin hole"
    elif kind == "cylinder":
        name = f"{'bushing hole' if abs(radius(f) - i.bushing) < NEAR else 'fork end'} {side(p.Z)}"
    elif abs(d.Z) > 0.99 and abs(abs(p.Z) - i.gap / 2) < NEAR:
        name = f"slot {side(p.Z)}"
    elif abs(d.Z) > 0.99:
        name = f"{'yoke' if abs(abs(p.Z) - i.yoke / 2) < NEAR else 'shank'} {side(p.Z)} side"
    elif abs(d.Y) > 0.99 and d.Y < 0:
        name = "underside" if abs(p.Y + i.shank / 2) < NEAR else "strip groove top"
    elif abs(d.Y) > 0.99:
        name = "top"
    elif abs(off_strip) < i.strip:
        name = f"strip groove {'front' if off_strip < 0 else 'rear'}"
    elif abs(p.X - i.slot) < NEAR:
        name = "slot floor"
    else:
        name = "tenon end" if in_head else "shoulder"
    return name


def bushing_feature(f: Face, i: Inputs) -> str:
    kind, _, p = surface(f)
    if kind == "plane":
        return "inner end" if abs(abs(p.Z) - i.gap / 2) < NEAR else "outer end"
    return "bore" if radius(f) < i.bushing - NEAR else "outside"


def strip_feature(f: Face, i: Inputs) -> str:
    _, d, p = surface(f)
    if abs(d.Z) > 0.99:
        return f"{side(p.Z)} end"
    if abs(d.Y) > 0.99:
        return "top" if d.Y > 0 else "foot"
    return "front" if i.knuckle_at[0] > p.X else "rear"


def core_feature(f: Face, i: Inputs) -> str:
    """The knuckle's core's faces, and the covering's but for its inside."""
    kind, d, p = surface(f)
    if kind == "cylinder":
        return "side"
    if abs(d.Z) > 0.99:
        return f"{side(p.Z)} end"
    if abs(d.Y) > 0.99:
        return "slot floor"
    return f"slot {'front' if i.knuckle_at[0] > p.X else 'rear'}"


def covering_feature(f: Face, i: Inputs) -> str:
    inside = surface(f)[0] == "cylinder" and radius(f) < i.covering - NEAR
    return "inside" if inside else core_feature(f, i)


def pin_feature(f: Face, _i: Inputs) -> str:
    kind, _, p = surface(f)
    return "side" if kind == "cylinder" else f"{side(p.Z)} end"


def head_feature(f: Face, i: Inputs) -> str:
    kind, d, p = surface(f)
    if abs(d.Z) > 0.99 and kind == "plane":
        return f"{side(p.Z)} side"
    if kind == "cylinder" and abs(d.X) > 0.99:
        return "bore"
    if kind == "cylinder" and abs(radius(f) - i.cross_pin) < NEAR and abs(p.Y) < i.shank:
        return f"pin hole {side(p.Z)}"
    return of_outline(f, i.core.outline(), i.out)


def felt_feature(f: Face, i: Inputs) -> str:
    kind, d, p = surface(f)
    return f"{side(p.Z)} side" if kind == "plane" and abs(d.Z) > 0.99 else of_outline(f, felt_outline(i), i.out)


FEATURE: dict[str, Callable[[Face, Inputs], str]] = {
    SHANK: shank_feature, BUSHING: bushing_feature, CORE: core_feature, COVERING: covering_feature,
    STRIP: strip_feature,
    HEAD: head_feature, FELT: felt_feature, PIN: pin_feature,
}  # fmt: skip
BUILD = {SHANK: shank, CORE: knuckle_core, COVERING: covering, STRIP: strip, HEAD: head, FELT: felt, PIN: pin}


def bodies(number: str, i: Inputs) -> list[Body]:
    """Part `number`'s solids, in place at rest, bass first."""
    if number == BUSHING:
        at = Location(place(i))
        return copies("bushing", bushing(i), lambda f: feature(BUSHING, f, i),
                      [Placement(at), Placement(at, Plane.XY)])  # fmt: skip
    solid = BUILD[number](i)
    return [Body(transformed(solid, place(i)), tuple(feature(number, f, i) for f in faces_of(solid)))]
