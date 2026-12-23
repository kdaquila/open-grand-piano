"""What the hammer hangs from (cad/hinge.py: parts 40, 43, 44, 44A, 44B and 45) and its measures
(cad/hinge_check.py)."""

from dataclasses import replace

import pytest

from cad import artifacts, hinge, hinge_check
from cad.hammer import box, cut
from cad.hinge import DROP, FIXED, FLANGE, PIN, RAIL, REST, SCREW
from cad.solids import own
from model import section, string_path


@pytest.fixture(scope="module")
def built() -> hinge_check.Built:
    return hinge_check.build(section.defaults())


def test_every_face_is_named_once_but_what_a_slot_splits(built: hinge_check.Built) -> None:
    names = {n: [f for b in bodies for f in b.faces] for n, bodies in built.parts.items()}
    foot_and_body = ["bass side", "treble side", "foot front", "foot seat", "top", "underside", "relief", "relief end"]
    tongue = [f"tongue {x}" for x in ("top", "bass", "treble", "underside", "round")]
    holes = ["pin hole", "screw hole", "screw recess", "recess floor", "drop screw hole"]
    assert sorted(names[FLANGE]) == sorted([*foot_and_body, "shoulder", "shoulder", *tongue, *holes])
    for n in (PIN, RAIL):
        assert len(names[n]) == len(set(names[n]))
    slot = ["slot front", "slot rear", "slot floor"]
    want = [*slot, "end", "in the rail", "in the flange", "under the head", "head side", "head top", "head top"]
    assert sorted(names[SCREW]) == sorted(want)
    assert sorted(names[DROP]) == sorted(
        [*slot, "tip", "below the flange", "in the flange", "above the flange", "top", "top"])  # fmt: skip


def test_the_hinge_measures_as_designed(built: hinge_check.Built) -> None:
    assert hinge_check.problems(section.defaults(), built) == []


def test_the_pinblock_gives_way_to_the_flange() -> None:
    """The flange is the same wherever its pin stands; the pinblock's underside goes up to keep its room."""
    d = string_path.defaults()
    for c, planed in (({}, False), ({"bore": 52.0}, True), ({"agraffeHeight": 12.0}, True)):
        at, bottom = string_path.flange(d | c), string_path.pinblock_bottom(d | c)
        assert at.top - at.pivot[1] == pytest.approx(string_path.TONGUE_HALF)
        assert at.pivot[1] - at.seat == pytest.approx(string_path.RAIL_TOP)
        if planed:
            assert bottom - at.top == pytest.approx(string_path.PLATE_CLEAR)
        else:
            assert bottom - at.top > string_path.PLATE_CLEAR
            assert string_path.PINBLOCK_TOP - bottom == pytest.approx(string_path.PINBLOCK)
        assert string_path.tuning_pin_end(d | c) >= string_path.MIN_UNDER_PIN


def test_a_pinblock_the_tuning_pin_would_come_through_is_refused() -> None:
    d = string_path.defaults() | {"agraffeHeight": 12.0}
    assert string_path.tuning_pin_end(d) > string_path.MIN_UNDER_PIN
    with pytest.raises(ValueError, match="tuning pin"):
        string_path.pinblock_bottom(d | {"bore": 52.5})


def test_a_step_in_the_flanges_top_is_found(built: hinge_check.Built) -> None:
    v = section.defaults()
    i = hinge.inputs(v)
    lower = box(i.at.front - 1, i.at.rail_rear, i.at.top - 2, i.at.top + 1, i.wide)
    stepped = own(cut(hinge.flange(i), lower, "a step"), lambda f: hinge.flange_feature(f, i))
    found = hinge_check.problems(v, replace(built, parts=built.parts | {FLANGE: [stepped]}))
    assert any("level top's front end" in p for p in found), found


@pytest.mark.parametrize(("part", "field", "by", "says"), [
    (FLANGE, "tongue", 0.1, "tongue bass"),
    (FLANGE, "tongue_half", 0.2, "tongue round"),
    (FLANGE, "pin", 0.05, "pin hole"),
    (FLANGE, "recess", 0.2, "screw recess"),
    (FLANGE, "drop_x", 1.0, "drop screw hole"),
    (FLANGE, "drop", -0.1, "drop screw hole"),
    (PIN, "wide", -0.2, "bass end"),
    (PIN, "slot", 0.1, "bare"),
    (SCREW, "head", 0.1, "head side"),
    (SCREW, "screw", 0.1, "in the rail"),
    (RAIL, "screw", -0.1, "screw hole"),
])  # fmt: skip
def test_a_part_built_wrong_is_found(built: hinge_check.Built, part: str, field: str, by: float, says: str) -> None:
    v = section.defaults()
    i = hinge.inputs(v)
    wrong = hinge.bodies(part, replace(i, **{field: getattr(i, field) + by}))
    found = hinge_check.problems(v, replace(built, parts=built.parts | {part: wrong}))
    assert any(says in p for p in found), found


def test_a_wrong_regulation_is_found(built: hinge_check.Built) -> None:
    v = section.defaults()
    d, r = hinge.drop_inputs(v), hinge.rest_inputs(v)
    drop = hinge.drop_bodies(replace(d, tip=d.tip + 0.1))
    found = hinge_check.problems(v, replace(built, parts=built.parts | {DROP: drop}))
    assert len(found) == 1 and "tip" in found[0]
    rest = hinge.rest_bodies(replace(r, felt=replace(r.felt, y=r.felt.y + 0.1)))
    found = hinge_check.problems(v, replace(built, parts=built.parts | {REST: rest}))
    assert any("under the shank at rest" in p for p in found)
    assert any("share a face" in p for p in found)


@pytest.mark.parametrize("number", [*FIXED, DROP, REST])
def test_a_part_is_built_at_the_values_given(number: str) -> None:
    (part,) = [p for p in artifacts.PARTS if p.number == number]
    d = section.defaults()
    lower = d | {"bore": 55.0}
    assert part.key(lower) != part.key(d)
    assert part.build(lower)[0].solid.bounding_box().max.Y < part.build(d)[0].solid.bounding_box().max.Y
