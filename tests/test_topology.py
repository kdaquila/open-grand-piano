"""The cage's topology checks (model/topology.py), the owner's rules: clean cages pass, and a fan of
triangles, an n-gon and a cluster of poles each fail, on cages closed and wound outwards (#302)."""

import math

from model import cages, mesh_check, string_path, topology
from model.cages import box_builder
from model.mesh import Builder
from model.shapes import Mesh, Vec3


def closed(mesh: Mesh) -> bool:
    return not mesh_check.edge_problems(mesh) and mesh_check.volume(mesh) > 0


def test_the_sample_cages_pass() -> None:
    for mesh in cages.SAMPLES.values():
        assert closed(mesh)
        assert topology.problems(mesh) == []
    box, tube = topology.measure(cages.SAMPLES["box"]), topology.measure(cages.SAMPLES["tube"])
    assert (box.poles, box.needed) == (8, 8)  # a box's corners are the poles its shape needs
    assert (tube.poles, tube.needed) == (0, 16)  # a hole through it: none needed here, though a block's 16 might be


def test_a_fan_of_triangles_fails() -> None:
    """A box whose top is a fan of four triangles round a middle vertex."""
    b, c = box_builder((0.0, 0.0, 0.0), (10.0, 4.0, 10.0))
    b.faces.pop(1)  # the top
    mid = b.add((5.0, 4.0, 5.0))
    top = c[4:]
    for k in range(4):
        b.face(top[k], top[(k + 1) % 4], mid)
    mesh = b.mesh("brass")
    assert closed(mesh)
    found = topology.problems(mesh)
    assert any("fans" in p for p in found)
    assert any("triangles" in p for p in found)


def test_an_ngon_fails() -> None:
    """A hexagonal prism: its ends are n-gons."""
    b = Builder()
    pts = [(10 * math.cos(math.pi * k / 3), 10 * math.sin(math.pi * k / 3)) for k in range(6)]
    lo = b.add_all([(x, 0.0, z) for x, z in pts])
    hi = b.add_all([(x, 5.0, z) for x, z in pts])
    b.face(*lo)  # anticlockwise from +y in (x, z) is clockwise seen from below: facing down
    b.face(*hi[::-1])
    for k in range(6):
        n = (k + 1) % 6
        b.face(lo[k], hi[k], hi[n], lo[n])
    mesh = b.mesh("brass")
    assert closed(mesh)
    assert any("n-gons" in p for p in topology.problems(mesh))


def icosphere_quads() -> Mesh:
    """An icosahedron, each triangle split into three quads (its corners, edges' middles and middle): quads
    only, but every corner meets 5 edges and every middle 3."""
    t = (1 + math.sqrt(5)) / 2
    corners: list[Vec3] = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
                           (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]  # fmt: skip
    tris = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
            (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
            (6, 2, 10), (8, 6, 7), (9, 8, 1)]  # fmt: skip
    b = Builder()
    b.add_all(corners)
    mids: dict[tuple[int, int], int] = {}

    def mid(i: int, j: int) -> int:
        k = (min(i, j), max(i, j))
        if k not in mids:
            p, q = corners[i], corners[j]
            mids[k] = b.add(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2))
        return mids[k]

    for a, c, d in tris:
        o = b.add(tuple(sum(corners[i][k] for i in (a, c, d)) / 3 for k in range(3)))  # type: ignore[arg-type]
        b.face(a, mid(a, c), o, mid(d, a))
        b.face(c, mid(c, d), o, mid(a, c))
        b.face(d, mid(d, a), o, mid(c, d))
    return b.mesh("brass")


def test_a_cluster_of_poles_fails() -> None:
    mesh = icosphere_quads()
    assert closed(mesh)
    t = topology.measure(mesh)
    assert (t.triangles, t.ngons, t.fans) == (0, 0, 0)
    assert (t.poles, t.needed) == (32, 8)
    assert [p for p in topology.problems(mesh) if "poles" in p]


def test_a_block_with_holes_may_have_its_corners_and_its_holes_poles() -> None:
    """V - E + F nets a block's corners against its holes' poles: the allowance counts both (8 and 8 a hole)."""
    part = next(p for p in string_path.parts(string_path.defaults()).values() if p.id == "63")
    head = next(s for s in part.shapes if isinstance(s, Mesh) and s.fem)
    t = topology.measure(head)  # the agraffe: three holes through a turned block
    assert t.needed == 8 + 8 * 3
    assert topology.problems(head) == []
