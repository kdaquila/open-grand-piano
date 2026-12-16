"""Builders for meshes (shapes.Mesh), shared by every part that becomes one: in plain Python, as Blender
imports `model/` with no packages of its own.

- Builder: collects vertices, faces and landmarks, and makes the Mesh.
- swept: an outline in the section swept across the keyboard (a prism, as a mesh).
- revolved: a profile turned about an axis (a pin, a screw, a button, a collar).
- flat_triangles: a flat polygon with holes, triangulated (ear clipping, then edge flips for well-shaped
  triangles).
- zipped: the triangles of the strip between two loops or polylines, the way to grade a flat face from
  fine (round a hole) to coarse (its edges) with no sliver.
- filled: a convex flat face's triangles, with rings of points inset from its outline, for the FEM.
- improved: flips the edges inside a set of flat triangles to make their smallest angles larger.
- fillet: a rolling ball's arc, the round between two faces meeting at an edge (convex or concave).
- rounded_rect: a rectangle's outline with rounded corners, as points and their outward normals.
- rounded_sweep: an outline swept along a straight line, its ends' edges rounded.
- rounded_box: a box with every edge and corner rounded (a rounded rectangle, swept and rounded).

Each makes closed meshes wound outwards; model/mesh_check.py checks them, and is the reference where the
two disagree.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from itertools import pairwise

from model.bake import attach
from model.shapes import PLANAR, Edge, Loop, Mesh, Modifier, Point, Vec3, loop_area

Tri = tuple[int, int, int]
UV = Sequence[Point] | Mapping[int, Point]  # a flat face's points in its plane, by vertex index


class Builder:
    """A mesh being built: add vertices, faces (anticlockwise seen from outside), landmarks, and its
    edges' bevel weights and creases; mesh() makes it, with its recipe, its applied mesh attached
    (model/bake.py)."""

    def __init__(self) -> None:
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.marks: dict[str, tuple[int, ...]] = {}
        self.bevels: list[Edge] = []
        self.creases: list[Edge] = []
        self.pool: dict[tuple[float, float, float], int] = {}

    def at(self, p: Vec3) -> int:
        """The vertex at p: the one already there if a vertex was added through at() within 1e-7 mm of it,
        so bands that share an edge, and rounds that close to a pole, share their vertices."""
        key = (round(p[0], 7), round(p[1], 7), round(p[2], 7))
        if key not in self.pool:
            self.pool[key] = self.add(p)
        return self.pool[key]

    def add(self, p: Vec3) -> int:
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.verts) - 1

    def add_all(self, ps: Sequence[Vec3]) -> list[int]:
        return [self.add(p) for p in ps]

    def face(self, *idx: int) -> None:
        self.faces.append(tuple(idx))

    def face_out(self, idx: Sequence[int], out: Sequence[float]) -> None:
        """A face through idx, in order round it either way, wound so its normal points along out. A corner
        repeated next to itself (a band closing to a pole) counts once; with fewer than three left, no face."""
        f = [i for k, i in enumerate(idx) if i != idx[k - 1]]
        if len(set(f)) < 3:
            return
        if dot3(newell([self.verts[i] for i in f]), out) < 0:
            f.reverse()
        self.faces.append(tuple(f))

    def quad_out(self, idx: Sequence[int], out: Sequence[float]) -> None:
        """A face through four corners (or three, where two meet at a pole), wound along out: one quad if its
        corners are flat, else two triangles. Either way it starts from the corner whose fan (the way every
        face is cut into triangles) gives the larger smallest angle."""
        f = [i for k, i in enumerate(idx) if i != idx[k - 1]]
        if len(set(f)) < 4:
            self.face_out(f, out)
            return
        pts = [self.verts[i] for i in f]
        n = newell(pts)
        nn = math.sqrt(dot3(n, n))
        flat = nn > 0 and all(abs(dot3(n, sub(p, pts[0]))) / nn <= PLANAR / 10 for p in pts)
        k = max((0, 1), key=lambda k: min(min_angle3(pts[k], pts[k + 1], pts[k + 2]),
                                           min_angle3(pts[k], pts[k + 2], pts[(k + 3) % 4])))  # fmt: skip
        f = f[k:] + f[:k]
        if flat:
            self.face_out(f, out)
        else:
            self.face_out((f[0], f[1], f[2]), out)
            self.face_out((f[0], f[2], f[3]), out)

    def mark(self, name: str, idx: Sequence[int]) -> None:
        self.marks[name] = tuple(idx)

    def bevel(self, a: int, b: int, weight: float = 1.0) -> None:
        """Gives edge a-b a bevel weight: a Bevel in the recipe rounds it."""
        self.bevels.append((a, b, weight))

    def crease(self, a: int, b: int, weight: float = 1.0) -> None:
        """Creases edge a-b: a Subdivision in the recipe keeps it sharp (1) or partly so."""
        self.creases.append((a, b, weight))

    def mesh(self, m: str, fem: bool = False, recipe: Sequence[Modifier] = (), smooth: bool = False) -> Mesh:
        return attach(Mesh(tuple(self.verts), tuple(self.faces), m, tuple(self.marks.items()), fem, tuple(recipe),
                           tuple(self.bevels), tuple(self.creases), smooth))  # fmt: skip


# ---------- Flat faces ----------


def cross2(o: Point, a: Point, b: Point) -> float:
    """Twice the signed area of the triangle o, a, b (positive anticlockwise)."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def min_angle(a: Point, b: Point, c: Point) -> float:
    """A flat triangle's smallest angle, in degrees (0 if it's degenerate)."""
    out = 180.0
    for p, q, r in ((a, b, c), (b, c, a), (c, a, b)):
        u, v = (q[0] - p[0], q[1] - p[1]), (r[0] - p[0], r[1] - p[1])
        nu, nv = math.hypot(*u), math.hypot(*v)
        if nu == 0 or nv == 0:
            return 0.0
        cos = max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / (nu * nv)))
        out = min(out, math.degrees(math.acos(cos)))
    return out


