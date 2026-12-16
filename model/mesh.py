"""Builders for meshes (shapes.Mesh), shared by every part that becomes one: in plain Python, as Blender
imports `model/` with no packages of its own.

- Builder: collects vertices, faces and landmarks, and makes the Mesh.
- swept: an outline in the section swept across the keyboard (a prism, as a mesh).
- revolved: a profile turned about an axis (a pin, a screw, a button, a collar).
- flat_triangles: a flat polygon with holes, triangulated (ear clipping, then edge flips for well-shaped
  triangles).
- zipped: the triangles of the strip between two loops or polylines, the way to grade a flat face from
  fine (round a hole) to coarse (its edges) with no sliver.
- improved: flips the edges inside a set of flat triangles to make their smallest angles larger.

Each makes closed meshes wound outwards; model/mesh_check.py checks them, and is the reference where the
two disagree.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from itertools import pairwise

from model.bake import attach
from model.shapes import Edge, Loop, Mesh, Modifier, Point, Vec3, loop_area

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

    def add(self, p: Vec3) -> int:
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.verts) - 1

    def add_all(self, ps: Sequence[Vec3]) -> list[int]:
        return [self.add(p) for p in ps]

    def face(self, *idx: int) -> None:
        self.faces.append(tuple(idx))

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


def cross3(p: Sequence[float], q: Sequence[float]) -> Vec3:
    return (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])


def unit(p: Sequence[float]) -> Vec3:
    n = math.sqrt(sum(c * c for c in p))
    return (p[0] / n, p[1] / n, p[2] / n)


def faces_of(tris: list[Tri], flip: bool, idx: Callable[[int], int] = lambda i: i) -> list[tuple[int, int, int]]:
    """Triangles as faces, through idx (a face's own index to the mesh's), reversed if flip."""
    return [(idx(a), idx(c), idx(b)) if flip else (idx(a), idx(b), idx(c)) for a, b, c in tris]
