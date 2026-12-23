"""The backcheck and its wire (parts 22 and 23, #432): the regulation measured on the solids, the bends' radius where
there's room and where there isn't, and that the check notices a solid out of its place."""

import math
from dataclasses import replace

import pytest

from cad import artifacts, backcheck, check
from cad.posing import Frame, moves_trsf, placed
from model import action, mechanism, section, string_path, wire_path


def values(**ends: float) -> dict[str, float]:
    return string_path.defaults() | ends


def test_the_catching_face_stands_3_mm_behind_the_tail_at_let_off() -> None:
    rig = section.posed_rig({})[0]
    p = action.pose_with(rig, rig.escape - 1e-6, False)
    key = moves_trsf(mechanism.body_moves(rig, p)["key"])
    cover = placed(backcheck.cover(backcheck.inputs(values())), key)
    assert check.head_solid(rig, p.swing).distance_to(cover) == pytest.approx(3.0, abs=1e-5)


def test_the_hammer_is_caught_five_eighths_of_an_inch_under_the_string() -> None:
    """On the solids: falling from the string with the key at its dip, the head is off the covering until its crown is
    15.9 mm down, and there its tail touches it."""
    rig = section.posed_rig({})[0]
    caught = action.caught(rig)
    assert action.crown_gap(rig, caught.swing) == pytest.approx(15.9, abs=1e-6)
    cover = placed(backcheck.cover(backcheck.inputs(values())), moves_trsf(mechanism.body_moves(rig, caught)["key"]))

    def gap(fallen: float) -> float:
        return float(check.head_solid(rig, action.swing_at_gap(rig, fallen)).distance_to(cover))

    assert gap(15.9) == pytest.approx(0.0, abs=1e-5)
    gaps = [gap(d) for d in (0.0, 3.0, 8.0, 12.0, 15.0)]
    assert gaps == sorted(gaps, reverse=True) and gaps[-1] > 0.05


def test_the_bends_are_5_mm_and_shrink_only_where_theres_no_room() -> None:
    assert action.backcheck(section.posed_rig({})[0]).bends == (5.0, 5.0)
    first, second = action.backcheck(section.posed_rig({"strikePoint": 50.0})[0]).bends
    assert first == 5.0 and 3.2 < second < 3.4


@pytest.mark.parametrize("ends", [{}, {"strikePoint": 50.0}, {"strikePoint": 120.0}, {"keyboard": 65.0}])
def test_the_wires_path_is_smooth_and_ends_in_the_key_and_the_block(ends: dict[str, float]) -> None:
    b = action.backcheck(section.posed_rig(ends)[0])
    step, kink = wire_path.joints(b.path)
    assert step < 1e-9 and kink < 1e-6
    foot, end = b.path[0].at(0), b.path[-1].at(1)
    assert foot[0] == action.BACKCHECK_FOOT
    assert action.key_top(foot[0]) - foot[1] == pytest.approx(action.BACKCHECK_IN_KEY)
    # In the middle of the maple: as far from its glued face as from its back.
    (gx, gy), _, _, (rx, ry) = b.block
    nx, ny = (rx - gx) / math.dist((gx, gy), (rx, ry)), (ry - gy) / math.dist((gx, gy), (rx, ry))
    assert (end[0] - gx) * nx + (end[1] - gy) * ny == pytest.approx(
        (action.BACKCHECK_THICK - action.BACKCHECK_COVER) / 2
    )


def test_the_check_notices_a_backcheck_out_of_place(monkeypatch: pytest.MonkeyPatch) -> None:
    i = backcheck.inputs(values())
    assert check.backcheck_problems(values(), "") == []

    (x0, y0), (x1, y1), *back = i.cover
    nearer = replace(i, cover=((x0 - 0.5, y0), (x1 - 0.5, y1), back[0], back[1]))  # its catching face alone
    monkeypatch.setattr(backcheck, "inputs", lambda v: nearer)
    assert any("at let-off" in p for p in check.backcheck_problems(values(), ""))
    further = replace(i, cover=((x0 + 0.5, y0), (x1 + 0.5, y1), back[0], back[1]))
    monkeypatch.setattr(backcheck, "inputs", lambda v: further)
    assert any("in check from the catching face" in p for p in check.backcheck_problems(values(), ""))
    # The head stands over the wire's run with the strike point far back (at the defaults, 7 mm in front of it).
    monkeypatch.undo()
    far = values(strikePoint=120.0)
    stout = replace(backcheck.inputs(far), r=1.9)
    monkeypatch.setattr(backcheck, "inputs", lambda v: stout)
    assert any("the wire from the hammer head" in p for p in check.backcheck_problems(far, ""))


def test_each_solid_has_its_own_material_and_the_assembly_lifts_each_part_with_its_anchor() -> None:
    parts = {p.number: p for p in artifacts.PARTS}
    assert parts["22"].solid_materials() == ["leather", "maple"]
    assert parts["62"].solid_materials() == ["steel"] * 3
    with pytest.raises(ValueError, match="2 materials for 1 solids"):
        replace(parts["23"], materials=("steel", "maple")).solid_materials()
    assert artifacts.lift_of("22") == 0.0  # the keyboard stands where it's drawn
    assert artifacts.lift_of("62") == pytest.approx(-23.2)  # the plate, 188.3 above the key bed, drawn at 211.5
    assert artifacts.lift_of("T1") == 0.0


def test_the_overlap_check_the_scene_and_the_exports_lift_a_part_alike() -> None:
    at_rest = Frame(section.defaults())
    for part in artifacts.PARTS:
        t = at_rest.stand(part.number).TranslationPart()
        assert (t.X(), t.Y(), t.Z()) == pytest.approx((0.0, artifacts.lift_of(part.number), 0.0))
    raised = section.lifts(section.defaults() | {"keyboard": 65.0})
    assert raised["22"] == raised["23"] > 0.0
