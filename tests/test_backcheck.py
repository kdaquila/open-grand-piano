"""The backcheck and its wire (parts 22 and 23, #432): the regulation measured on the solids, the wire's straight
line, and that the check notices a solid out of its place."""

import math
from dataclasses import replace
from itertools import combinations

import pytest

from cad import artifacts, backcheck, check
from cad.posing import Frame, moves_trsf, placed
from cad.solids import faces_of
from model import action, mechanism, section, string_path


def values(**ends: float) -> dict[str, float]:
    return string_path.defaults() | ends


def test_the_tail_is_3_mm_from_the_catching_faces_plane_at_let_off_and_a_little_more_from_its_round() -> None:
    rig = section.posed_rig({})[0]
    p = action.pose_with(rig, rig.escape - 1e-6, False)
    key = moves_trsf(mechanism.body_moves(rig, p)["key"])
    cover = placed(backcheck.leather(backcheck.inputs(values())), key)
    face = action.backcheck(rig).leather[0]
    (x0, y0), (x1, y1) = face.a, face.b
    tx, ty = action.backcheck(rig).tail
    assert ((tx - x0) * (y1 - y0) - (ty - y0) * (x1 - x0)) / -math.dist((x0, y0), (x1, y1)) == pytest.approx(3.0)
    assert action.let_off_gap() == pytest.approx(3.422, abs=1e-3)
    assert check.head_solid(rig, p.swing).distance_to(cover) == pytest.approx(action.let_off_gap(), abs=1e-5)


def test_the_layers_are_the_profiles_shapes_and_meet_without_overlapping() -> None:
    i = backcheck.inputs(values())
    solids = [backcheck.leather(i), backcheck.cushion(i), backcheck.block(i)]
    width = i.band[1] - i.band[0]
    for outline, solid in zip((i.leather, i.felt, i.wood), solids, strict=True):
        pts = [p for s in outline for p in s.chords(200)]
        twice = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1], strict=True))
        side = next(f for f in faces_of(solid) if width / 2 - 1e-6 < f.center().Z)
        assert abs(twice) / 2 == pytest.approx(side.area, abs=1e-3)
    for a, b in combinations(solids, 2):
        assert a.distance_to(b) == pytest.approx(0.0, abs=1e-9)
        assert sum(s.volume for s in a.intersect(b) or []) == pytest.approx(0.0, abs=1e-6)


def test_the_leather_is_one_even_strip_over_a_cushion_that_ends_bluntly() -> None:
    """The strip's middle line, up the face, over the top and down the back, times its thickness and width is its
    volume; and the cushion runs from the round top past where the tail lands."""
    i = backcheck.inputs(values())
    r, axis = action.backcheck_round()
    long = axis + action.BACKCHECK_BELOW + math.pi * (r - action.BACKCHECK_LEATHER / 2) + action.BACKCHECK_WRAP
    assert 42.0 < long < 44.0  # what a strip of leather would be cut to
    width = i.band[1] - i.band[0]
    assert backcheck.leather(i).volume == pytest.approx(long * action.BACKCHECK_LEATHER * width)
    assert action.cushion_thickness(-action.BACKCHECK_FELT_DOWN) == pytest.approx(1.5)
    assert action.cushion_thickness(axis) == pytest.approx(2.5)


def shifted(o: action.Outline, dx: float) -> action.Outline:
    """An outline moved dx along the key."""
    return tuple(replace(s, a=(s.a[0] + dx, s.a[1]), b=(s.b[0] + dx, s.b[1]), mid=s.mid and (s.mid[0] + dx, s.mid[1]))
                 for s in o)  # fmt: skip


