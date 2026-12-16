"""The agraffe (part 63) as two meshes: its head, the block the strings pass through, and its collar, the
round seat under it on the plate. The pilot of the meshing standard (.claude/rules/model.md): plain
geometry, straight edges (the fillets, the bearing edge's radius and the arched top are #121's).

The head is a block HEAD_ALONG along the string, HEAD_ACROSS across the keyboard and HEAD_HIGH high, its
bottom HOLE_UP below the holes' centres. Each of its three holes runs on its own axis, sloped in the
section and turned in plan as its string's path sets it (string_path.Geometry.hole_slope, hole_in_plan),
HOLE_STEPS facets round, countersunk at 90° on both faces. The FEM study meshes the head (#85), so its
triangles are well shaped (mesh_check.FEM_MIN_ANGLE): its bore is cut into rings at most BORE_STEP apart,
and each face grades from its holes out to its edges through a square cell round each hole, a band round
the cells and a coarser band inside its edges (mesh.zipped). The collar is a plain cylinder.

Landmarks (the head's): for hole k (0 the bass string's, 2 the treble's), "k bore front" and "k bore rear",
the bore's rings at the countersinks' inner edges; "k mouth front" and "k mouth rear", the countersinks'
rims on the faces; "k bearing", the bore's top line from front to rear, where its string bears (its
bottom line, if the string turns up there); and "seat",
the head's bottom edge, where it sits on the collar.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from model.mesh import Builder, cross3, improved, revolved, unit, zipped
from model.shapes import CIRCLE_STEPS, Mesh, Point, Vec3, loop_area

HEAD_ALONG = 4.0  # mm, along the string (the owner's target, 2026-12-14)
HEAD_ACROSS = 12.0  # mm, across the keyboard (the owner's target)
HEAD_HIGH = 7.3  # mm, the seat to the top (the owner's target, at its arch's crown)
HOLE_UP = 3.5  # the holes' centres above the head's bottom (Bolduc photo)
AGRAFFE_HOLE = 1.4  # the hole's diameter (design): wide enough for the 1.40 mm cord sold to clean agraffe holes
# (Steve's Piano Service, SH561); the photo's about 1 mm is too coarse to read, and can't pass the wire
COUNTERSINK = 2.0  # the countersinks' diameter on both faces (Bolduc photo), cut at 90° (design)
COLLAR = 12.0  # the round collar, across (estimate from the Bolduc photo)
HOLE_STEPS = 32  # facets round each bore and countersink (design, as CIRCLE_STEPS)
BORE_STEP = 0.6  # mm: the bore's rings at most this far apart, for the FEM's triangles (design)
FACE_STEP = 0.75  # mm: the face's band round its cells, about this far between points (design)
EDGE_STEP = 1.5  # mm: the face's edges, about this far between points (design)
UP: Vec3 = (0.0, 1.0, 0.0)


def axis_of(slope: float, plan: float) -> Vec3:
    """A hole's axis (unit, towards the tail): sloped by slope in the section and turned by plan in plan."""
    return unit((1.0, math.tan(slope), math.tan(plan)))


def frame(t: Vec3) -> tuple[Vec3, Vec3]:
    """A hole's ring axes: up, square to its axis t, and across, so its rings run anticlockwise seen
    from +t, starting at the top."""
    d = sum(a * b for a, b in zip(UP, t, strict=True))
    e_up = unit(tuple(u - d * c for u, c in zip(UP, t, strict=True)))
    return e_up, cross3(t, e_up)


def along(p: Vec3, d: Vec3, s: float) -> Vec3:
    return (p[0] + s * d[0], p[1] + s * d[1], p[2] + s * d[2])


def rect_points(z0: float, y0: float, z1: float, y1: float, nz: int, ny: int) -> list[Point]:
    """A rectangle's points in a face's (z, y), anticlockwise from its top-left corner: nz steps along
    its top and bottom, ny up its sides."""
    top = [(z0 + (z1 - z0) * i / nz, y1) for i in range(nz, 0, -1)]
    left = [(z0, y1 - (y1 - y0) * i / ny) for i in range(ny)]
    bottom = [(z0 + (z1 - z0) * i / nz, y0) for i in range(nz)]
    right = [(z1, y0 + (y1 - y0) * i / ny) for i in range(ny)]
    return left + bottom + right + top