def is_convex(pts: Sequence[Point]) -> bool:
    """Whether a loop turns the same way at every corner, never straight on (anticlockwise or not)."""
    n = len(pts)
    turns = [cross2(pts[i - 1], pts[i], pts[(i + 1) % n]) for i in range(n)]
    return all(t > 1e-12 for t in turns) or all(t < -1e-12 for t in turns)


def segments_cross(a: Point, b: Point, c: Point, d: Point) -> bool:
    """Whether segments a-b and c-d cross at a point inside both (touching ends don't count)."""
    d1, d2 = cross2(c, d, a), cross2(c, d, b)
    d3, d4 = cross2(a, b, c), cross2(a, b, d)
    return d1 * d2 < 0 and d3 * d4 < 0


def bridged(uv: UV, outer: list[int], holes: list[list[int]]) -> list[int]:
    """One loop of vertex indices through an outer loop (anticlockwise) and its holes (clockwise), each
    hole joined to the loop by a bridge there and back, from its rightmost vertex to the nearest vertex
    of the loop it can see."""
    loop = list(outer)
    for hole in sorted(holes, key=lambda h: -max(uv[i][0] for i in h)):
        k = max(range(len(hole)), key=lambda i: uv[hole[i]][0])
        start = hole[k:] + hole[:k]
        m = uv[start[0]]
        edges = [(loop[i], loop[(i + 1) % len(loop)]) for i in range(len(loop))]
        for h in holes:
            edges += [(h[i], h[(i + 1) % len(h)]) for i in range(len(h))]
        best, best_d = -1, math.inf
        for j, v in enumerate(loop):
            p = uv[v]
            d = math.dist(m, p)
            if d >= best_d:
                continue
            if any(segments_cross(m, p, uv[a], uv[b]) for a, b in edges if start[0] not in (a, b) and v not in (a, b)):
                continue
            best, best_d = j, d
        if best < 0:
            raise ValueError("a hole that can't be bridged to its outline")
        loop = loop[: best + 1] + start + [start[0], loop[best]] + loop[best + 1 :]
    return loop


