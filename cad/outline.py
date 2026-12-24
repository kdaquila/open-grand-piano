"""Outlines in plan for a cast part's solids (#447, the plate): exact lines and arcs, each tangent to the next, so what
is extruded from them has planes and cylinders for sides, which OpenCascade cuts, joins and rounds reliably. (A spline
through as many points gave walls whose cut by a sloping plane came out 21 mm off, 2026-12-23.) What follows the piano's
rim is the exception: its fair curve is a spline of few spans, at its own parameters, in a few long edges (rim).

Points are (x, z), the model's plan axes; the faces lie at y = 0, facing up."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from build123d import Edge, Face, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

from model import plate, shell
from model.shapes import Point

Line = Sequence[Point]
TURNED = math.radians(75)  # two arcs turn no further than this between them (arcs)
RIM_SPLIT = 3  # the points on each span of the rim's curve that its faces are drawn through (rim)
RIM_PIECES = 4  # and how many edges it's cut into
CLOSE = 0.15  # mm: how near the arcs run to the points they're drawn through (arcs)


def at(p: Point) -> Vector:
    return Vector(p[0], 0.0, p[1])


def unit(p: Point) -> Point:
    n = math.hypot(*p)
    return (p[0] / n, p[1] / n)


def lines(points: Line) -> list[Edge]:
    """Straight from each point to the next."""
    return [Edge.make_line(at(a), at(b)) for a, b in pairwise(points) if math.dist(a, b) > 1e-6]


def bent(line: Line, r: float = plate.BEND) -> list[Edge]:
    """A polyline with its corners rounded, each round tangent to both its sides (plate.rounds)."""
    out: list[Edge] = []
    last = line[0]
    for a, m, b in plate.rounds(tuple(line), r):
        out += lines((last, a))
        out.append(Edge.make_three_point_arc(at(a), at(m), at(b)))
        last = b
    return out + lines((last, line[-1]))


def beside(line: Line, d: float) -> list[Point]:
    """A polyline moved d to one side (from x towards z, as it runs), mitred at its corners."""
    if d == 0:
        return list(line)
    normals = [(-u[1] * d, u[0] * d) for u in (unit((b[0] - a[0], b[1] - a[1])) for a, b in pairwise(line))]
    out = [(line[0][0] + normals[0][0], line[0][1] + normals[0][1])]
    for p, n, m in zip(line[1:-1], normals[:-1], normals[1:], strict=True):
        k = d * d / (d * d + n[0] * m[0] + n[1] * m[1])
        out.append((p[0] + (n[0] + m[0]) * k, p[1] + (n[1] + m[1]) * k))
    return [*out, (line[-1][0] + normals[-1][0], line[-1][1] + normals[-1][1])]


def longer(line: Line, share: float = 0.2) -> list[Point]:
    """A polyline run on past both its ends, by a share of its end sides."""

    def on(p: Point, q: Point) -> Point:
        return (q[0] + (q[0] - p[0]) * share, q[1] + (q[1] - p[1]) * share)

    return [on(line[1], line[0]), *line[1:-1], on(line[-2], line[-1])]


@dataclass(frozen=True)
class Arc:
    """An arc from a, heading t, to b, heading u (unit vectors): straight where the two agree."""

    a: Point
    t: Point
    b: Point
    u: Point

    def beside(self, d: float) -> "Arc":
        """The arc about the same centre, d to one side (as `beside`)."""
        (ax, az), (bx, bz) = self.a, self.b
        return Arc((ax - self.t[1] * d, az + self.t[0] * d), self.t, (bx - self.u[1] * d, bz + self.u[0] * d), self.u)

    def edge(self) -> Edge:
        if abs(self.t[0] * self.u[1] - self.t[1] * self.u[0]) < 1e-9:
            return Edge.make_line(at(self.a), at(self.b))
        return Edge.make_tangent_arc(at(self.a), at(self.t), at(self.b))


def biarc(a: Point, t: Point, b: Point, u: Point) -> tuple[Arc, Arc]:
    """Two arcs from a, heading t, to b, heading u, tangent where they meet, their ends' tangents equally long."""
    v, w = (b[0] - a[0], b[1] - a[1]), (t[0] + u[0], t[1] + u[1])
    vw, vv, k = v[0] * w[0] + v[1] * w[1], v[0] ** 2 + v[1] ** 2, 2 * (1 - t[0] * u[0] - t[1] * u[1])
    d = vv / (2 * vw) if k < 1e-12 else (math.sqrt(vw * vw + k * vv) - vw) / k
    p, q = (a[0] + t[0] * d, a[1] + t[1] * d), (b[0] - u[0] * d, b[1] - u[1] * d)
    middle, heading = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), unit((q[0] - p[0], q[1] - p[1]))
    return Arc(a, t, middle, heading), Arc(middle, heading, b, u)


