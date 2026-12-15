"""Middle C's damper (step 2.2): drawn at rest round the key's tail and the strings, and lifted by a slow
press of the key, deterministically.

The damper is a backaction in the Steinway way (Igrec, Pianos Inside Out, p. 74): the underlever is
hinged at its back on a flange screwed to the underlever tray, which is hinged to the belly rail; the
underlever reaches forward over the key's tail. Its top flange carries the damper wire, which runs up
through the guide rail's bushing, between middle C's unison and the next note's, to the head; the
head's trichord wedge felts rest on the strings under the damper's own weight.

Pressed slowly, the key's tail rises, and its end felt meets the underlever when the hammer is half
way to the string (pp. 74, 181): from there on the underlever turns with the key, and the damper rises
straight up with the top flange. With the key held down, the damper can still be lifted FREE_PLAY by
hand before the underlever meets the damper stop rail (p. 178). The underlever tray sits TRAY_GAP under
the underlever (pp. 186, 402); the sustain pedal turns it up on its end pin (pedals.py), carrying the
underlever's flange with it, and its felt lifts the underlever as the key's end felt does: the
underlever rests on whichever lifts it more, or else hangs from the damper resting on the strings.

Coordinates are the section's, in the keyboard anchor's frame as drawn; the head and its felts sit on
the strings, so they hang from the plate anchor, and their points are moved by the two anchors'
difference (the rig's rel) to meet the wire.
"""

import math
from dataclasses import dataclass, replace
from functools import lru_cache

from model import action, string_path
from model.action import OWNER, PIO, Pose, Rig, boundary, moved_loop, moved_shape, rect
from model.section_parts import PARTS as PORTED
from model.section_types import Part
from model.shapes import Band, Circle, Line, Point, Poly, Rect, Shape, outlines, side_turned, translated

# The regulation (Igrec, Pianos Inside Out, 2013).
LIFT_AT = 0.5  # of the hammer's blow: the key catches the underlever about half way (pp. 74, 181)
FREE_PLAY = 2.0  # mm: the damper lifted by hand, the key held down, before the stop rail; 1-3 mm (p. 178)
TRAY_GAP = 1.5  # mm: the tray's travel at its front before it lifts the underlever, 1-1.5 mm (p. 186;
# "about 2 mm", p. 402)
WEDGE_BELOW = 0.5  # mm: the wedge felts' tips below the strings, "only slightly" (p. 183)
FELT_WIDTH = 9.5  # mm: the wedge felt across the strings (Renner, as string_path's damperLength says)

# The key end felt on the key's tail (part 24, as ported): the underlever's lift comes from it.
KEY_END_FELT = outlines(next(p for p in PORTED if p.id == "24").shapes[0])[0]

# The backaction, a design round the key's tail, the belly rails and the hammer.
UNDER_FRONT = 484.0  # the underlever's front, over the key end felt
UNDER_REAR = 596.0
UNDER_THICK = 10.0
UNDER_PIN_X = 586.0  # its centre pin, half way up it, in the flange on the tray
TRAY_FELT = 2.0
TRAY_THICK = 10.0
TRAY_FRONT = 515.0  # behind the key's tail (511.6)
TRAY_REAR = 602.0  # at the birch belly rail (602.9)
TRAY_PIN: Point = (597.0, -9.0)  # its hinge pin: x, and y from the underlever's underside (further back
# and lower than the underlever's centre pin, p. 405)
PITMAN_X = 538.8  # the pitman dowel's middle, under the tray (part 93)
WIRE_X = 519.0  # the wire's straight run: behind the hammer's felt (507.7 at most) and the backcheck,
# in front of the front belly rail (525.7)
WIRE = 1.6  # mm, thick
WIRE_Z: Band = (5.3, 6.9)  # across: between middle C's outer string (5.1) and the next note's
FLANGE = (513.0, 12.0, 16.0)  # the top flange: its front, length and height
GUIDE_RAIL = (512.0, 818.0, 28.0, 12.0)  # on the front belly rail (its top 818.0), reaching forward over the wire
STOP_RAIL = (538.0, 552.4)  # its front and back: screwed to the spruce belly rail's face
STOP_FELT = 3.0
FRONT_BELLY_FOOT = 785.9  # the front belly rail's underside, as drawn (it hangs from the plate anchor)
STOP_UNDER = 1.6  # the stop rail's top under it
SPRING_X = 566.0  # the tray spring, beside middle C's underlever, up to the spruce belly rail's underside
BELLY_UNDERSIDE = 738.3
HEAD_UP = 14.0  # the head's height above its felt
HEAD_OVER = 2.0  # how far the head reaches past its felt, front and back
ATTACH = 6.6  # the wire's place in the head, behind the felt's front: over WIRE_X at the defaults
WIRE_IN = 6.0  # how far the wire is screwed into the head
BEND_UP = 4.0  # where the wire bends towards the head, above the guide rail