def flat_triangles(uv: UV, outer: list[int], holes: Sequence[list[int]] = ()) -> list[Tri]:
    """A flat polygon's triangles, anticlockwise: its outline and holes as indices into uv (their points
    in the face's plane, in any winding), by ear clipping, the edges inside flipped (improved)."""
    out_loop = outer if loop_area([uv[i] for i in outer]) > 0 else outer[::-1]
    hole_loops = [h if loop_area([uv[i] for i in h]) < 0 else h[::-1] for h in holes]
    ring = bridged(uv, out_loop, hole_loops) if hole_loops else list(out_loop)
    tris: list[Tri] = []
    guard = 0
    while len(ring) > 3:
        guard += 1
        if guard > 10 * len(uv) + 1000:
            raise ValueError("a flat polygon that won't triangulate (does it cross itself?)")
        n = len(ring)
        best, best_q = -1, -1.0
        for i in range(n):
            a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
            pa, pb, pc = uv[a], uv[b], uv[c]
            if cross2(pa, pb, pc) <= 1e-12:
                continue
            if any(
                v not in (a, b, c)
                and uv[v] not in (pa, pb, pc)
                and cross2(pa, pb, uv[v]) >= 0
                and cross2(pb, pc, uv[v]) >= 0
                and cross2(pc, pa, uv[v]) >= 0
                for v in ring
            ):
                continue
            q = min_angle(pa, pb, pc)
            if q > best_q:
                best, best_q = i, q
        if best < 0:
            raise ValueError("a flat polygon with no ear left (does it cross itself?)")
        tris.append((ring[best - 1], ring[best], ring[(best + 1) % n]))
        ring.pop(best)
    tris.append((ring[0], ring[1], ring[2]))
    return improved(uv, tris)


def zipped(uv: UV, inner: list[int], outer: list[int], closed: bool = True) -> list[Tri]:
    """The triangles of the strip between two loops (closed) or two polylines, both running the same way
    with the strip on their right (both loops anticlockwise, inner inside outer), and starting across from
    each other. Each step takes the next vertex from the side that's behind, by the fraction of its length
    walked, so the two stay across from each other; where they're nearly level, from whichever side gives
    the better-shaped triangle. The triangles come out anticlockwise in uv."""
    a = [*inner, inner[0]] if closed else list(inner)
    b = [*outer, outer[0]] if closed else list(outer)
    fa, fb = walked(uv, a), walked(uv, b)
    i = j = 0
    tris: list[Tri] = []
    while i < len(a) - 1 or j < len(b) - 1:
        ta = (a[i], a[i + 1], b[j]) if i < len(a) - 1 else None
        tb = (a[i], b[j + 1], b[j]) if j < len(b) - 1 else None
        qa = quality(uv, ta) if ta else -2.0
        qb = quality(uv, tb) if tb else -2.0
        if qa < 0 and qb < 0:
            raise ValueError("the strip between two loops folds over: are they wound alike, one inside the other?")
        if ta is None or tb is None or (qa < 0) != (qb < 0):
            take_a = qa > qb
        else:
            # Level within half a step of either side: the better triangle; otherwise the side behind.
            da, db = fa[i + 1] - fa[i], fb[j + 1] - fb[j]
            gap = fa[i + 1] - fb[j + 1]
            take_a = qa >= qb if abs(gap) < min(da, db) / 2 else gap < 0
        tris.append(ta if take_a and ta else tb)  # type: ignore[arg-type]
        if take_a and ta:
            i += 1
        else:
            j += 1
    return [t if cross2(uv[t[0]], uv[t[1]], uv[t[2]]) > 0 else (t[0], t[2], t[1]) for t in tris]


