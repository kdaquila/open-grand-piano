"""The shapes a part is drawn from, their outlines in the section, and their solids in 3D.

All in millimetres. The section's axes: x from the front face of the key slip towards the tail, y up
from the floor; and across the keyboard, z, from middle C's plane (the middle of its three strings)
towards the treble. Every shape names its material (see materials.py).

A shape drawn in the section is a prism in 3D: its outline swept across the keyboard over its band z,
(z0, z1); without one it takes its part's band (see section.py). A Plan shape is drawn in plan instead,
in x and z, and swept up between two heights: the case's rim and lid. A Side shape is drawn from the
side, looking along x from the front, in z and y, and swept from front to back: the parts that turn
across the keyboard (the soft pedal's shift lever). The outline of either in the section is where
middle C's plane cuts it. A Rod runs straight between two points in 3D, a string that fans sideways
as it falls, say; its outline in the section is where middle C's plane cuts it too. A Mesh is a closed
cage in 3D given vertex by vertex and face by face, with the modifiers that make its final form, its
applied mesh (model/mesh.py and model/cages.py build them, model/bake.py applies them); the way forward
for every part (.claude/rules/model.md's meshing standard), its outline in the section is its applied
mesh's cut.
"""

import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise

Point = tuple[float, float]
Loop = list[Point]
Band = tuple[float, float]  # (z0, z1) across the keyboard, mm

ARC_STEPS = 6  # straight steps per quarter circle of a rounded corner
CIRCLE_STEPS = 32
CURVE_STEPS = 10  # straight steps per Bézier curve of a path


@dataclass(frozen=True)
class Rect:
    """A rectangle: (x, y) is its corner nearest the key slip and the floor; r rounds its corners."""

    x: float
    y: float
    w: float
    h: float
    m: str
    r: float = 0.0
    z: Band | None = None


@dataclass(frozen=True)
class Circle:
    cx: float
    cy: float
    r: float
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Poly:
    """A polygon through its corners, in order."""

    pts: tuple[Point, ...]
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Path:
    """An outline in SVG path syntax, limited to absolute M, L, Q, C and Z with "x,y" pairs."""

    d: str
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Line:
    """A wire, rod or string: a polyline drawn w wide."""

    pts: tuple[Point, ...]
    w: float
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Plan:
    """A shape drawn in plan: a polygon through (x, z) corners, swept up from y0 to y1."""

    pts: tuple[Point, ...]
    y0: float
    y1: float
    m: str


@dataclass(frozen=True)
class Side:
    """A shape drawn from the side: a polygon through (z, y) corners, swept from x0 back to x1."""

    pts: tuple[Point, ...]
    x0: float
    x1: float
    m: str


Vec3 = tuple[float, float, float]  # (x, y, z) in the section's axes, mm

ROD_SIDES = 8  # a rod's cross-section: a regular polygon of this many sides, its corners on its circle


@dataclass(frozen=True)
class Rod:
    """A straight wire or pin in 3D, w across, from a to b (x, y, z): one that runs neither along a
    section shape's sweep nor in one plan or side plane, like a string fanning sideways as it falls."""

    a: Vec3
    b: Vec3
    w: float
    m: str


PLANAR = 1e-4  # mm: how far a mesh face's corner may stand off its plane


@dataclass(frozen=True)
class Bevel:
    """A Bevel modifier, limited to the edges with a bevel weight (Mesh.bevels): each such edge rounded
    over its weight times width (mm) a side, in segments segments, its profile's shape profile (0.5 a
    round, Blender's default)."""

    width: float
    segments: int
    profile: float = 0.5


@dataclass(frozen=True)
class Subdivision:
    """A Subdivision Surface modifier (Catmull-Clark) at levels, its edges' creases (Mesh.creases) kept
    sharp in proportion to their weight."""

    levels: int