def off(p: Point, a: Arc) -> float:
    """How far a point is from an arc's circle (or its line)."""
    v, bend = (p[0] - a.a[0], p[1] - a.a[1]), a.t[0] * a.u[1] - a.t[1] * a.u[0]
    if abs(bend) < 1e-9:
        return abs(v[0] * a.t[1] - v[1] * a.t[0])
    w = (a.b[0] - a.a[0], a.b[1] - a.a[1])
    r = (w[0] ** 2 + w[1] ** 2) / (2 * (w[1] * a.t[0] - w[0] * a.t[1]))
    return abs(math.hypot(v[0] + a.t[1] * r, v[1] - a.t[0] * r) - abs(r))


def arcs(points: Line, close: float = CLOSE) -> list[Arc]:
    """A smooth curve given by many points, as few arcs as run within `close` of them, each tangent to the next: a pair
    at a time, each pair as long as it can be, but for the last two: a last pair much shorter than the one before it
    shares their length out evenly, so the curve never ends in a stub too short to round a corner on."""
    n = len(points)

    def heading(j: int) -> Point:
        """The tangent of the circle through a point and its neighbours; an end's, its last side's."""
        if j in (0, n - 1):
            a, b = (points[0], points[1]) if j == 0 else (points[-2], points[-1])
            return unit((b[0] - a[0], b[1] - a[1]))
        e, f, g = points[j - 1 : j + 2]
        p, q = math.dist(e, f), math.dist(f, g)
        return unit(((f[0] - e[0]) * q / p + (g[0] - f[0]) * p / q, (f[1] - e[1]) * q / p + (g[1] - f[1]) * p / q))

    headings = [heading(j) for j in range(n)]

    def pair(j: int, k: int) -> tuple[Arc, Arc] | None:
        """Two arcs from one point to a later one, if they stay near enough to those between."""
        t, u = headings[j], headings[k]
        if t[0] * u[0] + t[1] * u[1] < math.cos(TURNED):
            return None
        two = biarc(points[j], t, points[k], u)
        m, h = two[0].b, two[0].u
        near = all(off(p, two[(p[0] - m[0]) * h[0] + (p[1] - m[1]) * h[1] > 0]) < close for p in points[j + 1 : k])
        return two if near else None

    out: list[Arc] = []
    j = 0
    while j < n - 1:
        k = next(k for k in range(n - 1, j, -1) if k == j + 1 or pair(j, k) is not None)
        if 0 < n - 1 - k < (k - j) / 4:  # the evenest split that fits
            middle = (j + n - 1) / 2
            shared = [m for m in range(j + 1, k) if pair(j, m) and pair(m, n - 1)]
            k = min(shared, key=lambda m: abs(m - middle), default=k)
        out += pair(j, k) or biarc(points[j], headings[j], points[k], headings[k])
        j = k
    return out


def rim_at(t: float, d: float) -> Point:
    """The rim's curve (shell.CONTROLS) moved d in from its outside, where it has come to t: a span for every 1, from
    where the treble side leaves straight, round to the spine."""
    c = [(shell.KEY_SLIP_X + x, shell.BASS_SIDE + z) for x, z in reversed(shell.CONTROLS)]
    k = min(int(t), len(c) - 4)
    u, near = t - k, c[k : k + 4]

    def mean(a: float, b: float, e: float, f: float) -> Point:
        (x0, z0), (x1, z1), (x2, z2), (x3, z3) = near
        return a * x0 + b * x1 + e * x2 + f * x3, a * z0 + b * z1 + e * z2 + f * z3

    x, z = mean((1 - u) ** 3 / 6, (3 * u**3 - 6 * u**2 + 4) / 6, (-3 * u**3 + 3 * u**2 + 3 * u + 1) / 6, u**3 / 6)
    ax, az = unit(mean(-((1 - u) ** 2) / 2, (3 * u**2 - 4 * u) / 2, (-3 * u**2 + 2 * u + 1) / 2, u**2 / 2))
    return x + az * d, z - ax * d


def rim_where(d: float, z: float) -> float:
    """How far along that curve comes to z, on its way round the tail to the spine."""
    early, late = len(shell.CONTROLS) / 2, len(shell.CONTROLS) - 3.0  # between these
    while late - early > 1e-9:
        middle = (early + late) / 2
        early, late = (middle, late) if rim_at(middle, d)[1] > z else (early, middle)
    return late


