"""Every solid as a closed triangle mesh, for the overlap check (overlaps.py) alone: two solids overlap
where their meshes share more than VOLUME_EPS, and a join's depth is the thinnest side of the smallest
box round what they share. Nothing Blender runs imports this, so it uses the gate's libraries: manifold3d
for the meshes and their common volume, trimesh (with scipy's convex hull) for the box at any angle.

A solid drawn in the section ("xy") is its outline extruded across the keyboard, one drawn in plan
("xz") its outline extruded up between its heights, one drawn from the side ("zy") its outline extruded
back between its depths; a rod is the convex hull of its two end rings (rod_rings), its 8-sided tube; a
mesh (shapes.Mesh) is its applied mesh's triangles (model/bake.py), as Blender and the FEM study take them
(its cage's, where it has no recipe and the bake was skipped; one with a recipe and no applied mesh is
left out, noted in SKIPPED, and the gate says its baked checks were skipped).
Each is built once per shape and place, and checked as it's built: closed and manifold (manifold3d
won't make it otherwise), wound outwards, and as big as its outline times its length.
"""

import math

import numpy as np
from manifold3d import CrossSection, Error, Manifold, Mesh64, OpType
from scipy.spatial import QhullError
from trimesh.bounds import oriented_bounds

from model import bake
from model.mesh_check import volume
from model.shapes import Mesh, Solid, loop_area, rod_rings, triangles

VOLUME_EPS = 0.01  # mm³: solids sharing less than this (a 0.1 mm square, 1 mm thick) touch
EPS = 1e-6  # mm: boxes closer than this touch

Box = tuple[float, float, float, float, float, float]  # x0, y0, z0, x1, y1, z1
Key = tuple[str, tuple[tuple[float, float], ...], float, float, object, str, object]


class MeshError(ValueError):
    """A solid that doesn't make a closed, outward-wound mesh of its own size."""


# The meshes left out of the overlap check: a recipe, and no applied mesh (the bake was skipped).
SKIPPED: set[int] = set()


def surface(s: Solid) -> Mesh | None:
    """A mesh solid's surface: its applied mesh (model/bake.py)."""
    if s.mesh is None:
        return None
    got = bake.surface(s.mesh)
    if got is None and not bake.skipped():
        raise MeshError(f"a mesh ({s.mesh.m}) at {s.mesh.verts[0]} has no applied mesh: the bake missed it")
    return got


def checked(s: Solid) -> bool:
    """Whether a solid takes part in the overlap check: all do but a mesh with no applied mesh to check."""
    if s.mesh is not None and surface(s) is None:
        SKIPPED.add(id(s.mesh))
        return False
    return True


def placed(plane: str, lo: float) -> list[list[float]]:
    """The 3 by 4 transform from an extrusion's axes (the outline's u and v, the sweep w from 0) to the
    section's x, y, z, for a solid drawn in plane whose sweep starts at lo: rows x, y, z of (u, v, w, 1)."""
    return {
        "xy": [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, lo]],
        "xz": [[1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, lo], [0.0, 1.0, 0.0, 0.0]],
        "zy": [[0.0, 0.0, 1.0, lo], [0.0, 1.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]],
    }[plane]


_MESHES: dict[Key, tuple[Manifold, Box]] = {}


def key(s: Solid) -> Key:
    return (s.plane, tuple(s.loop), s.lo, s.hi, s.ends, s.m, s.mesh)


def expected_volume(s: Solid) -> float:
    """The solid's volume from its outline: its area times its length (a rod's too, its tube being straight);
    a mesh's from its own triangles."""
    if (m := surface(s)) is not None:
        return volume(m)
    return abs(loop_area(s.loop)) * (s.hi - s.lo)