@dataclass(frozen=True)
class SmoothByAngle:
    """Blender's Smooth by Angle (the Geometry Nodes asset Shade Auto Smooth adds): shading only, each edge
    drawn sharp where its faces meet at more than angle (degrees), smooth elsewhere. It moves no vertex, so
    the bake leaves it out (model/bake.py's cage_data) and only the drawing has it."""

    angle: float = 30.0


Modifier = Bevel | Subdivision | SmoothByAngle
Edge = tuple[int, int, float]  # an edge (its two vertices' indices, either order) and its weight, 0 to 1


@dataclass(frozen=True)
class Mesh:
    """A mesh in 3D, in the section's axes (mm). It's a cage (.claude/rules/model.md's meshing standard):
    its vertices, and its faces as vertex indices wound anticlockwise seen from outside, quads by
    preference; closed, but its faces needn't be flat. Its recipe, the modifiers Blender applies to it in
    order, makes its final form, the applied mesh, with its edges' bevel weights (bevels) and creases
    (creases). The bake (model/bake.py) applies it in Blender; the applied mesh is what's checked,
    measured, cut for the section and handed on, its faces triangles (model/mesh_check.py). With no
    recipe the applied mesh is the cage itself, triangulated. smooth: shade it smooth in Blender.

    landmarks name the vertices that matter (a hole's bore ring, its bearing line), each a tuple of
    indices in order; the rest is shape only. They're carried through the bake (a landmark's vertex on an
    edge a Bevel rounds is lost, and the bake says so). fem marks a mesh the FEM study meshes, held to
    well-shaped triangles too. applied: the applied mesh, once the bake has it (bake.attach); moving the
    cage moves it too."""

    verts: tuple[Vec3, ...]
    faces: tuple[tuple[int, ...], ...]
    m: str
    landmarks: tuple[tuple[str, tuple[int, ...]], ...] = ()
    fem: bool = False
    recipe: tuple[Modifier, ...] = ()
    bevels: tuple[Edge, ...] = ()
    creases: tuple[Edge, ...] = ()
    smooth: bool = False
    applied: "Mesh | None" = field(default=None, compare=False, repr=False)

    def landmark(self, name: str) -> list[Vec3]:
        """A landmark's vertices, in order."""
        for key, idx in self.landmarks:
            if key == name:
                return [self.verts[i] for i in idx]
        raise KeyError(f"no landmark {name!r}")

    def moved(self, f: Callable[[Vec3], Vec3]) -> "Mesh":
        """The mesh with every vertex moved by f, its applied mesh too (a rigid move keeps them as they
        were)."""
        applied = self.applied.moved(f) if self.applied is not None else None
        return replace(self, verts=tuple(f(v) for v in self.verts), applied=applied)


def fan(face: Sequence[int]) -> list[tuple[int, int, int]]:
    """A face's triangles: a fan from its first corner."""
    return [(face[0], face[k], face[k + 1]) for k in range(1, len(face) - 1)]


def triangles(mesh: Mesh) -> list[tuple[int, int, int]]:
    """A mesh's triangles, face by face."""
    return [t for f in mesh.faces for t in fan(f)]


