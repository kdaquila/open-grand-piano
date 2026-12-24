"""What the plate's solid (cad/plate.py) is built with: the outlines' arcs, the rounds and their checks, the kept
castings, the folds in a mesh, and the plate's own checks finding what they should. The full casting is `piano
check`'s; here the sharp one, quick to make, stands in for it."""

import math
from itertools import pairwise
from pathlib import Path

import pytest
from build123d import Box, Cylinder, Edge, Face, Pos, Solid
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS

from cad import gltf, outline, plate, plate_check, plate_faces, rounds, stored
from cad.overlaps import nearby
from cad.solids import own
from model import string_path


def whole(shape: object) -> Solid:
    (solid,) = shape.solids()  # type: ignore[attr-defined]
    assert isinstance(solid, Solid)
    return solid


# The outlines.


def test_arcs_keep_to_a_smooth_line() -> None:
    points = [(100.0 * math.cos(math.radians(a)), 100.0 * math.sin(math.radians(a))) for a in range(0, 91, 3)]
    found = outline.arcs(points)
    assert 2 <= len(found) < 20  # not one for each of the thirty sides
    for a, b in pairwise(found):
        assert math.dist(a.b, b.a) < 1e-9
        assert math.dist(a.u, b.t) < 1e-9
    for arc in found:
        assert math.hypot(*arc.b) == pytest.approx(100.0, abs=outline.CLOSE)
        middle = arc.edge().position_at(0.5)
        assert math.hypot(middle.X, middle.Z) == pytest.approx(100.0, abs=outline.CLOSE)


def test_a_line_beside_another_stays_its_distance() -> None:
    line = ((0.0, 0.0), (100.0, 0.0), (200.0, 50.0))
    for d in (-10.0, 10.0):
        moved = outline.beside(line, d)
        for (a, b), (p, q) in zip(pairwise(line), pairwise(moved), strict=True):
            along = outline.unit((b[0] - a[0], b[1] - a[1]))
            for r in (p, q):
                assert abs((r[0] - a[0]) * -along[1] + (r[1] - a[1]) * along[0]) == pytest.approx(10.0)


# The rounds.


def test_folds_tell_roots_from_edges_and_uprights() -> None:
    step = whole(Box(40, 10, 40) + Pos(0, 10, 0) * Box(20, 10, 40))
    found = rounds.folds(step)
    assert sum(f.root for f in found) == 2
    assert all(f.turn == pytest.approx(-90.0) for f in found if f.root)
    assert not any(f.upright for f in found if f.root)
    assert any(f.upright and f.turn == pytest.approx(90.0) for f in found)


def test_edges_that_run_smoothly_on_are_one_chain() -> None:
    slot = whole(Box(60, 10, 40) - Cylinder(8, 20, rotation=(90, 0, 0)))
    top = [f for f in rounds.folds(slot) if f.at[1] > 4.9]
    assert sorted(len(c) for c in rounds.chains(top)) == [1, 1, 1, 1, 1]  # four sides and the hole's rim


def test_a_fillet_is_none_where_it_cannot_be() -> None:
    box = whole(Box(40, 10, 40))
    chains = rounds.chains(rounds.folds(box))
    round_ = rounds.fillet(box, [(chains[0], 2.0)])
    assert round_ is not None
    assert box.volume - round_.volume == pytest.approx((4 - math.pi) * chains[0][0].long, rel=1e-6)
    assert rounds.fillet(box, [(chains[0], 30.0)]) is None


def test_an_edge_a_round_has_taken_isnt_mistaken_for_the_one_beside_it() -> None:
    """Two edges 5 mm apart: with the one rounded away, nothing is left of it, not the other."""
    (bar,) = Box(200, 40, 5).solids()
    up = [c for c in rounds.chains(rounds.folds(bar)) if c[0].long > 199]
    one, *others = up
    done = rounds.fillet(bar, [(one, 1.0)])
    assert done is not None
    gone, *stay = rounds.found_again(done, [one, *others])
    assert gone == () and [len(c) for c in stay] == [1, 1, 1]


def test_a_loose_corner_is_found() -> None:
    box = whole(Box(40, 10, 40))
    assert rounds.loose(box) == []
    BRep_Builder().UpdateVertex(TopoDS.Vertex(box.vertices()[0].wrapped), 2.0)
    assert box.is_valid  # OpenCascade doesn't mind
    assert len(rounds.loose(box)) == 1