def filled(uv: dict[int, Point], loop: list[int], step: float, new: Callable[[Point], int]) -> list[Tri]:
    """A convex flat face's triangles, well shaped however many points its outline has: rings inset from
    its outline step at a time (each its outline offset inwards, its points about step apart), lofted one
    to the next, the innermost ear-clipped; then the edges flipped (improved), the inner points moved a few
    times to their neighbours' middle, and flipped again. loop: the outline, indices into uv (its points in
    the face's plane, either way round); new(p): a new vertex at p in that plane, its index (filled adds it
    to uv). The triangles come out anticlockwise in uv."""
    outer = loop if loop_area([uv[i] for i in loop]) > 0 else [loop[0], *loop[1:][::-1]]
    pts = [uv[i] for i in outer]
    work: dict[int, Point] = dict(uv)
    temp = -1  # the inner points' ids until they're placed
    tris: list[Tri] = []
    k = 1
    while True:
        poly = inset(pts, k * step)
        per = sum(math.dist(p, q) for p, q in zip(poly, [*poly[1:], poly[0]], strict=True)) if poly else 0.0
        n = round(per / step)
        if len(poly) < 3 or n < 3 or loop_area(poly) < (step * step) / 4:
            break
        ring = resampled(poly, n)
        j = min(range(n), key=lambda j: math.dist(ring[j], work[outer[0]]))
        idx = list(range(temp, temp - n, -1))
        temp -= n
        for i, p in zip(idx, ring[j:] + ring[:j], strict=True):
            work[i] = p
        tris += lofted(work, idx, outer)
        outer = idx
        k += 1
    tris = improved(work, tris + flat_triangles(work, outer))
    inner = {i for t in tris for i in t if i < 0}
    for _ in range(SMOOTHING):
        near: dict[int, set[int]] = {i: set() for i in inner}
        for t in tris:
            for i in t:
                if i in near:
                    near[i].update(v for v in t if v != i)
        for i, ns in near.items():
            old = work[i]
            work[i] = (sum(work[v][0] for v in ns) / len(ns), sum(work[v][1] for v in ns) / len(ns))
            if any(cross2(work[t[0]], work[t[1]], work[t[2]]) <= 1e-12 for t in tris if i in t):
                work[i] = old  # it would fold a triangle over: stay
        tris = improved(work, tris)
    placed = {i: new(work[i]) for i in inner}
    for i, v in placed.items():
        uv[v] = work[i]
    return [(placed.get(a, a), placed.get(b, b), placed.get(c, c)) for a, b, c in tris]


SMOOTHING = 5  # rounds of moving a filled face's inner points to their neighbours' middle


def lofted(uv: UV, inner: list[int], outer: list[int]) -> list[Tri]:
    """The triangles of the strip between two closed loops, both anticlockwise, inner inside outer and
    starting across from each other: each step takes the shorter of the two diagonals forward (the usual
    rule for lofting), or the other where that one would fold over. Unlike zipped, it follows the loops'
    shapes rather than the fraction of their lengths walked, for loops of differing proportions."""
    a, b = [*inner, inner[0]], [*outer, outer[0]]
    i = j = 0
    tris: list[Tri] = []
    while i < len(a) - 1 or j < len(b) - 1:
        ta = (a[i], a[i + 1], b[j]) if i < len(a) - 1 else None
        tb = (a[i], b[j + 1], b[j]) if j < len(b) - 1 else None
        qa = quality(uv, ta) if ta else -2.0
        qb = quality(uv, tb) if tb else -2.0
        if qa < 0 and qb < 0:
            raise ValueError("the strip between two loops folds over: are they wound alike, one inside the other?")
        if ta is None or qa < 0:
            take_a = False
        elif tb is None or qb < 0:
            take_a = True
        else:
            take_a = math.dist(uv[a[i + 1]], uv[b[j]]) <= math.dist(uv[a[i]], uv[b[j + 1]])
        tris.append(ta if take_a else tb)  # type: ignore[arg-type]
        i, j = (i + 1, j) if take_a else (i, j + 1)
    return [t if cross2(uv[t[0]], uv[t[1]], uv[t[2]]) > 0 else (t[0], t[2], t[1]) for t in tris]


