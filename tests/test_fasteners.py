"""The plate's bolts, screws and support dowels (parts 74, 75, 75A, 75B and 76) as CAD solids: one in every boss, each
measuring as designed and sitting on its iron, a wrong one found; and the holes the wood under the plate needs."""

from collections import Counter
from dataclasses import replace

import pytest
from build123d import Vector

from cad import fastener_check, fasteners
from cad.solids import Body
from model import case, frame, plate, section, string_path


@pytest.fixture(scope="module")
def built() -> fastener_check.Built:
    return fastener_check.build(section.defaults())


def test_every_boss_has_one_and_every_one_fits(built: fastener_check.Built) -> None:
    assert fastener_check.problems(section.defaults(), built) == []


def test_there_is_one_fastener_in_every_boss() -> None:
    at = string_path.frame_at(section.defaults())
    bolts = [f.boss for n in (frame.NOSE, frame.RIM, frame.FRONT_EDGE, frame.WEB) for f in frame.fasteners(n, at)]
    assert sorted(bolts) == sorted(b.name for b in plate.bosses(at))
    assert len(bolts) == sum(fasteners.COUNTS.values()) - fasteners.COUNTS[frame.DOWEL] == 32


@pytest.mark.parametrize(("number", "change", "says"), [
    (frame.RIM, {"r": 4.1}, "radius"),
    (frame.RIM, {"high": 6.0}, "head's top"),
    (frame.RIM, {"flats": 14.0}, "across the flats"),
    (frame.NOSE, {"over": 9.0}, "its end over its seat"),
    (frame.NOSE, {"tip": (1.5, 1.0)}, "flat end's radius"),
    (frame.FRONT_EDGE, {"tip": (1.0, 4.0)}, "end's cone, high"),
    (frame.WEB, {"flats": 10.0}, "head's diameter"),
    (frame.WEB, {"slot": (2.0, 1.0)}, "slot's floor"),
    (frame.DOWEL, {"bore": 5.0}, "bore's radius"),
    (frame.DOWEL, {"slope": 0.0}, "top's slope"),
])  # fmt: skip
def test_a_wrong_one_is_found(built: fastener_check.Built, number: str, change: dict[str, object], says: str) -> None:
    v = section.defaults()
    wrong = fasteners.bodies(replace(fasteners.inputs(number, v), **change))  # type: ignore[arg-type]
    found = with_these(built, number, wrong)
    assert any(says in p for p in found), found


def test_one_standing_off_its_seat_or_sunk_in_it_is_found(built: fastener_check.Built) -> None:
    i = fasteners.inputs(frame.FRONT_EDGE, section.defaults())
    for by in (0.1, -0.1):
        moved = tuple(replace(f, seat=f.seat + by, end=f.end + by) for f in i.each)
        found = with_these(built, frame.FRONT_EDGE, fasteners.bodies(replace(i, each=moved)))
        assert sum("doesn't sit right on the plate" in p for p in found) == len(i.each), found


def with_these(built: fastener_check.Built, number: str, bodies: list[Body]) -> list[str]:
    """What the check says with a part's solids swapped for these."""
    iron = {id(new): built.iron[id(old)] for new, old in zip(bodies, built.each[number], strict=True)}
    return fastener_check.problems(
        section.defaults(), replace(built, each=built.each | {number: bodies}, iron=built.iron | iron)
    )


def test_the_bolts_are_blunt_and_only_the_web_screws_pointed(built: fastener_check.Built) -> None:
    for number, bodies in built.each.items():
        for body in bodies:
            assert ("point" in body.faces) == (number == frame.WEB)
            assert ("end chamfer" in body.faces) == (number in (frame.NOSE, frame.RIM, frame.FRONT_EDGE))


def test_every_fastener_is_the_right_way_up(built: fastener_check.Built) -> None:
    for number in (frame.NOSE, frame.RIM, frame.FRONT_EDGE, frame.WEB):
        for body in built.each[number]:
            box = body.solid.bounding_box()
            assert body.solid.center().Y > box.center().Y  # its head or nut is the heavy end
            assert body.solid.is_inside(Vector(box.center().X, box.min.Y + 0.5, box.center().Z))


def test_the_wood_under_the_plate_has_a_hole_for_each() -> None:
    at = string_path.frame_at(section.defaults())
    holes = frame.wood_holes(at)
    assert Counter((h.host, h.by) for h in holes) == {
        ("71", frame.FRONT_EDGE): 6, ("71", frame.WEB): 11, ("81", frame.NOSE): 3, ("81", frame.DOWEL): 12,
        ("100A", frame.DOWEL): 12, ("100A", frame.RIM): 12, ("101", frame.NOSE): 3,
    }  # fmt: skip
    assert all(h.top > h.floor for h in holes)
    # A bolt's hole goes on down from the floor of its dowel's.
    floors = {h.boss: h.floor for h in holes if (h.host, h.by) == ("100A", frame.DOWEL)}
    assert all(h.top == floors[h.boss] for h in holes if (h.host, h.by) == ("100A", frame.RIM))
    # The inner rim and the beams, both down to the case's foot, keep wood under the bolts
    # (the holes are in the plate's frame, the case's foot in the key bed's).
    lift = section.lifts(section.defaults())[frame.NOSE]
    assert min(h.floor for h in holes if h.host in ("100A", "101")) + lift > case.FOOT + 5
