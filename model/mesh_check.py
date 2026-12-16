"""The mesh checks, the reference for every applied mesh (shapes.Mesh, as the bake makes it from its cage:
model/bake.py): part of `uv run piano check`, through model/validate.py, at the defaults and at every
parameter's minimum and maximum. Nothing Blender runs imports this, so it may use the gate's libraries
(numpy). A cage is checked by model/topology.py, and closed and wound outwards by the first checks here.

- Closed and manifold: every edge shared by exactly two faces, once each way (so wound consistently).
- Wound outwards: its volume is positive.
- No degenerate triangle: none with an area under MIN_AREA.
- Each face flat (every corner within shapes.PLANAR of its plane) and convex (turning the same way at
  every corner, about the face's normal).
- No self-intersections: no edge of one triangle passes through another triangle that shares no vertex
  with it, and no two such triangles lying in one plane overlap (a box round each triangle, swept along x,
  sorts out the pairs worth testing, PAIRS at a time).
- A mesh marked fem: every triangle's smallest angle at least FEM_MIN_ANGLE, for a tetrahedral mesher.
"""

import math
from collections import Counter
from collections.abc import Iterator
from functools import cache

import numpy as np

from model.shapes import PLANAR, Mesh, Vec3, triangles

MIN_AREA = 1e-6  # mm²
FEM_MIN_ANGLE = 10.0  # degrees (a design: a tetrahedral mesher's well-shaped boundary)
# Candidate pairs of triangles tested at once by the self-intersection check (each costs some hundreds of
# bytes across its arrays), so a dense applied mesh thin along x stays within memory.
PAIRS = 500_000


def volume(mesh: Mesh) -> float:
    """A closed mesh's volume (positive when it's wound outwards), by the divergence theorem."""
    v = mesh.verts
    total = 0.0
    for a, b, c in triangles(mesh):
        p, q, r = v[a], v[b], v[c]
        total += (
            p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0])
        )
    return total / 6


def sub(p: Vec3, q: Vec3) -> Vec3:
    return (p[0] - q[0], p[1] - q[1], p[2] - q[2])


def cross(p: Vec3, q: Vec3) -> Vec3:
    return (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])


def dot(p: Vec3, q: Vec3) -> float:
    return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]


def angles(p: Vec3, q: Vec3, r: Vec3) -> list[float]:
    """A triangle's three angles, in degrees."""
    out = []
    for a, b, c in ((p, q, r), (q, r, p), (r, p, q)):
        u, w = sub(b, a), sub(c, a)
        nu, nw = math.sqrt(dot(u, u)), math.sqrt(dot(w, w))
        if nu == 0 or nw == 0:
            return [0.0, 0.0, 180.0]
        out.append(math.degrees(math.acos(max(-1.0, min(1.0, dot(u, w) / (nu * nw))))))
    return out


def face_problems(mesh: Mesh) -> list[str]:
    """Faces that aren't flat and convex, and degenerate triangles."""
    v = mesh.verts
    out: list[str] = []
    for k, f in enumerate(mesh.faces):
        if len(f) < 3 or len(set(f)) != len(f):
            out.append(f"face {k} has {len(f)} corners or repeats one")
            continue
        # Newell's normal: the face's plane, whatever its first corner.
        n = [0.0, 0.0, 0.0]
        for i in range(len(f)):
            p, q = v[f[i]], v[f[(i + 1) % len(f)]]
            n[0] += (p[1] - q[1]) * (p[2] + q[2])
            n[1] += (p[2] - q[2]) * (p[0] + q[0])
            n[2] += (p[0] - q[0]) * (p[1] + q[1])
        nn = math.sqrt(dot((n[0], n[1], n[2]), (n[0], n[1], n[2])))
        if nn == 0:
            out.append(f"face {k} has no area")
            continue
        unit = (n[0] / nn, n[1] / nn, n[2] / nn)
        centre = tuple(sum(v[i][c] for i in f) / len(f) for c in range(3))
        off = max(abs(dot(sub(v[i], centre), unit)) for i in f)  # type: ignore[arg-type]
        if off > PLANAR:
            out.append(f"face {k} isn't flat: a corner {off:.2g} mm off its plane")
        if len(f) > 3:
            turns = [dot(cross(sub(v[f[i]], v[f[i - 1]]), sub(v[f[(i + 1) % len(f)]], v[f[i]])), unit)
                     for i in range(len(f))]  # fmt: skip
            if min(turns) <= 0:
                out.append(f"face {k} isn't convex")
        for a, b, c in [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]:
            area = math.sqrt(dot(x := cross(sub(v[b], v[a]), sub(v[c], v[a])), x)) / 2
            if area < MIN_AREA:
                out.append(f"face {k}: a degenerate triangle ({area:.2g} mm²)")
    return out


def edge_problems(mesh: Mesh) -> list[str]:
    """Edges not shared by exactly two faces, once each way."""
    directed = Counter((a, b) for f in mesh.faces for a, b in zip(f, (*f[1:], f[0]), strict=True))
    out: list[str] = []
    open_, twice = 0, 0
    for (a, b), n in directed.items():
        if n > 1:
            twice += 1
        elif (b, a) not in directed:
            open_ += 1
    if open_:
        out.append(f"{open_} edges with a face on one side only: the mesh isn't closed")
    if twice:
        out.append(f"{twice} edges run the same way in two faces: faces wound inconsistently, or a non-manifold edge")
    return out


