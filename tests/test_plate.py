"""The whole plate (model/plate.py): its checks find what they should, and its sums agree with ones done another way."""

import math
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise

import pytest

from cad.drawing import plan
from model import case, plate, shell, string_path, validate
from model.placement import PLATE_TAIL, TAIL_CLEAR
from model.shapes import Point


@pytest.fixture(scope="module")
def at() -> plate.FrameAt:
    return string_path.frame_at(string_path.defaults())


def moved(monkeypatch: pytest.MonkeyPatch, where: plate.FrameAt, name: str, changes: dict[str, object]) -> list[str]:
    """What the check says with one boss changed."""
    every = plate.bosses(where)
    assert any(b.name == name for b in every)
    changed = tuple(replace(b, **changes) if b.name == name else b for b in every)  # type: ignore[arg-type]
    monkeypatch.setattr(plate, "bosses", lambda _: changed)
    return [p for p in plate.boss_problems(where) if name in p]


def test_every_check_passes_at_the_defaults(at: plate.FrameAt) -> None:
    assert plate.problems(at) == []
    assert validate.plate_clearance_problems() == []


def test_the_families(at: plate.FrameAt) -> None:
    count = {f: sum(b.family == f for b in plate.bosses(at)) for f in plate.FAMILIES}
    assert count == {plate.FRONT_EDGE: 6, plate.ON_STRUTS: 3, plate.ON_RIM: 12, plate.ON_WEB: 11}


@pytest.mark.parametrize(
    ("name", "changes", "says"),
    [
        ("front edge 5", {"hole": 14.0}, "mm of iron round its hole"),
        ("front edge 5", {"pad": 16.0}, "too small for its head"),
        ("front edge 5", {"hole": 7.0}, "no wider than its bolt"),
        ("front edge 5", {"at": (248.0, 517.0)}, "from the front flange"),
        ("front edge 5", {"at": (253.7, 503.0)}, "from the second treble strut's rib"),
        ("front edge 5", {"end": 826.0}, "above the pinblock's bottom"),
        ("web 5", {"at": (306.0, -46.0)}, "from a tuning pin's coil"),
        ("web 5", {"at": (332.0, -46.0)}, "of wood beside its bolt"),
        ("web 5", {"at": (462.0, -46.0)}, "out of the casting"),
        ("web 8", {"at": (253.7, 230.0)}, "into 'front edge 4'"),
        ("middle strut's foot", {"at": (1505.0, -61.2)}, "from a soundboard rib"),
        ("bass struts' crossing", {"at": (1800.0, -450.0)}, "out of the casting"),
        ("bass struts' crossing", {"seat": 870.0}, "weaker at its hole"),
        ("rim flange 6", {"at": (1737.6, 196.0)}, "its dowel needing"),
        ("front edge 5", {"at": (253.7, 493.5)}, "stands in the second treble strut's rib"),
    ],
)
def test_a_misplaced_boss_is_found(
    monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt, name: str, changes: dict[str, object], says: str
) -> None:
    found = moved(monkeypatch, at, name, changes)
    if says.startswith("into"):  # the first of the two is the one named
        assert any(says.removeprefix("into ") in p or "into 'web 8'" in p for p in plate.boss_problems(at))
    else:
        assert any(says in p for p in found), found


def test_nose_bolts_stand_on_their_struts() -> None:
    crossing, middle, treble = (p for _, p in plate.NOSE_AT)
    for (x, z), strut in ((crossing, 0), (crossing, 1), (middle, 2), (treble, 3)):
        assert z == pytest.approx(plate.STRUTS[strut].z(x), abs=0.1)


def test_every_nose_bolt_lands_in_the_middle_of_a_beam(at: plate.FrameAt) -> None:
    """Three beams aim at the bolts, so each bolt has half a beam's width of wood either side; and none is let off."""
    assert plate.beam_problems(at) == []
    noses = [b for b in plate.bosses(at) if b.family == plate.ON_STRUTS]
    assert len(noses) == 3
    for b in noses:
        assert plate.beam_wood(b) == pytest.approx(case.WIDTH / 2, abs=0.1)


@pytest.mark.parametrize(("beam", "bolt"), [(0, "bass struts' crossing"), (2, "middle strut's foot"),
                                            (4, "first treble strut's foot")])  # fmt: skip
