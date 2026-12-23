"""The exact overlap and join check on the CAD solids (cad/overlaps.py) and their posing (cad/posing.py), on
test pairs and a test spring: the real parts don't make pairs yet."""

import math
import time
from collections.abc import Callable
from dataclasses import replace

import pytest
from build123d import Box, Circle, Cylinder, Helix, Plane, Pos, Solid, Vector, sweep
from OCP.gp import gp_Pnt, gp_Trsf

from cad import artifacts, overlaps, posing, string
from cad.overlaps import Piece
from cad.posing import Seat, Spring, Vec3
from cad.solids import own
from model import mechanism, poses, section, string_path
from model.joins import CLEARANCE, CONTACT_DEPTH, TOUCH, Join
from model.section_types import Part
from model.shapes import Circle as ModelCircle
from model.shapes import Line, Path, Poly, Rect, Rod, Side, outlines


class Moves:
    """A test's poses: each part (or seat's body, by part number) moved by its own transform."""

    def __init__(self, moved: dict[str, gp_Trsf] | None = None):
        self.moved = moved or {}

    def stand(self, number: str) -> gp_Trsf:
        return self.moved.get(number, gp_Trsf())

    def seat(self, s: Seat) -> Vec3:
        p = gp_Pnt(*s.point).Transformed(self.stand(s.body) if s.body else gp_Trsf())
        return (p.X(), p.Y(), p.Z())


def one(*pieces: Piece, joins: list[Join] | None = None) -> overlaps.Report:
    """The check at rest alone."""
    return overlaps.check(pieces, [("at rest", Moves())], joins or [])


def only(shape: object) -> Solid:
    """A build123d result's one solid."""
    (solid,) = shape.solids()  # type: ignore[attr-defined]
    assert isinstance(solid, Solid)
    return solid


def body(part: str, solid: Solid, k: int | None = None) -> Piece:
    return Piece(part, f"{part} Test{'' if k is None else f' [{k}]'}", solid)


def cube(x: float = 0.0, size: float = 10.0) -> Solid:
    return only(Pos(x, 0, 0) * Box(size, size, size))


# Two boxes: touching, overlapping, apart.


def test_boxes_touching_are_no_overlap() -> None:
    assert one(body("A", cube()), body("B", cube(10.0))).problems == []


def test_boxes_overlapping_that_arent_a_join_fail() -> None:
    found = one(body("A", cube()), body("B", cube(9.9))).problems
    assert found == ["at rest: A Test overlaps B Test (10 mm³, 0.100 mm deep), and they aren't a join"]


def test_boxes_apart_make_no_pair_beyond_the_margin() -> None:
    near = one(body("A", cube()), body("B", cube(10.3)))
    assert near.problems == [] and near.pairs == {("A Test", "B Test")}
    assert one(body("A", cube()), body("B", cube(15.0))).pairs == set()


def test_solids_far_apart_are_measured_no_closer_than_far() -> None:
    """A distance from FAR up says only that: FAR is past every kind's reach, so no join meets by it."""
    assert overlaps.FAR > overlaps.MARGIN
    assert overlaps.measure(cube(), cube(11.05)).distance == pytest.approx(1.05)
    assert overlaps.measure(cube(), cube(13.0)).distance == overlaps.FAR
    # Two solids whose boxes are near and which are 3 mm apart: the join fails, its distance said exactly.
    corner = only(Box(20, 20, 20) - Pos(5, 5, 0) * Box(20, 20, 30))  # an L, its arms 5 mm thick
    within = body("P", only(Pos(3, 3, 0) * Box(10, 10, 20)))
    found = one(within, body("H", corner), joins=INSERTED).problems
    assert len(found) == 1 and "its parts don't meet (3.000 mm apart, more than 1 mm)" in found[0]


def test_a_solid_inside_another_overlaps() -> None:
    found = one(body("A", cube()), body("B", cube(size=2.0))).problems
    assert len(found) == 1 and "B Test (8 mm³" in found[0]


