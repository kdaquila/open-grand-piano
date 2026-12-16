"""The mesh checks (model/mesh_check.py) and builders (model/mesh.py): a broken mesh fails, each builder's
meshes pass, and the agraffe's head, with its landmarks, comes from `model/` without Blender (#39)."""

import math
from dataclasses import replace

import pytest
from baking import baked

from model import agraffe, mesh_check, string_path, topology, validate
from model.mesh import flat_triangles, revolved, rounded_box, rounded_rect, rounded_sweep, swept
from model.shapes import Mesh, loop_area, mesh_cut, nested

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


def test_the_agraffe_comes_from_the_model() -> None:
    """Part 63 and its landmarks, read from `model/` alone (the FEM study's way in, #85): a cage keeping the
    topology rules with no exception, its applied mesh passing every check and measuring as designed."""
    part = next(p for p in string_path.parts(string_path.defaults()).values() if p.id == "63")
    head = next(s for s in part.shapes if isinstance(s, Mesh) and s.fem)
    assert topology.problems(head) == []
    t = topology.measure(head)
    assert (t.triangles, t.ngons, t.fans) == (0, 0, 0)
    applied = baked(head)
    assert mesh_check.problems(applied) == ()
    sides = applied.landmark("sides")  # the flats' edges: a chord of the turned body
    flats = 2 * math.sqrt((agraffe.DIAMETER / 2) ** 2 - (agraffe.THICKNESS / 2) ** 2)
    assert math.isclose(max(p[2] for p in sides) - min(p[2] for p in sides), flats, abs_tol=1e-4)
    seat = applied.landmark("seat")  # the collar's rim on the plate
    assert all(math.isclose(p[1], string_path.PLATE_Y, abs_tol=1e-4) for p in seat)
    assert all(math.isclose(math.hypot(p[0] - string_path.AGRAFFE_X, p[2]), agraffe.DIAMETER / 2, abs_tol=1e-4)
               for p in seat)  # fmt: skip
    assert all(p[1] < string_path.PLATE_Y for p in applied.landmark("shank end"))
    v = string_path.defaults()
    m = string_path.agraffe_measured(v)
    assert m is not None
    assert all(math.isclose(d, string_path.AGRAFFE_SPACING, abs_tol=1e-6) for d in m.spacing)
    assert all(abs(b) < 0.01 for b in m.bearing)
    want = v["agraffeBearingRound"]
    assert all(math.isclose(e, want, rel_tol=validate.ROUND_TOLERANCE) for e in m.edges)


@pytest.mark.parametrize(
    "key",
    ["counterBearingHeight", "agraffeHeight", "wireDiameter", "agraffeBearingRound", "agraffeArchRise"],
)  # fmt: skip
def test_the_agraffe_passes_at_the_ends(key: str) -> None:
    prm = next(p for p in string_path.PARAMS if p.key == key)
    for value in (prm.lo, prm.hi):
        v = string_path.defaults() | {key: value}
        cage = string_path.agraffe_body(v, string_path.AGRAFFE_X)
        assert topology.problems(cage) == []
        assert mesh_check.problems(baked(cage)) == ()
        m = string_path.agraffe_measured(v)  # measured at the ends too, not only checked
        assert m is not None
        assert all(math.isclose(e, v["agraffeBearingRound"], rel_tol=validate.ROUND_TOLERANCE) for e in m.edges)
        assert all(abs(b) < 0.01 for b in m.bearing)


def test_a_rounded_box_passes() -> None:
    """Every edge rounded, the corners eighths of a sphere; and a box as round as it can be, a sphere."""
    box = rounded_box((0.0, 0.0, 0.0), (13.0, 3.3, 12.0), 0.3, "brass")
    assert mesh_check.problems(box) == ()
    assert math.isclose(mesh_check.volume(box), 13 * 3.3 * 12, rel_tol=0.01)
    ball = rounded_box((0.0, 0.0, 0.0), (4.0, 4.0, 4.0), 2.0, "brass")
    assert mesh_check.problems(ball) == ()
    assert math.isclose(mesh_check.volume(ball), 4 / 3 * math.pi * 8, rel_tol=0.08)  # facets cut inside


def test_a_rounded_sweep_passes() -> None:
    """A rounded rectangle with straight sides cut into points (so its ends are triangulated), swept on a
    tilted axis with its ends rounded."""
    outline = rounded_rect(-3.0, -1.0, 3.0, 2.0, 1.0, step=0.5)
    s = math.sqrt(0.5)
    mesh = rounded_sweep(outline, (1.0, 2.0, 3.0), (s, s, 0.0), (0.0, 0.0, 1.0), 0.0, 5.0, 0.5, "brass")
    assert mesh_check.problems(mesh) == ()
    assert mesh_check.volume(mesh) > 0


def test_overlapping_flat_triangles_fail() -> None:
    """A closed sliver of two triangles (back to back) lying on the cube's top face, in its plane: no edge
    passes through a triangle, so the edge test alone misses it."""
    verts = (*CUBE.verts, (2.0, 2.0, 5.0), (6.0, 2.0, 5.0), (2.0, 6.0, 5.0))
    found = mesh_check.problems(replace(CUBE, verts=verts, faces=(*CUBE.faces, (8, 9, 10), (8, 10, 9))))
    assert any("cross each other" in p for p in found)


def test_a_cut_groups_its_loops_into_outlines_and_holes() -> None:
    def square(c: float, h: float) -> list[tuple[float, float]]:
        return [(c - h, -h), (c + h, -h), (c + h, h), (c - h, h)]

    big, hole, island, apart = square(0, 10), square(0, 5), square(0, 2), square(30, 3)
    groups = nested([hole, apart, island, big])
    assert sorted(groups, key=len) == [[apart], [island], [big, hole]]

    # The agraffe's cut through its middle hole: the head above the bore apart from the rest.
    agraffe = baked(string_path.agraffe_body(string_path.defaults(), string_path.AGRAFFE_X))
    assert [len(g) for g in nested(mesh_cut(agraffe))] == [1, 1]


def test_a_loop_counted_inside_no_outline_is_filled_on_its_own() -> None:
    # Two loops each starting inside the other (as a bad cut could give): both odd, no outline to hold them.
    a = [(0.5, 1.0), (-2.0, -2.0), (2.0, -2.0)]
    b = [(0.0, -1.0), (2.0, 3.0), (-2.0, 3.0)]
    assert sorted(len(g) for g in nested([a, b])) == [1, 1]