def inset(pts: Sequence[Point], d: float) -> list[Point]:
    """A convex polygon (anticlockwise) inset by d: each side moved in by d, the corners where they meet
    (by clipping a large square with each side's half-plane). Empty when nothing is left."""
    big = 1e6
    poly: list[Point] = [(-big, -big), (big, -big), (big, big), (-big, big)]
    for a, b in zip(pts, [*pts[1:], pts[0]], strict=True):
        ex, ey = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(ex, ey)
        if ln < 1e-12:
            continue
        nx, ny = -ey / ln, ex / ln  # inwards, for an anticlockwise polygon
        o = (a[0] + d * nx, a[1] + d * ny)

        def side(p: Point, o: Point = o, nx: float = nx, ny: float = ny) -> float:
            return (p[0] - o[0]) * nx + (p[1] - o[1]) * ny

        out: list[Point] = []
        for p, q in zip(poly, [*poly[1:], poly[0]], strict=True):
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        poly = out
        if len(poly) < 3:
            return []
    return [p for k, p in enumerate(poly) if math.dist(p, poly[k - 1]) > 1e-9]


def resampled(poly: Sequence[Point], n: int) -> list[Point]:
    """n points evenly along a closed polygon's perimeter, from its first corner."""
    pts = [*poly, poly[0]]
    lengths = [math.dist(p, q) for p, q in pairwise(pts)]
    total = sum(lengths)
    out: list[Point] = []
    seg, walked_to = 0, 0.0
    for i in range(n):
        target = total * i / n
        while walked_to + lengths[seg] < target:
            walked_to += lengths[seg]
            seg += 1
        t = (target - walked_to) / lengths[seg] if lengths[seg] else 0.0
        p, q = pts[seg], pts[seg + 1]
        out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def walked(uv: UV, idx: list[int]) -> list[float]:
    """The fraction of a polyline's length walked at each of its points."""
    out = [0.0]
    for p, q in pairwise(idx):
        out.append(out[-1] + math.dist(uv[p], uv[q]))
    return [d / out[-1] for d in out]


def quality(uv: UV, t: Tri) -> float:
    """How well-shaped a triangle is for the zipper: its smallest angle, or -1 if it's folded over (wound
    anticlockwise, for a strip on the sides' right) or flat."""
    area = -cross2(uv[t[0]], uv[t[1]], uv[t[2]])
    if area <= 1e-12:
        return -1.0
    return min_angle(uv[t[0]], uv[t[1]], uv[t[2]])


def improved(uv: UV, tris: list[Tri], rounds: int = 20) -> list[Tri]:
    """The triangles (anticlockwise in uv), with each edge inside them flipped wherever that makes the
    two triangles' smallest angle larger: the edges on the outside (used once) stay."""
    tris = list(tris)
    for _ in range(rounds):
        by_edge: dict[tuple[int, int], int] = {}
        for k, (a, b, c) in enumerate(tris):
            for p, q in ((a, b), (b, c), (c, a)):
                by_edge[(p, q)] = k
        changed = False
        done: set[int] = set()
        for (p, q), k in list(by_edge.items()):
            other = by_edge.get((q, p))
            if other is None or k in done or other in done:
                continue
            r = next(v for v in tris[k] if v not in (p, q))
            s = next(v for v in tris[other] if v not in (p, q))
            # The quad p, s, q, r (anticlockwise): flip p-q to r-s if it's convex there and better.
            if cross2(uv[r], uv[p], uv[s]) <= 1e-12 or cross2(uv[s], uv[q], uv[r]) <= 1e-12:
                continue
            before = min(min_angle(*(uv[v] for v in tris[k])), min_angle(*(uv[v] for v in tris[other])))
            t1, t2 = (r, p, s), (s, q, r)
            after = min(min_angle(*(uv[v] for v in t1)), min_angle(*(uv[v] for v in t2)))
            if after > before + 1e-9:
                tris[k], tris[other] = t1, t2
                done |= {k, other}
                changed = True
        if not changed:
            break
    return tris


# ---------- Solids ----------