def test_a_contact_join_touches_and_may_overlap_its_depth() -> None:
    joins = [Join("A", "B", "contact", "screwed face to face")]
    assert one(body("A", cube()), body("B", cube(10.0)), joins=joins).problems == []
    assert one(body("A", cube()), body("B", cube(10.0 - CONTACT_DEPTH / 2)), joins=joins).problems == []
    deep = one(body("A", cube()), body("B", cube(9.0)), joins=joins).problems
    assert deep == ["at rest: A Test overlaps B Test (100 mm³, 1.000 mm deep), deeper than join A-B "
                    "(contact, screwed face to face) allows (0.5 mm)"]  # fmt: skip


def test_a_join_whose_parts_dont_meet_fails() -> None:
    joins = [Join("A", "B", "contact", "screwed face to face")]
    found = one(body("A", cube()), body("B", cube(10.5)), joins=joins).problems
    assert found == ["at rest: join A-B (contact, screwed face to face): its parts don't meet (0.500 mm apart, "
                     f"more than {TOUCH:g} mm)"]  # fmt: skip
    far = one(body("A", cube()), body("B", cube(20.0)), joins=joins).problems
    assert far and "more than 1 mm apart" in far[0]


# A pin in a hole.


def host() -> Solid:
    return only(Box(20, 20, 20) - Cylinder(3.0, 30))


def pin(radius: float) -> Solid:
    return only(Cylinder(radius, 30))


INSERTED = [Join("P", "H", "inserted", "the pin through its hole")]


def test_a_pin_with_clearance_is_seated_and_no_overlap() -> None:
    assert one(body("P", pin(2.9)), body("H", host()), joins=INSERTED).problems == []
    assert one(body("P", pin(2.9)), body("H", host())).problems == []  # apart, if not a join


def test_a_pin_too_loose_in_its_hole_isnt_seated() -> None:
    found = one(body("P", pin(3.0 - CLEARANCE - 0.2)), body("H", host()), joins=INSERTED).problems
    assert len(found) == 1 and "its parts don't meet (1.200 mm apart, more than 1 mm)" in found[0]


def test_a_pin_driven_in_with_interference() -> None:
    """A 0.1 mm interference: within an inserted join's depth, a failure if it isn't a join."""
    assert one(body("P", pin(3.1)), body("H", host()), joins=INSERTED).problems == []
    found = one(body("P", pin(3.1)), body("H", host())).problems
    assert found == ["at rest: P Test overlaps H Test (38.3 mm³, 0.101 mm deep), and they aren't a join"]
    deep = one(body("P", pin(3.6)), body("H", host()), joins=INSERTED).problems
    assert len(deep) == 1 and "0.619 mm deep), deeper than join P-H (inserted" in deep[0]


# Two solids of one part.


def test_two_solids_of_one_part_are_a_pair() -> None:
    found = one(body("A", cube(), 0), body("A", cube(9.0), 1)).problems
    assert found == ["at rest: A Test [0] overlaps A Test [1] (100 mm³, 1.000 mm deep), and they aren't a join"]
    joins = [Join("A", "A", "drawn", "on purpose")]
    assert one(body("A", cube(), 0), body("A", cube(9.0), 1), joins=joins).problems == []


# Poses.


def slid(dx: float) -> gp_Trsf:
    return posing.shift(dx=dx)


def test_a_pose_that_moves_a_part_into_another_fails_there() -> None:
    pieces = [body("A", cube()), body("B", cube(12.0))]
    report = overlaps.check(pieces, [("at rest", Moves()), ("pressed", Moves({"B": slid(-3.0)}))], [])
    assert report.problems == ["pressed: A Test overlaps B Test (100 mm³, 1.000 mm deep), and they aren't a join"]
    assert report.poses == 2


def test_two_solids_moved_together_are_measured_once() -> None:
    pieces = [body("A", cube(), 0), body("A", cube(10.0), 1), body("B", cube(40.0))]
    posers = [("at rest", Moves())] + [(f"{d}", Moves({"A": slid(d)})) for d in (1.0, 2.0, 3.0)]
    report = overlaps.check(pieces, posers, [])
    assert report.problems == []
    assert len(report.times[("A Test [0]", "A Test [1]")]) == 1  # at rest, then moved together


