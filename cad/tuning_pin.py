"""Middle C's three tuning pins (part 64) as CAD solids, bass first: one shape, placed three times as copies on the axes
its strings' coils wind round (model/wire_path.py's tuning_pins), each turned so its eye faces its coil's end.

The shape, from the top down: a domed crown, its rim blended into what's below; four flats for the tuning lever, square
round the axis and narrowing slightly towards the top, running out into the round TUNING_PIN_FLATS below it, where the
eye goes through from one flat to the opposite one; the round pin; and a short cone, its tip rounded onto a flat end. It
is one profile turned about its axis, so every round of it is exact, then the flats cut, the rim blended and the eye
cut. The side is two faces, split where the thread ends: the thread is a finish (Blender's), never geometry. Axes and
units are the model's (mm, x towards the tail, y up, z across towards the treble), each pin in its place in the
piano."""

import math
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Axis, Edge, Face, GeomType, Location, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

from cad.solids import Body, Placement, copies
from model import string_path, wire_path
from model.wire_path import TuningPin

NUMBER, NAME = "64", "Tuning pin"
COUNT = 3
PAST = 1.0  # mm: how far the cutters reach past what they cut
FLATS = ("flat, mouth", "flat, bass", "flat, back", "flat, treble")  # round from where the wire goes in


@dataclass(frozen=True)
class Inputs:
    """What the pins are built from (mm). Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    pins: tuple[TuningPin, ...]
    r: float = string_path.TUNING_PIN / 2
    length: float = string_path.TUNING_PIN_LENGTH
    flats: float = string_path.TUNING_PIN_FLATS
    taper: float = string_path.TUNING_PIN_TAPER
    crown: float = string_path.TUNING_PIN_CROWN
    rim: float = string_path.TUNING_PIN_RIM
    nose: float = string_path.TUNING_PIN_NOSE
    tip: float = string_path.TUNING_PIN_TIP / 2
    tip_round: float = string_path.TUNING_PIN_TIP_ROUND
    eye: float = string_path.TUNING_PIN_EYE / 2
    thread: float = string_path.TUNING_PIN_THREAD

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def bottom(self) -> float:
        """The pin's lower end, up its axis from its eye (so negative)."""
        return self.flats - self.length


def inputs(v: dict[str, float]) -> Inputs:
    return Inputs(wire_path.tuning_pins(v))


def only(shape: Shape, what: str) -> Solid:
    solids = shape.solids()
    if len(solids) != 1:
        raise ValueError(f"the tuning pin: {len(solids)} solids after {what}, not 1")
    return solids[0]


def cut(a: Solid, b: Solid, what: str) -> Solid:
    return only(Shape.cast(BRepAlgoAPI_Cut(a.wrapped, b.wrapped).Shape()), what)


def shape(i: Inputs) -> Solid:
    """The pin in its own frame: its eye's middle at the origin, y up its axis, x out along the eye to its mouth."""
    r, low, n = i.r, i.bottom, i.tip_round
    slope = math.atan((r - i.tip) / i.nose)  # the cone's lean out from the axis, going up
    turn = math.pi / 2 - slope  # from the flat end round to the cone
    back = n * math.tan(turn / 2)  # the tip's round starts this far before the corner and ends as far past it
    flat = i.tip - back
    onto = (i.tip + back * math.sin(slope), low + back * math.cos(slope))
    middle = (flat + n * math.sin(turn / 2), low + n * (1 - math.cos(turn / 2)))
    dome = i.flats - i.crown  # the crown's centre, on the axis
    half = math.asin(r / i.crown) / 2
    up = [onto, (r, low + i.nose), (r, low + i.thread), (r, dome + math.sqrt(i.crown**2 - r**2))]
    edges = [Edge.make_line((0.0, low), (flat, low)), Edge.make_three_point_arc((flat, low), middle, onto)]
    edges += [Edge.make_line(a, b) for a, b in pairwise(up)]
    crown = (i.crown * math.sin(half), dome + i.crown * math.cos(half))
    edges += [Edge.make_three_point_arc(up[-1], crown, (0.0, i.flats)), Edge.make_line((0.0, i.flats), (0.0, low))]
    whole = only(Solid.revolve(Face(Wire(edges)), 360, Axis.Y), "its profile turned")
    # Each flat's plane touches the round at the eye's level and leans in by half the taper.
    top, lean = i.flats + PAST, i.taper / 2
    wedge = [(r, 0.0), (2 * r, 0.0), (2 * r, top), (r - lean * top, top)]
    face = Face(Wire.make_polygon([Vector(x, y, -2 * r) for x, y in wedge], close=True))
    tool = Solid.extrude(face, Vector(0, 0, 4 * r))
    for k, name in enumerate(FLATS):
        whole = cut(whole, tool.rotate(Axis.Y, 90.0 * k), name)
    (top_face,) = whole.faces().filter_by(GeomType.SPHERE)
    whole = only(whole.fillet(i.rim, top_face.edges()), "its rim blended")
    eye = Solid.make_cylinder(i.eye, 2 * (r + PAST), Plane(origin=(-r - PAST, 0, 0), z_dir=(1, 0, 0)))
    return cut(whole, eye, "its eye")


def place(p: TuningPin) -> Placement:
    mouth, axis = Vector(*p.mouth), Vector(*p.axis)
    return Placement(Location(Plane(origin=p.eye, x_dir=mouth, z_dir=mouth.cross(axis))))


def feature(f: Face, i: Inputs) -> str:
    """A face's feature, in the shape's frame: "crown", "rim" (each piece of the blend round it), the four FLATS, "side,
    smooth", "eye", "side, threaded", "nose", "nose round" and "end"."""
    round_names = {GeomType.SPHERE: "crown", GeomType.CONE: "nose", GeomType.TORUS: "nose round"}
    if f.geom_type not in (GeomType.CYLINDER, GeomType.PLANE):
        return round_names.get(f.geom_type, "rim")
    box = f.bounding_box()
    if f.geom_type == GeomType.CYLINDER:
        if i.bottom + i.thread + 1e-3 > box.max.Y:
            return "side, threaded"
        return "eye" if 2 * i.eye > box.max.Y else "side, smooth"
    n = f.normal_at(f.center())
    if n.Y < -0.5:
        return "end"
    turn = round(math.degrees(math.atan2(-n.Z, n.X)) / 90) % 4
    return FLATS[turn]


def bodies(i: Inputs) -> list[Body]:
    return copies("tuning pin", shape(i), lambda f: feature(f, i), [place(p) for p in i.pins])


def build(v: dict[str, float]) -> list[Body]:
    return bodies(inputs(v))