def mesh_cut(mesh: Mesh, z: float = 0.0) -> list[Loop]:
    """Where the plane at z (middle C's if not given) cuts a mesh: closed outlines in the section, (x, y).
    Each triangle crossing the plane gives a segment, and the segments join into loops end to end. A
    vertex on the plane counts as above it, so the cut runs through it rather than beside it."""

    def above(i: int) -> bool:
        return mesh.verts[i][2] >= z

    def point(i: int, j: int) -> tuple[tuple[int, int], Point]:
        """Where edge i-j crosses the plane, and its key: the vertex, if one's on the plane."""
        a, b = mesh.verts[i], mesh.verts[j]
        if a[2] == z:
            return (i, i), (a[0], a[1])
        if b[2] == z:
            return (j, j), (b[0], b[1])
        s = (z - a[2]) / (b[2] - a[2])
        return (min(i, j), max(i, j)), (a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1]))

    links: dict[tuple[int, int], list[tuple[int, int]]] = {}
    where: dict[tuple[int, int], Point] = {}
    for tri in triangles(mesh):
        crossing = [(tri[k], tri[(k + 1) % 3]) for k in range(3) if above(tri[k]) != above(tri[(k + 1) % 3])]
        if len(crossing) != 2:
            continue
        (ka, pa), (kb, pb) = point(*crossing[0]), point(*crossing[1])
        if ka == kb:
            continue  # the triangle only touches the plane at a vertex
        where[ka], where[kb] = pa, pb
        links.setdefault(ka, []).append(kb)
        links.setdefault(kb, []).append(ka)
    loops: list[Loop] = []
    while links:
        start = next(iter(links))
        keys = [start]
        prev, cur = start, links[start][0]
        while cur != start:
            keys.append(cur)
            nxt = [k for k in links.get(cur, []) if k != prev]
            if not nxt or len(keys) > len(links):
                raise ValueError(f"a mesh's cut at z = {z} doesn't close in loops (is the mesh closed and manifold?)")
            prev, cur = cur, nxt[0]
        for k in keys:
            links.pop(k, None)
        loop = straightened(distinct([where[k] for k in keys]))
        if len(loop) >= 3:
            loops.append(loop)
    return loops


def straightened(loop: Loop) -> Loop:
    """A loop without the points that stand in a straight line between their neighbours (within PLANAR:
    an applied mesh comes back from Blender in 32-bit floats, its straight lines no straighter)."""
    out = list(loop)
    k = 0
    while len(out) > 3 and k < len(out):
        a, b, c = out[k - 1], out[k], out[(k + 1) % len(out)]
        span = math.dist(a, c)
        if span > 0 and abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / span < PLANAR:
            out.pop(k)
        else:
            k += 1
    return out


Shape = Rect | Circle | Poly | Path | Line | Plan | Side | Rod | Mesh


@dataclass(frozen=True)
class Solid:
    """A prism: an outline in one plane, swept between two levels along the third axis. plane "xy":
    an outline in the section, swept across the keyboard from lo to hi (z); "xz": an outline in plan,
    swept up from lo to hi (y). plane "rod": a rod's cross-section (rod_loop), swept along its axis
    from ends[0] to ends[1], with lo 0 and hi its length. plane "mesh": a mesh as it is (no loop, lo
    and hi 0)."""

    plane: str  # "zy" too: an outline drawn from the side, (z, y), swept from lo back to hi (x)
    loop: Loop
    lo: float
    hi: float
    m: str
    ends: tuple[Vec3, Vec3] | None = None
    mesh: Mesh | None = None


def solids(shape: Shape, band: Band) -> list[Solid]:
    """The shape's solids in 3D; band is its part's, for a section shape that has none of its own."""
    if isinstance(shape, Plan):
        return [Solid("xz", distinct(list(shape.pts)), shape.y0, shape.y1, shape.m)]
    if isinstance(shape, Side):
        return [Solid("zy", distinct(list(shape.pts)), shape.x0, shape.x1, shape.m)]
    if isinstance(shape, Rod):
        return [rod_solid(shape)]
    if isinstance(shape, Mesh):
        return [Solid("mesh", [], 0.0, 0.0, shape.m, mesh=shape)]
    z0, z1 = shape.z or band
    return [Solid("xy", loop, z0, z1, shape.m) for loop in outlines(shape)]


def rod_solid(rod: Rod) -> Solid:
    """A rod's solid."""
    return Solid("rod", rod_loop(rod.w), 0.0, math.dist(rod.a, rod.b), rod.m, (rod.a, rod.b))


def rod_loop(w: float) -> Loop:
    """A rod's cross-section, w across: a regular polygon of ROD_SIDES sides in its own axes (rod_axes)."""
    r, n = w / 2, ROD_SIDES
    return [(r * math.cos(math.pi * (2 * i + 1) / n), r * math.sin(math.pi * (2 * i + 1) / n)) for i in range(n)]