def test_the_check_stops_itself_past_its_budget() -> None:
    report = overlaps.check([body("A", cube())], [("at rest", Moves())] * 3, [], budget=-1.0)
    assert report.stopped and report.poses == 0
    assert "budget" in report.problems[0]


# A test spring, rebuilt between its seats.

TURNS = 5
COIL = 4.0  # the coil's radius
WIRE = 0.5  # the wire's
SEAT_Y = 30.0  # the moving seat's height at rest


def coil(a: Vec3, b: Vec3) -> Solid:
    """A helical spring of TURNS turns between two seats, each touching it at its wire's end."""
    va, vb = Vector(*a), Vector(*b)
    axis = (vb - va).normalized()
    length = (vb - va).length
    end = WIRE  # how far the wire's centre stands off each seat: r cos(its slope), solved by iteration
    for _ in range(20):
        slope = math.atan((length - 2 * end) / TURNS / (2 * math.pi * COIL))
        end = WIRE * math.cos(slope)
    path = Helix((length - 2 * end) / TURNS, length - 2 * end, COIL, center=va + axis * end, direction=axis)
    profile = Plane(origin=path @ 0, z_dir=path % 0) * Circle(WIRE)
    return only(sweep(profile, path=path, is_frenet=True))


SPRING = Spring((Seat((COIL, 0.0, 0.0)), Seat((COIL, SEAT_Y, 0.0), body="T2")), coil)
SEATED = [Join("S", "T1", "contact", "the spring on its seat"), Join("S", "T2", "contact", "the spring under its seat")]


def seats() -> list[Piece]:
    lower = only(Pos(COIL, -2.0, 0) * Box(20, 4, 20))
    upper = only(Pos(COIL, SEAT_Y + 2.0, 0) * Box(20, 4, 20))
    return [body("T1", lower), body("T2", upper)]


def test_a_spring_rebuilt_between_its_seats_touches_both_in_every_pose() -> None:
    lifts = (0.0, -4.0, -8.0, 3.0)
    posers = [(f"the seat lifted {d:g} mm", Moves({"T2": posing.shift(dy=d)})) for d in lifts]
    spring = Piece("S", "S Spring", coil(*(Moves().seat(s) for s in SPRING.seats)), SPRING)
    report = overlaps.check([spring, *seats()], posers, SEATED)
    assert report.problems == []
    assert len(report.rebuilds["S Spring"]) == len(lifts)
    print(f"the test spring's rebuilds: {', '.join(f'{t * 1000:.0f} ms' for t in report.rebuilds['S Spring'])}")
    for d in lifts:  # its contacts measured, each touching
        a, b = (Moves({"T2": posing.shift(dy=d)}).seat(s) for s in SPRING.seats)
        solid = coil(a, b)
        lower, upper = seats()
        upper_moved = posing.placed(upper.solid, posing.shift(dy=d))
        assert overlaps.measure(solid, lower.solid).distance <= TOUCH
        assert overlaps.measure(solid, upper_moved).distance <= TOUCH
        assert overlaps.measure(solid, upper_moved).volume <= overlaps.VOLUME


def test_a_spring_moved_rather_than_rebuilt_is_crushed() -> None:
    rigid = Piece("S", "S Spring", coil(*(Moves().seat(s) for s in SPRING.seats)))
    report = overlaps.check([rigid, *seats()], [("at rest", Moves()), ("down", Moves({"T2": posing.shift(dy=-4.0)}))],
                            SEATED)  # fmt: skip
    assert len(report.problems) == 1 and report.problems[0].startswith("down: S Spring overlaps T2 Test")


def test_the_spring_rebuilds_in_reasonable_time() -> None:
    start = time.perf_counter()
    coil((0.0, 0.0, 0.0), (0.0, 25.0, 0.0))
    assert time.perf_counter() - start < 2.0


# The posing transforms against the model's own posed parts.