def swept(loop: Loop, z0: float, z1: float, m: str, fem: bool = False) -> Mesh:
    """An outline in the section (x, y), swept across the keyboard from z0 to z1: a prism, as a mesh. Its
    ends are one face each where the outline is convex, triangulated where it isn't."""
    pts = loop if loop_area(loop) > 0 else loop[::-1]
    n = len(pts)
    b = Builder()
    lo = b.add_all([(x, y, z0) for x, y in pts])
    hi = b.add_all([(x, y, z1) for x, y in pts])
    if is_convex(pts):
        b.face(*lo[::-1])  # facing -z: clockwise seen from +z
        b.face(*hi)
    else:
        for t in flat_triangles(pts, list(range(n))):
            b.face(lo[t[0]], lo[t[2]], lo[t[1]])
            b.face(hi[t[0]], hi[t[1]], hi[t[2]])
    for i in range(n):
        j = (i + 1) % n
        b.face(lo[i], lo[j], hi[j], hi[i])
    return b.mesh(m, fem)


def ring(centre: Vec3, e1: Vec3, e2: Vec3, r: float, steps: int, phase: float = 0.0) -> list[Vec3]:
    """Points round a circle of radius r about centre, in the plane of the unit vectors e1 and e2, from e1
    towards e2 (anticlockwise seen from e1 x e2), the first at phase (radians) from e1."""
    out: list[Vec3] = []
    for k in range(steps):
        a = phase + 2 * math.pi * k / steps
        c, s = r * math.cos(a), r * math.sin(a)
        out.append((centre[0] + c * e1[0] + s * e2[0], centre[1] + c * e1[1] + s * e2[1],
                    centre[2] + c * e1[2] + s * e2[2]))  # fmt: skip
    return out


def revolved(
    profile: Sequence[Point], origin: Vec3, axis: Vec3, e1: Vec3, steps: int, m: str, fem: bool = False
) -> Mesh:
    """A profile turned about an axis: (radius, height along the axis) points from the axis round to the
    axis again (radius 0 at both ends, the profile's other points off it), turned about the unit axis
    through origin, starting from the unit vector e1 (square to it). Where the profile leaves or meets the
    axis square to it, that end is one flat face; otherwise its end is a cone to a point on the axis."""
    if profile[0][0] != 0 or profile[-1][0] != 0 or any(r <= 0 for r, _ in profile[1:-1]):
        raise ValueError("a revolved profile runs from the axis to the axis, off it in between")
    e2 = cross3(axis, e1)
    b = Builder()

    def at_axis(h: float) -> Vec3:
        return (origin[0] + h * axis[0], origin[1] + h * axis[1], origin[2] + h * axis[2])

    rings = [b.add_all(ring(at_axis(h), e1, e2, r, steps)) for r, h in profile[1:-1]]
    # The profile runs up the axis on its outside: each band between two rings faces out.
    for lo, hi in pairwise(rings):
        for k in range(steps):
            n = (k + 1) % steps
            b.face(lo[k], lo[n], hi[n], hi[k])
    first, last = rings[0], rings[-1]
    if profile[0][1] == profile[1][1]:
        b.face(*first[::-1])
    else:
        tip = b.add(at_axis(profile[0][1]))
        for k in range(steps):
            b.face(tip, first[(k + 1) % steps], first[k])
    if profile[-1][1] == profile[-2][1]:
        b.face(*last)
    else:
        tip = b.add(at_axis(profile[-1][1]))
        for k in range(steps):
            b.face(tip, last[k], last[(k + 1) % steps])
    return b.mesh(m, fem)


# ---------- Rounded edges ----------

FILLET_STEPS = 4  # facets to a quarter round, on every fillet (the meshing standard; a design)

Outline = list[tuple[Point, Point]]  # a closed outline's points, each with its outward unit normal


def arc_steps(angle: float) -> int:
    """Facets for a round turning through angle (radians): FILLET_STEPS to a quarter, at least one."""
    return max(1, math.ceil(FILLET_STEPS * angle / (math.pi / 2) - 1e-9))


def slerp(u: Vec3, v: Vec3, t: float) -> Vec3:
    """The unit vector a fraction t of the way from unit u to unit v, along the great circle between them."""
    th = math.acos(max(-1.0, min(1.0, dot3(u, v))))
    if th < 1e-12:
        return u
    a, c = math.sin((1 - t) * th) / math.sin(th), math.sin(t * th) / math.sin(th)
    return (a * u[0] + c * v[0], a * u[1] + c * v[1], a * u[2] + c * v[2])


