"""Middle C's three tuning pins (part 64) as CAD solids, bass first: one shape, placed three times as copies on the axes
its strings' coils wind round (model/wire_path.py's tuning_pins), each turned so its eye faces its coil's end.

The shape, from the top down: a gently domed crown; four flats for the tuning lever, square round the axis and
narrowing towards the top, running out into the round TUNING_PIN_FLATS below it, where the eye goes through from one
flat to the opposite one; the round pin; and a rounded lower end with a small flat. It is one profile turned about its
axis, so every round is exact, then the flats and the eye cut. The side is two faces, split where the thread ends: the
thread is a finish (Blender's), never geometry. Axes and units are the model's (mm, x towards the tail, y up, z across
towards the treble), each pin in its place in the piano."""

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
    nose: float = string_path.TUNING_PIN_NOSE
    end: float = string_path.TUNING_PIN_END / 2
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
    r, low, n = i.r, i.bottom, i.nose
    ball = low + math.sqrt(n**2 - i.end**2)  # the lower end's centre, on the axis
    dome = i.flats - i.crown  # the crown's centre, on the axis
    rim = dome + math.sqrt(i.crown**2 - r**2)
    half = math.asin(r / i.crown) / 2
    line = [(0.0, low), (i.end, low)]
    turn = (math.asin(i.end / n) + math.asin(r / n)) / 2
    corner = (n * math.sin(turn), ball - n * math.cos(turn))
    up = [(r, ball - math.sqrt(n**2 - r**2)), (r, low + i.thread), (r, rim)]
    edges = [Edge.make_line(*line), Edge.make_three_point_arc(line[1], corner, up[0])]
    edges += [Edge.make_line(a, b) for a, b in pairwise(up)]
    crown = (i.crown * math.sin(half), dome + i.crown * math.cos(half))
    edges += [Edge.make_three_point_arc(up[-1], crown, (0.0, i.flats)), Edge.make_line((0.0, i.flats), line[0])]
    whole = only(Solid.revolve(Face(Wire(edges)), 360, Axis.Y), "its profile turned")
    # Each flat's plane touches the round at the eye's level and leans in by half the taper.
    top, lean = i.flats + PAST, i.taper / 2
    wedge = [(r, 0.0), (2 * r, 0.0), (2 * r, top), (r - lean * top, top)]
    face = Face(Wire.make_polygon([Vector(x, y, -2 * r) for x, y in wedge], close=True))
    tool = Solid.extrude(face, Vector(0, 0, 4 * r))
    for k, name in enumerate(FLATS):
        whole = cut(whole, tool.rotate(Axis.Y, 90.0 * k), name)
    eye = Solid.make_cylinder(i.eye, 2 * (r + PAST), Plane(origin=(-r - PAST, 0, 0), z_dir=(1, 0, 0)))
    return cut(whole, eye, "its eye")


def place(p: TuningPin) -> Placement:
    mouth, axis = Vector(*p.mouth), Vector(*p.axis)
    return Placement(Location(Plane(origin=p.eye, x_dir=mouth, z_dir=mouth.cross(axis))))


def feature(f: Face, i: Inputs) -> str:
    """A face's feature, in the shape's frame: "crown", the four FLATS, "side, smooth", "eye", "side, threaded", "end
    round" and "end"."""
    if f.geom_type == GeomType.SPHERE:
        return "crown" if f.center().Y > 0 else "end round"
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