def rod_axes(a: Vec3, b: Vec3) -> tuple[Vec3, Vec3]:
    """Two unit vectors square to the rod from a to b and to each other: its cross-section's axes, the
    first level (square to y too) unless the rod stands nearly upright."""
    length = math.dist(a, b)
    t = tuple((q - p) / length for p, q in zip(a, b, strict=True))
    up = (0.0, 1.0, 0.0) if abs(t[1]) < 0.9 else (1.0, 0.0, 0.0)
    e1 = cross(t, up)
    n1 = math.hypot(*e1)
    e1 = (e1[0] / n1, e1[1] / n1, e1[2] / n1)
    return e1, cross(t, e1)


def cross(p: Sequence[float], q: Sequence[float]) -> Vec3:
    return (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])


def rod_rings(sol: Solid) -> tuple[list[Vec3], list[Vec3]]:
    """A rod solid's corners round its two ends, in 3D."""
    assert sol.ends is not None
    a, b = sol.ends
    e1, e2 = rod_axes(a, b)

    def ring(c: Vec3) -> list[Vec3]:
        return [(c[0] + u * e1[0] + v * e2[0], c[1] + u * e1[1] + v * e2[1], c[2] + u * e1[2] + v * e2[2])
                for u, v in sol.loop]  # fmt: skip

    return ring(a), ring(b)


CUT_AXES = {0: (2, 1), 1: (0, 2), 2: (0, 1)}  # the plane square to each axis, as its outline's (u, v): zy, xz, xy


def rod_cut(sol: Solid, axis: int, value: float) -> Loop:
    """Where the plane at value along axis (0 x, 1 y, 2 z) cuts a rod solid: a convex outline in that
    plane's axes (CUT_AXES: (z, y) across x, (x, z) across y, (x, y) across z), or none."""
    ra, rb = rod_rings(sol)
    n = len(ra)
    edges = [(ra[i], ra[(i + 1) % n]) for i in range(n)] + [(rb[i], rb[(i + 1) % n]) for i in range(n)]
    edges += list(zip(ra, rb, strict=True))
    u, v = CUT_AXES[axis]
    pts: list[Point] = []
    for p, q in edges:
        if (p[axis] - value) * (q[axis] - value) <= 0 and p[axis] != q[axis]:
            s = (value - p[axis]) / (q[axis] - p[axis])
            pts.append((p[u] + s * (q[u] - p[u]), p[v] + s * (q[v] - p[v])))
    hull = convex_hull(pts)
    return hull if len(hull) >= 3 and abs(loop_area(hull)) > 1e-9 else []


def convex_hull(pts: list[Point]) -> Loop:
    """The convex hull of points, anticlockwise (Andrew's monotone chain)."""
    ps = sorted(set(pts))
    if len(ps) < 3:
        return ps

    def half(seq: list[Point]) -> list[Point]:
        out: list[Point] = []
        for p in seq:
            while (
                len(out) >= 2
                and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]))
                <= 0
            ):
                out.pop()
            out.append(p)
        return out

    return half(ps)[:-1] + half(ps[::-1])[:-1]


def across(shape: Shape, z0: float, z1: float) -> Shape:
    """The shape, given its own band across the keyboard."""
    if isinstance(shape, Plan | Side | Rod | Mesh):
        raise ValueError("a plan, side, rod or mesh shape has no band: it's drawn across the keyboard already")
    return replace(shape, z=(z0, z1))