def intersections(mesh: Mesh) -> int:
    """How many pairs of triangles that share no vertex cross each other (an edge of one through the other)."""
    tris = np.array(triangles(mesh), dtype=int)
    if len(tris) == 0:
        return 0
    t = np.array(mesh.verts, dtype=float)[tris]  # (n, 3 corners, 3)
    lo, hi = t.min(axis=1) - 1e-9, t.max(axis=1) + 1e-9
    total = 0
    for near_i, near_j in box_pairs(lo, hi):
        apart = ~(tris[near_i][:, :, None] == tris[near_j][:, None, :]).any(axis=(1, 2))
        i, j = near_i[apart], near_j[apart]
        hit = crossing(t[i], t[j]) | crossing(t[j], t[i]) | flat_overlap(t[i], t[j])
        total += int(hit.sum())
    return total


def box_pairs(lo: np.ndarray, hi: np.ndarray, limit: int = PAIRS) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """The pairs (i < j) of boxes (corners lo, hi: (n, 3)) that meet, by sweeping along x: each box against
    those starting after it and before it ends, then the other two axes. In chunks of about `limit`
    candidates (more only where one box alone has more), so a mesh thin along x, whose boxes nearly all
    overlap there, still fits in memory."""
    order = np.argsort(lo[:, 0], kind="stable")
    start = lo[order, 0]
    end = np.searchsorted(start, hi[order, 0], side="right")  # boxes k < end start before box's end
    count = np.maximum(end - np.arange(len(order)) - 1, 0)
    total = np.cumsum(count)
    row = 0
    while row < len(order):
        # The rows from `row` whose candidates, together, come to about `limit` (at least one row).
        stop = max(int(np.searchsorted(total, total[row] - count[row] + limit, side="right")), row + 1)
        rows, n = np.arange(row, stop), count[row:stop]
        a = np.repeat(rows, n)
        # Each box's run of followers: a + 1, a + 2, ... (its own count of them).
        first = np.repeat(np.cumsum(n) - n, n)
        b = a + 1 + np.arange(n.sum()) - first
        i, j = order[a], order[b]
        meet = np.all((lo[i, 1:] <= hi[j, 1:]) & (lo[j, 1:] <= hi[i, 1:]), axis=1)
        i, j = i[meet], j[meet]
        yield np.minimum(i, j), np.maximum(i, j)
        row = stop


def flat_overlap(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """For each pair, whether triangles p and q lie in one plane and overlap there (by more than touching):
    no edge of either separates them, tested in the plane's own two axes."""
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    size = np.linalg.norm(n, axis=1)
    unit = n / np.where(size > 0, size, 1.0)[:, None]
    off = np.abs(np.einsum("ijk,ik->ij", q - p[:, :1], unit)).max(axis=1)
    same = (size > 0) & (off < 1e-9)
    if not same.any():
        return np.asarray(same)
    p, q, unit = p[same], q[same], unit[same]
    # The plane's axes: drop the normal's largest component.
    drop = np.abs(unit).argmax(axis=1)
    keep = np.array([[1, 2], [0, 2], [0, 1]])[drop]
    pick = np.repeat(keep[:, None, :], 3, axis=1)
    p2, q2 = np.take_along_axis(p, pick, axis=2), np.take_along_axis(q, pick, axis=2)  # (pairs, 3, 2)

    def cross2(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        return np.asarray(u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0])

    apart = np.zeros(len(p), dtype=bool)
    for a, b in ((p2, q2), (q2, p2)):
        sign = np.sign(cross2(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]))
        for k in range(3):
            e0, e1 = a[:, k], a[:, (k + 1) % 3]
            d = e1 - e0
            side = d[:, None, 0] * (b[:, :, 1] - e0[:, None, 1]) - d[:, None, 1] * (b[:, :, 0] - e0[:, None, 0])
            apart |= np.all(side * sign[:, None] <= 1e-12, axis=1)
    out = np.zeros(len(same), dtype=bool)
    out[same] = ~apart
    return out


def crossing(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """For each pair, whether an edge of triangle p passes through triangle q, strictly inside both
    (Möller-Trumbore, all pairs at once): p and q are (pairs, 3 corners, 3)."""
    eps = 1e-9
    e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    out = np.zeros(len(p), dtype=bool)
    for k in range(3):
        o, d = p[:, k], p[:, (k + 1) % 3] - p[:, k]
        h = np.cross(d, e2)
        det = np.einsum("ij,ij->i", e1, h)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = o - q[:, 0]
        u = np.einsum("ij,ij->i", s, h) * inv
        w = np.cross(s, e1)
        v = np.einsum("ij,ij->i", d, w) * inv
        tt = np.einsum("ij,ij->i", e2, w) * inv
        out |= ok & (u > eps) & (v > eps) & (u + v < 1 - eps) & (tt > eps) & (tt < 1 - eps)
    return out


def smallest_angle(mesh: Mesh) -> float:
    """The smallest angle of any of a mesh's triangles, in degrees."""
    v = mesh.verts
    return min(min(angles(v[a], v[b], v[c])) for a, b, c in triangles(mesh))


@cache
def problems(mesh: Mesh) -> tuple[str, ...]:
    """What's wrong with a mesh, by the checks above (none if it passes)."""
    out = edge_problems(mesh) + face_problems(mesh)
    vol = volume(mesh)
    if vol <= 0:
        out.append(f"its volume is {vol:.4g} mm³: wound inwards")
    if n := intersections(mesh):
        out.append(f"{n} pairs of triangles cross each other")
    if mesh.fem and (a := smallest_angle(mesh)) < FEM_MIN_ANGLE:
        out.append(f"a triangle's smallest angle is {a:.2f}°, under the FEM's {FEM_MIN_ANGLE:g}°")
    return tuple(out)
