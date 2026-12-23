"""The soft pedal (step 2.5): the left pedal shifts the key frame, and with it the keys and the whole
action, sideways towards the treble, so the hammer misses the left string of its unison (una corda),
pressed slowly, deterministically.

On most grands the soft pedal shifts the entire keyboard and action to the side, usually to the right
(Igrec, Pianos Inside Out, p. 74), traditionally far enough for each hammer to clear the leftmost string
of its unison (pp. 75, 178). The key frame slides on the key bed between the end blocks; a return
spring on its right side pushes it back (pp. 137, 155).

The left pedal turns on its pin as the damper pedal does (pedals.py) and lifts its pedal rod into the
soft pedal lever, which runs across under the key bed to the bass end, where it's hinged in a block.
Near its hinge, a felt on its top lifts the short arm of the key frame shift crank, pinned in a bracket
under the key bed; the crank's upright arm comes up through a slot in the key bed and pushes the key
frame's left end towards the treble. At the right end, the return spring's arm, pinned in its own
bracket and sprung, comes up through the key bed and pushes back. The lever, the crank and the spring
turn across the keyboard, so they're drawn from the side (shapes.Side), and the key frame slides.

The regulation, hardcoded: almost no free play at the pedal before the key frame starts shifting
(p. 180), which places the rod's nut; and the shift, SHIFT, the hammer's head centred between middle
C's left string and the next note's (so it misses the one and doesn't reach the other: the tradition,
pp. 75, 178), which places the capstan above the lever that stops it (p. 180) and so sets the pedal's
travel. The crank, the lever and the spring are designs; no source gives their sizes.

Coordinates are the section's; the lever, the crank and the spring drawn from the side in (z, y), in the
key bed's frame. The crank and the spring reach up to the key frame, which rises with the keyboard
anchor (Pose.frame_up), so their regulation follows it.
"""

from dataclasses import dataclass, replace
from functools import lru_cache

from model import pedals, placement, sostenuto, string_path
from model.action import OWNER, PIO, Pose, Rig, boundary, moved_loop, overlap, rect
from model.damper import Lift, LiftMoves, SideTurn, moved_part_shape
from model.section_types import Part
from model.shapes import Band, Circle, Line, Loop, Point, Rect, Shape, Side, across, outlines

# The regulation.
FREE_PLAY = 0.5  # mm at the pedal's front before the key frame shifts: "almost no free play" (p. 180)
# The shift: the head's bass edge past middle C's left string, and its treble edge short of the next
# note's left string, by as much each side, where the hammer strikes (the unison narrows towards the agraffe).
# Regulated once, at the defaults: move the speaking length or the strike point and the report's two
# clearances part (about 0.26 and 0.64 mm at their sliders' far ends).
SHIFT = string_path.soft_shift()

# The key frame, between the end blocks: END_GAP clear of them at rest on the left, and shifted on the
# right.
END_GAP = 2.0  # design
Z_FRAME: Band = (placement.KEYBOARD[0] + END_GAP, placement.KEYBOARD[1] - SHIFT - END_GAP)
FRAME = {"2", "3", "6", "10", "11", "11A"}  # the frame and its rails, across the keyboard
# Behind SLOT_X the frame is slotted where the dowels come up through the key bed (the sostenuto's and
# the damper pedal's pitman), wide enough for the shift.
SLOT_X = 505.0
SLOT_CLEAR = 1.0
FACE_Y: tuple[float, float] = (654.0, 673.0)  # the frame's ends: its underside to its back rail's top
REACH_Y = 668.0  # how high the crank and the spring reach up the frame's ends

# The parts that ride on the key frame and have no body of their own (the key and the action do, and
# ride on it: mechanism.py): the frame and its rails, the pins and cloths on them, C sharp's key top, the
# action's brackets and rails, the let-off button and the hammer's flange. The dags stay (p. 152).
RIDERS = (
    "2", "3", "4", "5", "5A", "6", "7", "8", "9", "9A", "10", "11", "11A", "12", "12A", "13", "17",
    "25", "26", "27", "40", "41", "42", "42A", "43", "44", "44A", "44B", "45",
)  # fmt: skip

