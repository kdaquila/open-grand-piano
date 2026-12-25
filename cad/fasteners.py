"""What holds the plate down, as CAD solids, one in every one of its bosses: the nose bolts (part 74), the plate bolts
round the rim (75) down their support dowels (76), the front edge bolts (75A) and the web screws (75B), bass first.
Every number is model/'s: the places, diameters and lengths plate.py's (its bosses), the heads, points and slot
frame.py's.

- **A bolt** (75, 75A) is a round shank under a hex head, chamfered on top, its lower end blunt: flat, its edge
  chamfered.
- **A nose bolt** (74) is a round rod with a hex nut on the iron, chamfered on both sides, its top standing just over
  it and its lower end as a bolt's; the rod and the nut are one solid.
- **A web screw** (75B) is turned whole: its flat head's cone lies on the plate's countersink, its top flush with the
  iron and slotted, and it ends in a cone, a screw's point.
- **A dowel** (76) is bored through for its bolt, and its top is cut to the slope of the iron that rests on it.

No threads: a side is split where the wood that holds it starts ("side, clear" above, "side, held" below), and the
thread is Blender's to draw. Each is built upright about the y axis, its seat at y = 0, and placed: where a part's are
all one length they're copies of one shape, else each is built from its own. Units and axes are the model's (mm, x
towards the tail, y up, z across towards the treble), each in its place in the piano, in the plate's frame as drawn."""

import math
from collections.abc import Callable
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Axis, Edge, Face, GeomType, Location, Plane, Solid, Vector, Wire

from cad.hammer import NEAR, PAST, box, common, cut, fuse, only
from cad.solids import Body, Placement, copies, faces_of, transformed
from model import frame, plate, string_path
from model.frame import DOWEL, FRONT_EDGE, NOSE, RIM, WEB, Fastener

NAMES = {NOSE: "Nose bolt", RIM: "Plate bolt", FRONT_EDGE: "Front edge bolt", WEB: "Web screw",
         DOWEL: "Plate support dowel"}  # fmt: skip
ROUND_THE_RIM = len(plate.rim_bolts())
COUNTS = {NOSE: len(plate.NOSE_AT), RIM: ROUND_THE_RIM, FRONT_EDGE: len(plate.FRONT_Z), WEB: len(plate.WEB_AT),
          DOWEL: ROUND_THE_RIM}  # fmt: skip
Profile = list[tuple[float, float]]  # out from the axis, and up


@dataclass(frozen=True)
class Inputs:
    """What one of the parts is built from (mm). Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    number: str
    each: tuple[Fastener, ...]
    r: float  # the shank's, or the dowel's
    flats: float = 0.0  # the head's or nut's, across; the web screw's head's diameter
    high: float = 0.0  # the head or nut
    over: float = 0.0  # the nose bolt's end, over its seat
    face: float = frame.HEX_FACE
    chamfer: float = frame.HEX_CHAMFER
    tip: tuple[float, float] = (frame.BOLT_CHAMFER, frame.BOLT_CHAMFER)  # how far its lower end narrows, and how high
    sink: float = plate.SINK_ANGLE
    slot: tuple[float, float] = frame.SCREW_SLOT
    bore: float = frame.DOWEL_BORE / 2
    slope: float = 0.0  # the iron over the dowels: its rise for each mm towards the tail

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(number: str, v: dict[str, float]) -> Inputs:
    each = frame.fasteners(number, string_path.frame_at(v))
    match number:
        case frame.NOSE:
            return Inputs(number, each, plate.NOSE_BOLT / 2, plate.NUT, frame.NUT_H, plate.NOSE_BOLT_OVER)
        case frame.WEB:
            return Inputs(
                number,
                each,
                plate.WEB_SCREW / 2,
                plate.WEB_SCREW_HEAD,
                tip=(plate.WEB_SCREW / 2 * (1 - frame.POINT_TIP), plate.WEB_SCREW * frame.POINT),
            )
        case frame.DOWEL:
            return Inputs(number, each, plate.DOWEL / 2, slope=plate.rim_under(1.0) - plate.rim_under(0.0))
        case _:
            return Inputs(number, each, plate.BOLT / 2, plate.BOLT_HEAD, frame.BOLT_HEAD_H)


# Building, about the y axis, the seat at y = 0.


def turned(profile: Profile) -> Solid:
    """A closed profile, one side of it on the axis, turned about it."""
    edges = [Edge.make_line(p, q) for p, q in pairwise([*profile, profile[0]])]
    return only(Solid.revolve(Face(Wire(edges)), 360, Axis.Y), "a profile turned")


def shank(i: Inputs, f: Fastener) -> Profile:
    """The shank's profile, from the axis at its end up to where the wood starts."""
    end = f.end - f.seat
    narrows, high = i.tip
    return [(0.0, end), (i.r - narrows, end), (i.r, end + high), (i.r, f.wood - f.seat)]


