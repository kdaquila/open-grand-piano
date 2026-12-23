"""The backcheck and its wire (parts 22 and 23, #432): the regulation measured on the solids, the bends' radius where
there's room and where there isn't, and that the check notices a solid out of its place."""

import math
from dataclasses import replace

import pytest

from cad import agraffe, artifacts, backcheck, check
from cad.posing import Frame, moves_trsf, placed
from cad.solids import faces_of
from model import action, mechanism, section, string_path, wire_path


def values(**ends: float) -> dict[str, float]:
    return string_path.defaults() | ends


def test_the_tail_is_3_mm_from_the_catching_faces_plane_at_let_off_and_a_little_more_from_its_round() -> None:
    rig = section.posed_rig({})[0]
    p = action.pose_with(rig, rig.escape - 1e-6, False)
    key = moves_trsf(mechanism.body_moves(rig, p)["key"])
    cover = placed(backcheck.cover(backcheck.inputs(values())), key)
    (x0, y0), (x1, y1), *_ = action.backcheck(rig).cover
    tx, ty = action.backcheck(rig).tail
    assert ((tx - x0) * (y1 - y0) - (ty - y0) * (x1 - x0)) / -math.dist((x0, y0), (x1, y1)) == pytest.approx(3.0)
    assert action.let_off_gap() == pytest.approx(3.385, abs=1e-3)
    assert check.head_solid(rig, p.swing).distance_to(cover) == pytest.approx(action.let_off_gap(), abs=1e-5)


def test_the_tops_edges_are_rounded_and_the_joint_stays_flat() -> None:
    i = backcheck.inputs(values())
    cover = {backcheck.cover_feature(f, i): f for f in faces_of(backcheck.cover(i))}
    block = {backcheck.block_feature(f, i): f for f in faces_of(backcheck.block(i))}
    assert agraffe.radius(cover["top round"]) == pytest.approx(2.0)
    assert agraffe.radius(block["top round"]) == pytest.approx(3.0)
    width = i.band[1] - i.band[0]
    assert cover["top"].area / width == pytest.approx(0.5)  # the leather's flat, up to the joint
    assert block["top"].area / width == pytest.approx(4.5)
    assert cover["glued face"].area == pytest.approx(block["glued face"].area) == pytest.approx(24.0 * width)
    # The profile the model keeps is the same shape, its rounds in chords.
    for poly, solid in zip(action.backcheck_shapes(action.backcheck(section.posed_rig({})[0]))[:2],
                           (cover, block), strict=True):  # fmt: skip
        pts = poly.pts
        twice = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1], strict=True))
        assert abs(twice) / 2 == pytest.approx(solid["treble side"].area, abs=0.05)
    left = replace(i, front_round=1.0)
    assert left.key() != i.key()


def test_the_check_notices_another_round(monkeypatch: pytest.MonkeyPatch) -> None:
    sharper = replace(backcheck.inputs(values()), front_round=1.0)
    monkeypatch.setattr(backcheck, "inputs", lambda v: sharper)
    found = check.backcheck_problems(values(), "")
    assert any("covering's top round's radius" in p for p in found)
    assert any("covering from the hammer's tail at let-off" in p for p in found)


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
    further = replace(i, cover=((x0 + 0.2, y0), (x1 + 0.2, y1), back[0], back[1]))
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