def test_a_bolt_that_misses_its_beam_is_found(
    monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt, beam: int, bolt: str
) -> None:
    """Take a bolt's beam away, or turn it until the bolt is too near its side, and the plate's checks fail."""
    whole = case.LAYOUT
    monkeypatch.setattr(case, "LAYOUT", (*whole[:beam], *whole[beam + 1 :]))
    assert [p for p in plate.problems(at) if bolt in p and "of wood beside its bolt" in p]
    start, (x, z) = whole[beam]
    turned = (start, (x, z + case.WIDTH / 2 - 1.0))
    monkeypatch.setattr(case, "LAYOUT", (*whole[:beam], turned, *whole[beam + 1 :]))
    assert [p for p in plate.problems(at) if bolt in p and "of wood beside its bolt" in p]


def test_the_beams_stand_apart_with_steinways_volume(monkeypatch: pytest.MonkeyPatch) -> None:
    assert validate.beam_problems() == []
    first, second, *rest = case.LAYOUT
    monkeypatch.setattr(case, "LAYOUT", (first, (first[0] + 60.0, second[1]), *rest))  # overlapping at the front
    assert "beams 1 and 2, counted from the bass, run into each other" in validate.beam_problems()
    monkeypatch.setattr(case, "LAYOUT", (first, (second[0], (2000.0, 170.0)), *rest))  # crossing further back
    assert "beams 2 and 3, counted from the bass, run into each other" in validate.beam_problems()
    monkeypatch.setattr(case, "LAYOUT", (first, second, *rest))
    monkeypatch.setattr(case, "WIDTH", 76.0)
    assert any("of the volume of Steinway's" in p for p in validate.beam_problems())


def test_a_slimmer_strut_buckles(monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt) -> None:
    """The bass strut as a plain 11 by 55 mm bar has almost no margin, and the check says so."""
    bass = replace(plate.STRUTS[0], section=plate.Section(11.0, 16.0, 11.0, 55.0))
    monkeypatch.setattr(plate, "STRUTS", (bass, *plate.STRUTS[1:]))
    assert plate.buckling(at)[0].margin == pytest.approx(0.044, abs=0.002)
    assert any("bass strut has a margin" in p for p in plate.problems(at))


def test_the_crossing_strut_carries_its_own_share(at: plate.FrameAt) -> None:
    """It's sized for the strings nearest it, not a third of them, and leans on the bass strut, which gives: held as if
    by a rigid one, its margin would read too well."""
    strut, found = plate.STRUTS[1], plate.buckling(at)[1]
    assert found.strut.load == plate.CROSS_LOAD >= found.share
    assert plate.bass_spring() == pytest.approx(614, abs=2)
    assert found.margin == pytest.approx(1.66, abs=0.01)
    assert plate.carried(strut, at, 1e12) / plate.CROSS_LOAD == pytest.approx(2.27, abs=0.01)


def test_a_low_strut_is_found(monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt) -> None:
    low = replace(plate.STRUTS[2], level=((0.0, -1.0, 49.0),))
    monkeypatch.setattr(plate, "STRUTS", (*plate.STRUTS[:2], low, *plate.STRUTS[3:]))
    assert any("middle strut is -1.0 mm over the bridge pins" in p for p in plate.problems(at))


def test_the_treble_struts_pass_through_a_notch_in_the_bridge(
    monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt
) -> None:
    """As deep as the design allows, level with the others on top; any deeper is found."""
    assert [plate.bridge_notch(s, at) for s in plate.STRUTS] == pytest.approx([0, 0, 0, 11.0, 11.0])
    for s in plate.STRUTS[3:]:
        lo, hi = plate.strut_heights(s, at, s.joints[-1] - 1.0)
        assert (hi - lo, hi) == pytest.approx((s.section.depth, plate.frame_top(at)))
    low = replace(plate.STRUTS[4], level=((0.0, -14.0, 53.0),))
    monkeypatch.setattr(plate, "STRUTS", (*plate.STRUTS[:4], low))
    assert any("second treble strut needs a notch 13.0 mm deep in the bridge" in p for p in plate.problems(at))


def test_a_struts_section_by_strips() -> None:
    """The section's area and second moments against sums over thin strips."""
    s, n = plate.LONG, 20000
    dy = s.depth / n
    strips = [((i + 0.5) * dy, s.foot if (i + 0.5) * dy < s.foot_thick else s.rib) for i in range(n)]
    area = sum(w * dy for _, w in strips)
    mid = sum(y * w * dy for y, w in strips) / area
    assert s.area == pytest.approx(area, rel=1e-6)
    assert s.sideways == pytest.approx(sum(w**3 * dy / 12 for _, w in strips), rel=1e-6)
    assert s.vertical == pytest.approx(sum((y - mid) ** 2 * w * dy for y, w in strips), rel=1e-6)