def points(part: Part, shape: object, lift: float) -> list[Vec3]:
    """A shape's defining points in 3D, comparable point for point after a rigid move."""
    z0 = (getattr(shape, "z", None) or section.band_of(part))[0]
    match shape:
        case Rod(a, b):
            return [(a[0], a[1] + lift, a[2]), (b[0], b[1] + lift, b[2])]
        case Side():
            return [(shape.x0, y + lift, z) for z, y in shape.pts]
        case ModelCircle(cx, cy, _):
            return [(cx, cy + lift, z0)]
        case Rect() | Poly() | Line() | Path():
            return [(x, y + lift, z0) for loop in outlines(shape) for x, y in loop]
    return []


@pytest.mark.parametrize(
    "values",
    [
        {section.KEY_DEPTH: 5.0},
        {section.KEY_DEPTH: 10.0, section.SUSTAIN_DEPTH: 10.0},
        poses.played([{section.SUSTAIN_DEPTH: 1.0}])[0] | {section.SOSTENUTO_DEPTH: 5.0},
        {section.SOFT_DEPTH: 2.5, section.KEY_DEPTH: 10.0},
    ],
)
def test_posing_moves_parts_as_the_model_does(values: dict[str, float]) -> None:
    rest = {p.id: p for p in section.PARTS}
    frame = posing.Frame(values)
    worst, n = 0.0, 0
    for p in section.parts(values):
        if p.id not in mechanism.BODY or p == rest[p.id]:
            continue
        lift = frame.moved[p.anchor]
        t = frame.part(p.id)
        for a, b in zip(rest[p.id].shapes, p.shapes, strict=True):
            for q, r in zip(points(rest[p.id], a, lift), points(p, b, lift), strict=True):
                g = gp_Pnt(*q).Transformed(t)
                worst, n = max(worst, math.dist((g.X(), g.Y(), g.Z()), r)), n + 1
    assert n > 100
    assert worst < 1e-4  # a path's points are written to 4 places (shapes.translated)


def test_the_lid_turns_as_the_mechanism_carries_a_point() -> None:
    frame = posing.Frame({section.LID_POSE: 2.0})
    pt = (1500.0, 1000.0, 300.0)
    for body in ("lid", "flap", "prop"):
        got = gp_Pnt(*pt).Transformed(frame.body(body, "keyboard"))
        want = mechanism.turned_point(body, frame.pose, pt, frame.moved)
        assert math.dist((got.X(), got.Y(), got.Z()), want) < 1e-9


# The test part of several solids (#412's T1): its solids are taken pair by pair, within the part too.


def test_the_test_part_s_solids_are_pieces_named_as_its_bodies() -> None:
    (t1,) = artifacts.TEST_PARTS
    found = overlaps.pieces([t1])
    assert [p.name for p in found] == t1.labels() == [f"T1 Sample [{k}]" for k in range(4)]
    assert {p.part for p in found} == {"T1"}
    assert one(*found).problems == []  # as built, 4 to 5 mm apart: no pair within the margin


def test_two_solids_of_the_test_part_that_overlap_fail() -> None:
    (t1,) = artifacts.TEST_PARTS
    block, pin1, pin2, pin3 = overlaps.pieces([t1])  # [0] the block, [1] to [3] the pins, 8 mm apart
    nearer = replace(pin3, solid=posing.placed(pin3.solid, posing.shift(dz=-6.0)))  # into pin [2]
    report = one(block, pin1, pin2, nearer)
    assert report.pairs == {("T1 Sample [2]", "T1 Sample [3]")}
    assert len(report.problems) == 1
    assert report.problems[0].startswith("at rest: T1 Sample [2] overlaps T1 Sample [3] (")
    assert report.problems[0].endswith("and they aren't a join")


def test_a_wound_wire_just_inside_a_block_is_an_overlap() -> None:
    """OpenCascade's box round a spline surface may be wider than the wire, which mustn't make it look as if some of
    it stood outside the block."""
    wire = string.solid(string.inputs(string_path.defaults()), 1)
    tight = wire.bounding_box()
    size = tight.max - tight.min + Vector(0.02, 0.02, 0.02)
    block = Solid.make_box(size.X, size.Y, size.Z, Plane(tight.min - Vector(0.01, 0.01, 0.01)))
    assert overlaps.measure(wire, block).volume == pytest.approx(wire.volume, rel=1e-3)