def slid(shape: Shape, dz: float) -> Shape:
    """The shape, moved across the keyboard by dz (one without a band of its own takes its part's,
    which the part's slide moves: section.py)."""
    match shape:
        case Plan():
            return replace(shape, pts=tuple((x, z + dz) for x, z in shape.pts))
        case Side():
            return replace(shape, pts=tuple((z + dz, y) for z, y in shape.pts))
        case Rod(a, b):
            return replace(shape, a=(a[0], a[1], a[2] + dz), b=(b[0], b[1], b[2] + dz))
        case Mesh():
            return shape.moved(lambda p: (p[0], p[1], p[2] + dz))
        case _ if shape.z is not None:
            return replace(shape, z=(shape.z[0] + dz, shape.z[1] + dz))
    return shape


def side_turned(shape: Shape, centre: Point, angle: float) -> Shape:
    """A side shape, turned by angle (degrees, anticlockwise seen from the front: z towards the treble,
    y up) about centre, (z, y)."""
    if not isinstance(shape, Side):
        raise ValueError("only a side shape turns across the keyboard")
    cz, cy = centre
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return replace(
        shape, pts=tuple((cz + (z - cz) * c - (y - cy) * s, cy + (z - cz) * s + (y - cy) * c) for z, y in shape.pts)
    )


def translated(shape: Shape, dx: float, dy: float = 0.0) -> Shape:
    """The shape, moved in the section by (dx, dy)."""

    def moved(pts: tuple[Point, ...]) -> tuple[Point, ...]:
        return tuple((x + dx, y + dy) for x, y in pts)

    match shape:
        case Rect():
            return replace(shape, x=shape.x + dx, y=shape.y + dy)
        case Circle():
            return replace(shape, cx=shape.cx + dx, cy=shape.cy + dy)
        case Poly() | Line():
            return replace(shape, pts=moved(shape.pts))
        case Path(d):
            tokens = TOKEN.findall(d)
            out = []
            for t in tokens:
                if "," in t:
                    x, y = (float(v) for v in t.split(","))
                    out.append(f"{x + dx:.4f},{y + dy:.4f}")
                else:
                    out.append(t)
            return replace(shape, d=" ".join(out))
        case Plan() | Side() | Rod() | Mesh():
            return translated_3d(shape, dx, dy)


def translated_3d(shape: Plan | Side | Rod | Mesh, dx: float, dy: float) -> Shape:
    """A plan, side, rod or mesh shape, moved in the section by (dx, dy)."""
    match shape:
        case Plan():
            return replace(shape, pts=tuple((x + dx, z) for x, z in shape.pts), y0=shape.y0 + dy, y1=shape.y1 + dy)
        case Side():
            return replace(shape, pts=tuple((z, y + dy) for z, y in shape.pts), x0=shape.x0 + dx, x1=shape.x1 + dx)
        case Rod(a, b):
            return replace(shape, a=(a[0] + dx, a[1] + dy, a[2]), b=(b[0] + dx, b[1] + dy, b[2]))
        case Mesh():
            return shape.moved(lambda p: (p[0] + dx, p[1] + dy, p[2]))


def rotated(shape: Shape, centre: Point, angle: float) -> Shape:
    """The shape, turned in the section by angle (degrees, anticlockwise: x towards the tail, y up)
    about centre. A rectangle becomes the polygon of its corners (its rounding kept)."""
    if isinstance(shape, Plan | Side):
        raise ValueError("a plan or side shape doesn't turn in the section")
    cx, cy = centre
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def turn(p: Point) -> Point:
        x, y = p[0] - cx, p[1] - cy
        return (cx + x * c - y * s, cy + x * s + y * c)

    match shape:
        case Rect():
            return Poly(tuple(turn(p) for p in rect_loop(shape)), shape.m, shape.z)
        case Circle():
            x, y = turn((shape.cx, shape.cy))
            return replace(shape, cx=x, cy=y)
        case Poly() | Line():
            return replace(shape, pts=tuple(turn(p) for p in shape.pts))
        case Rod(a, b):
            (ax, ay), (bx, by) = turn((a[0], a[1])), turn((b[0], b[1]))
            return replace(shape, a=(ax, ay, a[2]), b=(bx, by, b[2]))
        case Mesh():
            return shape.moved(lambda p: (*turn((p[0], p[1])), p[2]))
        case Path(d):
            out = []
            for t in TOKEN.findall(d):
                if "," in t:
                    x, y = turn(tuple(float(v) for v in t.split(",")))  # type: ignore[arg-type]
                    out.append(f"{x:.4f},{y:.4f}")
                else:
                    out.append(t)
            return replace(shape, d=" ".join(out))