@dataclass(frozen=True)
class Lift:
    """A move straight up by dy (mm): the damper's, guided by its wire's bushing."""

    dy: float


@dataclass(frozen=True)
class SideTurn:
    """A turn across the keyboard, about an axis along x through centre (z, y), by angle (degrees,
    anticlockwise seen from the front): the soft pedal's lever, crank and return spring (shift.py)."""

    centre: Point
    angle: float


Move = tuple[Point, float] | Lift | SideTurn
LiftMoves = tuple[Move, ...]


def moved_part_shape(shape: Shape, moves: LiftMoves) -> Shape:
    """A shape moved by turns and lifts, in order (a slide across the keyboard moves the whole part:
    section.slid_part)."""
    for m in moves:
        if isinstance(m, Lift):
            if m.dy:
                shape = translated(shape, 0.0, m.dy)
        elif isinstance(m, SideTurn):
            if m.angle:
                shape = side_turned(shape, m.centre, m.angle)
        else:
            shape = moved_shape(shape, (m,))
    return shape


@dataclass(frozen=True)
class DamperRig:
    """The damper at rest, its regulation solved."""

    bottom: float  # the underlever's underside at rest
    pin: Point  # its centre pin
    hold: Point  # where the top flange hangs on it: the damper rises as this point does
    stop: float  # the stop rail felt's underside


def underlever_loop(bottom: float) -> list[Point]:
    top = bottom + UNDER_THICK
    return [(UNDER_FRONT, bottom + 2.0), (UNDER_FRONT + 2.0, bottom), (UNDER_REAR, bottom), (UNDER_REAR, top),
            (UNDER_FRONT, top)]  # fmt: skip


def lift_face(bottom: float) -> list[Point]:
    """The underlever over the key end felt, from its underside up (tall, so a key end felt above the
    underside always overlaps it): where the key lifts it."""
    return rect(UNDER_FRONT + 2.0, bottom, max(x for x, _ in KEY_END_FELT) - UNDER_FRONT, 40.0)


def end_felt(key: float) -> list[Point]:
    return moved_loop(KEY_END_FELT, ((action.BALANCE, key),))


def half_blow_depth(rig: Rig) -> float:
    """The key depth at which the hammer's crown is LIFT_AT of its blow from rest."""
    rest = action.crown_gap(rig, rig.g.swing)
    return boundary(
        lambda d: action.crown_gap(rig, action.pose_with(rig, d, False).swing) <= rest * (1 - LIFT_AT),
        0.0,
        rig.escape,
    )[1]


def lift_of(d: DamperRig, angle: float) -> float:
    """How far the damper has risen with the underlever turned by angle."""
    return action.turn(d.hold, d.pin, angle)[1] - d.hold[1]


def stop_angle(d: DamperRig) -> float:
    """The underlever's turn where its top meets the stop rail felt (a negative angle: its front up)."""
    x0, x1 = STOP_RAIL[0] + 1.0, STOP_RAIL[1]

    def hits(a: float) -> bool:
        return action.top_over(moved_loop(underlever_loop(d.bottom), ((d.pin, a),)), x0, x1) >= d.stop

    return boundary(hits, 0.0, -30.0)[1]