# The lever, the crank and the return spring: drawn from the side (z, y), in the key bed's frame, all
# between X_BACK (x). A design.
KEY_BED_UNDERSIDE = placement.KEY_BED_UNDERSIDE
X_BACK: tuple[float, float] = (486.0, 506.0)  # behind the front legs' blocks (x < 481)
ROD_Z = placement.PEDAL_Z["left"]
LEVER_Y, LEVER_H = 580.0, 12.0
LEVER_TOP = LEVER_Y + LEVER_H
HINGE: Point = (placement.KEYBOARD[0] - 95.75, LEVER_Y + LEVER_H / 2)  # (z, y): in its block at the bass end
LEVER_END = ROD_Z + 13.25
ARM_X: tuple[float, float] = (455.0, X_BACK[0])  # its side arm, over the pedal rod
ARM_Z: Band = (ROD_Z - 12.75, LEVER_END)
LEATHER = (ROD_Z - 8.9, LEVER_Y - 3.6, 17.8, 3.6)  # (z, y, width, height) under the side arm
# The crank: pinned at CRANK, its upright arm against the frame's left end, its short arm reaching
# CRANK_B towards the bass, over the lever's tip felt.
ARM_T = 6.0  # the crank's and the spring's arms, thick
CRANK: Point = (Z_FRAME[0] - ARM_T / 2, 600.0)
CRANK_B = 26.0
TIP_Z = CRANK[0] - CRANK_B
TIP_FELT = (TIP_Z - 4.0, LEVER_TOP, 8.0, CRANK[1] - ARM_T / 2 - LEVER_TOP)
SPRING: Point = (Z_FRAME[1] + ARM_T / 2, 600.0)  # the return spring's pin, its arm against the right end
COIL = 5.0  # the spring's coil round its pin
PIN_R = 2.0
CAPSTAN_Z = -300.0  # the stop capstan over the lever (z): far enough out for a clear stop
CAPSTAN = 8.0  # across
DEPTH_MAX = 25.0  # the Pose slider's end: past the travel at any parameters' values (5.5-21 mm, with frame_up)


# The chain, from the side.


def crank_loops(frame_up: float) -> tuple[Loop, Loop]:
    """The crank at rest: its upright arm, up to the frame's left end, and its short arm."""
    cz, cy = CRANK
    t = ARM_T / 2
    upright = rect(cz - t, cy - t, ARM_T, REACH_Y + frame_up - (cy - t))
    short = rect(TIP_Z - 4.0, cy - t, cz + t - (TIP_Z - 4.0), ARM_T)
    return upright, short


def spring_loop(frame_up: float) -> Loop:
    """The return spring's arm at rest, up to the frame's right end."""
    sz, sy = SPRING
    t = ARM_T / 2
    return rect(sz - t, sy - t, ARM_T, REACH_Y + frame_up - (sy - t))


def frame_end(frame_up: float, slide: float, right: bool) -> Loop:
    """The frame's end, 20 mm of it, slid by slide."""
    y0, y1 = FACE_Y
    z = Z_FRAME[1] - 20.0 if right else Z_FRAME[0]
    return rect(z + slide, y0 + frame_up, 20.0, y1 - y0)


def nut_loop(gap: float, lift: float) -> Loop:
    """The pedal rod's nut, from the side, lifted by lift: with the rod under it, so however far it's
    lifted it pushes the lever rather than passing it."""
    return rect(ROD_Z - 6.0, LEATHER[1] - gap - 100.0 + lift, 12.0, 100.0)


def lever_angle(nut: Loop) -> float:
    """The lever as it rests, under the crank's short arm, or turned up (anticlockwise, seen from the
    front) where the rod's nut pushes it."""
    leather = rect(*LEATHER)

    def clear(a: float) -> bool:
        return not overlap(moved_loop(leather, ((HINGE, a),)), nut)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, 20.0)[1]