def built(s: Solid) -> Manifold:
    """The solid as a mesh, checked: closed and manifold, wound outwards, and its expected volume."""
    if s.plane == "rod":
        ra, rb = rod_rings(s)
        m = Manifold.hull_points(np.array(ra + rb, dtype=float))
    elif s.plane == "mesh" and (mesh := surface(s)) is not None:
        m = Manifold(Mesh64(vert_properties=np.array(mesh.verts, dtype=float),
                            tri_verts=np.array(triangles(mesh), dtype=np.uint64)))  # fmt: skip
    elif s.plane in ("xy", "xz", "zy"):
        loop = s.loop if loop_area(s.loop) > 0 else s.loop[::-1]  # anticlockwise, or it extrudes to nothing
        m = CrossSection([loop]).extrude(s.hi - s.lo).transform(placed(s.plane, s.lo))
    else:
        raise MeshError(f"a solid of an unknown kind: {s.plane}")
    if m.status() != Error.NoError:
        raise MeshError(f"a {s.plane} solid ({s.m}) gives no mesh: {m.status()}")
    want, got = expected_volume(s), m.volume()
    if got <= 0 or not math.isclose(got, want, rel_tol=1e-6, abs_tol=1e-6):
        where = s.mesh.verts[0] if s.mesh is not None else s.loop[0]
        raise MeshError(f"a {s.plane} solid ({s.m}) at {where} makes a mesh of {got:.6g} mm³, not {want:.6g}")
    return m


def mesh(s: Solid) -> tuple[Manifold, Box]:
    """The solid's mesh and its box, built once per shape and place."""
    k = key(s)
    hit = _MESHES.get(k)
    if hit is None:
        m = built(s)
        x0, y0, z0, x1, y1, z1 = (float(v) for v in m.bounding_box())
        hit = _MESHES[k] = (m, (x0, y0, z0, x1, y1, z1))
    return hit


def boxes_meet(a: Box, b: Box) -> bool:
    return all(min(a[k + 3], b[k + 3]) - max(a[k], b[k]) > EPS for k in range(3))


def common(a: Solid, b: Solid) -> Manifold | None:
    """What two solids share, if it's more than VOLUME_EPS (none, quickly, if their boxes don't meet)."""
    ma, ba = mesh(a)
    mb, bb = mesh(b)
    if not boxes_meet(ba, bb):
        return None
    shared = ma ^ mb
    return shared if shared.volume() > VOLUME_EPS else None


def common_volume(a: Solid, b: Solid) -> float:
    shared = common(a, b)
    return 0.0 if shared is None else float(shared.volume())


def overlap(a: Solid, b: Solid) -> bool:
    return common(a, b) is not None


def thinnest(shared: Manifold) -> float:
    """The thinnest side of the smallest box round a mesh: square to the axes, or at any angle (trimesh's
    oriented box, nearly the smallest), whichever is less."""
    x0, y0, z0, x1, y1, z1 = shared.bounding_box()
    square = min(x1 - x0, y1 - y0, z1 - z0)
    points = np.asarray(shared.to_mesh64().vert_properties)[:, :3]
    try:
        # trimesh's bounds functions aren't annotated, though the package is marked typed.
        _, extents = oriented_bounds(points)  # type: ignore[no-untyped-call]
    except QhullError:
        return float(square)
    except ValueError as e:  # flat to the hull's rounding ("Points must be coplanar"): the square box stands
        if "coplanar" not in str(e):
            raise
        return float(square)
    return float(min(square, *extents))


def depth(a: Solid, b: Solid) -> float:
    """How deep two solids overlap: the thinnest side of the smallest box round what they share (0 if
    they share no more than VOLUME_EPS)."""
    shared = common(a, b)
    return 0.0 if shared is None else thinnest(shared)


def swallows(host: list[Solid], part: list[Solid]) -> bool:
    """Whether a part lies wholly inside another (each given as its solids): every solid of it within the
    other's, but for VOLUME_EPS."""
    if not host or not part:
        return False
    whole = Manifold.batch_boolean([mesh(s)[0] for s in host], OpType.Add)
    for s in part:
        m, _ = mesh(s)
        if (whole ^ m).volume() < m.volume() - VOLUME_EPS:
            return False
    return True