@lru_cache(maxsize=64)
def damper_for(v_items: tuple[tuple[str, float], ...], rel: float) -> DamperRig:
    """The damper for the string path's values and the anchors' difference, regulated."""
    rig = action.rig_for(v_items, rel)
    bottom = max(y for _, y in end_felt(action.key_angle(half_blow_depth(rig))))
    pin = (UNDER_PIN_X, bottom + UNDER_THICK / 2)
    hold = (WIRE_X, bottom + UNDER_THICK)
    d = DamperRig(bottom, pin, hold, math.inf)
    held = underlever_angle(d, action.key_angle(action.DIP))
    # The stop: FREE_PLAY more lift at the head than the key gives, held down.
    extra = boundary(lambda a: lift_of(d, a) >= lift_of(d, held) + FREE_PLAY, held, held - 20.0)[1]
    top = action.top_over(moved_loop(underlever_loop(bottom), ((pin, extra),)), STOP_RAIL[0] + 1.0, STOP_RAIL[1])
    return replace(d, stop=top)


def damper_of(rig: Rig) -> DamperRig:
    return damper_for(rig.v, rig.rel)


def tray_pin(d: DamperRig) -> Point:
    return (TRAY_PIN[0], d.bottom + TRAY_PIN[1])


def tray_top(d: DamperRig) -> float:
    """The tray's top, under its felt."""
    return d.bottom - TRAY_GAP - TRAY_FELT


def cushion(d: DamperRig) -> list[Point]:
    """The tray's cushion over the pitman dowel, at rest: the pitman pushes its underside."""
    return rect(PITMAN_X - 6.0, tray_top(d) - TRAY_THICK - 4.0, 12.0, 4.0)


def under_moves(d: DamperRig, a: float, tray: float) -> action.Moves:
    """The underlever turned by a on its centre pin, which the tray carries, turned by tray."""
    return ((d.pin, a), (tray_pin(d), tray))


@lru_cache(maxsize=1024)
def underlever_angle(d: DamperRig, key: float, tray: float = 0.0, floor: float = 0.0) -> float:
    """The underlever's turn on its centre pin (relative to the tray, turned by tray): as far front down
    as the damper resting on the strings lets it, unless the key's end felt or the tray's felt lifts it
    further, or the sostenuto holds the damper floor up (sostenuto.py)."""
    if key == 0.0 and tray == 0.0 and floor == 0.0:
        return 0.0
    hold_y = d.hold[1]
    felt = end_felt(key)
    face = lift_face(d.bottom)
    # The tray's felt, reaching down from its top so it can only lift the underlever, not pass it.
    tray_felt = moved_loop(rect(TRAY_FRONT + 1.0, tray_top(d) - 40.0, 40.0, 40.0 + TRAY_FELT), ((tray_pin(d), tray),))
    loop = underlever_loop(d.bottom)

    def below_strings(a: float) -> bool:
        return moved_loop([d.hold], under_moves(d, a, tray))[0][1] < hold_y - 1e-9

    def on_key(a: float) -> bool:
        return action.overlap(felt, moved_loop(face, under_moves(d, a, tray)))

    def on_tray(a: float) -> bool:
        return action.overlap(tray_felt, moved_loop(loop, under_moves(d, a, tray)))

    def on_blade(a: float) -> bool:
        return moved_loop([d.hold], under_moves(d, a, tray))[0][1] < hold_y + floor - 1e-9

    # Each is False with the underlever lifted high (-30) and True once it's let down too far (10); with
    # the tray at rest, the damper on the strings leaves the underlever exactly as drawn.
    rest = boundary(below_strings, -30.0, 10.0)[0] if tray else 0.0
    held = boundary(on_blade, -30.0, 10.0)[0] if floor else 0.0
    return min(rest, held, *(boundary(f, -30.0, 10.0)[0] for f in (on_key, on_tray)))


@dataclass(frozen=True)
class DamperPose:
    underlever: float  # its turn on its centre pin, relative to the tray
    tray: float  # the tray's turn on its end pin
    lift: float


def pose(rig: Rig, p: Pose, tray: float = 0.0, floor: float = 0.0) -> DamperPose:
    """Where the press p, the tray turned by tray (the sustain pedal's, pedals.py) and the sostenuto's
    blade holding the damper floor up (sostenuto.py) leave the damper. At rest, exactly as drawn."""
    if p.key == 0.0 and tray == 0.0 and floor == 0.0:
        return DamperPose(0.0, 0.0, 0.0)
    d = damper_of(rig)
    a = underlever_angle(d, p.key, tray, floor)
    return DamperPose(a, tray, moved_loop([d.hold], under_moves(d, a, tray))[0][1] - d.hold[1])