def crank_angle(lever: float, frame_up: float) -> float:
    """The crank resting on the lever's tip felt, turned (clockwise, its upright arm towards the
    treble) as far as the felt pushes its short arm."""
    felt = moved_loop(rect(*TIP_FELT), ((HINGE, lever),))
    short = crank_loops(frame_up)[1]

    def clear(c: float) -> bool:
        return not overlap(moved_loop(short, ((CRANK, c),)), felt)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, -30.0)[1]


def slide_by(crank: float, frame_up: float) -> float:
    """How far the crank's upright arm pushes the key frame towards the treble."""
    upright = moved_loop(crank_loops(frame_up)[0], ((CRANK, crank),))

    def clear(s: float) -> bool:
        return not overlap(upright, frame_end(frame_up, s, right=False))

    return 0.0 if clear(0.0) else boundary(clear, 0.0, 20.0)[1]


def spring_angle(slide: float, frame_up: float) -> float:
    """The return spring's arm, pushed back (clockwise) by the frame's right end."""
    face = frame_end(frame_up, slide, right=True)

    def clear(a: float) -> bool:
        return not overlap(moved_loop(spring_loop(frame_up), ((SPRING, a),)), face)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, -30.0)[1]


@dataclass(frozen=True)
class Chain:
    """Where a press of the soft pedal leaves its chain: turns in degrees (anticlockwise; the lever,
    the crank and the spring seen from the front), lifts and the slide in mm."""

    pedal: float
    rod: float
    lever: float
    crank: float
    slide: float
    spring: float