def fillet(c: Vec3, d1: Vec3, d2: Vec3, r: float, steps: int) -> list[Vec3]:
    """A fillet between two faces meeting at an edge, where a ball of radius r centred at c touches both:
    its arc's points, steps + 1 of them, from the ball's touch on the first face (at c + r d1) round to its
    touch on the second (c + r d2). Convex (the ball inside the solid): d1, d2 are the faces' outward normals.
    Concave (the ball outside, filling a corner): they're the faces' inward normals. Swept along a straight
    edge (c moving along it), its arcs make the round as planar quads."""
    return [along(c, slerp(d1, d2, i / steps), r) for i in range(steps + 1)]


def rounded_rect(u0: float, v0: float, u1: float, v1: float, r: float, step: float = math.inf) -> Outline:
    """A rectangle's outline, from (u0, v0) to (u1, v1), anticlockwise, its corners rounded to radius r in
    FILLET_STEPS facets; its straight sides cut into pieces at most step long."""
    if not 0 < r <= min(u1 - u0, v1 - v0) / 2:
        raise ValueError("a rounded rectangle's corners can't be larger than half its sides")
    out: Outline = []
    corners = (((u1 - r, v0 + r), -math.pi / 2), ((u1 - r, v1 - r), 0.0),
               ((u0 + r, v1 - r), math.pi / 2), ((u0 + r, v0 + r), math.pi))  # fmt: skip
    for k, ((cu, cv), a0) in enumerate(corners):
        for i in range(FILLET_STEPS + 1):
            a = a0 + math.pi / 2 * i / FILLET_STEPS
            n = (math.cos(a), math.sin(a))
            out.append(((cu + r * n[0], cv + r * n[1]), n))
        # The straight side to the next corner, along this corner's last normal.
        (pu, pv), n = out[-1]
        (cu2, cv2), _ = corners[(k + 1) % 4]
        qu, qv = cu2 + r * n[0], cv2 + r * n[1]
        pieces = max(1, math.ceil(math.dist((pu, pv), (qu, qv)) / step - 1e-9)) if step < math.inf else 1
        out += [((pu + (qu - pu) * i / pieces, pv + (qv - pv) * i / pieces), n) for i in range(1, pieces)]
    # Where the straight sides have length 0 (r half the side), a corner's last point is the next's first.
    return [o for k, o in enumerate(out) if math.dist(o[0], out[k - 1][0]) > 1e-12]