# The regulation, as met.


def measured(rig: Rig) -> dict[str, float]:
    d = damper_of(rig)
    start = boundary(lambda k: underlever_angle(d, action.key_angle(k)) != 0.0, 0.0, action.DIP)[1]
    rest = action.crown_gap(rig, rig.g.swing)
    at_start = action.crown_gap(rig, action.pose_with(rig, start, False).swing)
    held = lift_of(d, underlever_angle(d, action.key_angle(action.DIP)))
    return {
        "liftAt": (rest - at_start) / rest,
        "lift": held,
        "freePlay": lift_of(d, stop_angle(d)) - held,
    }


def report(rig: Rig) -> list[list[object]]:
    """The damper's regulation as met, for the Measured panel: rows of label, value, unit."""
    m = measured(rig)
    return [
        ["Damper: starts lifting with the hammer this far to the string", m["liftAt"] * 100, "%"],
        ["Damper: its lift with the key held down", m["lift"], "mm"],
        ["Damper: its free play to the stop rail, the key held down", m["freePlay"], "mm"],
    ]


# The bodies a press moves: the tray turns on its end pin, carrying the underlever's flange; the
# underlever turns on its centre pin, in the flange; the damper rises straight up.

BODY: dict[str, str] = {
    **{i: "tray" for i in ("49", "49B", "51", "52")},
    **{i: "underlever" for i in ("53", "53A")},
    **{i: "damper" for i in ("54", "55", "58", "60", "61")},
}
BODY_PARENT: dict[str, str | None] = {"tray": None, "underlever": "tray", "damper": None}


def body_turns(rig: Rig, p: Pose, tray: float = 0.0, floor: float = 0.0) -> dict[str, tuple[Point, float]]:
    """Each body's pin and its turn (degrees, anticlockwise) from rest, relative to its parent: the
    damper doesn't turn."""
    d = damper_of(rig)
    dp = pose(rig, p, tray, floor)
    return {"tray": (tray_pin(d), dp.tray), "underlever": (d.pin, dp.underlever), "damper": (d.hold, 0.0)}


def body_lifts(rig: Rig, p: Pose, tray: float = 0.0, floor: float = 0.0) -> dict[str, float]:
    """How far each body has risen straight up from rest (mm): only the damper does."""
    return {"tray": 0.0, "underlever": 0.0, "damper": pose(rig, p, tray, floor).lift}


def body_moves(rig: Rig, p: Pose, tray: float = 0.0, floor: float = 0.0) -> dict[str, LiftMoves]:
    """Each body's moves from rest: its own, then its parent's."""
    turns, lifts = body_turns(rig, p, tray, floor), body_lifts(rig, p, tray, floor)

    def moves(body: str) -> LiftMoves:
        parent = BODY_PARENT[body]
        return (turns[body], Lift(lifts[body]), *(moves(parent) if parent else ()))

    return {b: moves(b) for b in turns}


# The parts.

NAMES: dict[str, tuple[str, str, str, str]] = {
    "59": ("Damper guide rail", "", "dampers", "Bushed rail that keeps each damper wire moving straight up and down."),
    "58": ("Damper wire", "", "dampers", "Rod connecting the underlever to the damper head."),
    "57": ("Damper stop rail", "", "dampers", "Rail that limits how high the dampers can rise."),
    "54": ("Underlever top flange", "", "dampers", "Block on the underlever that the damper wire screws into."),
    "55": (
        "Damper wire screw", "", "dampers",
        "Clamps the damper wire in the underlever top flange; used to set damper height.",
    ),
    "53": (
        "Underlever", "", "dampers",
        "Lever lifted by the key tail (or the tray) that raises the damper off the strings.",
    ),
    "53A": (
        "Underlever lead", "", "dampers", "Weight in the underlever that helps the damper fall back onto the strings."
    ),
    "52": ("Underlever flange", "", "dampers", "Hinge that fixes each underlever to the underlever tray."),
    "49": (
        "Underlever tray", "", "dampers",
        "Rail that lifts every damper underlever at once when the sustain pedal is pressed.",
    ),
    "49A": ("Underlever tray end pin", "Pivot pin", "dampers", "Pin the underlever tray swings on."),
    "49B": ("Underlever tray felt", "", "dampers", "Felt on the tray where it meets the underlevers."),
    "51": ("Underlever tray cushion", "", "dampers", "Cushion where the pitman dowel pushes up on the tray."),
    "50": (
        "Underlever tray spring", "", "dampers", "Spring that returns the underlever tray when the pedal is released."
    ),
    "50A": ("Underlever tray spring punching", "", "dampers", "Felt washer the tray spring bears on."),
    "60": ("Damper head", "", "dampers", "Wooden block that carries the damper felts."),
    "61": (
        "Damper felts", "", "dampers",
        "Felt that rests on the strings and stops them sounding when the key is released.",
    ),
}  # fmt: skip

