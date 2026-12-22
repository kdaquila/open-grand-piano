"""The moving hammer's six parts (46 to 48B) as solids (cad/hammer.py) and their measures (cad/hammer_check.py)."""

import math
from collections import Counter
from dataclasses import replace

import pytest

from cad import artifacts, gltf, hammer, hammer_check
from cad.hammer import BUSHING, FELT, HEAD, KNUCKLE, PIN, SHANK
from model import section, string_path


def test_the_parts_are_solids_with_every_face_named() -> None:
    built = hammer_check.build(string_path.defaults())
    names = {n: Counter(f for b in bodies for f in b.faces) for n, bodies in built.parts.items()}
    assert {n: len(bodies) for n, bodies in built.parts.items()} == {
        SHANK: 1, BUSHING: 2, KNUCKLE: 1, HEAD: 1, PIN: 1, FELT: 1}  # fmt: skip
    for side in ("bass", "treble"):
        for name in (f"slot {side}", f"bushing hole {side}", f"fork end {side}", f"shoulder {side}"):
            assert names[SHANK][name] == 1, name
    assert names[SHANK]["slot floor"] == names[SHANK]["tenon end"] == 1
    assert names[BUSHING] == {"bore": 2, "outside": 2, "inner end": 2, "outer end": 2}
    assert names[KNUCKLE] == {"side, seated": 1, "side, free": 1, "bass end": 2, "treble end": 2}
    assert names[PIN] == {"side": 1, "bass end": 1, "treble end": 1}
    assert names[HEAD]["end round"] == names[HEAD]["tail"] == names[FELT]["crown"] == names[FELT]["inside round"] == 1


def test_the_hinge_adds_up_across() -> None:
    """The numbers #433's flange is built from: the tongue stands clear in the slot, the pin runs the shank's width."""
    assert pytest.approx(string_path.SHANK_WIDTH) == 2 * string_path.FORK_ARM + string_path.FORK_SLOT
    assert pytest.approx(string_path.FORK_SLOT) == string_path.TONGUE + 2 * string_path.TONGUE_CLEAR
    assert string_path.CENTRE_PIN < string_path.BUSHING


def test_the_hammer_measures_as_designed() -> None:
    v = string_path.defaults()
    assert hammer_check.problems(v, hammer_check.build(v)) == []


@pytest.mark.parametrize(("field", "by", "part", "says"), [
    ("slot", 2.0, SHANK, "slot floor"),
    ("gap", 0.1, SHANK, "slot"),
    ("bushing", 0.05, SHANK, "bushing"),
    ("pin", 0.05, BUSHING, "bore"),
    ("knuckle", 0.05, KNUCKLE, "part 47"),
    ("round", -0.2, HEAD, "edge round"),
    ("mortise", 0.1, HEAD, "mortise"),
    ("felt", 0.1, FELT, "crown"),
    ("angle", 0.001, HEAD, "part 48"),
])  # fmt: skip
def test_a_part_built_wrong_is_found(field: str, by: float, part: str, says: str) -> None:
    v = string_path.defaults()
    right = hammer_check.build(v)
    wrong = replace(right.inputs, **{field: getattr(right.inputs, field) + by})
    built = replace(right, parts=right.parts | {part: hammer.bodies(part, wrong)})
    found = hammer_check.problems(v, built)
    assert any(says in p for p in found), found


def test_the_wood_under_the_mortise_is_never_thinner_than_its_round() -> None:
    v = string_path.defaults() | {"headLength": 51.0}
    with pytest.raises(ValueError, match="under the hammer shank's mortise"):
        string_path.hammer_profile(v)


def test_no_triangle_is_without_area() -> None:
    """The head's rounded corners are balls' eighths, whose poles OpenCascade gives a triangle with no area."""
    (part,) = [p for p in artifacts.PARTS if p.number == HEAD]
    for _, body in part.bodies():
        mesh = gltf.tessellate(body.solid, body.faces, artifacts.LINEAR, math.radians(10))
        for t in mesh.triangles:
            assert len({mesh.positions[k] for k in t}) == 3


@pytest.mark.parametrize("number", hammer.NUMBERS)
def test_a_part_is_built_at_the_values_given(number: str) -> None:
    """Not at the defaults: its key and its solids follow the model's values (cad/artifacts.py's Part)."""
    (part,) = [p for p in artifacts.PARTS if p.number == number]
    d = section.defaults()
    lower = d | {"bore": d["bore"] + 1.0}  # the centre pin lower under the string
    assert part.key(lower) != part.key(d)
    at, there = (part.build(v)[0].solid.center() for v in (d, lower))
    assert (at - there).length > 0.01