def plan_cut(pts: Sequence[Point], z: float = 0.0) -> list[tuple[float, float]]:
    """Where the plane at z (middle C's, z = 0, if not given) runs inside a plan polygon: (x0, x1) spans,
    front to back."""
    xs: list[float] = []
    for (x0, z0), (x1, z1) in zip(pts, [*pts[1:], *pts[:1]], strict=True):
        if (z0 > z) != (z1 > z):
            xs.append(x0 + (x1 - x0) * (z - z0) / (z1 - z0))
    xs.sort()
    return list(pairwise(xs))[::2]


def outlines(shape: Shape) -> list[Loop]:
    """The shape as closed outlines (a line gives one per segment), with no repeated points."""
    match shape:
        case Rect():
            return [distinct(rect_loop(shape))]
        case Circle(cx, cy, r):
            steps = range(CIRCLE_STEPS)
            return [
                [
                    (
                        cx + r * math.cos(2 * math.pi * i / CIRCLE_STEPS),
                        cy + r * math.sin(2 * math.pi * i / CIRCLE_STEPS),
                    )
                    for i in steps
                ]
            ]
        case Poly(pts):
            return [distinct(list(pts))]
        case Path(d):
            return [distinct(loop) for loop in path_loops(d)]
        case Line(pts, w):
            return [segment_loop(a, b, w) for a, b in pairwise(pts) if a != b]
        case Plan() | Side() | Rod() | Mesh():
            return cut_outlines(shape)


class NotBaked(ValueError):
    """A mesh with a recipe whose applied mesh can't be had: the bake was skipped (model/bake.py)."""


def cut_outlines(shape: Plan | Side | Rod | Mesh) -> list[Loop]:
    """A plan, side, rod or mesh shape's outlines in the section: where middle C's plane cuts it (a mesh's
    applied mesh, model/bake.py; its hole through the cut is a loop of its own, inside its outline)."""
    if isinstance(shape, Mesh):
        from model import bake  # bake builds on this module

        applied = bake.surface(shape)
        if applied is None:
            raise NotBaked("a mesh with modifiers, not baked: its cut can't be had")
        return mesh_cut(applied)
    if isinstance(shape, Rod):
        cut = rod_cut(rod_solid(shape), 2, 0.0)
        return [cut] if cut else []
    if isinstance(shape, Plan):
        return [[(a, shape.y0), (b, shape.y0), (b, shape.y1), (a, shape.y1)] for a, b in plan_cut(shape.pts)]
    return [[(shape.x0, a), (shape.x1, a), (shape.x1, b), (shape.x0, b)] for a, b in side_cut(shape.pts)]


def side_cut(pts: Sequence[Point], z: float = 0.0) -> list[tuple[float, float]]:
    """Where the plane at z (middle C's if not given) runs inside a side polygon: (y0, y1) spans."""
    return plan_cut([(y, zz) for zz, y in pts], z)


def rect_loop(s: Rect) -> Loop:
    """A rectangle's corners, anticlockwise from the bottom left, each rounded by r if it's given."""
    r = min(s.r, s.w / 2, s.h / 2)
    corners = [(s.x, s.y), (s.x + s.w, s.y), (s.x + s.w, s.y + s.h), (s.x, s.y + s.h)]
    if r <= 0:
        return corners
    # Each corner's arc, about a centre r in from both sides; the angles turn anticlockwise.
    centres = [(s.x + r, s.y + r), (s.x + s.w - r, s.y + r), (s.x + s.w - r, s.y + s.h - r), (s.x + r, s.y + s.h - r)]
    loop: Loop = []
    for i, (cx, cy) in enumerate(centres):
        start = math.pi + i * math.pi / 2
        for k in range(ARC_STEPS + 1):
            a = start + k * (math.pi / 2) / ARC_STEPS
            loop.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return loop