REST = Chain(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


def chain_from_rod(gap: float, rod: float, frame_up: float, pedal: float = 0.0) -> Chain:
    lever = lever_angle(nut_loop(gap, rod))
    crank = crank_angle(lever, frame_up)
    slide = slide_by(crank, frame_up)
    return Chain(pedal, rod, lever, crank, slide, spring_angle(slide, frame_up))


@lru_cache(maxsize=256)
def chain(gap: float, depth: float, frame_up: float) -> Chain:
    if depth == 0.0:
        return REST
    a = pedals.pedal_angle(depth)
    return chain_from_rod(gap, pedals.rod_lift(a), frame_up, a)


@dataclass(frozen=True)
class ShiftRig:
    """The soft pedal's chain at rest, regulated."""

    nut_gap: float  # mm between the rod's nut and the lever's leather at rest
    travel: float  # mm at the pedal's front, down to the stop capstan
    capstan: float  # the capstan's tip, y, where the lever's top meets it at full travel


SLID = 1e-4  # mm: a slide less than this is the solver's rounding


def lever_top_at(lever: float, z: float) -> float:
    """The lever's top over z, turned by lever."""
    (az, ay), (bz, by) = moved_loop([(HINGE[0], LEVER_TOP), (LEVER_END, LEVER_TOP)], ((HINGE, lever),))
    return ay + (by - ay) * (z - az) / (bz - az)


@lru_cache(maxsize=64)
def rig(frame_up: float) -> ShiftRig:
    """The chain regulated, for the key frame's height (Pose.frame_up)."""
    start = boundary(lambda r: chain_from_rod(0.0, r, frame_up).slide > SLID, 0.0, 40.0)[1]
    gap = pedals.rod_lift(pedals.pedal_angle(FREE_PLAY)) - start
    travel = boundary(lambda s: chain(gap, s, frame_up).slide >= SHIFT, FREE_PLAY, 60.0)[1]
    shifted = chain(gap, travel, frame_up)
    if not (0.0 < start < 40.0 and shifted.slide >= SHIFT - SLID):
        raise ValueError(f"the soft pedal can't shift the key frame {SHIFT:.2f} mm (frame_up {frame_up})")
    lever = shifted.lever
    top = max(lever_top_at(lever, CAPSTAN_Z - CAPSTAN / 2), lever_top_at(lever, CAPSTAN_Z + CAPSTAN / 2))
    return ShiftRig(gap, travel, top)


def travel() -> float:
    """The soft pedal's travel at the defaults."""
    return rig(0.0).travel


def posed_chain(p: Pose) -> Chain:
    """Where the press p leaves the soft pedal's chain: its depth no further than the capstan."""
    r = rig(p.frame_up)
    return chain(r.nut_gap, min(max(p.soft, 0.0), r.travel), p.frame_up)


def slide(p: Pose) -> float:
    """How far the press p shifts the key frame (and the keys and action) towards the treble."""
    return posed_chain(p).slide


# The regulation, as met.


def measured(rig_: Rig, frame_up: float = 0.0) -> dict[str, float]:
    r = rig(frame_up)
    start = boundary(lambda s: chain(r.nut_gap, s, frame_up).slide > SLID, 0.0, r.travel)[1]
    shifted = chain(r.nut_gap, r.travel, frame_up).slide
    half = string_path.HEAD_WIDTH / 2
    wire = rig_.g.r
    v = dict(rig_.v)
    u, share = string_path.unison_at(v, v["strikePoint"]), placement.NOTE_SHARE
    return {
        "freePlay": start,
        "travel": r.travel,
        "shift": shifted,
        "leftClear": (-half + shifted) - (-u + wire),  # the head's bass edge past middle C's left string
        "nextClear": (share - u - wire) - (half + shifted),  # its treble edge short of C sharp's left string
    }


def report(rig_: Rig, frame_up: float = 0.0) -> list[list[object]]:
    """The soft pedal's regulation as met, for the Measured panel: rows of label, value, unit."""
    m = measured(rig_, frame_up)
    return [
        ["Soft pedal: its free play before the key frame shifts, at its front", m["freePlay"], "mm"],
        ["Soft pedal: its travel at its front", m["travel"], "mm"],
        ["Soft pedal held down: the key frame's shift towards the treble", m["shift"], "mm"],
        ["Soft pedal held down: the hammer's edge past middle C's left string", m["leftClear"], "mm"],
        ["Soft pedal held down: the hammer's edge short of C sharp's left string", m["nextClear"], "mm"],
    ]


# The bodies.

BODY: dict[str, str] = {
    **{i: "softPedal" for i in ("88A-L", "88C-L")},
    **{i: "softPedalRod" for i in ("89-L", "89A-L")},
    **{i: "softLever" for i in ("90-L", "90B-L", "90C-L")},
    "93-L": "shiftCrank",
    "2A": "returnSpring",
    **dict.fromkeys(RIDERS, "keyFrame"),
}
BODY_PARENT: dict[str, str | None] = dict.fromkeys(
    ("softPedal", "softPedalRod", "softLever", "shiftCrank", "returnSpring", "keyFrame"), None
)
BODY_ANCHOR = {
    "softPedal": "floor", "softPedalRod": "floor", "softLever": "keyBed", "shiftCrank": "keyBed",
    "returnSpring": "keyBed", "keyFrame": "keyboard",
}  # fmt: skip
SIDE_X = sum(X_BACK) / 2  # where the side-turning bodies' pivots sit along x (any x: their pins run along it)
FRAME_PIVOT: Point = (300.0, 660.0)  # the key frame's pivot (it only slides)


def body_turns(p: Pose) -> dict[str, tuple[Point, float]]:
    """The bodies that turn in the section: their pins and turns (degrees, anticlockwise)."""
    c = posed_chain(p)
    return {
        "softPedal": (pedals.PEDAL_PIN, c.pedal),
        "softPedalRod": (pedals.FOOT, 0.0),
        "keyFrame": (FRAME_PIVOT, 0.0),
    }


def side_turns(p: Pose) -> dict[str, tuple[Point, float]]:
    """The bodies that turn across the keyboard: their pins (z, y) and turns (degrees, anticlockwise
    seen from the front)."""
    c = posed_chain(p)
    return {"softLever": (HINGE, c.lever), "shiftCrank": (CRANK, c.crank), "returnSpring": (SPRING, c.spring)}


def body_lifts(p: Pose) -> dict[str, float]:
    return dict.fromkeys(BODY_PARENT, 0.0) | {"softPedalRod": posed_chain(p).rod}


def slides(p: Pose) -> dict[str, float]:
    """How far each body slides across the keyboard (mm): only the key frame does."""
    return dict.fromkeys(BODY_PARENT, 0.0) | {"keyFrame": slide(p)}


def body_moves(p: Pose) -> dict[str, LiftMoves]:
    turns, sides, lifts = body_turns(p), side_turns(p), body_lifts(p)
    out: dict[str, LiftMoves] = {b: (turns[b], Lift(lifts[b])) for b in turns}
    out |= {b: (SideTurn(*sides[b]), Lift(lifts[b])) for b in sides}
    return out  # the key frame's slide moves its parts whole (section.slid_part)


# The parts.

NAMES: dict[str, tuple[str, str, str, str]] = {
    "90-L": ("Soft pedal lever", "Shift lever", "pedals",
             "Lever under the key bed, hinged at the bass end: the pedal rod lifts it, and it lifts the key frame "
             "shift crank."),
    "90B-L": ("Trapwork leather punching", "", "pedals", "Leather washer where the pedal rod meets the lever."),
    "90C-L": ("Soft pedal lever tip felt", "", "pedals", "Felt on the lever near its hinge, under the shift crank."),
    "90D-L": ("Soft pedal lever stop capstan", "", "pedals",
              "Capstan under the key bed that stops the lever, and the pedal, at full travel."),
    "92-L": ("Soft pedal lever block", "", "pedals", "Block under the key bed that the soft pedal lever is hinged in."),
    "93-L": ("Key frame shift crank", "", "pedals",
             "Crank under the key bed whose upright arm pushes the key frame's left end towards the treble."),
    "93A-L": ("Key frame shift crank bracket", "", "pedals", "Bracket under the key bed that the crank turns in."),
    "2A": ("Key frame return spring", "", "keys", "Sprung arm that pushes the key frame back to the bass."),
    "2B": ("Key frame return spring bracket", "", "keys", "Bracket under the key bed that the return spring turns in."),
}  # fmt: skip

DRAWN_FRAME = ("2A", "2B")  # after the key frame
DRAWN_TRAPWORK = ("92-L", "90-L", "90B-L", "90C-L", "90D-L", "93A-L", "93-L")  # after the sostenuto's


def part(part_id: str, shapes: tuple[Shape, ...], src: str, note: str, anchor: str, across: Band) -> Part:
    name, aka, system, desc = NAMES[part_id]
    return Part(part_id, name, aka, system, anchor, desc, shapes, src, note, across=across)


def side(loop: Loop, x: tuple[float, float], m: str) -> Side:
    return Side(tuple(loop), x[0], x[1], m)


def disc(centre: Point, r: float, x: tuple[float, float], m: str) -> Side:
    """A round pin or coil along x, from the side."""
    (loop,) = outlines(Circle(centre[0], centre[1], r, m))
    return side(loop, x, m)


def cheeks(centre: Point, half: float, bottom: float, m: str) -> tuple[Side, Side]:
    """A bracket's two cheeks either side of X_BACK, hanging from the key bed's underside to bottom."""
    z, _ = centre
    loop = rect(z - half, bottom, 2 * half, KEY_BED_UNDERSIDE - bottom)
    return side(loop, (X_BACK[0] - 4.0, X_BACK[0]), m), side(loop, (X_BACK[1], X_BACK[1] + 4.0), m)


PIN_X: tuple[float, float] = (X_BACK[0] - 4.0, X_BACK[1] + 4.0)


def parts(p: Pose, moved: dict[str, float]) -> dict[str, Part]:
    """The soft pedal's parts, posed by the press p; moved: how far each anchor has moved from the
    drawing (the rod is cut to fit)."""
    r = rig(p.frame_up)
    bodies = body_moves(p)

    def on(body: str, *shapes: Shape) -> tuple[Shape, ...]:
        return tuple(moved_part_shape(s, bodies[body]) for s in shapes)

    out: dict[str, Part] = {}
    zc = ROD_Z
    # The left pedal, its rod and nut: the damper pedal's, working the lever.
    nut_x, nut_w, nut_h = pedals.NUT
    nut_top = LEATHER[1] + moved["keyBed"] - r.nut_gap
    rod = Line(((pedals.ROD_X, nut_top - nut_h), pedals.FOOT), pedals.ROD, "steel")
    nut = Rect(nut_x, nut_top - nut_h, nut_w, nut_h, "steel", r=1.2)
    out["88A-L"] = pedals.part(
        "88A-L",
        on("softPedal", pedals.PEDAL),
        "design",
        f"{OWNER}: the ported pedal, turning on its pin.",
        "floor",
        (zc - 12.5, zc + 12.5),
    )
    out["88C-L"] = pedals.part(
        "88C-L", on("softPedal", pedals.BOOT), "estimate", "As ported.", "floor", (zc - 9.5, zc + 9.5)
    )
    out["89-L"] = pedals.part(
        "89-L",
        on("softPedalRod", rod),
        "design",
        f"{OWNER}: up to the soft pedal lever.",
        "floor",
        (zc - 6.0, zc + 6.0),
    )
    out["89A-L"] = pedals.part(
        "89A-L",
        on("softPedalRod", nut),
        f"{PIO}, p. 180",
        f"Set so the pedal goes down only {FREE_PLAY} mm at its front before the key frame shifts "
        "(almost no free play).",
        "floor",
        (zc - 6.0, zc + 6.0),
    )
    # The lever: its beam from its hinge to the pedal rod, and its side arm out over the rod.
    beam = rect(HINGE[0] - 8.0, LEVER_Y, LEVER_END - HINGE[0] + 8.0, LEVER_H)
    arm = rect(ARM_Z[0], LEVER_Y, ARM_Z[1] - ARM_Z[0], LEVER_H)
    out["90-L"] = part(
        "90-L",
        on("softLever", side(beam, X_BACK, "maple"), side(arm, ARM_X, "maple")),
        "design",
        f"{OWNER}: hinged at the bass end, behind the front leg; it lifts the crank near its hinge, so the "
        "pedal's push is geared down.",
        "keyBed",
        placement.SLICE,
    )
    out["90B-L"] = part(
        "90B-L",
        on("softLever", side(rect(*LEATHER), ARM_X, "leather")),
        "design",
        f"{OWNER}: under the lever's side arm, over the pedal rod's nut.",
        "keyBed",
        placement.SLICE,
    )
    out["90C-L"] = part(
        "90C-L",
        on("softLever", side(rect(*TIP_FELT), X_BACK, "felt_green")),
        "design",
        f"{OWNER}: under the crank's short arm.",
        "keyBed",
        placement.SLICE,
    )
    capstan = Rect(sum(X_BACK) / 2 - CAPSTAN / 2, r.capstan, CAPSTAN, KEY_BED_UNDERSIDE - r.capstan, "steel",
                   z=(CAPSTAN_Z - CAPSTAN / 2, CAPSTAN_Z + CAPSTAN / 2))  # fmt: skip
    out["90D-L"] = part(
        "90D-L",
        (capstan,),
        f"{PIO}, p. 180",
        f"Turned down to stop the lever where the key frame has shifted {SHIFT:.2f} mm: the hammer's head "
        "between middle C's left string and the next note's.",
        "keyBed",
        placement.SLICE,
    )
    out["92-L"] = part(
        "92-L",
        (*cheeks(HINGE, 8.0, LEVER_Y - 4.0, "maple"), disc(HINGE, PIN_R, PIN_X, "steel")),
        "design",
        f"{OWNER}: screwed under the key bed, the lever pinned between its cheeks.",
        "keyBed",
        placement.SLICE,
    )
    # The crank: its upright arm up through the key bed to the frame's left end, its short arm over the
    # lever's tip felt.
    upright, short = crank_loops(p.frame_up)
    out["93-L"] = part(
        "93-L",
        on("shiftCrank", side(upright, X_BACK, "maple"), side(short, X_BACK, "maple")),
        "design",
        f"{OWNER}: up through a slot in the key bed; its arms geared so the pedal shifts the frame a few mm.",
        "keyBed",
        placement.SLICE,
    )
    out["93A-L"] = part(
        "93A-L",
        (*cheeks(CRANK, 7.0, CRANK[1] - 4.0, "maple"), disc(CRANK, PIN_R, PIN_X, "steel")),
        "design",
        f"{OWNER}: screwed under the key bed, the crank pinned between its cheeks.",
        "keyBed",
        placement.SLICE,
    )
    # The return spring: a sprung arm up through the key bed to the frame's right end, its coil round
    # its pin.
    out["2A"] = part(
        "2A",
        on("returnSpring", side(spring_loop(p.frame_up), X_BACK, "steel"), disc(SPRING, COIL, X_BACK, "steel")),
        f"{PIO}, pp. 137, 155",
        f"On the key frame's right side; a sprung arm, up through a slot in the key bed (a design, {OWNER}).",
        "keyBed",
        placement.SLICE,
    )
    out["2B"] = part(
        "2B",
        (*cheeks(SPRING, 7.0, SPRING[1] - COIL - 2.0, "maple"), disc(SPRING, PIN_R, PIN_X, "steel")),
        "design",
        f"{OWNER}: screwed under the key bed, the spring pinned between its cheeks.",
        "keyBed",
        placement.SLICE,
    )
    return out


# The key frame and its rails, across the keyboard.


def slots() -> list[Band]:
    """Where the frame is slotted behind SLOT_X (z, at rest): round the sostenuto dowel and the pitman,
    wide enough for the shift."""
    z_dowel = sum(sostenuto.Z_LINK) / 2
    z_pitman = placement.PEDAL_Z["right"]
    holes = [(z_dowel - sostenuto.DOWEL / 2, z_dowel + sostenuto.DOWEL / 2),
             (z_pitman - pedals.PITMAN / 2, z_pitman + pedals.PITMAN / 2)]  # fmt: skip
    return [(lo - SHIFT - SLOT_CLEAR, hi + SLOT_CLEAR) for lo, hi in sorted(holes)]


def between(band: Band, cuts: list[Band]) -> list[Band]:
    """The band with the cuts taken out."""
    out, lo = [], band[0]
    for a, b in cuts:
        out.append((lo, a))
        lo = b
    return [*out, (lo, band[1])]


def framed(part_: Part) -> Part:
    """A frame part, across the keyboard: slotted behind SLOT_X."""
    pieces = between(Z_FRAME, slots())
    shapes: list[Shape] = []
    for s in part_.shapes:
        xs = [x for loop in outlines(s) for x, _ in loop]
        if max(xs) <= SLOT_X:
            shapes.append(across(s, *Z_FRAME))
        elif isinstance(s, Rect) and s.x < SLOT_X:
            shapes.append(replace(s, w=SLOT_X - s.x, z=Z_FRAME))
            back = replace(s, x=SLOT_X, w=s.x + s.w - SLOT_X)
            shapes.extend(across(back, *b) for b in pieces)
        else:
            shapes.extend(across(s, *b) for b in pieces)
    note = "Across the keyboard between the end blocks, slotted where the dowels come up behind it."
    return replace(part_, shapes=tuple(shapes), across=Z_FRAME, note=f"{part_.note} {note}".strip())


__all__ = [
    "BODY", "BODY_ANCHOR", "BODY_PARENT", "DRAWN_FRAME", "DRAWN_TRAPWORK", "FRAME", "framed", "parts", "report",
    "side_turns", "slide", "slides", "travel",
]  # fmt: skip