def hexagon(i: Inputs, under: bool) -> Solid:
    """A head or a nut standing on the seat, two of its flats facing the bass and the treble (so no corner points at
    the strut a front edge bolt stands beside), its corners chamfered on top, and under it too if it's a nut."""
    corner = i.flats / math.sqrt(3)
    turn = (math.radians(30 + 60 * k) for k in range(6))
    face = Face(Wire.make_polygon([Vector(corner * math.sin(a), 0, corner * math.cos(a)) for a in turn], close=True))
    block = Solid.extrude(face, Vector(0, i.high, 0))
    flat, out = i.flats * i.face / 2, corner + PAST
    fall = (out - flat) * math.tan(math.radians(i.chamfer))
    low = [(0.0, 0.0), (flat, 0.0), (out, fall)] if under else [(0.0, 0.0), (out, 0.0)]
    return common(block, turned([*low, (out, i.high - fall), (flat, i.high), (0.0, i.high)]), "its corners chamfered")


def bolt(i: Inputs, f: Fastener) -> Solid:
    return fuse(turned([*shank(i, f), (i.r, 0.0), (0.0, 0.0)]), hexagon(i, under=False), "its head")


def nose_bolt(i: Inputs, f: Fastener) -> Solid:
    return fuse(turned([*shank(i, f), (i.r, i.over), (0.0, i.over)]), hexagon(i, under=True), "its nut")


def web_screw(i: Inputs, f: Fastener) -> Solid:
    head = i.flats / 2
    deep = (head - i.r) / math.tan(math.radians(i.sink / 2))
    whole = turned([*shank(i, f), (i.r, -deep), (head, 0.0), (0.0, 0.0)])
    wide, down = i.slot
    return cut(whole, box(-head - PAST, head + PAST, -down, PAST, wide / 2), "its slot")


def dowel(i: Inputs, f: Fastener) -> Solid:
    end, high = f.end - f.seat, i.r + PAST  # high: past the slope's top
    held = [(i.bore, end), (i.r, end), (i.r, f.wood - f.seat)]
    whole = turned([*held, (i.r, high), (i.bore, high)])
    out = i.r + PAST
    over = [(-out, -out * i.slope), (out, out * i.slope), (out, 2 * high), (-out, 2 * high)]
    face = Face(Wire.make_polygon([Vector(x, y, -out) for x, y in over], close=True))
    return cut(whole, Solid.extrude(face, Vector(0, 0, 2 * out)), "its top cut to the iron")


BUILD: dict[str, Callable[[Inputs, Fastener], Solid]] = {
    NOSE: nose_bolt, RIM: bolt, FRONT_EDGE: bolt, WEB: web_screw, DOWEL: dowel}  # fmt: skip


# Naming: each face for its feature, in the shape's own frame.


def side_feature(f: Face, i: Inputs, wood: float) -> str:
    """A round side's: the bore, a nose bolt's end over its nut, or the shank's two."""
    y = f.center().Y
    if i.number == DOWEL and f.radius is not None and f.radius < i.bore + NEAR:
        return "bore"
    if i.number == NOSE and y > i.high:
        return "side, over the nut"
    return "side, held" if y < wood else "side, clear"


def flat_feature(f: Face, i: Inputs, end: float) -> str:
    """A flat face's: "end", "top", "under the head|nut", "head|nut side" (six), "head|nut top", "slot side" (two) and
    "slot floor"."""
    p, n = f.center(), f.normal_at(f.center())
    what = "nut" if i.number == NOSE else "head"
    if abs(n.Y) < 0.5:
        return "slot side" if i.number == WEB else f"{what} side"
    if abs(p.Y - end) < NEAR:
        return "end"
    if i.number == DOWEL or (i.number == NOSE and i.high + NEAR < p.Y):
        return "top"
    if n.Y < 0:
        return f"under the {what}"
    return "slot floor" if i.number == WEB and p.Y < -NEAR else f"{what} top"


def feature(f: Face, i: Inputs, end: float, wood: float) -> str:
    """A face's feature; a cone's is "point" (a web screw's) or "end chamfer" (a bolt's), "head cone", or "head|nut
    chamfer" ("nut chamfer, under" beneath it)."""
    if f.geom_type == GeomType.CYLINDER:
        return side_feature(f, i, wood)
    if f.geom_type == GeomType.PLANE:
        return flat_feature(f, i, end)
    y = f.bounding_box().center().Y
    if y < wood:
        return "point" if i.number == WEB else "end chamfer"
    if i.number == WEB:
        return "head cone"
    if i.number == NOSE:
        return "nut chamfer" if y > i.high / 2 else "nut chamfer, under"
    return "head chamfer"


def bodies(i: Inputs) -> list[Body]:
    """The part's solids, bass first: copies of one shape if they're all one length, else each its own."""
    places = [Placement(Location(Plane((f.at[0], f.seat, f.at[1])))) for f in i.each]
    sizes = [(round(f.seat - f.end, 6), round(f.seat - f.wood, 6)) for f in i.each]

    def shaped(f: Fastener) -> tuple[Solid, Callable[[Face], str]]:
        return BUILD[i.number](i, f), lambda face: feature(face, i, f.end - f.seat, f.wood - f.seat)

    if len(set(sizes)) == 1:
        return copies(NAMES[i.number].lower(), *shaped(i.each[0]), places)
    out = []
    for f, place in zip(i.each, places, strict=True):
        solid, name = shaped(f)
        out.append(Body(transformed(solid, place.trsf), tuple(name(x) for x in faces_of(solid))))
    return out


def build(number: str, v: dict[str, float]) -> list[Body]:
    return bodies(inputs(number, v))