def test_a_failed_round_is_left_and_said() -> None:
    box = whole(Box(40, 10, 40))
    good, bad = rounds.chains(rounds.folds(box))[:2]
    out, left = rounds.staged(box, "edges", [rounds.Task(good, 2.0), rounds.Task(bad, 500.0)])
    assert out.volume < box.volume
    assert [str(x).split(":")[0] for x in left] == ["edges"]


# The kept castings.


def test_a_stored_solid_is_made_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(stored, "FOLDER", tmp_path / "stored")
    code = tmp_path / "code.py"
    code.write_text("a")
    made: list[int] = []

    def make() -> tuple[Solid, list[str]]:
        made.append(1)
        return whole(Box(1, 2, 3)), ["said"]

    for given in ("x", "x", "y"):
        solid, notes = stored.keep("box", given, [code], make)
        assert solid.volume == pytest.approx(6.0)
        assert notes == ["said"]
    assert len(made) == 2
    code.write_text("b")
    stored.keep("box", "x", [code], make)
    assert len(made) == 3


# The mesh.


def test_a_fold_in_a_mesh_goes_and_nothing_else() -> None:
    at = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    tetrahedron = [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)]
    assert gltf.unfolded(tetrahedron, at) == tetrahedron
    assert gltf.unfolded([*tetrahedron, (1, 2, 0), (0, 2, 1)], at) in (tetrahedron, [*tetrahedron[1:], (0, 2, 1)])
    assert gltf.unfolded([(0, 1, 2), (0, 1, 2)], at) == [(0, 1, 2), (0, 1, 2)]  # the same way up: no fold


def test_a_far_solid_has_no_near_faces() -> None:
    a, b = whole(Box(10, 10, 10)), whole(Pos(30, 0, 0) * Box(10, 10, 10))
    assert nearby(a.wrapped, b.wrapped, 5.0) == []
    assert len(nearby(a.wrapped, b.wrapped, 21.0)) >= 1


def test_a_long_curved_face_is_near_only_where_its_iron_is() -> None:
    """A long thin wall round a corner: its box holds what stands inside the bend, 100 mm clear of it."""
    path = Edge.make_three_point_arc((400, 0, 0), (283, 283, 0), (0, 400, 0))
    wall = Face.extrude(path, (0, 0, 20))
    inside, beside = (whole(Pos(x, x, 10) * Box(10, 10, 10)) for x in (200, 274))
    assert nearby(wall.wrapped, inside.wrapped, 1.0) == []
    assert len(nearby(wall.wrapped, beside.wrapped, 10.0)) == 1


# The plate, its edges sharp.


AWAY = string_path.defaults() | {"counterBearingAt": 35.0}  # off the defaults, so it isn't rounded


@pytest.fixture(scope="module")
def sharp() -> tuple[plate.Inputs, Solid]:
    i = plate.inputs(AWAY)
    return i, plate.solid(i)


def test_only_the_defaults_are_rounded() -> None:
    v = string_path.defaults()
    assert plate.inputs(v).rounded
    for name, value in (("counterBearingAt", 30.0), ("frontLength", 115.0), ("bridgeHeight", 25.0)):
        assert not plate.inputs(v | {name: value}).rounded


def test_the_named_faces_are_there(sharp: tuple[plate.Inputs, Solid]) -> None:
    i, solid = sharp
    names = {plate_faces.feature(f, i) for f in solid.faces()}
    assert {"counter-bearing", "agraffe seat", "hitch rail top", "web underside", "flange back", "capo edge"} <= names


def test_the_plates_checks_pass_and_find_a_plugged_hole(sharp: tuple[plate.Inputs, Solid]) -> None:
    i, solid = sharp

    def said(s: Solid) -> list[str]:
        return plate_check.problems(AWAY, own(s, lambda f: plate_faces.feature(f, i)))

    assert said(solid) == []
    x, z = i.hitch_pins[1]
    plug = whole(Pos(x, i.at.hitch_top - 3.0, z) * Cylinder(1.5, 6.0, rotation=(90, 0, 0)))
    assert any("hitch pin" in p for p in said(whole(solid + plug)))
