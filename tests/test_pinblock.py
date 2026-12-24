"""Middle C's tuning pins (part 64) and the pinblock (71) as CAD solids: they measure as designed, a wrong one is
found, each string's end lies in its pin's eye, and a block left too thin or too short is refused."""

import math
import re
from dataclasses import replace
from pathlib import Path

import pytest
from build123d import GeomType

from cad import overlaps, pinblock, pinblock_check, string, tuning_pin
from cad import plate as cad_plate
from cad.solids import faces_of, own
from model import plate, report, section, string_path, wire_path


@pytest.fixture(scope="module")
def built() -> pinblock_check.Built:
    return pinblock_check.build(section.defaults())


def test_the_pins_and_the_block_measure_as_designed(built: pinblock_check.Built) -> None:
    assert pinblock_check.problems(section.defaults(), built) == []


@pytest.mark.parametrize(("field", "by", "says"), [
    ("r", 0.05, "radius"),
    ("length", 0.5, "length"),
    ("flats", 0.5, "eye below its top"),
    ("taper", 0.01, "lean"),
    ("crown", 1.0, "crown's radius"),
    ("shoulder", -0.1, "shoulder's radius"),
    ("nose", 0.5, "nose's length"),
    ("tip", 0.2, "nose's slope"),
    ("tip_round", 0.1, "nose's round's radius"),
    ("eye", 0.05, "eye's radius"),
    ("thread", 1.0, "thread's end"),
])  # fmt: skip
def test_a_wrong_pin_is_found(built: pinblock_check.Built, field: str, by: float, says: str) -> None:
    v = section.defaults()
    i = tuning_pin.inputs(v)
    wrong = tuning_pin.bodies(replace(i, **{field: getattr(i, field) + by}))
    found = pinblock_check.problems(v, replace(built, pins=wrong))
    assert any(says in p for p in found), found


@pytest.mark.parametrize(("change", "says"), [
    ({"r": 3.6}, "hole 0's radius"),
    ({"bottom": 822.0}, "the thickness"),
    ({"top": 861.0}, "the top"),
])  # fmt: skip
def test_a_wrong_block_is_found(built: pinblock_check.Built, change: dict[str, float], says: str) -> None:
    v = section.defaults()
    i = replace(pinblock.inputs(v), **change)  # type: ignore[arg-type]  # each field changed is a float
    found = pinblock_check.problems(v, replace(built, block=own(pinblock.solid(i), lambda f: pinblock.feature(f, i))))
    assert any(says in p for p in found), found


def test_a_hole_too_shallow_for_its_pin_is_found(built: pinblock_check.Built) -> None:
    v = section.defaults()
    i = pinblock.inputs(v)
    h = i.holes[1]
    x, y, z = h.floor
    up = (x + h.axis[0], y + h.axis[1], z + h.axis[2])
    i = replace(i, holes=(i.holes[0], replace(h, floor=up), i.holes[2]))
    found = pinblock_check.problems(v, replace(built, block=own(pinblock.solid(i), lambda f: pinblock.feature(f, i))))
    assert any("pin 1 and the pinblock don't share a face" in p for p in found), found


@pytest.mark.parametrize("change", [{}, {"wireDiameter": 0.8}, {"wireDiameter": 1.3}, {"coilHeight": 10.0}])
def test_each_strings_end_lies_in_its_pins_eye(change: dict[str, float]) -> None:
    """It goes in at the eye's mouth and stops BECKET_SHORT inside the pin's far side, touching no wall."""
    v = section.defaults() | change
    for pin, body, path in zip(wire_path.tuning_pins(v), tuning_pin.build(v), wire_path.wire_paths(v), strict=True):
        tip = path.segments[0].at(0)
        assert math.dist(tip, pin.eye) == pytest.approx(string_path.TUNING_PIN / 2 - wire_path.BECKET_SHORT)
        wire = string.swept(path.segments[:2], v["wireDiameter"] / 2, "the becket")
        assert wire.distance_to(body.solid) > 0.01


