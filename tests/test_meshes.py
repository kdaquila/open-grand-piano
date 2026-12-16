"""The mesh checks (model/mesh_check.py) and builders (model/mesh.py): a broken mesh fails, each builder's
meshes pass, and the agraffe's head, with its landmarks, comes from `model/` without Blender (#39)."""

import math
from dataclasses import replace

import pytest

from model import agraffe, mesh_check, string_path
from model.mesh import flat_triangles, revolved, swept
from model.shapes import Mesh, loop_area, mesh_cut

CUBE = swept([(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)], -5.0, 5.0, "brass")


def test_a_cube_passes() -> None:
    assert mesh_check.problems(CUBE) == ()
    assert math.isclose(mesh_check.volume(CUBE), 1000.0)


def test_a_missing_face_fails() -> None:
    broken = replace(CUBE, faces=CUBE.faces[:-1])
    assert any("isn't closed" in p for p in mesh_check.problems(broken))


def test_a_flipped_face_fails() -> None:
    flipped = replace(CUBE, faces=(CUBE.faces[0][::-1], *CUBE.faces[1:]))
    assert any("wound inconsistently" in p for p in mesh_check.problems(flipped))


def test_crossing_triangles_fail() -> None:
    """Two closed tetrahedra in one mesh, one poking through the other's face: closed and wound outwards,
    but crossing itself."""

    def tetra(
        o: tuple[float, float, float], base: int
    ) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
        x, y, z = o
        verts = [(x, y, z), (x + 4, y, z), (x, y + 4, z), (x, y, z + 4)]
        faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]
        return verts, [tuple(base + i for i in f) for f in faces]

    va, fa = tetra((0.0, 0.0, 0.0), 0)
    vb, fb = tetra((1.0, 1.0, 1.0), 4)
    crossed = Mesh(tuple(va + vb), tuple(fa + fb), "brass")
    found = mesh_check.problems(crossed)
    assert any("cross each other" in p for p in found)
    assert not any("closed" in p for p in found)


def test_a_bent_or_concave_face_fails() -> None:
    bent = list(CUBE.verts)
    bent[0] = (bent[0][0], bent[0][1], bent[0][2] + 0.01)  # a corner of a square face off its plane
    assert any("isn't flat" in p for p in mesh_check.problems(replace(CUBE, verts=tuple(bent))))
    dart = swept([(0.0, 0.0), (10.0, 0.0), (5.0, 2.0), (5.0, 10.0)], 0.0, 1.0, "brass")
    assert mesh_check.problems(dart) == ()  # its concave ends are triangulated, so they pass
    concave = replace(dart, faces=((3, 2, 1, 0), (4, 5, 6, 7), *dart.faces[4:]))
    assert any("isn't convex" in p for p in mesh_check.problems(concave))


def test_slivers_fail_only_where_the_fem_meshes() -> None:
    sliver = swept([(0.0, 0.0), (100.0, 0.0), (100.0, 1.0), (0.0, 1.0)], 0.0, 1.0, "brass")
    assert mesh_check.problems(sliver) == ()
    assert any("smallest angle" in p for p in mesh_check.problems(replace(sliver, fem=True)))


def test_a_revolved_profile_passes() -> None:
    pin = revolved([(0.0, 0.0), (2.0, 0.0), (2.0, 10.0), (1.0, 12.0), (0.0, 12.0)], (0.0, 0.0, 0.0),
                   (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 32, "steel")  # fmt: skip
    assert mesh_check.problems(pin) == ()
    tip = revolved([(0.0, 0.0), (2.0, 0.0), (2.0, 10.0), (0.0, 12.0)], (0.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                   (1.0, 0.0, 0.0), 16, "steel")  # fmt: skip
    assert mesh_check.problems(tip) == ()


def test_a_flat_polygon_with_holes_triangulates() -> None:
    outer = [(0.0, 0.0), (20.0, 0.0), (20.0, 10.0), (0.0, 10.0)]
    holes = [[(5 + 2 * math.cos(a), 5 + 2 * math.sin(a)) for a in (2 * math.pi * k / 12 for k in range(12))],
             [(14.0, 4.0), (16.0, 4.0), (16.0, 6.0), (14.0, 6.0)]]  # fmt: skip
    uv = outer + [p for h in holes for p in h]
    idx = [list(range(4)), list(range(4, 16)), list(range(16, 20))]
    tris = flat_triangles(uv, idx[0], idx[1:])
    area = sum(abs(loop_area([uv[a], uv[b], uv[c]])) for a, b, c in tris)
    assert math.isclose(area, 200 - 6 * 2**2 * math.sin(math.pi / 6) - 4, rel_tol=1e-9)  # less a 12-gon, a square
    assert all(loop_area([uv[a], uv[b], uv[c]]) > 0 for a, b, c in tris)


def test_the_cut_of_a_mesh_is_its_outline() -> None:
    (loop,) = mesh_cut(CUBE)
    assert math.isclose(abs(loop_area(loop)), 100.0)
    assert len(loop) == 4


def test_the_agraffe_head_comes_from_the_model() -> None:
    """Part 63's head and its landmarks, read from `model/` alone (the FEM study's way in, #85)."""
    part = next(p for p in string_path.parts(string_path.defaults()).values() if p.id == "63")
    head = next(s for s in part.shapes if isinstance(s, Mesh) and s.fem)
    assert mesh_check.problems(head) == ()
    for k in range(3):
        for name in ("bore front", "bore rear", "mouth front", "mouth rear", "bearing"):
            assert head.landmark(f"{k} {name}")
    seat = head.landmark("seat")
    assert math.isclose(max(p[2] for p in seat) - min(p[2] for p in seat), agraffe.HEAD_ACROSS)
    v = string_path.defaults()
    m = string_path.agraffe_measured(v)
    assert m is not None
    assert all(math.isclose(d, string_path.AGRAFFE_SPACING) for d in m.spacing)
    assert all(abs(b) < 0.01 for b in m.bearing)


@pytest.mark.parametrize("key", ["counterBearingHeight", "agraffeHeight", "wireDiameter"])
def test_the_agraffe_head_passes_at_the_ends(key: str) -> None:
    prm = next(p for p in string_path.PARAMS if p.key == key)
    for value in (prm.lo, prm.hi):
        v = string_path.defaults() | {key: value}
        g, paths = string_path.geometry(v), string_path.strings_3d(v)
        head = agraffe.head(string_path.AGRAFFE_X, g.hole_y, g.hole_slope,
                            tuple(string_path.hole_in_plan(p) for p in paths), g.turn >= 0)  # fmt: skip
        assert mesh_check.problems(head) == ()


def test_overlapping_flat_triangles_fail() -> None:
    """A closed sliver of two triangles (back to back) lying on the cube's top face, in its plane: no edge
    passes through a triangle, so the edge test alone misses it."""
    verts = (*CUBE.verts, (2.0, 2.0, 5.0), (6.0, 2.0, 5.0), (2.0, 6.0, 5.0))
    found = mesh_check.problems(replace(CUBE, verts=verts, faces=(*CUBE.faces, (8, 9, 10), (8, 10, 9))))
    assert any("cross each other" in p for p in found)