def test_the_strings_load_is_all_shared_out() -> None:
    """The struts' shares and what the side wall takes make up the strings' whole load."""
    last = plate.STRUTS[4]
    edge = (last.z(plate.at_bar(last)) + plate.SPAN[1] - plate.SIDE_WIDE / 2) / 2
    wall = plate.STRING_LOAD * (shell.KEYS_BASS + shell.KEYBOARD - edge) / shell.KEYBOARD
    assert sum(plate.shares()) + wall == pytest.approx(plate.STRING_LOAD)


def test_mass_of_a_plain_box(monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt) -> None:
    """The mass sum on one box with a hole in it, its overlap with itself counted once."""

    def square(x: float, side: float) -> tuple[Point, ...]:
        h = side / 2
        return ((x - h, -h), (x + h, -h), (x + h, h), (x - h, h))

    middle = plate.FRONT + 500.0
    nothing = plate.Solid(square(-100.0, 1.0), plate.flat(0.0), plate.flat(0.0))
    box = plate.Solid(square(middle, 400.0), plate.flat(0.0), plate.flat(10.0))
    half = plate.Solid(square(middle, 400.0), plate.flat(5.0), plate.flat(12.0))
    monkeypatch.setattr(plate, "slabs", lambda _: plate.Slabs(*[nothing] * 5))
    monkeypatch.setattr(plate, "solids", lambda _: [box, half])
    monkeypatch.setattr(plate, "openings", lambda: [square(middle, 100.0)])
    monkeypatch.setattr(plate, "bosses", lambda _: ())
    got = plate.mass.__wrapped__(at)
    assert got == pytest.approx((400.0**2 - 100.0**2) * 12.0 * plate.IRON_DENSITY, rel=1e-9)


def test_mass_settles(monkeypatch: pytest.MonkeyPatch, at: plate.FrameAt) -> None:
    coarse = plate.mass(at)
    monkeypatch.setattr(plate, "MASS_STEP", 2.0)
    assert coarse == pytest.approx(plate.mass.__wrapped__(at), rel=0.01)


def test_the_plate_stays_inside_the_rim(at: plate.FrameAt) -> None:
    rim = shell.inset(shell.RIM)
    ring = [*rim, (0.0, rim[-1][1]), (0.0, rim[0][1])]
    for p in (*plate.web(), *plate.hitch_plate(at)):
        assert plate.margin(p, ring) >= TAIL_CLEAR - 0.6, p
    assert max(x for x, _ in plate.hitch_plate(at)) >= PLATE_TAIL


def test_the_rim_bolts_stand_round_the_edge() -> None:
    bolts = plate.rim_bolts()
    gaps = [math.dist(a, b) for a, b in pairwise(bolts)]
    assert len(bolts) == 12
    assert 200.0 < min(gaps) < max(gaps) < 300.0, gaps
    assert (plate.dowel_x(), 0.0) in bolts


def test_the_plan_marks_every_boss(at: plate.FrameAt) -> None:
    text = "".join(t for t in ET.fromstring(plan.draw()).itertext())
    for family, (_, letter, _) in plan.FAMILY.items():
        n = sum(b.family == family for b in plate.bosses(at))
        assert all(f"{letter}{i + 1}" in text for i in range(n))


def bends(line: Sequence[Point], step: float = 60.0) -> list[float]:
    """How much an outline turns over each `step` mm along it, in degrees, one way positive."""
    out, along, turned = [], 0.0, 0.0
    for a, b, c in zip(line, line[1:], line[2:], strict=False):
        ways = [math.atan2(q[1] - p[1], q[0] - p[0]) for p, q in ((a, b), (b, c))]
        turned += math.degrees(math.remainder(ways[1] - ways[0], math.tau))
        along += math.dist(a, b)
        if along >= step:
            out.append(turned)
            along, turned = 0.0, 0.0
    return out


def test_the_hitch_plates_front_edge_is_one_even_curve(at: plate.FrameAt) -> None:
    """It bends one way all along, never abruptly: no wave, no kink (the owner, on #447's review)."""
    turns = bends(plate.front_edge(at))
    way = 1.0 if sum(turns) > 0 else -1.0
    assert min(way * t for t in turns) > -0.05, turns  # nowhere back the other way
    assert max(way * t for t in turns) < 7.0, turns
    assert max(abs(a - b) for a, b in pairwise(turns)) < 2.5, turns  # its bend grows and shrinks evenly


def test_waves_are_found() -> None:
    wavy = [(10.0 * i, 3.0 * math.sin(i / 3)) for i in range(100)]
    turns = bends(wavy)
    assert min(turns) < -0.05 < 0.05 < max(turns)