def test_the_end_is_rounded_before_the_flats_are_cut() -> None:
    """The owner's design (2026-12-23): the whole end rounded, then four flats cut from it and nothing blended after, so
    a piece of the shoulder is left between each two flats, on a strip of the round pin 0.84 mm wide."""
    i = tuning_pin.inputs(section.defaults())
    shape = tuning_pin.shape(i)
    kinds = {f.geom_type for f in faces_of(shape)}
    assert kinds == {GeomType.PLANE, GeomType.CYLINDER, GeomType.CONE, GeomType.SPHERE, GeomType.TORUS}
    named = [(tuning_pin.feature(f, i), f) for f in faces_of(shape)]
    (crown,) = (f for name, f in named if name == "crown")
    (side,) = (f for name, f in named if name == "side, smooth")
    pieces = [f for name, f in named if name == "shoulder"]
    assert len(pieces) == 4
    for piece in pieces:
        for other in (crown, side):
            (e,) = (e for e in piece.edges() if any(e.is_same(o) for o in other.edges()))
            assert piece.normal_at(e @ 0.5).dot(other.normal_at(e @ 0.5)) == pytest.approx(1.0, abs=1e-6)
            if other is side:
                assert e.length == pytest.approx(0.84, abs=0.01)


def test_the_eye_joins_two_opposite_flats_where_they_start() -> None:
    i = tuning_pin.inputs(section.defaults())
    shape = tuning_pin.shape(i)
    faces = {tuning_pin.feature(f, i): f for f in faces_of(shape)}
    for name in ("flat, mouth", "flat, back"):
        assert faces["eye"].distance_to(faces[name]) == pytest.approx(0.0, abs=1e-7)
    for name in ("flat, bass", "flat, treble"):
        assert faces["eye"].distance_to(faces[name]) > 1.0
    assert faces["flat, mouth"].center().X > 0 > faces["flat, back"].center().X


@pytest.mark.parametrize(("change", "where"), [
    ({"agraffeHeight": 12.0, "bore": 48.0}, "under"),
    ({"strikePoint": 70.0}, "behind"),
    ({"frontLength": 140.0}, "in front of"),
])  # fmt: skip
def test_a_block_that_leaves_a_pin_too_little_wood_is_refused(change: dict[str, float], where: str) -> None:
    with pytest.raises(ValueError, match=f"wood {where} the tuning pins"):
        pinblock.inputs(section.defaults() | change)


def test_the_block_stops_in_front_of_the_slanting_web() -> None:
    """At the longest strikePoint the hammer's flange lets the block back into the web, whose bank slants: at its bass
    end it comes down nearest the front. The block's own check and the plate's shape there."""
    v = section.defaults() | {"strikePoint": 120.0}
    rear = string_path.pinblock_rear(v)
    web = string_path.web_section(string_path.bank(v))
    down = max(x for x, y in web.pts if y == string_path.PINBLOCK_TOP) + plate.WEB_SLANT * plate.SPAN[0]
    assert rear == pytest.approx(down - plate.MIN_BLOCK_ROOM)
    assert rear < string_path.geometry(v).pivot[0] - string_path.FLANGE_FRONT - string_path.PLATE_CLEAR
    assert pinblock.inputs(v).x == (plate.FRONT + plate.FLANGE, rear)
    assert plate.problems(string_path.frame_at(v)) == []
    assert pinblock_check.problems(v, pinblock_check.build(v)) == []
    iron, block = cad_plate.web(cad_plate.inputs(v))[0], pinblock.solid(pinblock.inputs(v))
    assert overlaps.measure(iron, block).volume < 1e-3


def test_the_blocks_bass_end_stays_inside_the_lip() -> None:
    v = section.defaults()
    block = pinblock.solid(pinblock.inputs(v))
    lip = plate.lip_line(string_path.pinblock_rear(v))
    inside = [p.Z - plate.along(lip, p.X) for p in block.vertices() if p.Z < 0]
    assert min(inside) == pytest.approx(plate.BLOCK_IN)


def test_the_report_refuses_a_block_too_short_for_its_pins() -> None:
    v = section.defaults() | {"agraffeHeight": 12.0, "bore": 52.0, "strikePoint": 75.0}
    with pytest.raises(ValueError, match="wood behind the tuning pins"):
        report.rows(v)


@pytest.mark.parametrize(("script", "says", "want"), [
    ("p71_pinblock.py", r"^PLIES = (\d+)", string_path.PLIES),
    ("p64_tuning_pin.py", r"^TILT = math\.radians\(([\d.]+)\)", string_path.TUNING_PIN_TILT),
])  # fmt: skip
def test_the_dressing_repeats_the_models_numbers(script: str, says: str, want: float) -> None:
    """Blender's scripts don't import model/, so the two they repeat are held to it here."""
    text = (Path(__file__).parents[1] / "blender" / "cad_parts" / script).read_text(encoding="utf-8")
    found = re.search(says, text, re.MULTILINE)
    assert found and float(found[1]) == want