def rounded_sweep(outline: Outline, origin: Vec3, eu: Vec3, ev: Vec3, w0: float, w1: float, r: float, m: str) -> Mesh:
    """An outline in the plane of the unit vectors eu, ev through origin (points (u, v) with their outward
    normals; convex, its corners' radii at least r), swept along eu x ev from w0 to w1, the edges round both
    ends rounded to radius r (FILLET_STEPS facets): the ends are flat faces, the outline inset by r. Planar
    faces; not graded for the FEM's triangles."""
    ew = cross3(eu, ev)
    if not 0 < r <= (w1 - w0) / 2:
        raise ValueError("a rounded sweep's rounds can't be larger than half its length")
    b = Builder()

    def at(u: float, v: float, w: float) -> Vec3:
        return tuple(origin[i] + u * eu[i] + v * ev[i] + w * ew[i] for i in range(3))  # type: ignore[return-value]

    def normal(n: Point, nw: float) -> Vec3:
        return tuple(n[0] * eu[i] + n[1] * ev[i] + nw * ew[i] for i in range(3))  # type: ignore[return-value]

    # Rows from the w0 end's face round to the w1 end's: (inset, w, the surface's normal: its part along the
    # outline's normal, and along w).
    rows: list[tuple[float, float, float, float]] = []
    for i in range(FILLET_STEPS + 1):
        a = math.pi / 2 * i / FILLET_STEPS
        rows.append((r - r * math.sin(a), w0 + r - r * math.cos(a), math.sin(a), -math.cos(a)))
    rows += [(inset, w0 + w1 - w, sn, -nw) for inset, w, sn, nw in rows[::-1]]
    grid = [[b.at(at(p[0] - row[0] * n[0], p[1] - row[0] * n[1], row[1])) for p, n in outline] for row in rows]
    k = len(outline)
    for j in range(len(rows) - 1):
        sn, nw = rows[j][2] + rows[j + 1][2], rows[j][3] + rows[j + 1][3]
        for i in range(k):
            i2 = (i + 1) % k
            n = sn * (outline[i][1][0] + outline[i2][1][0]), sn * (outline[i][1][1] + outline[i2][1][1])
            b.quad_out((grid[j][i], grid[j][i2], grid[j + 1][i2], grid[j + 1][i]), normal(n, 2 * nw))
    # Each end: one face where its outline turns at every corner, triangulated where its sides run straight
    # through points (each shared with the band beside it).
    end = [i for k, i in enumerate(grid[0]) if i != grid[0][k - 1]]
    uv = {i: (p[0] - r * n[0], p[1] - r * n[1]) for i, (p, n) in zip(grid[0], outline, strict=True)}
    for ends, nw in ((end, -1.0), ([grid[-1][grid[0].index(i)] for i in end], 1.0)):
        if is_convex([uv[i] for i in end]):
            b.face_out(ends, normal((0.0, 0.0), nw))
        else:
            for t in flat_triangles(uv, end):
                b.face_out([ends[end.index(i)] for i in t], normal((0.0, 0.0), nw))
    return b.mesh(m)


def rounded_box(lo: Vec3, hi: Vec3, r: float, m: str) -> Mesh:
    """A box from corner lo to corner hi, square to the axes, every edge rounded to radius r (its corners
    eighths of a sphere): a rounded rectangle in (x, z), swept up y with both ends rounded."""
    outline = rounded_rect(lo[0], -hi[2], hi[0], -lo[2], r)  # v = -z, so that eu x ev is up
    return rounded_sweep(outline, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0), lo[1], hi[1], r, m)


def along(p: Vec3, d: Vec3, s: float) -> Vec3:
    return (p[0] + s * d[0], p[1] + s * d[1], p[2] + s * d[2])


def sub(p: Sequence[float], q: Sequence[float]) -> Vec3:
    return (p[0] - q[0], p[1] - q[1], p[2] - q[2])


def dot3(p: Sequence[float], q: Sequence[float]) -> float:
    return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]


def newell(pts: Sequence[Vec3]) -> Vec3:
    """A polygon's normal by Newell's method (its length twice its area), whatever its first corner."""
    n = [0.0, 0.0, 0.0]
    for p, q in zip(pts, [*pts[1:], pts[0]], strict=True):
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return (n[0], n[1], n[2])


def min_angle3(a: Vec3, b: Vec3, c: Vec3) -> float:
    """A triangle's smallest angle in 3D, in degrees (0 if it's degenerate)."""
    out = 180.0
    for p, q, s in ((a, b, c), (b, c, a), (c, a, b)):
        u, v = sub(q, p), sub(s, p)
        nu, nv = math.sqrt(dot3(u, u)), math.sqrt(dot3(v, v))
        if nu == 0 or nv == 0:
            return 0.0
        out = min(out, math.degrees(math.acos(max(-1.0, min(1.0, dot3(u, v) / (nu * nv))))))
    return out


def cross3(p: Sequence[float], q: Sequence[float]) -> Vec3:
    return (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])


def unit(p: Sequence[float]) -> Vec3:
    n = math.sqrt(sum(c * c for c in p))
    return (p[0] / n, p[1] / n, p[2] / n)


def faces_of(tris: list[Tri], flip: bool, idx: Callable[[int], int] = lambda i: i) -> list[tuple[int, int, int]]:
    """Triangles as faces, through idx (a face's own index to the mesh's), reversed if flip."""
    return [(idx(a), idx(c), idx(b)) if flip else (idx(a), idx(b), idx(c)) for a, b, c in tris]
