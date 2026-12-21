"""The poses and the check that posed parts ride rigidly on their bodies (model/poses.py)."""

from dataclasses import replace

from model import poses, section
from model.shapes import Path, Poly, translated


def test_same_compares_numbers_to_the_tolerance() -> None:
    a = Poly(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), "maple")
    assert poses.same(a, translated(a, 1e-9))
    assert not poses.same(a, translated(a, 1e-3))
    p = Path("M 0.0,0.0 L 1.0,0.0 L 0.0,1.0 Z", "maple")
    assert poses.same(p, Path("M 0.0000,0.0000 L 1.0000,0.0000 L 0.0000,1.0000 Z", "maple"))
    assert not poses.same(p, Path("M 0.0,0.0 L 1.0,0.0 L 0.0,1.1 Z", "maple"))
    assert not poses.same(p, Path("M 0.0,0.0 L 1.0,0.0 Q 0.0,1.0 Z", "maple"))


def test_a_pose_moves_parts_rigidly() -> None:
    rest = {p.id: p for p in section.PARTS}
    values = {section.KEY_DEPTH: 5.0}
    assert poses.rigid_problems(rest, section.parts(values), values) == []


def test_a_part_bent_out_of_its_bodys_move_is_found() -> None:
    rest = {p.id: p for p in section.PARTS}
    values = {section.KEY_DEPTH: 5.0}
    posed = [replace(p, shapes=tuple(translated(s, 0.01) for s in p.shapes)) if p.id == "28" else p
             for p in section.parts(values)]  # fmt: skip
    found = poses.rigid_problems(rest, posed, values)
    assert len(found) == 1
    assert "28" in found[0]


def test_every_pose_parameter_is_a_key_the_parts_take() -> None:
    keys = {p.key for p in poses.POSE_PARAMS}
    assert keys == {section.KEY_DEPTH, section.SUSTAIN_DEPTH, section.SOSTENUTO_DEPTH, section.SOFT_DEPTH,
                    section.LID_POSE}  # fmt: skip
    assert len(poses.poses()) > 100