def rim(d: float, late: float) -> tuple[list[Edge], Point, Point]:
    """The rim's curve moved d in from its outside, from where the treble side leaves straight round the tail to `late`
    along it, and its two ends. One cubic spline, as fair as the rim is, through its true points, RIM_SPLIT to each of
    the rim's own spans, at the rim's own parameters: within 0.1 mm of shell.inset. It's cut into RIM_PIECES long edges:
    OpenCascade adds up areas and volumes edge by edge, too coarsely on one of 2.9 m (0.5 kg out)."""
    last = len(shell.CONTROLS) - 3  # the whole of it, wherever it's to end: one curve for one d
    ts = [k / RIM_SPLIT for k in range(last * RIM_SPLIT + 1)]
    points = [rim_at(t, d) for t in ts]

    def heading(t: float, u: float) -> Vector:
        return (at(rim_at(u, d)) - at(rim_at(t, d))) / (u - t)

    ends = [heading(0.0, 1e-4), heading(last - 1e-4, last)]
    whole = Edge.make_spline([*map(at, points)], [*ends], parameters=ts, scale=False)
    each = last / RIM_PIECES
    pieces = []
    for k in range(RIM_PIECES):
        curve = whole.geom_adaptor().BSpline().Copy()
        curve.Segment(k * each, min((k + 1) * each, late))
        pieces.append(Edge(BRepBuilderAPI_MakeEdge(curve).Edge()))
    end = pieces[-1] @ 1
    return pieces, points[0], (end.X, end.Z)


# Faces in plan, and what's made of them.


def region(edges: Iterable[Edge]) -> Face:
    """A closed outline's face, facing up whichever way the outline runs."""
    face = Face(Wire(edges))
    if face.normal_at().Y > 0:
        return face
    level = gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0))
    return Face(BRepBuilderAPI_MakeFace(level, face.outer_wire().wrapped, True).Face())


def polygon(points: Line) -> Face:
    return region(lines([*points, points[0]]))


def disc(p: Point, r: float) -> Face:
    return region([Edge.make_circle(r, Plane(at(p), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))])


def ribbon(line: Line, wide: float, nose: bool = False, bend: float = plate.BEND) -> Face:
    """A bar in plan, wide across, along a line with its bends rounded, `bend` on its outer side; with a nose, its far
    end is a half circle about the line's end."""
    left, right = beside(line, wide / 2), beside(line, -wide / 2)
    end = lines((left[-1], right[-1]))
    if nose:
        q, d = line[-1], unit((line[-1][0] - line[-2][0], line[-1][1] - line[-2][1]))
        tip = (q[0] + d[0] * wide / 2, q[1] + d[1] * wide / 2)
        end = [Edge.make_three_point_arc(at(left[-1]), at(tip), at(right[-1]))]
    return region([*bent(left, bend), *end, *bent(right, bend), *lines((right[0], left[0]))])


def eased(face: Face, corners: Iterable[tuple[Point, float]]) -> Face:
    """An outline with its corners nearest these places rounded, each to its radius."""
    for p, r in corners:
        nearest = min(face.vertices(), key=lambda v: (v.center() - at(p)).length)
        face = one_face(face.fillet_2d(r, [nearest]), "a corner")
    return region(face.outer_wire().edges())


def one_face(shape: Shape, what: str) -> Face:
    faces = shape.faces()
    if len(faces) != 1:
        raise ValueError(f"{what}: {len(faces)} pieces in plan, not one")
    return faces[0]


def both(a: Face, b: Face, what: str) -> Face:
    """Where two outlines overlap."""
    return one_face(Shape.cast(BRepAlgoAPI_Common(a.wrapped, b.wrapped).Shape()), what)


def overlaps(a: Face, b: Face) -> list[Face]:
    """Where two outlines overlap, in as many places as they do."""
    return list(Shape.cast(BRepAlgoAPI_Common(a.wrapped, b.wrapped).Shape()).faces())


def less(a: Face, b: Face, what: str) -> Face:
    return one_face(Shape.cast(BRepAlgoAPI_Cut(a.wrapped, b.wrapped).Shape()), what)


def joined(a: Face, b: Face, what: str) -> Face:
    """Two overlapping outlines as one."""
    merge = ShapeUpgrade_UnifySameDomain(BRepAlgoAPI_Fuse(a.wrapped, b.wrapped).Shape(), True, True, True)
    merge.Build()
    return one_face(Shape.cast(merge.Shape()), what)


def raised(face: Face, y0: float, y1: float) -> Solid:
    """An outline extruded straight up from one height to another."""
    return Solid.extrude(face.moved(Plane((0, y0, 0)).location), Vector(0, y1 - y0, 0))