# The parameters' ends (#421): the parts built at each setting's values.


def made_of(number: str, solid: Callable[[section.Values], Solid], reads: tuple[str, ...] = ()) -> artifacts.Part:
    """A part of one solid built from the values it reads."""
    return artifacts.Part(number, "Test", "steel", (0.5, 0.5, 0.5, 1.0), lambda v: {k: v[k] for k in reads},
                          lambda v: [own(solid(v), lambda _: "face")])  # fmt: skip


def test_the_check_plays_the_strings_and_the_keyboard_anchor_s_ends() -> None:
    played = overlaps.settings()
    assert [s.name for s in played] == [
        "", "with sideBearing=6, bridgePinSpacing=10", "with sideBearing=6, bridgePinSpacing=24",
        "with sideBearing=15, bridgePinSpacing=10", "with sideBearing=15, bridgePinSpacing=24",
        "with keyboard=40", "with keyboard=65",
    ]  # fmt: skip
    assert [len(s.poses) for s in played] == [len(overlaps.pose_values()) - 1, *[len(poses.stroke_depths())] * 4, 5, 5]
    assert [s.rest_counts for s in played] == [True] * 5 + [False] * 2
    assert all(s.values.keys() == section.defaults().keys() for s in played)


def test_the_strings_ends_play_the_key_s_stroke_alone() -> None:
    """Each depth, and either side of where the jack trips at that end."""
    for s in overlaps.settings()[1:5]:
        assert [p[section.KEY_DEPTH] for p in s.poses] == poses.stroke_depths()
        assert all(p.keys() == {section.KEY_DEPTH} for p in s.poses)
        trip = section.posed_rig(s.values)[0].escape
        assert any(abs(p[section.KEY_DEPTH] - (trip - 0.01)) < 1e-6 for p in s.poses)
        assert any(abs(p[section.KEY_DEPTH] - (trip + 0.01)) < 1e-6 for p in s.poses)


def pressed(gap: float) -> list[artifacts.Part]:
    """A block riding the key (22), 10 mm taller for each degree of side bearing on its top, and one on the plate (73)
    above it, `gap` clear of it at rest where the side bearing is steepest (15 degrees; the default's is 13)."""
    up = section.lifts(section.defaults())
    x, y = 480.0, 750.0  # by the key's tail
    under = y + 10.0 * 15.0 + gap + up["22"] - up["73"]  # the upper block's underside, as its anchor draws it
    return [
        made_of("22", lambda v: only(Pos(x, y, 0) * Box(10, 20 * v["sideBearing"], 10)), ("sideBearing",)),
        made_of("73", lambda _: only(Pos(x, under + 5.0, 0) * Box(60, 10, 10))),
    ]


def test_an_overlap_only_in_the_stroke_at_a_string_s_end_is_found() -> None:
    """At the steepest side bearing the block clears its neighbour at rest and rises into it with the key; at the
    defaults and the least, it's still short of it at the stroke's end."""
    parts, played = pressed(2.0), overlaps.settings()[:5]
    at_rest = overlaps.play([replace(s, poses=()) for s in played], parts, [])
    assert not any(r.problems for _, r in at_rest)  # all the check saw before it played the stroke here
    found = {s.name: r.problems for s, r in overlaps.play(played, parts, []) if r.problems}
    assert set(found) == {s.name for s in played if s.values["sideBearing"] == 15}
    for name, problems in found.items():
        assert all(p.startswith("the key at ") and f" mm {name}: 22 Test overlaps 73 Test" in p for p in problems)


def test_an_overlap_at_rest_at_a_string_s_end_is_reported_and_as_it_deepens() -> None:
    steepest = next(s for s in overlaps.settings() if s.values["sideBearing"] == 15)
    ((_, report),) = overlaps.play([steepest], pressed(-0.5), [])
    assert report.aside == []
    assert len(report.problems) == 1 + len(steepest.poses)
    assert report.problems[0].startswith(f"at rest {steepest.name}: 22 Test overlaps 73 Test")
    assert "0.500 mm deep" in report.problems[0]


