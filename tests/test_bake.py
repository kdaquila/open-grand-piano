"""The bake (model/bake.py): a cage's key, its data, and how the checks fall back without Blender; and,
where the gate's bake ran, the sample cages' applied meshes from Blender passing every applied check with
their landmarks carried through (#302). Where the bake was skipped those last tests are skipped too, and
the gate says its baked checks were SKIPPED."""

import math
from collections.abc import Iterator
from dataclasses import replace

import pytest
from baking import baked

from model import bake, cages, mesh_check
from model.shapes import Bevel, Mesh, SmoothByAngle, Subdivision, mesh_cut

BOX, TUBE = cages.SAMPLES["box"], cages.SAMPLES["tube"]


def bare(mesh: Mesh) -> Mesh:
    """The cage without its attached applied mesh."""
    return replace(mesh, applied=None)


def test_the_key_follows_what_makes_the_applied_mesh() -> None:
    box = bare(BOX)
    assert bake.key(box) == bake.key(replace(box, m="steel", fem=True, smooth=False))
    assert bake.key(box) != bake.key(replace(box, recipe=(Bevel(1.0, 3), Subdivision(2))))
    tube = bare(TUBE)
    assert bake.key(tube) != bake.key(replace(tube, creases=tube.creases[1:]))
    assert bake.key(box) != bake.key(replace(box, bevels=box.bevels[1:]))
    assert bake.key(box) != bake.key(box.moved(lambda p: (p[0] + 1.0, p[1], p[2])))


def test_smooth_by_angle_is_shading_and_not_baked() -> None:
    """It moves no vertex (checked in Blender 5.3): not in the cage's data, so not in its key."""
    tube = bare(TUBE)
    assert any(isinstance(m, SmoothByAngle) for m in tube.recipe)
    assert all(m["kind"] != "smooth by angle" for m in bake.cage_data(tube)["recipe"])
    plain = replace(tube, recipe=tuple(m for m in tube.recipe if not isinstance(m, SmoothByAngle)))
    assert bake.key(plain) == bake.key(tube)
    assert bake.modifier_of(bake.modifier_data(SmoothByAngle(45.0))) == SmoothByAngle(45.0)


def test_a_cage_survives_its_data() -> None:
    for mesh in cages.SAMPLES.values():
        back = bake.cage_of(bake.cage_data(mesh))
        assert bake.key(back) == bake.key(mesh)


@pytest.fixture
def skipped() -> Iterator[None]:
    """The bake as if skipped (no Blender), restored after."""
    saved = dict(bake.state())
    bake._STATE.clear()
    bake._STATE.update(blender=None, why="a test")
    yield
    bake._STATE.clear()
    bake._STATE.update(saved)


@pytest.mark.usefixtures("skipped")
def test_without_the_bake_a_cage_with_no_recipe_stands_for_itself() -> None:
    plain = replace(bare(BOX), recipe=())
    assert bake.surface(plain) is plain
    assert bake.surface(bare(BOX)) is None


def test_the_sample_cages_bake_and_pass_every_applied_check() -> None:
    for mesh in cages.SAMPLES.values():
        applied = baked(mesh)
        assert all(len(f) == 3 for f in applied.faces)
        assert mesh_check.problems(applied) == ()
        assert mesh_cut(applied, 5.0)
        assert len(applied.verts) > 2 * len(mesh.verts)  # really modified


def test_landmarks_come_through_the_bake() -> None:
    """The box's bottom corners, which its bevel leaves alone, stay where the cage has them; the tube's bore rim comes
    back in order, pulled in a little by the subdivision, at its top."""
    box = baked(BOX)
    for p, q in zip(BOX.landmark("bottom"), box.landmark("bottom"), strict=True):
        assert math.dist(p, q) < 1e-5
    tube = baked(TUBE)
    rim = tube.landmark("bore top")
    assert len(rim) == 8
    assert all(math.isclose(p[1], 8.0, abs_tol=1e-5) and 2.5 < math.hypot(p[0], p[2]) < 3.0 for p in rim)
    angles = [math.atan2(-p[2], p[0]) % (2 * math.pi) for p in rim]  # the ring runs from x towards -z
    assert angles == sorted(angles)


def test_a_moved_cage_moves_its_applied_mesh() -> None:
    box = baked(BOX)
    moved = BOX.moved(lambda p: (p[0] + 100.0, p[1], p[2]))
    assert moved.applied is not None
    assert math.isclose(moved.applied.verts[0][0], box.verts[0][0] + 100.0)


def test_landmarks_the_bake_cant_carry_fail() -> None:
    box = bare(BOX)
    assert bake.landmark_problems(box) == []
    long = replace(box, landmarks=(("x" * (bake.NAME_MAX + 1), (0, 1)),))
    assert any("name is over" in p for p in bake.landmark_problems(long))
    twice = replace(box, landmarks=(("twice", (0, 1, 0)),))
    assert any("repeats a vertex" in p for p in bake.landmark_problems(twice))