def segment_loop(a: Point, b: Point, w: float) -> Loop:
    """A straight piece of a line, w wide, as a rectangle round it."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * w / 2, dx / length * w / 2
    return [(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)]


TOKEN = re.compile(r"[MLQCZ]|-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?")


def path_loops(d: str) -> list[Loop]:
    """A path's subpaths as point lists, its curves cut into straight steps."""
    if re.search(r"[^MLQCZ\d\s,.\-]", d) or not d.lstrip().startswith("M"):
        raise ValueError(f"a path must start with M and use only M, L, Q, C and Z with x,y pairs: {d}")
    loops: list[Loop] = []
    command = ""
    points: list[Point] = []
    for token in TOKEN.findall(d):
        if token in "MLQCZ":
            command = token
            if command == "M":
                loops.append([])
            elif command == "Z" and loops and loops[-1]:
                # After Z, drawing goes on from the subpath's start, as a new subpath.
                loops.append([loops[-1][0]])
            continue
        x, y = (float(v) for v in token.split(","))
        points.append((x, y))
        need = {"M": 1, "L": 1, "Q": 2, "C": 3}[command]
        if len(points) < need:
            continue
        loop = loops[-1]
        if command in ("M", "L"):
            loop.append(points[0])
        else:
            start = loop[-1]
            loop.extend(bezier([start, *points], CURVE_STEPS)[1:])
        points = []
    # (A Z at the very end leaves a subpath holding only its start point: not a loop.)
    return [loop for loop in loops if len(loop) > 1]


def bezier(control: list[Point], steps: int) -> list[Point]:
    """Points along a Bézier curve (quadratic or cubic), from its start to its end."""
    n = len(control) - 1
    out: list[Point] = []
    for k in range(steps + 1):
        t = k / steps
        x = y = 0.0
        for i, (px, py) in enumerate(control):
            weight = math.comb(n, i) * (1 - t) ** (n - i) * t**i
            x += weight * px
            y += weight * py
        out.append((x, y))
    return out


def distinct(loop: Loop) -> Loop:
    """A loop without points repeating their neighbour (nor the last repeating the first)."""
    out: Loop = []
    for p in loop:
        if not out or math.dist(p, out[-1]) > 1e-6:
            out.append(p)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-6:
        out.pop()
    return out


def loop_area(loop: Loop) -> float:
    """A loop's signed area (positive when it runs anticlockwise), by the shoelace formula."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1], strict=True)) / 2


def inside(p: Point, loop: Loop) -> bool:
    """Whether a point is inside a loop (even-odd: a ray to the right crosses it an odd number of times)."""
    out = False
    for a, b in zip(loop, loop[1:] + loop[:1], strict=True):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            out = not out
    return out


def nested(loops: Sequence[Loop]) -> list[list[Loop]]:
    """A cut's loops in groups, each an outline and then the holes directly inside it. A loop inside an
    even number of others is an outline, inside an odd number a hole; a cut through a hole in a part
    (the agraffe's middle hole) parts it into outlines side by side, each filled on its own."""
    depth = [sum(inside(a[0], b) for j, b in enumerate(loops) if j != i) for i, a in enumerate(loops)]
    groups = {i: [loops[i]] for i, d in enumerate(depth) if d % 2 == 0}
    for i, d in enumerate(depth):
        if d % 2:
            outer = [j for j in groups if depth[j] == d - 1 and inside(loops[i][0], loops[j])]
            # A loop touching another (its first point on the other's edge) can count wrongly: fill it
            # as an outline of its own rather than fail.
            groups.setdefault(outer[0] if outer else i, []).append(loops[i])
    return list(groups.values())