# The order they're drawn in (later over earlier), where the prototype drew its damper.
DRAWN = ("59", "58", "57", "54", "55", "53", "53A", "56", "52", "49", "49A", "49B", "51", "50", "50A", "60", "61")


def part(part_id: str, shapes: tuple[Shape, ...], src: str, note: str, anchor: str = "keyboard") -> Part:
    name, aka, system, desc = NAMES[part_id]
    return Part(part_id, name, aka, system, anchor, desc, shapes, src, note)


def felt_place(rig: Rig) -> tuple[float, float, float]:
    """Where the damper felt sits on the strings, in the plate's frame: its front, its underside (on the
    string's top, which slopes) and the wedges' tips (WEDGE_BELOW the string's underside)."""
    v = dict(rig.v)
    g, r = rig.g, rig.g.r
    xd = g.A[0] + v["damperAt"] - v["damperLength"] / 2
    ends = (g.speaking_y(xd), g.speaking_y(xd + v["damperLength"]))
    return xd, max(ends) + r, min(ends) - r - WEDGE_BELOW


def parts(rig: Rig, p: Pose, tray: float = 0.0, floor: float = 0.0) -> dict[str, Part]:
    """The damper's parts (but its sostenuto tab, sostenuto.py's), posed: by the press p, the tray turned
    by tray (pedals.py) and the sostenuto holding it floor up."""
    v = dict(rig.v)
    d = damper_of(rig)
    bodies = body_moves(rig, p, tray, floor)
    on_tray, under, damp = bodies["tray"], bodies["underlever"], bodies["damper"]

    def on(moves: LiftMoves, *shapes: Shape) -> tuple[Shape, ...]:
        return tuple(moved_part_shape(s, moves) for s in shapes)

    b = d.bottom
    top = b + UNDER_THICK
    top_of_tray = tray_top(d)
    tray_bottom = top_of_tray - TRAY_THICK
    fx, fl, fh = FLANGE
    gx, gy, gw, gh = GUIDE_RAIL
    xd, yd, tip = felt_place(rig)
    length = v["damperLength"]
    felt_up = string_path.DAMPER_FELT_UP
    head_bottom = yd + felt_up  # the plate's frame
    attach = (xd + ATTACH, head_bottom + rig.rel + WIRE_IN)  # the keyboard's frame
    bend = gy + gh + BEND_UP + rig.rel  # the guide rail hangs from the plate anchor, with the front belly rail
    wire = Line(((WIRE_X, top + 2.0), (WIRE_X, bend), attach), WIRE, "steel", z=WIRE_Z)
    s0, s1 = STOP_RAIL
    stop_top = FRONT_BELLY_FOOT + rig.rel - STOP_UNDER  # under the front belly rail, which follows the plate
    spring = Line(action.zigzag((SPRING_X, top_of_tray), (SPRING_X, BELLY_UNDERSIDE - 3.0)), 1.6, "steel")
    half = FELT_WIDTH / 2
    # Two wedges between middle C's three strings, clear of each by 0.4 mm where they're closest: at the felt's
    # front, as the unison narrows towards the agraffe.
    inner, outer = rig.g.r, string_path.unison_at(v, xd - rig.g.A[0]) - rig.g.r
    felts = (
        Rect(xd, yd, length, felt_up, "felt", z=(-half, half)),
        Rect(xd, tip, length, yd - tip, "felt", z=(inner + 0.4, outer - 0.4)),
        Rect(xd, tip, length, yd - tip, "felt", z=(-outer + 0.4, -inner - 0.4)),
    )
    return {
        "59": part("59", (Rect(gx, gy, gw, gh, "maple"),), "design",
                   f"{OWNER}: on the front belly rail, reaching forward over the wire, its hole bushed.", "plate"),
        "58": part("58", on(damp, wire), "design",
                   f"{OWNER}: straight up through the guide rail, bent above it to the head; between middle C's "
                   "unison and the next note's."),
        "57": part("57", (Rect(s0, d.stop + STOP_FELT, s1 - s0, stop_top - d.stop - STOP_FELT, "maple"),
                          Rect(s0 + 1.0, d.stop, s1 - s0 - 1.0, STOP_FELT, "felt_green")),
                   f"{PIO}, p. 178",
                   f"{FREE_PLAY:.0f} mm of free play at the head with the key held down (1-3 mm); the rail a design."),
        "54": part("54", on(damp, Rect(fx, top - 2.0, fl, fh, "maple")), "design",
                   f"{OWNER}: hinged on the underlever, so the damper rises straight up."),
        "55": part("55", on(damp, Rect(fx - 1.5, top + 2.0, 2.0, 3.6, "steel")), "design",
                   f"{OWNER}: low on the top flange, under the sostenuto rod."),
        "53": part("53", on(under, Poly(tuple(underlever_loop(b)), "maple")), f"{PIO}, pp. 74, 181",
                   f"Placed so the key end felt meets it with the hammer {LIFT_AT:.0%} of the way to the string; "
                   "its shape a design."),
        "53A": part("53A", on(under, Circle(560.0, b + UNDER_THICK / 2, 4.0, "lead")), "design", OWNER),
        "52": part("52", on(on_tray, Rect(UNDER_PIN_X - 7.0, top_of_tray, 14.0, d.pin[1] + 3.0 - top_of_tray, "maple")),
                   "design",
                   f"{OWNER}: screwed to the tray (the Steinway way, {PIO}, p. 405)."),
        "49": part("49", on(on_tray, Rect(TRAY_FRONT, tray_bottom, TRAY_REAR - TRAY_FRONT, TRAY_THICK, "maple")),
                   f"{PIO}, pp. 186, 402",
                   f"Its felt {TRAY_GAP} mm under the underlever (1-1.5 mm, p. 186; about 2 mm, p. 402); the "
                   "sustain pedal turns it up; its shape a design."),
        "49A": part("49A", (Circle(TRAY_PIN[0], b + TRAY_PIN[1], 2.4, "steel"),), f"{PIO}, p. 405",
                    "Further back and lower than the underlever's centre pin; its place a design."),
        "49B": part("49B", on(on_tray, Rect(TRAY_FRONT + 1.0, top_of_tray, 40.0, TRAY_FELT, "felt")), "design",
                    f"{OWNER}: under the underlever, in front of the tray spring."),
        "51": part("51", on(on_tray, Rect(PITMAN_X - 6.0, tray_bottom - 4.0, 12.0, 4.0, "felt")), "design",
                   f"{OWNER}: over the pitman dowel."),
        "50": part("50", (spring,), "design", f"{OWNER}: beside middle C's underlever."),
        "50A": part("50A", (Rect(SPRING_X - 6.0, BELLY_UNDERSIDE - 3.0, 12.0, 3.0, "felt"),), "design",
                    f"{OWNER}: under the spruce belly rail."),
        "60": part("60", on(damp, Rect(xd - HEAD_OVER, head_bottom, length + 2 * HEAD_OVER, HEAD_UP, "birch")),
                   "design",
                   f"{OWNER}: a plain block over its felt.", "plate"),
        "61": part("61", on(damp, *felts), "design",
                   f"Trichord wedges between the strings, their tips {WEDGE_BELOW} mm below them ({PIO}, p. 183); "
                   f"{FELT_WIDTH} mm wide (Renner); its place along the string is the damperAt parameter.", "plate"),
    }  # fmt: skip
