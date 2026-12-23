"""Middle C's three strings (part 62) as CAD solids, bass first: each one wire, a circle the wire's diameter swept
along its whole path (model/wire_path.py) from its end in its tuning pin's eye, round the pin, over the
counter-bearing's felt, through its agraffe hole, round its two bridge pins, and round its hitch pin in an eye to its
twist's end. The path runs smooth through every joint, so each string is one solid whose faces meet tangent, its two
ends cut square. Axes and units are the model's (mm, x towards the tail, y up, z across towards the treble), in place
in the piano.

The sweep's surfaces are exact where its path is: a cylinder along each straight run, a torus round each arc.
Along a winding whose height changes (the coil, the eye's sides, the twist) the path is a spline through points
STEP apart, within 1e-6 mm of the winding, and the surface OpenCascade's sweep of it.

Each string is its own solid, built from its own numbers (cad/solids.py's own): their lengths and paths differ."""

import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass

from build123d import Edge, Face, GeomType, Plane, Shape, Solid, Vector, Wire
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe

from model import wire_path
from model.wire_path import Bend, Run, Segment, Wind, WirePath

NUMBER, NAME = "62", "String"
STRINGS = 3
CHORD = 0.05  # mm: the glTF's, for a part about 1 m long (.claude/rules/cad.md)
# The glTF's angle between normals, not the 10° the other parts use: a winding's surface is a B-spline, which
# OpenCascade meshes about four times as finely as a torus, so at 10° the coils and twists alone pass the 4 MB budget.
ANGLE = math.radians(12.0)
STEP = math.radians(5.0)  # how far apart round its axis a winding's spline is held


@dataclass(frozen=True)
class Inputs:
    """What the strings are built from (mm): the wire's radius and each string's path, bass first. Its hash is the
    artifacts' staleness key (cad/artifacts.py)."""

    r: float
    paths: tuple[WirePath, ...]

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    """The strings' inputs at the string path's parameters v."""
    return Inputs(v["wireDiameter"] / 2, wire_path.wire_paths(v))


def edge(s: Segment) -> Edge:
    """A segment of the path as an edge: a line, a circular arc, or a winding's spline."""
    if isinstance(s, Run):
        return Edge.make_line(Vector(*s.a), Vector(*s.b))
    if isinstance(s, Bend) or level(s):
        return Edge.make_three_point_arc(*(Vector(*s.at(t)) for t in (0.0, 0.5, 1.0)))
    n = max(8, math.ceil(s.angle / STEP))
    return Edge.make_spline([Vector(*s.at(j / n)) for j in range(n + 1)],
                            tangents=[Vector(*s.along(0)), Vector(*s.along(1))], scale=False)  # fmt: skip


def level(s: Wind) -> bool:
    """Whether a winding is a plain circle's arc."""
    return s.rate0 == s.rate1 == 0 and s.angle < 2 * math.pi


def spine(segments: Sequence[Segment]) -> Wire:
    """A wire's centre line, one edge per segment."""
    joined = BRepBuilderAPI_MakeWire()
    for s in segments:
        joined.Add(edge(s).wrapped)
    if not joined.IsDone():
        raise ValueError("a wire's path doesn't join up")
    return Wire(joined.Wire())


def swept(segments: Sequence[Segment], r: float, name: str) -> Solid:
    """A wire of radius r swept along its path, one face a segment and its two cut ends: any part's (the backcheck's
    wire's too, cad/backcheck.py)."""
    first = segments[0]
    end = Plane(origin=Vector(*first.at(0)), z_dir=Vector(*first.along(0)))
    profile = Face(Wire(Edge.make_circle(r, end)))
    pipe = BRepOffsetAPI_MakePipe(spine(segments).wrapped, profile.wrapped)
    if not pipe.IsDone():
        raise ValueError(f"{name}: its sweep failed")
    solids = Shape.cast(pipe.Shape()).solids()
    if len(solids) != 1:
        raise ValueError(f"{name} is {len(solids)} solids, not 1")
    return solids[0]


def solid(i: Inputs, k: int) -> Solid:
    """String k (0 the bass): the wire swept along its path."""
    return swept(i.paths[k].segments, i.r, f"string {k}")


def solids(i: Inputs) -> list[Solid]:
    return [solid(i, k) for k in range(len(i.paths))]


def segment_of(f: Face, path: WirePath) -> Segment:
    """The segment a face was swept along: the one whose middle its own middle is nearest."""
    p = f.position_at(0.5, 0.5)
    return min(path.segments, key=lambda s: math.dist((p.X, p.Y, p.Z), s.at(0.5)))


def feature(f: Face, path: WirePath) -> str:
    """A face's feature: its segment's name, or "becket end" (in its tuning pin's eye) or "twist end"."""
    if f.geom_type == GeomType.PLANE:
        c = f.center()
        ends = {"becket end": path.segments[0].at(0), "twist end": path.segments[-1].at(1)}
        return min(ends, key=lambda n: math.dist((c.X, c.Y, c.Z), ends[n]))
    return segment_of(f, path).name