def test_the_check_notices_a_layer_out_of_place(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each layer moved 0.1 mm along the key, the others left: it cuts into its neighbours, and is out of its place."""
    i = backcheck.inputs(values())
    cases = [
        (replace(i, leather=shifted(i.leather, 0.1)), "the leather's overlap with the block"),
        (replace(i, felt=shifted(i.felt, 0.1)), "the cushion's front behind the catching face"),
        (replace(i, wood=shifted(i.wood, 0.1)), "the block's back behind the catching face"),
    ]
    for wrong, want in cases:
        monkeypatch.setattr(backcheck, "inputs", lambda v, wrong=wrong: wrong)
        assert any(want in p for p in check.backcheck_problems(values(), ""))


def test_the_hammer_is_caught_five_eighths_of_an_inch_under_the_string() -> None:
    """On the solids: falling from the string with the key at its dip, the head is off the covering until its crown is
    15.9 mm down, and there its tail touches it."""
    rig = section.posed_rig({})[0]
    caught = action.caught(rig)
    assert action.crown_gap(rig, caught.swing) == pytest.approx(15.9, abs=1e-6)
    cover = placed(backcheck.leather(backcheck.inputs(values())), moves_trsf(mechanism.body_moves(rig, caught)["key"]))

    def gap(fallen: float) -> float:
        return float(check.head_solid(rig, action.swing_at_gap(rig, fallen)).distance_to(cover))

    assert gap(15.9) == pytest.approx(0.0, abs=1e-5)
    gaps = [gap(d) for d in (0.0, 3.0, 8.0, 12.0, 15.0)]
    assert gaps == sorted(gaps, reverse=True) and gaps[-1] > 0.05


@pytest.mark.parametrize("ends", [{}, {"strikePoint": 50.0}, {"strikePoint": 120.0}, {"keyboard": 65.0}])
def test_the_wire_is_straight_from_the_key_into_the_block(ends: dict[str, float]) -> None:
    b = action.backcheck(section.posed_rig(ends)[0])
    low, foot, entry, end = b.path[0].at(0), b.path[1].at(0), b.path[2].at(0), b.path[2].at(1)
    assert math.dist(low, foot) + math.dist(foot, entry) + math.dist(entry, end) == pytest.approx(math.dist(low, end))
    assert foot[1] == pytest.approx(action.key_top(foot[0]))
    assert math.dist(low, foot) == pytest.approx(action.BACKCHECK_IN_KEY)
    assert math.dist(entry, end) * math.cos(math.radians(action.BACKCHECK_TILT)) == pytest.approx(14.0)
    # Its end stands BACKCHECK_LINE back from the catching face.
    (x0, y0), (x1, y1) = b.leather[0].a, b.leather[0].b
    off = ((end[0] - x0) * (y1 - y0) - (end[1] - y0) * (x1 - x0)) / math.dist((x0, y0), (x1, y1))
    assert off == pytest.approx(action.BACKCHECK_LINE)


def test_the_check_notices_a_backcheck_out_of_place(monkeypatch: pytest.MonkeyPatch) -> None:
    i = backcheck.inputs(values())
    assert check.backcheck_problems(values(), "") == []
    nearer, further = (replace(i, leather=shifted(i.leather, dx)) for dx in (-0.2, 0.2))
    monkeypatch.setattr(backcheck, "inputs", lambda v: nearer)
    assert any("at let-off" in p for p in check.backcheck_problems(values(), ""))
    monkeypatch.setattr(backcheck, "inputs", lambda v: further)
    assert any("in check from the catching face" in p for p in check.backcheck_problems(values(), ""))
    monkeypatch.undo()
    monkeypatch.setattr(action, "BACKCHECK_UNDER", 9.0)  # the wire comes nearer than that in the press
    assert any("the wire from the hammer head" in p for p in check.backcheck_problems(values(), ""))


def test_the_wire_stands_in_the_key_until_the_strike_point_is_too_far_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """Up to KEY_REACHES its hole has its wood behind it; at the range's end the wire's foot is off the key's tail,
    which the check leaves to #434."""
    monkeypatch.setattr(check, "KEY_REACHES", 120.0)
    assert check.backcheck_problems(values(strikePoint=105.0), "") == []
    assert any(
        "the wood behind the wire in the key" in p for p in check.backcheck_problems(values(strikePoint=120.0), "")
    )


def test_each_solid_has_its_own_material_and_the_assembly_lifts_each_part_with_its_anchor() -> None:
    parts = {p.number: p for p in artifacts.PARTS}
    assert parts["22"].solid_materials() == ["felt_red", "maple", "leather"]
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