def test_an_overlap_at_one_setting_s_end_alone_is_found_there() -> None:
    """A block that grows with the side bearing reaches its neighbour only at the steepest."""
    grown = made_of("A", lambda v: cube(size=v["sideBearing"]), ("sideBearing",))
    beside = made_of("B", lambda _: cube(12.0))  # from x = 7: the block reaches 3 at 6°, 6.5 at 13°, 7.5 at 15°
    at_rest = [replace(s, poses=()) for s in overlaps.settings()]
    found = overlaps.play(at_rest, [grown, beside], [])
    wrong = {s.name: r.problems for s, r in found if r.problems}
    assert set(wrong) == {n for n in (s.name for s in at_rest) if "sideBearing=15" in n}
    for name, problems in wrong.items():
        assert len(problems) == 1 and problems[0].startswith(
            f"at rest {name}: A Test overlaps B Test (50 mm³, 0.500 mm deep)"
        )


def test_a_part_whose_key_is_the_same_is_built_once_and_its_pairs_measured_once() -> None:
    builds = []

    def counted(_: section.Values) -> Solid:
        builds.append(1)
        return cube()

    at_rest = [replace(s, poses=()) for s in overlaps.settings()]
    found = overlaps.play(at_rest, [made_of("A", counted), made_of("B", lambda _: cube(10.0))], [])
    assert len(found) == 7 and len(builds) == 1
    assert sum(len(t) for _, r in found for t in r.times.values()) == 1
    assert all(r.pairs == {("A Test", "B Test")} for _, r in found)


def test_parts_on_two_anchors_stand_as_the_anchors_hold_them() -> None:
    """A block on the key (15) and one on the plate (73), each built in its anchor's drawn frame: 2 mm apart in 3D
    at the defaults, they overlap with the keyboard anchor raised more than that."""
    up = section.anchor_offsets(section.defaults())
    above = 10.0 + 2.0 + up["keyboard"] - up["plate"]
    parts = [made_of("15", lambda _: cube()), made_of("73", lambda _: only(Pos(0, above, 0) * Box(10, 10, 10)))]
    default = section.defaults()["keyboard"]
    raised = [
        overlaps.Setting(f"raised {d:g}", section.defaults() | {"keyboard": default + d}) for d in (0.0, 1.9, 3.0)
    ]
    assert [len(r.problems) for _, r in overlaps.play(raised, parts, [])] == [0, 0, 1]


def test_only_what_the_pose_adds_counts_where_rest_doesn_t() -> None:
    """At a setting whose rest doesn't count, the overlap and the open join already there are set aside in every
    pose, and what a pose makes is a problem."""
    solids = [body("A", cube()), body("B", cube(9.0)), body("C", cube(-12.0)), body("D", cube(30.0))]
    joins = [Join("A", "D", "contact", "never met")]
    posers = [("at rest", Moves()), ("pressed", Moves({"A": slid(-3.0)})), ("nudged", Moves({"A": slid(0.5)}))]
    report = overlaps.check(solids, posers, joins, rest_counts=False)
    assert report.problems == ["pressed: A Test overlaps C Test (100 mm³, 1.000 mm deep), and they aren't a join"]
    assert len(report.aside) == 2
    assert len(overlaps.check(solids, posers, joins).problems) > 2


def test_the_settings_share_one_budget() -> None:
    found = overlaps.play(overlaps.settings(), [made_of("A", lambda _: cube())], [], budget=-1.0)
    assert len(found) == 1 and found[0][1].stopped


def test_a_seat_is_lifted_by_its_anchor() -> None:
    frame = posing.Frame(section.defaults())
    assert frame.seat(Seat((1.0, 2.0, 3.0), None, "plate")) == pytest.approx((1.0, 2.0 + frame.moved["plate"], 3.0))


def test_a_piano_part_the_model_doesn_t_list_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """It has no anchor, so it can't be stood right to the others."""
    monkeypatch.setattr(artifacts, "PARTS", [made_of("999", lambda _: cube())])
    with pytest.raises(ValueError, match="no anchor for part 999 Test"):
        overlaps.pieces()