def square_points(zc: float, yc: float, h: float, n: int) -> list[Point]:
    """A square cell's points round a hole at (zc, yc), h each way, n steps a side: anticlockwise from the
    middle of its top, as the hole's rim starts."""
    pts = rect_points(zc - h, yc - h, zc + h, yc + h, n, n)
    # rect_points starts at the top-left corner; the top's middle is n / 2 steps back from it.
    k = len(pts) - n // 2
    return pts[k:] + pts[:k]


def steps(length: float, step: float) -> int:
    return max(1, round(length / step))


def head(x: float, hole_y: float, slope: float, holes: Sequence[tuple[float, float]], top: bool = True) -> Mesh:
    """The agraffe's head, its holes' centres at height hole_y where x is (the agraffe's line), each hole
    given as its place across there and its axis's angle in plan (radians), all sloping by slope in the
    section. top: whether the wires bear on their holes' tops (they turn down there), or their bottoms."""
    b = Builder()
    x0, x1 = x - HEAD_ALONG / 2, x + HEAD_ALONG / 2
    bottom = hole_y - HOLE_UP
    rho, sink = AGRAFFE_HOLE / 2, COUNTERSINK / 2
    depth = sink - rho  # a 90° countersink is as deep along its axis as it widens
    mouths: list[tuple[list[int], list[int]]] = []
    for k, (z, plan) in enumerate(holes):
        t = axis_of(slope, plan)
        e_up, e_side = frame(t)
        c = (x, hole_y, z)
        s_front, s_rear = (x0 - x) / t[0] + depth, (x1 - x) / t[0] - depth
        n_seg = 2 * math.ceil((s_rear - s_front) / BORE_STEP / 2)  # even, so a ring stands at the middle
        rings: list[list[int]] = []
        for i in range(n_seg + 1):
            ctr = along(c, t, s_front + (s_rear - s_front) * i / n_seg)
            rings.append(b.add_all(ring_points(ctr, e_up, e_side, rho)))

        front = mouth(b, rings[0], c, t, -1.0, x0)
        rear = mouth(b, rings[-1], c, t, 1.0, x1)
        n = HOLE_STEPS
        for j in range(n):
            m = (j + 1) % n
            b.face(front[j], rings[0][j], rings[0][m], front[m])
            for lo, hi in pairwise(rings):
                b.face(lo[j], hi[j], hi[m], lo[m])
            b.face(rings[-1][j], rear[j], rear[m], rings[-1][m])
        b.mark(f"{k} bore front", rings[0])
        b.mark(f"{k} bore rear", rings[-1])
        b.mark(f"{k} mouth front", front)
        b.mark(f"{k} mouth rear", rear)
        b.mark(f"{k} bearing", [r[0 if top else HOLE_STEPS // 2] for r in rings])
        mouths.append((front, rear))

    zs = [z for z, _ in holes]
    h = (zs[1] - zs[0]) / 2 if len(zs) > 1 else sink + 0.5
    if any(abs(b - a - 2 * h) > 1e-9 for a, b in pairwise(zs)):
        raise ValueError("the agraffe's holes must be evenly spaced: each face's cells are one width")
    # The cells centre on where the holes' axes meet each face (they slope together), so a steep hole's
    # rim stays in the middle of its cell.
    rise = HEAD_ALONG / 2 * math.tan(slope)
    edges_front = face(b, x0, bottom, zs, HOLE_UP - rise, h, [m[0] for m in mouths], outward=-1.0)
    edges_rear = face(b, x1, bottom, zs, HOLE_UP + rise, h, [m[1] for m in mouths], outward=1.0)
    (ft, fb, fl, fr), (rt, rb, rl, rr) = edges_front, edges_rear
    # The top, bottom and sides, quads between the two faces' edges (z rising along top and bottom, y up the sides).
    for i in range(len(ft) - 1):
        b.face(ft[i], ft[i + 1], rt[i + 1], rt[i])
        b.face(fb[i], rb[i], rb[i + 1], fb[i + 1])
    for i in range(len(fr) - 1):
        b.face(fr[i], rr[i], rr[i + 1], fr[i + 1])
        b.face(fl[i], fl[i + 1], rl[i + 1], rl[i])
    b.mark("seat", fb + rb[::-1])
    return b.mesh("brass", fem=True)


def mouth(b: Builder, bore: list[int], c: Vec3, t: Vec3, sign: float, face_x: float) -> list[int]:
    """A countersink's rim on a face at x = face_x: each point of the bore's ring there (about the axis
    through c along t) carried out along the cone, at 45°, to the face (sign -1 the front, 1 the rear)."""
    out = []
    for idx in bore:
        p = b.verts[idx]
        u = unit(sub3(p, axis_point(c, t, p)))
        g = (sign * t[0] + u[0], sign * t[1] + u[1], sign * t[2] + u[2])
        out.append(b.add(along(p, g, (face_x - p[0]) / g[0])))
    return out


def ring_points(ctr: Vec3, e_up: Vec3, e_side: Vec3, r: float) -> list[Vec3]:
    out = []
    for j in range(HOLE_STEPS):
        a = 2 * math.pi * j / HOLE_STEPS
        cu, su = r * math.cos(a), r * math.sin(a)
        out.append((ctr[0] + cu * e_up[0] + su * e_side[0], ctr[1] + cu * e_up[1] + su * e_side[1],
                    ctr[2] + cu * e_up[2] + su * e_side[2]))  # fmt: skip
    return out


def axis_point(c: Vec3, t: Vec3, p: Vec3) -> Vec3:
    """The foot of p on the axis through c along t."""
    s = sum((p[i] - c[i]) * t[i] for i in range(3))
    return along(c, t, s)


def face(
    b: Builder,
    fx: float,
    bottom: float,
    zs: list[float],
    yc: float,
    h: float,
    mouths: list[list[int]],
    outward: float,
) -> tuple[list[int], list[int], list[int], list[int]]:
    """One of the head's faces, at x = fx, through its holes' rims (mouths): its triangles, graded from
    a square cell round each hole (half-width h, centred yc above the bottom and at its place across zs),
    through a band round the cells, to its edges. Returns
    its edges' vertices: top and bottom (z rising), left and right (y rising)."""
    pool: dict[Point, int] = {}
    uv: dict[int, Point] = {}

    def at(p: Point) -> int:
        key = (round(p[0], 9), round(p[1], 9))
        if key not in pool:
            pool[key] = b.add((fx, bottom + p[1], p[0]))
            uv[pool[key]] = p
        return pool[key]

    for m in mouths:
        for i in m:
            uv[i] = (b.verts[i][2], b.verts[i][1] - bottom)
    n_cell = 8  # points per side of a cell: its rim's 32 points face 32 of its edges'
    tris: list[tuple[int, int, int]] = []
    for z, m in zip(zs, mouths, strict=True):
        inner = m if loop_area([uv[i] for i in m]) > 0 else [m[0], *m[1:][::-1]]
        cell = [at(p) for p in square_points(z, yc, h, n_cell)]
        tris += zipped(uv, inner, cell)
    bz0, bz1, by0, by1 = zs[0] - h, zs[-1] + h, yc - h, yc + h
    per = 2 * h / n_cell
    block = [at(p) for p in rect_points(bz0, by0, bz1, by1, round((bz1 - bz0) / per), n_cell)]
    w = HEAD_ACROSS / 2
    mz, my0, my1 = (bz1 + w) / 2, by0 / 2, (by1 + HEAD_HIGH) / 2
    band = [at(p) for p in rect_points(-mz, my0, mz, my1, steps(2 * mz, FACE_STEP), steps(my1 - my0, FACE_STEP))]
    nz, ny = steps(HEAD_ACROSS, EDGE_STEP), steps(HEAD_HIGH, EDGE_STEP)
    edge_pts = rect_points(-w, 0.0, w, HEAD_HIGH, nz, ny)
    edge = [at(p) for p in edge_pts]
    tris += zipped(uv, block, band)
    tris += zipped(uv, band, edge)
    for a, c, d in improved(uv, tris):
        b.face(a, c, d) if outward < 0 else b.face(a, d, c)
    # The edges, as rect_points lays them out: left (down), bottom, right (up), top (right to left).
    left = edge[: ny + 1][::-1]
    bottom_edge = edge[ny : ny + nz + 1]
    right = edge[ny + nz : 2 * ny + nz + 1]
    top = [*edge[2 * ny + nz :], edge[0]][::-1]
    return top, bottom_edge, left, right


def collar(x: float, plate_y: float, top: float) -> Mesh:
    """The agraffe's collar: a cylinder COLLAR across, standing on the plate's top at plate_y up to top
    (the head's seat), its axis upright through (x, middle C's plane)."""
    return revolved(
        [(0.0, 0.0), (COLLAR / 2, 0.0), (COLLAR / 2, top - plate_y), (0.0, top - plate_y)],
        (x, plate_y, 0.0), UP, (1.0, 0.0, 0.0), CIRCLE_STEPS, "brass",
    )  # fmt: skip


@dataclass(frozen=True)
class Measured:
    """What the head's landmarks measure (mm and degrees), hole by hole from the bass string's."""

    spacing: tuple[float, ...]  # between neighbouring holes' centres, across the keyboard, at the agraffe's line
    slope: tuple[float, ...]  # each hole's axis in the section, degrees (up towards the tail)
    plan: tuple[float, ...]  # each hole's axis in plan, degrees (towards the treble)
    bearing: tuple[float, ...]  # each wire's gap to its hole's bearing line (negative: they overlap)
    walls: tuple[float, float]  # the outer holes' walls, to the head's bass and treble sides


def centre(pts: Sequence[Vec3]) -> Vec3:
    n = len(pts)
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


def segment_gap(p1: Vec3, q1: Vec3, p2: Vec3, q2: Vec3) -> float:
    """The shortest distance between two segments in 3D."""
    d1, d2, r = sub3(q1, p1), sub3(q2, p2), sub3(p1, p2)
    a, e, f = dot3(d1, d1), dot3(d2, d2), dot3(d2, r)
    c, b = dot3(d1, r), dot3(d1, d2)
    den = a * e - b * b
    s = min(1.0, max(0.0, (b * f - c * e) / den)) if den > 1e-15 else 0.0
    t = (b * s + f) / e
    if t < 0 or t > 1:
        t = min(1.0, max(0.0, t))
        s = min(1.0, max(0.0, (t * b - c) / a))
    return math.dist(along(p1, d1, s), along(p2, d2, t))


def sub3(p: Vec3, q: Vec3) -> Vec3:
    return (p[0] - q[0], p[1] - q[1], p[2] - q[2])


def dot3(p: Vec3, q: Vec3) -> float:
    return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]


def measure(head_mesh: Mesh, wires: Sequence[Sequence[Vec3]], r: float) -> Measured:
    """Measures the head from its landmarks: its holes' centres (halfway between their bore rings), their
    axes (front ring's centre to rear's), each wire's gap to its hole's bearing line (wires: each string's
    centre line through its hole, a polyline; r its radius) and the outer holes' walls (the head's sides
    from its seat)."""
    n = len(wires)
    fronts = [centre(head_mesh.landmark(f"{k} bore front")) for k in range(n)]
    rears = [centre(head_mesh.landmark(f"{k} bore rear")) for k in range(n)]
    mids = [centre([f, b]) for f, b in zip(fronts, rears, strict=True)]
    axes = [sub3(b, f) for f, b in zip(fronts, rears, strict=True)]
    bearing = []
    for k, wire in enumerate(wires):
        line = head_mesh.landmark(f"{k} bearing")
        gaps = [segment_gap(p, q, a, b) for p, q in pairwise(line) for a, b in pairwise(wire)]
        bearing.append(min(gaps) - r)
    seat = head_mesh.landmark("seat")
    lo, hi = min(p[2] for p in seat), max(p[2] for p in seat)

    def hole(k: int) -> list[Vec3]:
        return [p for name in ("bore front", "bore rear", "mouth front", "mouth rear")
                for p in head_mesh.landmark(f"{k} {name}")]  # fmt: skip

    return Measured(
        tuple(b[2] - a[2] for a, b in pairwise(mids)),
        tuple(math.degrees(math.atan2(a[1], a[0])) for a in axes),
        tuple(math.degrees(math.atan2(a[2], a[0])) for a in axes),
        tuple(bearing),
        (min(p[2] for p in hole(0)) - lo, hi - max(p[2] for p in hole(n - 1))),
    )
