"""Middle C's strings (part 62): their paths as data (model/wire_path.py) and their solids (cad/string.py)."""

import itertools
import math

import pytest
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from cad import artifacts, overlaps, string
from model import string_path, wire_path
from model.wire_path import Bend, Run, Wind

ENDS = [{}, {"wireDiameter": 0.8}, {"wireDiameter": 1.3}, {"bridgePinSpacing": 24.0}, {"sideBearing": 15.0},
        {"rearLength": 110.0}, {"downbearing": 2.5}]  # fmt: skip


@pytest.mark.parametrize("setting", ENDS, ids=str)
def test_the_path_runs_smooth_from_coil_to_twist(setting: dict[str, float]) -> None:
    v = string_path.defaults() | setting
    for path in wire_path.wire_paths(v):
        step, kink = wire_path.joints(path.segments)
        assert step < 1e-9
        assert kink < 1e-9
        assert path.segments[0].name == "becket"
        assert path.segments[-1].name == "twist"


def test_the_coil_and_the_twist_wind_their_turns() -> None:
    path = wire_path.wire_path(string_path.defaults(), 1)

    def turns(name: str) -> float:
        return sum(s.angle for s in path.named(name) if isinstance(s, Wind)) / (2 * math.pi)

    assert turns("coil") == pytest.approx(string_path.COIL_TURNS)
    assert turns("twist") == pytest.approx(string_path.TWIST_TURNS)


@pytest.mark.parametrize("k", range(3))
def test_the_twist_winds_round_the_standing_wire(k: int) -> None:
    """A true helix: every point of the tail stands the same distance from the standing wire's own line."""
    v = string_path.defaults()
    path = wire_path.wire_path(v, k)
    (inside,) = path.named("inside the twist")
    a, d = inside.at(0.0), inside.along(0.0)
    want = (string_path.TWIST_ACROSS - 1) * v["wireDiameter"] / 2
    for s in path.named("twist"):
        for j in range(21):
            off = wire_path.cross(wire_path.sub(s.at(j / 20), a), d)
            assert math.hypot(*off) == pytest.approx(want, abs=1e-9)


def test_the_bends_at_the_supports_have_their_lengths() -> None:
    v = string_path.defaults()
    path = wire_path.wire_path(v, 1)
    lengths = {s.name: s.length for s in path.segments if isinstance(s, Bend)}
    natural = wire_path.natural_bend(v["wireDiameter"])
    assert natural == pytest.approx(7.40, abs=0.01)
    assert lengths["counter-bearing bend"] == pytest.approx(natural)
    assert lengths["agraffe bend"] == pytest.approx(natural)
    assert lengths["front pin bend"] == lengths["rear pin bend"] == pytest.approx(wire_path.PIN_BEND)
    (speaking,) = path.named("speaking length")
    assert isinstance(speaking, Run)
    # Between the agraffe's bend and the front pin's: the speaking length less half of each, near enough.
    assert speaking.length == pytest.approx(v["speakingLength"] - (natural + wire_path.PIN_BEND) / 2, abs=0.5)


def test_the_strings_are_three_solids_bass_first_with_named_faces() -> None:
    (part,) = [p for p in artifacts.PARTS if p.number == "62"]
    named = part.bodies()
    assert [n for n, _ in named] == ["62 String [0]", "62 String [1]", "62 String [2]"]
    for (_, body), path in zip(named, wire_path.wire_paths(string_path.defaults()), strict=True):
        assert body.copy is None
        assert set(body.faces) == {"becket end", "twist end"} | {s.name for s in path.segments}
        area = math.pi * (string_path.defaults()["wireDiameter"] / 2) ** 2
        assert body.solid.volume == pytest.approx(area * path.length, rel=1e-3)


def test_the_distance_face_by_face_is_the_whole_solids() -> None:
    """overlaps.distance, which leaves out the faces too far to matter, equals OpenCascade's over the two solids."""
    a, b = (string.solid(string.inputs(string_path.defaults()), k) for k in (0, 1))
    whole = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    assert overlaps.distance(a, b) == pytest.approx(whole.Value(), abs=1e-6)
    assert overlaps.distance(a, b, enough=0.1) == 0.1  # they're further apart than that


@pytest.mark.parametrize("wire", [0.8, 1.006, 1.3])
def test_a_notes_pins_stand_in_one_column_and_its_strings_run_down_their_treble_side(wire: float) -> None:
    """The owner's call (2026-12-23): the farthest pin is the treble string's, so no string crosses another's pin."""
    front = string_path.defaults()["frontLength"]
    for n in (-1, 0, 1):
        places = [string_path.pin_place(3 * n + k, front) for k in range(3)]
        for near, far in itertools.pairwise(places):
            assert far.front - near.front == pytest.approx(string_path.PIN_PITCH)
            assert far.z - near.z == pytest.approx(string_path.PIN_LEAN)
        for k, own in enumerate(places):
            hole = string_path.hole(3 * n + k)
            for j in range(k):  # the nearer pins, which this string runs past
                x = places[j].front
                z = hole + (own.z - hole) * x / own.front
                assert z - string_path.pin_z(3 * n + j, front, wire) > string_path.TUNING_PIN / 2 + 1.5 * wire
    across = [string_path.pin_place(3 * n, front).front for n in (0, 1, 2)]
    assert across[1] - across[0] == across[1] - across[2] == string_path.PIN_PITCH / 2


@pytest.mark.parametrize("change", [{}, {"frontLength": 121.0}, {"frontLength": 126.0}, {"wireDiameter": 1.3}])
def test_the_gaps_within_a_column_are_equal(change: dict[str, float]) -> None:
    """The owner's call (2026-12-23): one pitch for every note's column, in the layout and between the pins as built
    (their eyes follow the coils, which moves them a few thousandths of a millimetre)."""
    v = string_path.defaults() | change
    for n in range(-4, 5):
        a, b, c = (string_path.pin_place(3 * n + k, v["frontLength"]).front for k in range(3))
        assert b - a == pytest.approx(string_path.PIN_PITCH)
        assert c - b == pytest.approx(b - a)
    near, middle, far = (p.eye for p in wire_path.tuning_pins(v))
    assert math.dist(middle, far) == pytest.approx(math.dist(near, middle), abs=0.01)


def test_the_pin_field_is_six_even_rows_round_its_middle() -> None:
    front = string_path.defaults()["frontLength"]
    rows = sorted({round(string_path.pin_place(s, front).front, 9) for s in range(-6, 9)})
    assert len(rows) == 6
    assert sum(rows) / 6 == pytest.approx(front)
    assert {round(b - a, 9) for a, b in itertools.pairwise(rows)} == {string_path.PIN_PITCH / 2}
