"""The moving hammer's eight parts (46 to 48B) as solids (cad/hammer.py) and their measures (cad/hammer_check.py)."""

import math
from collections import Counter
from dataclasses import replace
from itertools import pairwise

import pytest

from cad import artifacts, gltf, hammer, hammer_check
from cad.hammer import BUSHING, CORE, COVERING, FELT, HEAD, PIN, SHANK, STRIP
from model import hammer_shape, section, string_path


def test_the_parts_are_solids_with_every_face_named() -> None:
    built = hammer_check.build(string_path.defaults())
    names = {n: Counter(f for b in bodies for f in b.faces) for n, bodies in built.parts.items()}
    assert {n: len(bodies) for n, bodies in built.parts.items()} == {
        SHANK: 1, BUSHING: 2, CORE: 1, COVERING: 1, STRIP: 1, HEAD: 1, PIN: 1, FELT: 1}  # fmt: skip
    for side in ("bass", "treble"):
        for name in (
            f"slot {side}",
            f"bushing hole {side}",
            f"fork end {side}",
            f"yoke {side} side",
            f"shank {side} side",
        ):
            assert names[SHANK][name] == 1, name
    assert names[SHANK]["slot floor"] == names[SHANK]["shoulder"] == names[SHANK]["tenon end"] == 1
    assert names[BUSHING] == {"bore": 2, "outside": 2, "inner end": 2, "outer end": 2}
    assert names[STRIP] == dict.fromkeys(("top", "foot", "front", "rear", "bass end", "treble end"), 1)
    assert set(names[CORE]) == {"side", "slot front", "slot rear", "slot floor", "bass end", "treble end"}
    assert set(names[COVERING]) == {"side", "inside", "slot front", "slot rear", "bass end", "treble end"}
    assert names[PIN] == {"side": 1, "bass end": 1, "treble end": 1}
    v = string_path.defaults()
    assert {s.name for s in string_path.hammer_core(v).outline()} <= set(names[HEAD])
    assert {s.name for s in string_path.hammer_felt(v)} <= set(names[FELT])


@pytest.mark.parametrize("key", ["bore", "shankThickness", "headLength", "coreThickness", "feltWidth", "feltHeight"])
def test_the_outlines_close_at_every_end(key: str) -> None:
    (prm,) = [p for p in string_path.PARAMS if p.key == key]
    for value in (prm.lo, prm.value, prm.hi):
        v = string_path.defaults() | {key: value}
        for outline in (string_path.hammer_core(v).outline(), string_path.hammer_felt(v)):
            for a, b in zip(outline, (*outline[1:], outline[0]), strict=True):
                assert math.dist(a.at(1), b.at(0)) < 1e-9, (a.name, b.name)
            pts = hammer_shape.samples(outline, 200)[:-1]
            shoelace = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(pts, (*pts[1:], pts[0]), strict=True)) / 2
            assert hammer_shape.area(outline) == pytest.approx(abs(shoelace), rel=1e-4)


def test_the_felt_is_the_owners_profile() -> None:
    """The owner's drawing's points, its two sides evened out, scaled to the felt's width and height."""
    v = string_path.defaults()
    outside = hammer_shape.felt_outside(v["bore"], v["feltWidth"], v["feltHeight"])
    pts = hammer_shape.samples(outside, 400)
    assert max(x for x, _ in pts) == pytest.approx(14.0) == -min(x for x, _ in pts)
    assert max(n for _, n in pts) == pytest.approx(54.0)
    assert outside[0].at(0) == pytest.approx((14 * 12.5 / 28.75, 13.0))  # its foot, half as wide as drawn
    assert outside[0].at(1) == pytest.approx((14.0, 54 - 41 * 35.5 / 107.75))  # its widest


def radius(c: hammer_shape.Cubic, t: float) -> float:
    """A cubic's signed radius: positive where it turns to the left."""
    (ax, ay), (bx, by), (cx, cy) = [(q[0] - p[0], q[1] - p[1]) for p, q in pairwise(c.p)]
    s = 1 - t
    dx, dy = (3 * (s * s * a + 2 * s * t * b + t * t * k) for a, b, k in ((ax, bx, cx), (ay, by, cy)))
    ex, ey = (6 * (s * (b - a) + t * (k - b)) for a, b, k in ((ax, bx, cx), (ay, by, cy)))
    turn = dx * ey - dy * ex
    return math.hypot(dx, dy) ** 3 / turn if turn else math.inf


@pytest.mark.parametrize("width", [22, 28, 30])
@pytest.mark.parametrize("height", [36, 41, 43])
def test_the_crown_is_tight_smooth_and_convex(width: float, height: float) -> None:
    """The owner's 11 to 14 mm at the top (2026-12-22), with no kink, hollow or flat where it meets the sides."""
    outside = hammer_shape.felt_outside(54.0, width, height)
    flank, crown, *_ = outside
    assert isinstance(flank, hammer_shape.Cubic)
    assert isinstance(crown, hammer_shape.Cubic)
    assert radius(crown, 1) == pytest.approx(hammer_shape.FELT_CROWN)
    assert 11 <= hammer_shape.FELT_CROWN <= 14
    assert flank.p[2][0] == flank.p[3][0] == crown.p[0][0] == crown.p[1][0]  # upright where they meet
    assert all(0 < radius(crown, k / 50) < 30 for k in range(51))
    assert all(radius(flank, k / 50) > 0 for k in range(1, 51))
    if (width, height) == (28, 41):
        assert all(12.49 < radius(crown, k / 50) < 15.1 for k in range(51))


def test_a_blunt_crown_is_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """The outline itself gone blunt, so the solids still lie on it: only the crown's radius tells."""
    tight = hammer_shape.felt_outside

    def blunt(bore: float, width: float, height: float) -> hammer_shape.Outline:
        flank, crown, *_ = tight(bore, width, height)
        assert isinstance(crown, hammer_shape.Cubic)
        a, b, c, d = crown.p
        rear = flank, replace(crown, p=(a, b, (c[0] * 1.3, c[1]), d))
        return *rear, *hammer_shape.mirrored(rear, "rear", "front")

    monkeypatch.setattr(hammer_shape, "felt_outside", blunt)
    v = string_path.defaults()
    found = hammer_check.problems(v, hammer_check.build(v))
    assert sum("radius at the top" in p for p in found) == 2, found


def test_the_owners_proportions() -> None:
    v = string_path.defaults()
    core = string_path.hammer_core(v)
    assert v["hammerDistance"] / v["shankThickness"] == pytest.approx(24, rel=0.01)
    assert v["bore"] - core.tip == pytest.approx(9.5)  # the felt over the core's half-round end
    assert core.under_felt()[1] == hammer_shape.Arc("tip round", (0.0, core.tip - 2.75), 2.75, 0.0, math.pi)


def test_the_hinge_adds_up_across() -> None:
    """The numbers #433's flange is built from: the tongue stands clear in the slot, the pin runs the yoke's width."""
    assert pytest.approx(string_path.YOKE_WIDTH) == 2 * string_path.FORK_ARM + string_path.FORK_SLOT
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
    ("covering", 0.05, COVERING, "part 47B"),
    ("knuckle_core", 0.05, CORE, "part 47A"),
    ("strip", 0.1, STRIP, "part 47C"),
    ("strip_deep", 0.3, SHANK, "strip groove"),
    ("round", -0.2, SHANK, "edge round"),
    ("yoke", 0.2, SHANK, "yoke"),
    ("tenon_step", 0.1, HEAD, "bore"),
    ("felt_width", 0.1, FELT, "part 48A"),
    ("felt_height", 0.1, FELT, "part 48A"),
    ("angle", 0.001, HEAD, "part 48"),
])  # fmt: skip
def test_a_part_built_wrong_is_found(field: str, by: float, part: str, says: str) -> None:
    v = string_path.defaults()
    right = hammer_check.build(v)
    wrong = replace(right.inputs, **{field: getattr(right.inputs, field) + by})
    built = replace(right, parts=right.parts | {part: hammer.bodies(part, wrong)})
    found = hammer_check.problems(v, built)
    assert any(says in p for p in found), found


@pytest.mark.parametrize(("change", "says"), [
    ({"bore": 51.0}, "shoulder"), ({"feltHeight": 44.0}, "shoulder")])  # fmt: skip
def test_a_head_with_no_room_is_refused(change: dict[str, float], says: str) -> None:
    with pytest.raises(ValueError, match=says):
        string_path.hammer_core(string_path.defaults() | change)


@pytest.mark.parametrize("number", hammer.NUMBERS)
def test_no_triangle_is_without_area(number: str) -> None:
    (part,) = [p for p in artifacts.PARTS if p.number == number]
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
