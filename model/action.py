"""Middle C's key and action (step 2.1): drawn at rest round the hammer's knuckle, and posed through a
slow press of the key, deterministically.

The key is a seesaw on the balance rail. Its capstan lifts the wippen, which turns on its centre pin
at the back. The wippen carries the jack, standing just under the knuckle, and the repetition lever,
whose cloth the knuckle rests on. Pressed slowly, the key lifts the wippen, and the repetition lever
and the jack lift the hammer together. Near the end the drop screw stops the repetition lever's nose,
and the jack lifts the hammer alone, until its tender meets the let-off button and the jack trips out
from under the knuckle, the hammer about 1.5 mm from the string. The hammer drops back onto the
repetition lever, and the key goes on down to the front rail punching: the aftertouch. The hammer
never flies: it always rests on something (the owner's principle, 2026-12-11).

A pose is the press from rest down to a key depth, so it is the same every time. The regulation is
hardcoded (the owner's decision, 2026-12-12): the key dip, let-off, drop and aftertouch are Igrec's
figures, and the parts that set them are placed to meet them: the front rail's height, the capstan's
place along the key, the let-off button, the drop screw and the backcheck.

Coordinates are the section's, in the keyboard anchor's frame as drawn; the hammer hangs from the
plate anchor, so its points are moved by the two anchors' difference (rel) to meet the action.
Angles are degrees, anticlockwise (x towards the tail, y up).
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache

from model import keys, string_path
from model.section_types import Part
from model.shapes import Line, Loop, Point, Poly, Rect, Shape, Vec3, rotated
from model.wire_path import Bend, Corner, Run, dot, sub, unit

PIO = string_path.PIO
OWNER = "the owner's design, 2026-12-12"

# The regulation (Igrec, Pianos Inside Out, 2013).
DIP = 10.0  # mm: the key's dip at the touch point; 9.5-10.5 in most grands (p. 165)
AFTERTOUCH = 1.0  # mm: the key's travel after let-off (p. 173)
LET_OFF = 1.5  # mm: the hammer's crown from the string where the jack trips, under plain strings (p. 171)
DROP = 1.5  # mm: how far the hammer drops after let-off, with the key held down (p. 173)
JACK_CLEAR = 0.1  # mm: the jack under the knuckle, at rest (p. 177)
REST_CLEAR = 3.0  # mm: the shank rest felt under the shank, at rest (p. 178)
BACKCHECK_CLEAR = 3.0  # mm: the hammer's tail from the backcheck at let-off, 2-4 mm on short keys (p. 368)
TOUCH_IN = 13.0  # mm: the touch point, in from the key's front, where the dip is measured (p. 280)

# The key (keys.py, step 1.5b): its front, its top at the touch point, the top of the balance rail bearing
# it rocks on, and its stick's top, straight from its front to its tail.
KEY_FRONT = keys.FRONT
KEY_TOP_FRONT = keys.STICK_TOP[0][1] + keys.TOP_THICK  # the white key top's top
BALANCE: Point = keys.BALANCE
KEY_TOP: tuple[Point, Point] = keys.STICK_TOP
KEY_UNDERSIDE_FRONT: Point = keys.UNDERSIDE[0]  # the key's front bottom corner, which meets the punching

# The front rail and its punchings: the rail stands on the key frame (665.9); the punchings stack on it.
FRAME_TOP = 665.9
FRONT_PIN_TOP = 696.7  # the front key pin's top, as ported; it stands in the rail, down to the frame
PUNCHING = 3.6  # the cloth punching, thick
PAPER = 0.6  # the paper punchings under it

# The action stack, drawn round the knuckle and the wippen's centre pin where the defaults put them
# (redrawn in step 1.5a, under the strings lowered to 7 5/8 in; re-based in 1.5b round the spread measured
# straight): the wippen's centre pin stands WIPPEN_DROP below the hammer's and SPREAD from it in a straight
# line, from Steinway's figures, so SPREAD_ALONG behind it. If the sliders move the
# hammer, stack() carries the drawing: along the action it is stretched between the knuckle and the
# wippen's pin, so the jack stays under the knuckle and the wippen reaches back to its pin; up and down,
# everything on the wippen and its rails goes with the wippen's pin, and what meets the hammer (the
# jack's top, the repetition lever) is placed from the knuckle, so the jack and the posts take up the
# difference.
KNUCKLE_DRAWN: Point = (367.58, 780.16)
WIPPEN_PIN: Point = (448.38, 731.27)
SPREAD = 112.0  # mm: the hammer's centre pin to the wippen's, a straight line (see the wippen's note)
WIPPEN_DROP = 63.4  # mm: the wippen's centre pin below the hammer's (see the wippen's note)
SPREAD_ALONG = math.sqrt(SPREAD**2 - WIPPEN_DROP**2)  # mm: so the wippen's pin is this far behind the hammer's
SPREAD_SRC = (
    f"the action spread, the hammer's centre pin to the wippen's, 112-114 mm in modern grands ({PIO}, "
    "pp. 282-283) and 111.5-114 mm (Erwin, Using the Erwin Action Ratio Gauge, 2019, a supplier's guide); "
    "Steinway's post-1984 figure 4 25/64 in, 111.5 mm (PTG forum, Steinway action spread, 2024: forum, "
    "relaying a spec sheet). A straight line between the two centre pins, as Igrec draws it (p. 282, Figure 465)"
)
DROP_SRC = (
    "Steinway's centre pins above the key bed, the hammer's 146 mm and the wippen's 82.6 mm, so 63.4 mm "
    "apart (PTG forum, What's more important: correct shank/wippen center pin distance to key bed or to "
    "bottom of string, 2023: forum, relaying the spec; a 1922 O measured 145 and 80.4); a Baldwin's 64 mm "
    "(PTG forum, Action spread, 2022)"
)
# The wippen's underside over the capstan: low enough (step 1.5b) that the balance point, the capstan's
# contact with the heel felt and the wippen's centre pin lie on one line at half the key's travel, within
# 0.1 mm at the defaults (Igrec's magic line, within +-2 mm: Pianos Inside Out, pp. 314, 378); the report
# gives the miss. The prototype's 719.4 missed it by 9 mm.
HEEL = 710.0
HEEL_FELT = 2.9
# Behind the repetition lever's post its top falls away under the lever's tail and the shank rest rail,
# and rises again round its centre pin; its heel runs low under the capstan, then rises over the wippen
# rail to the flange.
WIPPEN: tuple[Point, ...] = (
    (349.6, 740.3), (358.8, HEEL), (424.0, HEEL), (437.0, 720.0), (454.3, 725.3), (454.3, 735.5), (445.3, 735.5),
    (442.3, 732.0), (423.3, 732.0), (417.3, 735.0), (411.4, 735.0), (402.0, 746.3), (393.0, 746.3), (372.6, 747.8),
    (372.6, 754.3), (361.1, 754.3), (361.1, 747.8), (349.6, 747.8),
)  # fmt: skip
JACK_PIN_Y = 752.3
JACK_BOTTOM = 749.3
TOE_TOP = 755.3
TENDER: tuple[float, float, float] = (326.1, 10.0, 3.0)  # its front, length and thickness
REP_PIN_X = 397.5
REP_REAR = 421.9  # the repetition lever's tail
REP_WOOD = 8.0  # its thickness
CLOTH = 1.2  # the repetition lever's cloth under the knuckle
NOSE_DROP = 6.0  # how far its nose falls from the cloth's front to its front end
SPRING_X = 386.4
SPRING_SEAT = 747.2  # the repetition spring's seat on the wippen
JACK_SCREW_Y = 744.8  # the jack regulating screw's foot, in the wippen
FELT_BLOCK = 14.0  # the felt block on the repetition lever's nose, long
DROP_SCREW_AT = 14.0  # the drop screw's axis, in front of the hammer's centre pin: over the felt block's
# middle, so it meets it wherever the wippen has carried it, and clear of the shank's yoke in the flange
SEAT_36A: tuple[float, float] = (411.4, 735.0)  # where the regulating button sits on the wippen
POST_SEAT = 746.3
LET_OFF_RAIL: tuple[float, float, float, float] = (318.0, 768.5, 17.5, 8.0)  # under the hammer rail
REST_RAIL_X = 424.3  # the shank rest rail, between the repetition lever's tail and the wippen flange
REST_RAIL = 5.75  # its height, under its felt (its underside 742.2 at the defaults, over the wippen's)
SPOON: tuple[float, float, float] = (
    418.0,
    707.5,
    3.0,
)  # the spoon under the heel's back, its height (unused: the key lifts the damper)
WIPPEN_FLANGE: tuple[float, float, float, float] = (442.3, 719.3, 12.0, 17.0)  # round the centre pin, on its rail
WIPPEN_RAIL: tuple[float, float, float, float] = (440.3, 711.0, 18.0, 8.5)  # under the flange, over the key's rise

# The backcheck and its wire (parts 22 and 23, #432): CAD solids (cad/backcheck.py), drawn from these.
WNG_BACKCHECKS = (
    "Wessell, Nickel & Gross, How to install backchecks, rev. 7, 2009, "
    "https://technicians.wessellnickelandgross.com/media/pdfs/install_backchecks.pdf (read 2026-12-22)"
)
BACKCHECK_LEATHERS = (
    "buckskin over felt on WNG's (https://technicians.wessellnickelandgross.com/action-parts/back-checks); leather "
    "glued over an under-felt on older grands (PTG forum, https://my.ptg.org/discussion/gluing-backcheck-leather); the "
    "leather about 0.0725 in, 1.8 mm, as sold for grands (Howard Piano Industries, "
    "https://www.howardpianoindustries.com/piano-action-leather-buckskin/), or 1.0-1.5 mm (a hobbyist's advice, "
    "https://www.mmdigest.com/archives/Digests/199812/1998.12.26.09.html); all read 2026-12-22"
)
CHECKING = (
    "1/2 to 5/8 in from the hammer's top to the string (Howard Piano Industries, "
    "https://www.howardpianoindustries.com/adjusting-a-grand-pianos-backcheck-distance/), preferably 5/8 (a "
    "technician, PTG forum, https://my.ptg.org/discussion/1933-schiller-grand-regulation-specs); both read 2026-12-22"
)
BACKCHECK_CATCH = 15.9  # mm: the crown under the string where the tail first touches the catching face, the key at its
# dip (5/8 in, CHECKING); with BACKCHECK_CLEAR it sets the face's lean
RENNER_BACKCHECKS = f"{string_path.RENNER_2025}, pp. 24 and 30 (backchecks with wires, backcheck leather)"
BACKCHECK_BELOW = 24.0  # mm: the head, down from the tail's level at let-off (design: the tail lands 15 mm down)
BACKCHECK_ABOVE = 3.0  # mm: its round top, up from there (design: higher, and it nears the hammer's felt at rest;
# lower, and the round takes the leather further from the tail at let-off, let_off_gap)
BACKCHECK_THICK = 10.0  # mm: from the catching face to the wood's back, square to the face (the owner's design)
BACKCHECK_LEATHER = 1.5  # mm: the leather, one strip of even thickness (design, within BACKCHECK_LEATHERS)
BACKCHECK_WRAP = 6.0  # mm: how far the leather runs down the back below the round (design)
BACKCHECK_FELT_DOWN = 19.0  # mm: the cushion's blunt lower end, down from the tail's level at let-off (design: the
# tail lands over felt, with about 4 mm of it below)
BACKCHECK_FELT_LOW = 1.5  # mm: the cushion's thickness at its lower end (design)
BACKCHECK_FELT_HIGH = 2.5  # mm: and where the round top begins (design)
BACKCHECK_LINE = 6.25  # mm: the wire's end in the wood, back from the catching face (design)
BACKCHECK_WIRE = 1.8  # mm: the wire's diameter (the owner's design)
BACKCHECK_FOOT = 482.0  # where the wire stands in the key, along it (the owner's design)
BACKCHECK_IN_KEY = 15.0  # mm: how deep it stands in the key (design: it leaves 2.2 mm of wood under it, as WNG's
# hole stops 1.5-3 mm short of the key's underside); the key's hole, for #328 to cut: this deep, the wire across
BACKCHECK_IN_BLOCK = 14.0  # mm: how far it runs up the block's middle, 2 mm past halfway (design)
BACKCHECK_NECK = 4.0  # mm: it comes into line with the block this far below it, a bend between (design)
BACKCHECK_BEND = 5.0  # mm: its two bends' radius, of its centre line, where there's room (design)
BACKCHECK_STRAIGHT = 0.5  # mm: the least straight wire left either side of a bend (design)
BACKCHECK_UNDER = 2.0  # mm: the wire's knee under the hammer head's lowest corner at rest, and the wire's surface
# from the head
BACKCHECK_LOW = 3.0  # mm: the knee over the key's top, at the least (design)

# Bodies a pose turns, each by its own angle about its own pin, nested where one rides on another.
Moves = tuple[tuple[Point, float], ...]


@dataclass(frozen=True)
class Rig:
    """The action at rest, its regulation solved: everything a pose needs."""

    rel: float  # the plate anchor above the keyboard anchor, beyond the drawing's
    g: string_path.Geometry
    v: tuple[tuple[str, float], ...]
    pivot: Point  # the hammer's centre pin, in the keyboard frame
    knuckle: Point  # the knuckle's centre at rest
    shift: Point  # where the stack's drawing goes: along the action, the knuckle's move; up, the wippen pin's
    stretch: float  # how much the stack's drawing is stretched along the action, about the knuckle
    rep_line: tuple[Point, float]  # a point on the cloth's top and its slope
    capstan_x: float
    button_y: float  # the let-off button's underside
    drop_y: float  # the drop screw's tip
    escape: float  # the key depth where the jack trips out from under the knuckle


@dataclass(frozen=True)
class Pose:
    """The angles of a press to some depth: the key, the wippen, the jack and the repetition lever (on
    the wippen), and the hammer's swing down from the strike (string_path's swing). sustain is how far
    the sustain pedal is pressed (mm at its front), which the action ignores and the pedals and damper
    follow (pedals.py); sostenuto, how far the middle pedal is, and held, whether its rod holds the
    damper up (sostenuto.py); soft, how far the left pedal is, which shifts the key frame (shift.py),
    and frame_up, how far the key frame stands above the key bed beyond the drawing's (the keyboard
    anchor's), which the soft pedal's chain reaches up to; and lid, the Lid slider's pose (lid.stick: 0
    closed, 1 on the short stick, 2 on the long), which turns the lid and the prop (lid.py, prop.py)."""

    depth: float
    key: float
    wippen: float
    jack: float
    rep: float
    swing: float
    sustain: float = 0.0
    sostenuto: float = 0.0
    held: bool = False
    soft: float = 0.0
    frame_up: float = 0.0
    lid: float = 0.0


# Geometry.


def turn(p: Point, c: Point, a: float) -> Point:
    t = math.radians(a)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(t) - y * math.sin(t), c[1] + x * math.sin(t) + y * math.cos(t))


def moved_loop(loop: Loop, moves: Moves) -> Loop:
    for c, a in moves:
        loop = [turn(p, c, a) for p in loop]
    return loop


def moved_shape(shape: Shape, moves: Moves) -> Shape:
    for c, a in moves:
        if a:
            shape = rotated(shape, c, a)
    return shape


def overlap(a: Loop, b: Loop) -> bool:
    """Whether two convex outlines overlap (by more than touching): no axis separates them."""
    for poly in (a, b):
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1], strict=True):
            nx, ny = y0 - y1, x1 - x0
            length = math.hypot(nx, ny)
            if length < 1e-12:
                continue
            nx, ny = nx / length, ny / length
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) <= min(pb) + 1e-9 or max(pb) <= min(pa) + 1e-9:
                return False
    return True


def boundary(f: Callable[[float], bool], lo: float, hi: float, steps: int = 26) -> tuple[float, float]:
    """Where f turns from False (at lo) to True (at hi): the last False and first True found."""
    for _ in range(steps):
        mid = (lo + hi) / 2
        if f(mid):
            hi = mid
        else:
            lo = mid
    return lo, hi


def top_over(loop: Loop, x0: float, x1: float) -> float:
    """The highest point of an outline over x0..x1."""
    ys = [y for x, y in loop if x0 <= x <= x1]
    for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1], strict=True):
        for x in (x0, x1):
            if min(ax, bx) <= x <= max(ax, bx) and ax != bx:
                ys.append(ay + (by - ay) * (x - ax) / (bx - ax))
    return max(ys)


def rect(x: float, y: float, w: float, h: float) -> Loop:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def key_top(x: float) -> float:
    (x0, y0), (x1, y1) = KEY_TOP
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


@lru_cache(maxsize=4096)
def key_angle(depth: float) -> float:
    """The key's angle when its touch point has gone down by depth."""
    p = (KEY_FRONT + TOUCH_IN, KEY_TOP_FRONT)
    return boundary(lambda a: KEY_TOP_FRONT - turn(p, BALANCE, a)[1] >= depth, 0.0, 10.0)[1]


# The rig: the action at rest.


def hammer_at(rig: Rig, swing: float, u: float, n: float) -> Point:
    """A point of the hammer, given where it is at the strike (string_path's u, n), swung down by swing,
    in the keyboard frame."""
    x, y = replace(rig.g, swing=swing).hammer(u, n)
    return (x, y + rig.rel)


def knuckle_centre(rig: Rig, swing: float) -> Point:
    s = dict(rig.v)["shankThickness"]
    return hammer_at(rig, swing, *string_path.knuckle_at(s))


def knuckle_hits(rig: Rig, swing: float, loop: Loop) -> bool:
    """Whether the knuckle (a true circle, a little larger than its drawn outline) overlaps a convex
    outline."""
    c = knuckle_centre(rig, swing)
    inside = True
    nearest = math.inf
    for a, b in zip(loop, loop[1:] + loop[:1], strict=True):
        ex, ey = b[0] - a[0], b[1] - a[1]
        if ex * (c[1] - a[1]) - ey * (c[0] - a[0]) < 0:
            inside = False
        t = max(0.0, min(1.0, ((c[0] - a[0]) * ex + (c[1] - a[1]) * ey) / (ex * ex + ey * ey)))
        nearest = min(nearest, math.dist(c, (a[0] + t * ex, a[1] + t * ey)))
    return inside or nearest < string_path.KNUCKLE - 1e-9


def crown_gap(rig: Rig, swing: float) -> float:
    """The hammer's crown below the string (the string's underside), at a swing."""
    v = dict(rig.v)
    x, y = replace(rig.g, swing=swing).hammer(v["hammerDistance"], v["bore"])
    return rig.g.speaking_y(x) - rig.g.r - y


def swing_at_gap(rig: Rig, gap: float) -> float:
    return boundary(lambda s: crown_gap(rig, s) >= gap, -2.0, rig.g.swing + 5)[1]


def stack(rig: Rig, p: Point) -> Point:
    """A point of the stack's drawing (designed round KNUCKLE_DRAWN and WIPPEN_PIN), where the rig puts it:
    stretched along the action between the knuckle and the wippen's pin, moved up with the wippen's pin."""
    x0 = KNUCKLE_DRAWN[0]
    return (x0 + rig.shift[0] + (p[0] - x0) * rig.stretch, p[1] + rig.shift[1])


def rep_top(rig: Rig, x: float) -> float:
    """The repetition lever cloth's top, at rest."""
    (px, py), m = rig.rep_line
    return py + m * (x - px)


def pins(rig: Rig) -> tuple[Point, Point, Point]:
    """The wippen's, jack's and repetition lever's centre pins, at rest."""
    kx = rig.knuckle[0]
    rep_y = rep_top(rig, stack(rig, (REP_PIN_X, 0))[0]) - CLOTH - REP_WOOD / 2
    return (
        stack(rig, WIPPEN_PIN),
        (kx - 0.5, stack(rig, (0.0, JACK_PIN_Y))[1]),
        (stack(rig, (REP_PIN_X, 0))[0], rep_y),
    )


def jack_loop(rig: Rig) -> Loop:
    """The jack: its leg up to just under the knuckle, its toe forward to the tender."""
    kx, ky = rig.knuckle
    top = ky - string_path.KNUCKLE - JACK_CLEAR
    front = stack(rig, (TENDER[0] - 1.0, 0))[0]
    bottom, toe = stack(rig, (0, JACK_BOTTOM))[1], stack(rig, (0, TOE_TOP))[1]
    return [(front, bottom), (kx + 3.0, bottom), (kx + 3.0, top), (kx - 4.0, top), (kx - 4.0, toe), (front, toe)]


def jack_top(rig: Rig) -> Loop:
    """The jack's top, for its contact with the knuckle."""
    kx, ky = rig.knuckle
    top = ky - string_path.KNUCKLE - JACK_CLEAR
    return rect(kx - 4.0, top - 10.0, 7.0, 10.0)


def tender_loop(rig: Rig) -> Loop:
    """The tender, glued half a millimetre into the toe."""
    x, w, h = TENDER
    sx, sy = stack(rig, (x, TOE_TOP - 0.5))
    return rect(sx, sy, w, h + 0.5)


def cloth_loop(rig: Rig) -> Loop:
    kx = rig.knuckle[0]
    x0, x1 = kx - 9.0, kx + 9.0
    return [(x0, rep_top(rig, x0) - CLOTH), (x1, rep_top(rig, x1) - CLOTH), (x1, rep_top(rig, x1)),
            (x0, rep_top(rig, x0))]  # fmt: skip


def rep_loops(rig: Rig) -> tuple[Loop, Loop]:
    """The repetition lever's wood and the felt block on its nose."""
    kx = rig.knuckle[0]
    x0 = kx - 9.0
    xr = stack(rig, (REP_REAR, 0))[0]
    xn = rig.pivot[0] - string_path.FLANGE_FRONT + 1.0  # its nose, under the drop screw
    w0, wr = rep_top(rig, x0) - CLOTH, rep_top(rig, xr) - CLOTH
    nose = w0 - NOSE_DROP
    wood = [(xn, nose - 7.0), (x0, w0 - REP_WOOD), (xr, wr - REP_WOOD), (xr, wr), (x0, w0), (xn, nose)]
    slope = NOSE_DROP / (x0 - xn)
    end = xn + FELT_BLOCK
    felt = [(xn, nose), (end, nose + FELT_BLOCK * slope), (end, nose + FELT_BLOCK * slope + 2.0), (xn, nose + 2.0)]
    return wood, felt


def drop_screw_loop(rig: Rig) -> Loop:
    px, py = rig.pivot
    x = px - DROP_SCREW_AT - 1.8
    top = py - string_path.FLANGE_HALF + 4.0
    return rect(x, rig.drop_y, 3.6, top - rig.drop_y)


def button_loop(rig: Rig) -> Loop:
    x, w, _ = TENDER
    return rect(stack(rig, (x, 0))[0], rig.button_y, w, 4.0)


def heel_loop(rig: Rig) -> Loop:
    y = stack(rig, (0, HEEL))[1]
    return rect(rig.capstan_x - 10.0, y - HEEL_FELT, 20.0, HEEL_FELT)


def capstan_shape(rig: Rig) -> Rect:
    x = rig.capstan_x
    top = stack(rig, (0, HEEL))[1] - HEEL_FELT
    bottom = key_top(x) - 5.0
    return Rect(x - 3.55, bottom, 7.1, top - bottom, "brass", r=1.2)


def make_rig(v: dict[str, float], rel: float, capstan_x: float, button_y: float, drop_y: float) -> Rig:
    g = string_path.geometry(v)
    pivot = (g.pivot[0], g.pivot[1] + rel)
    s = v["shankThickness"]
    probe = Rig(rel, g, tuple(sorted(v.items())), pivot, (0, 0), (0, 0), 1.0, ((0, 0), 0), 0, 0, 0, 0)
    knuckle = hammer_at(probe, g.swing, *string_path.knuckle_at(s))
    # The cloth's top runs parallel to the shank, tangent to the knuckle from below.
    (ax, ay), (bx, by) = hammer_at(probe, g.swing, 0, 0), hammer_at(probe, g.swing, 100, 0)
    slope = (by - ay) / (bx - ax)
    phi = math.atan(slope)
    r = string_path.KNUCKLE
    tangent = (knuckle[0] + r * math.sin(phi), knuckle[1] - r * math.cos(phi))
    pin = (pivot[0] + SPREAD_ALONG, pivot[1] - WIPPEN_DROP)  # the wippen's centre pin
    shift = (knuckle[0] - KNUCKLE_DRAWN[0], pin[1] - WIPPEN_PIN[1])
    stretch = (pin[0] - knuckle[0]) / (WIPPEN_PIN[0] - KNUCKLE_DRAWN[0])
    return Rig(rel, g, probe.v, pivot, knuckle, shift, stretch, (tangent, slope), capstan_x, button_y, drop_y, 0.0)


# A pose: each body falls, or is pushed, until it meets what holds it.


def key_moves(rig: Rig, angle: float) -> Moves:
    return ((BALANCE, angle),)


def wippen_moves(rig: Rig, angle: float) -> Moves:
    return ((pins(rig)[0], angle),)


def wippen_angle(rig: Rig, key: float) -> float:
    """The wippen resting on the capstan: it falls (turns anticlockwise) until its heel meets it."""
    c = capstan_shape(rig)
    cap = moved_loop(rect(c.x, c.y, c.w, c.h), key_moves(rig, key))  # its corners, without the rounding
    heel = heel_loop(rig)
    return boundary(lambda a: overlap(moved_loop(heel, wippen_moves(rig, a)), cap), -20.0, 5.0)[0]


def jack_angle(rig: Rig, wippen: float) -> float:
    """The jack at its stop, or turned forward where the let-off button holds its tender down."""
    wip = wippen_moves(rig, wippen)
    jack_pin = pins(rig)[1]
    button = button_loop(rig)

    def hits(a: float) -> bool:
        return overlap(moved_loop(tender_loop(rig), ((jack_pin, a), *wip)), button)

    return 0.0 if not hits(0.0) else boundary(lambda a: not hits(a), 0.0, 30.0)[1]


def rep_angle(rig: Rig, wippen: float) -> float:
    """The repetition lever at its stop, or turned (nose down) where the drop screw holds it."""
    wip = wippen_moves(rig, wippen)
    rep_pin = pins(rig)[2]
    screw = drop_screw_loop(rig)
    felt = rep_loops(rig)[1]

    def hits(a: float) -> bool:
        return overlap(moved_loop(felt, ((rep_pin, a), *wip)), screw)

    return 0.0 if not hits(0.0) else boundary(lambda a: not hits(a), 0.0, 30.0)[1]


def resting_swing(rig: Rig, support: Loop) -> float:
    """The hammer falling (its swing growing) until the knuckle meets support."""
    return boundary(lambda s: knuckle_hits(rig, s, support), -2.0, rig.g.swing + 10.0)[0]


def jack_support(rig: Rig, wippen: float, jack: float) -> tuple[float, bool]:
    """Where the jack would hold the hammer, and whether it does: not if the knuckle would sit on the
    jack's rear corner, which tips the jack forward from under it (it has tripped)."""
    moves = ((pins(rig)[1], jack), *wippen_moves(rig, wippen))
    top = moved_loop(jack_top(rig), moves)
    s = resting_swing(rig, top)
    s_ = dict(rig.v)["shankThickness"]
    c = hammer_at(rig, s, *string_path.knuckle_at(s_))
    (fx, fy), (rx, ry) = top[3], top[2]  # its top's front and rear corners
    t = ((c[0] - fx) * (rx - fx) + (c[1] - fy) * (ry - fy)) / ((rx - fx) ** 2 + (ry - fy) ** 2)
    return s, t <= 1.0


def rep_support(rig: Rig, wippen: float, rep: float) -> float:
    moves = ((pins(rig)[2], rep), *wippen_moves(rig, wippen))
    return resting_swing(rig, moved_loop(cloth_loop(rig), moves))


def pose_with(rig: Rig, depth: float, tripped: bool) -> Pose:
    key = key_angle(depth)
    wippen = wippen_angle(rig, key)
    jack = jack_angle(rig, wippen)
    rep = rep_angle(rig, wippen)
    on_rep = rep_support(rig, wippen, rep)
    if not tripped:
        on_jack, holds = jack_support(rig, wippen, jack)
        return Pose(depth, key, wippen, jack, rep, min(on_rep, on_jack) if holds else on_rep)
    # Tripped: the hammer rests on the repetition lever, the jack pressed against the knuckle's front by
    # its spring, unless the let-off button holds it further forward.
    moves = wippen_moves(rig, wippen)

    def hits(a: float) -> bool:
        return knuckle_hits(rig, on_rep, moved_loop(jack_top(rig), ((pins(rig)[1], a), *moves)))

    clear = 0.0 if not hits(jack) else boundary(lambda a: not hits(a), jack, jack + 30.0)[1]
    return Pose(depth, key, wippen, max(jack, clear), rep, on_rep)


def escape_depth(rig: Rig) -> float:
    """The key depth where the jack trips: the knuckle would sit on its rear corner."""

    def tripped(d: float) -> bool:
        key = key_angle(d)
        wippen = wippen_angle(rig, key)
        return not jack_support(rig, wippen, jack_angle(rig, wippen))[1]

    return DIP + 1.0 if not tripped(DIP + 1.0) else boundary(tripped, 0.0, DIP + 1.0)[1]


def pose(rig: Rig, depth: float) -> Pose:
    """The press from rest to depth (0 to DIP, at the touch point). At rest, exactly as drawn: the
    contacts the solver would find there are the ones the rest pose is drawn with."""
    depth = min(max(depth, 0.0), DIP)
    if depth == 0.0:
        return Pose(0.0, 0.0, 0.0, 0.0, 0.0, rig.g.swing)
    return pose_with(rig, depth, depth >= rig.escape)


# The regulation, solved.


@lru_cache(maxsize=64)
def rig_for(v_items: tuple[tuple[str, float], ...], rel: float) -> Rig:
    """The action for the string path's values (sorted items) and the anchors' difference, regulated."""
    rig = make_rig(dict(v_items), rel, 390.0, OUT_OF_REACH, OUT_OF_REACH)
    target = LET_OFF
    for _ in range(3):
        rig = replace(rig, capstan_x=capstan_for(rig, target))
        rig = replace(rig, drop_y=drop_screw_for(rig))
        rig = replace(rig, button_y=button_for(rig, target))
        rig = replace(rig, escape=escape_depth(rig))
        # The hammer gets closest just before the jack trips: aim again by what it missed.
        target -= let_off(rig) - LET_OFF
    return rig


OUT_OF_REACH = 2000.0  # mm: a let-off button or drop screw too high to meet anything


def capstan_for(rig: Rig, target: float) -> float:
    """The capstan's place along the key: with no let-off button or drop screw yet, the jack lifts the
    crown to target from the string at the let-off depth."""
    free = replace(rig, button_y=OUT_OF_REACH, drop_y=OUT_OF_REACH)

    def short(x: float) -> bool:
        r = replace(free, capstan_x=x)
        return crown_gap(r, pose_with(r, DIP - AFTERTOUCH, False).swing) <= target

    # Somewhere under the wippen's flat underside (WIPPEN's second and third points), its heel felt (20 mm
    # long) wholly on it.
    (front, _), (rear, _) = WIPPEN[1], WIPPEN[2]
    return boundary(short, stack(rig, (front + 10.0, 0))[0], stack(rig, (rear - 10.0, 0))[0])[1]


def drop_screw_for(rig: Rig) -> float:
    """The drop screw's tip: with the key down, the repetition lever holds the crown LET_OFF + DROP
    from the string."""
    wip = wippen_moves(rig, wippen_angle(rig, key_angle(DIP)))
    swing = swing_at_gap(rig, LET_OFF + DROP)
    rep_pin = pins(rig)[2]
    cloth = cloth_loop(rig)
    rep = boundary(lambda a: not knuckle_hits(rig, swing, moved_loop(cloth, ((rep_pin, a), *wip))), 0.0, 30.0)[1]
    felt = moved_loop(rep_loops(rig)[1], ((rep_pin, rep), *wip))
    screw = drop_screw_loop(replace(rig, drop_y=0.0))
    return top_over(felt, screw[0][0], screw[1][0]) + 1e-6


def button_for(rig: Rig, target: float) -> float:
    """The let-off button's underside: the jack trips at the let-off depth, or sooner if the hammer gets
    to target from the string before it (where the capstan can't go far enough forward)."""
    free = replace(rig, button_y=OUT_OF_REACH)
    depth = DIP - AFTERTOUCH
    if crown_gap(free, pose_with(free, depth, False).swing) < target:
        depth = boundary(lambda d: crown_gap(free, pose_with(free, d, False).swing) < target, 0.0, depth)[0]
    wippen = wippen_angle(rig, key_angle(depth))
    jack = boundary(lambda a: not jack_support(rig, wippen, a)[1], 0.0, 30.0)[1]
    tender = moved_loop(tender_loop(rig), ((pins(rig)[1], jack), *wippen_moves(rig, wippen)))
    button = button_loop(replace(rig, button_y=0.0))
    return top_over(tender, button[0][0], button[1][0]) + 1e-6


def let_off(rig: Rig) -> float:
    """The crown's closest approach to the string, as the jack trips."""
    return crown_gap(rig, pose_with(rig, rig.escape - 1e-6, False).swing)


def measured(rig: Rig) -> dict[str, float]:
    """The regulation as the rig meets it: mm."""
    rest = pose(rig, 0.0)
    held = pose(rig, DIP)
    return {
        "dip": DIP,
        "letOff": let_off(rig),
        "drop": crown_gap(rig, held.swing) - let_off(rig),
        "aftertouch": DIP - rig.escape,
        "blow": crown_gap(rig, rest.swing),
        "ratio": (crown_gap(rig, rest.swing) - let_off(rig)) / rig.escape,
    }


def report(rig: Rig) -> list[list[object]]:
    """The regulation as met, for the Measured panel: rows of label, value, unit."""
    m = measured(rig)
    return [
        ["Let-off: the crown from the string as the jack trips", m["letOff"], "mm"],
        ["Drop: the hammer's fall after let-off, the key held down", m["drop"], "mm"],
        ["Aftertouch: the key's travel after let-off", m["aftertouch"], "mm"],
        ["Action ratio: the crown's travel to let-off per mm of key", m["ratio"], "to 1"],
        ["The capstan, behind the balance point", rig.capstan_x - BALANCE[0], "mm"],
    ]


def stack_report(rig: Rig, key_bed: float) -> list[list[object]]:
    """The stack's heights and spread against Steinway's figures, for the Measured panel: rows of label,
    value, unit. key_bed: the key bed's top in the keyboard's frame."""
    v = dict(rig.v)
    g = rig.g
    strike = g.speaking_y(g.A[0] + v["strikePoint"]) - g.r + rig.rel  # the string's underside, keyboard frame
    wippen = pins(rig)[0]
    contact = capstan_contact(rig)
    return [
        ["Strings' underside at the strike point, above the key bed (Steinway C, D: 193.7)", strike - key_bed, "mm"],
        ["Hammer's centre pin, above the key bed (Steinway: 146)", rig.pivot[1] - key_bed, "mm"],
        ["Strings to the hammer's centre pin (Steinway C, D: 49.2)", strike - rig.pivot[1], "mm"],
        ["Wippen's centre pin, above the key bed (Steinway: 82.6)", wippen[1] - key_bed, "mm"],
        [
            "Action spread, the hammer's centre pin to the wippen's, straight (Steinway: 111.5)",
            math.dist(wippen, rig.pivot),
            "mm",
        ],
        [
            "Knuckle distance, the hammer's centre pin to the knuckle's core (Igrec's model: 16.0; Steinway: 17)",
            math.dist(rig.pivot, rig.knuckle),
            "mm",
        ],
        [
            "The wippen's centre pin to the capstan's contact, straight, at half the dip (Igrec's model: 63; Erwin: "
            "about 66)",
            math.dist(wippen, contact),
            "mm",
        ],
        [
            "Key ratio, the balance point to the capstan's contact (straight, at half the dip) over the touch point "
            "to the balance point (Igrec's model: 47 %)",
            100.0 * math.dist(BALANCE, contact) / (BALANCE[0] - KEY_FRONT - TOUCH_IN),
            "%",
        ],
        [
            "Shank stage at rest: the hammer's turn per degree of the wippen's (Igrec's model: 5.78)",
            shank_stage(rig),
            "to 1",
        ],
        [
            "Magic line: the capstan's contact off the line from the balance to the wippen's pin, at half the dip "
            "(Igrec: within 2)",
            magic_miss(rig),
            "mm",
        ],
        [
            "Magic line's slope (Igrec's model: 19)",
            math.degrees(math.atan2(wippen[1] - BALANCE[1], wippen[0] - BALANCE[0])),
            "°",
        ],
        ["White key's top at its front, above the key bed", KEY_TOP_FRONT - key_bed, "mm"],
        ["C sharp's top above the naturals' (K7: about 12-13)", keys.SHARP_HEIGHT - keys.TOP_THICK, "mm"],
        [
            "C sharp held down: its front above the naturals' tops (Igrec: about 1.5 or more)",
            keys.sharp_held(DIP, TOUCH_IN),
            "mm",
        ],
    ]


def capstan_contact(rig: Rig) -> Point:
    """The capstan's contact with the heel felt where the key puts it at half its dip: where
    Igrec measures the key's and the wippen's arms from, straight (Pianos Inside Out, Table 6, Eq. 41)."""
    p = pose(rig, DIP / 2)
    return turn((rig.capstan_x, stack(rig, (0, HEEL))[1] - HEEL_FELT), BALANCE, p.key)


def shank_stage(rig: Rig, depth: float = 0.2) -> float:
    """The hammer's turn per degree of the wippen's over the first `depth` mm of the key's travel: Igrec's
    shank ratio over his cos(alpha), 3B / (3A cos alpha), 5.78 in his model (Eq. 41-42)."""
    p = pose(rig, depth)
    return abs((rig.g.swing - p.swing) / p.wippen)


def magic_miss(rig: Rig) -> float:
    """How far the capstan's contact with the heel felt lies off the line from the key's balance point to the
    wippen's centre pin, at half the key's dip (Igrec's magic line, Pianos Inside Out, pp. 314, 378): mm,
    positive above it."""
    w = pins(rig)[0]
    c = capstan_contact(rig)
    dx, dy = w[0] - BALANCE[0], w[1] - BALANCE[1]
    return ((c[1] - BALANCE[1]) * dx - (c[0] - BALANCE[0]) * dy) / math.hypot(dx, dy)


def rig_of(values: dict[str, float], rel: float) -> Rig:
    v = string_path.defaults() | {k: x for k, x in values.items() if k in KEYS}
    return rig_for(tuple(sorted(v.items())), round(rel, 9))


KEYS = {p.key for p in string_path.PARAMS}


# The parts.


NAMES: dict[str, tuple[str, str, str, str]] = {
    "25": ("Action bracket", "", "action", "Cast metal bracket that holds all the action rails at the right heights."),
    "26": ("Wippen rail", "", "action", "Rail the wippens are hinged to."),
    "27": ("Wippen flange", "", "action", "Hinge that fixes each wippen to the wippen rail."),
    "28": (
        "Wippen", "Repetition", "action",
        "The assembly lifted by the key; it carries the jack and the repetition lever.",
    ),
    "29": ("Wippen heel felt", "", "action", "Felt pad under the wippen where the capstan pushes on it."),
    "21": (
        "Capstan screw", "", "action",
        "Adjustable screw on the key that lifts the wippen; sets how the key and action meet.",
    ),
    "40": (
        "Shank rest felt", "Shank rest cloth in pianos with a shank rest rail", "action",
        "Cushion the hammer shank rests on when the key is up.",
    ),
    "34": ("Repetition lever post", "", "action", "Support that the repetition lever pivots on."),
    "35": (
        "Repetition lever", "Balancier", "action",
        "Spring-loaded lever that holds the hammer partway up so a note can be repeated quickly without a full "
        "key return.",
    ),
    "36": ("Repetition lever regulating screw", "", "action", "Sets how high the repetition lever can rise."),
    "36A": (
        "Repetition lever regulating button", "", "action",
        "Felt button on the wippen that the repetition lever regulating screw comes down on.",
    ),
    "37": (
        "Repetition spring", "", "action",
        "Spring that pushes the repetition lever up; its strength sets repetition speed.",
    ),
    "38": ("Repetition felt block", "", "action", "Felt on the repetition lever's end that the drop screw meets."),
    "39": ("Repetition end covering", "", "action", "Cloth on the end of the repetition lever under the knuckle."),
    "30": (
        "Jack", "Fly", "action",
        "Pushes the hammer up via the knuckle, then trips out of the way just before the hammer hits the string.",
    ),
    "31": ("Jack tender", "", "action", "The jack's toe; it hits the let-off button and trips the jack."),
    "32": ("Jack regulating screw", "", "action", "Sets the jack's position under the knuckle."),
    "32A": (
        "Jack regulating button", "", "action", "Button on the jack regulating screw that the jack rests against."
    ),
    "33": (
        "Wippen spoon", "", "action", "Small spoon on the wippen that lifts the damper underlever in some layouts."
    ),
    "22": (
        "Backcheck", "", "action",
        "Block with a round top, leather over a felt cushion on its face, that catches the hammer tail on its "
        "rebound so it can't bounce back to the string.",
    ),
    "23": (
        "Backcheck wire", "", "action",
        "Wire that holds the backcheck to the key and lets it be bent into position.",
    ),
    "43": ("Hammer rail", "", "action", "Rail the hammer shank flanges are mounted on."),
    "41": ("Let off rail", "", "action", "Rail carrying the let-off buttons."),
    "42": (
        "Let off screw", "", "action",
        "Adjusts where the jack trips: how close the hammer gets to the string before it flies free.",
    ),
    "42A": ("Let off button", "", "action", "Felt button the jack tender strikes to trip the jack."),
    "45": (
        "Drop screw", "", "action",
        "Sets how far the hammer drops after let-off before the repetition lever catches it.",
    ),
}  # fmt: skip

# The ported parts that ride on the key, and turn with it.
ON_KEY = {"15", "15A", "16", "18", "19", "20", "24"}
# The order they're drawn in (later over earlier): the bracket first, behind the keys; the rest where
# the prototype drew the action.
BRACKET = ("25",)
DRAWN = (
    "26", "27", "28", "29", "21", "40", "34", "35", "36", "36A", "37", "38", "39", "30", "31", "32", "32A", "33",
    "22", "23", "43", "41", "42", "42A", "45",
)  # fmt: skip


def part(part_id: str, shapes: tuple[Shape, ...], src: str, note: str, anchor: str = "keyboard") -> Part:
    name, aka, system, desc = NAMES[part_id]
    return Part(part_id, name, aka, system, anchor, desc, shapes, src, note, across=ACROSS.get(part_id))


ACROSS = {"45": (-2.0, 2.0)}  # the drop screw, as thick as itself


def zigzag(a: Point, b: Point, teeth: int = 4, amp: float = 3.0) -> tuple[Point, ...]:
    """A spring from a to b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length
    pts = [a]
    for k in range(1, 2 * teeth):
        t = k / (2 * teeth)
        side = amp if k % 2 else -amp
        pts.append((a[0] + dx * t + nx * side, a[1] + dy * t + ny * side))
    pts.append(b)
    return tuple(pts)


@dataclass(frozen=True)
class Stretch:
    """One side of an outline in the section, named for the face it makes: straight from a to b, or an arc through
    mid."""

    name: str
    a: Point
    b: Point
    mid: Point | None = None

    def chords(self, steps: int = 12) -> list[Point]:
        """Points along it, from a up to but not including b."""
        if self.mid is None:
            return [self.a]
        (cx, cy), r = circle_through(self.a, self.mid, self.b)
        start, half, end = (math.atan2(y - cy, x - cx) for x, y in (self.a, self.mid, self.b))
        turn_ = (end - start) % math.tau
        if (half - start) % math.tau > turn_:
            turn_ -= math.tau
        angles = [start + turn_ * k / steps for k in range(steps)]
        return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angles]


Outline = tuple[Stretch, ...]


def circle_through(p: Point, q: Point, s: Point) -> tuple[Point, float]:
    """The circle through three points: its centre and radius."""
    bx, by, cx, cy = q[0] - p[0], q[1] - p[1], s[0] - p[0], s[1] - p[1]
    d = 2 * (bx * cy - by * cx)
    b2, c2 = bx * bx + by * by, cx * cx + cy * cy
    x, y = (cy * b2 - by * c2) / d, (bx * c2 - cx * b2) / d
    return (p[0] + x, p[1] + y), math.hypot(x, y)


@dataclass(frozen=True)
class Backcheck:
    """The backcheck and its wire with the key at rest, in the keyboard anchor's frame as drawn: the outlines of its
    leather, its felt cushion and its wood, each side named for its face, in order round; the wire's path in middle C's
    plane, from its end in the key to its end in the wood, each segment tangent to the last; and the tail's corner as
    the jack trips, BACKCHECK_CLEAR from the catching face's plane."""

    leather: Outline
    felt: Outline
    wood: Outline
    path: tuple[Run | Bend, ...]
    tail: Point

    @property
    def bends(self) -> tuple[float, ...]:
        """The wire's bends' radii: BACKCHECK_BEND, or less where a corner has no room for it."""
        return tuple(s.radius for s in self.path if isinstance(s, Bend))


def head_tail(rig: Rig, swing: float) -> tuple[Point, Point, Point, Point]:
    """The hammer head's tail's corners, front to rear, swung down by swing: its front face's lower end, its chamfers'
    two ends along the tail, and its rear face's lower end, which is the tail the backcheck catches."""
    v = dict(rig.v)
    core, d = string_path.hammer_core(v), v["hammerDistance"]
    r, k = core.tail_half, core.chamfer
    front, first, last, rear = (
        hammer_at(rig, swing, d + u, core.tail + n) for u, n in ((-r, k), (k - r, 0.0), (r - k, 0.0), (r, k))
    )
    return front, first, last, rear


def caught(rig: Rig) -> Pose:
    """The hammer in check: the key held at its dip, the hammer fallen back from the string onto the backcheck, its
    crown BACKCHECK_CATCH under the string. Only the key and the hammer are placed: the repetition lever, which the
    knuckle holds down then, is as the slow press leaves it."""
    return replace(pose(rig, DIP), swing=swing_at_gap(rig, BACKCHECK_CATCH))


@lru_cache(maxsize=256)
def backcheck(rig: Rig) -> Backcheck:
    """The backcheck, its catching face leaning so that its plane stands BACKCHECK_CLEAR from the hammer's tail as the
    jack trips and the tail meets it where the hammer is caught; and its wire from the key. Drawn with the key at rest,
    so the tail's two places are taken back into the key's frame."""

    def tail(p: Pose) -> Point:
        return turn(head_tail(rig, p.swing)[-1], BALANCE, -p.key)

    t1, t0 = tail(pose_with(rig, rig.escape - 1e-6, False)), tail(caught(rig))
    # The face's line runs through t0 and passes t1 that far off, on the side away from the hammer.
    lean = math.atan2(t1[1] - t0[1], t1[0] - t0[0]) - math.asin(BACKCHECK_CLEAR / math.dist(t0, t1))
    ux, uy = math.cos(lean), math.sin(lean)
    nx, ny = uy, -ux

    def at(up: float, back: float) -> Point:
        """A point up the catching face from the tail's level at let-off, and back from its plane."""
        return t1[0] + ux * up + nx * (BACKCHECK_CLEAR + back), t1[1] + uy * up + ny * (BACKCHECK_CLEAR + back)

    neck = at(-BACKCHECK_BELOW - BACKCHECK_NECK, BACKCHECK_LINE)
    end = at(-BACKCHECK_BELOW + BACKCHECK_IN_BLOCK, BACKCHECK_LINE)
    entry = at(-BACKCHECK_BELOW, BACKCHECK_LINE)
    path = backcheck_wire(head_tail(rig, rig.g.swing), neck, entry, end)
    return Backcheck(*backcheck_layers(at), path, t1)


def backcheck_round() -> tuple[float, float]:
    """The round top: its outside's radius, half the head's thickness with the leather on both sides, and how far up
    from the tail's level at let-off its axis stands (below it, so negative)."""
    r = (BACKCHECK_THICK + BACKCHECK_LEATHER) / 2
    return r, BACKCHECK_ABOVE - r


def let_off_gap() -> float:
    """How near the hammer's tail comes to the leather as the jack trips: BACKCHECK_CLEAR from the catching face's
    plane, a little more from the leather itself, whose round top begins just below the tail there."""
    r, up = backcheck_round()
    return math.hypot(BACKCHECK_CLEAR + r, up) - r


def cushion_thickness(up: float) -> float:
    """The felt cushion's thickness at a height from the tail's level at let-off: BACKCHECK_FELT_LOW at its lower end,
    BACKCHECK_FELT_HIGH where the round begins, and on along the same slope."""
    _, axis = backcheck_round()
    slope = (BACKCHECK_FELT_HIGH - BACKCHECK_FELT_LOW) / (axis + BACKCHECK_FELT_DOWN)
    return BACKCHECK_FELT_LOW + slope * (up + BACKCHECK_FELT_DOWN)


def backcheck_layers(at: Callable[[float, float], Point]) -> tuple[Outline, Outline, Outline]:
    """The leather's, the cushion's and the wood's outlines, from at(up, back): up the catching face from the tail's
    level at let-off, back from its plane. The leather is one strip, up the face, over the round top and BACKCHECK_WRAP
    down the back. Under it the cushion lies on the wood's front, which slopes back towards the top to make room for it
    and steps out to the leather at the cushion's blunt lower end; the cushion's top and the wood's lie on one round,
    concentric with the leather's."""
    r, axis = backcheck_round()
    inner, skin, back = r - BACKCHECK_LEATHER, BACKCHECK_LEATHER, BACKCHECK_THICK
    low, step, wrap = -BACKCHECK_BELOW, -BACKCHECK_FELT_DOWN, axis - BACKCHECK_WRAP

    def on_round(up: float) -> float:
        """How far a point of the cushion's sloping back lies outside the inner round."""
        return math.hypot(up - axis, skin + cushion_thickness(up) - r) - inner

    up = boundary(lambda u: on_round(u) > 0, axis, axis + inner, 60)[0]
    meet = at(up, skin + cushion_thickness(up))
    a0, a1 = math.pi, math.atan2(up - axis, skin + cushion_thickness(up) - r)  # from the front, over the top

    def over(a: float) -> Point:
        return at(axis + inner * math.sin(a), r + inner * math.cos(a))

    ledge = at(step, skin + BACKCHECK_FELT_LOW)
    leather = (
        Stretch("catching face", at(low, 0.0), at(axis, 0.0)),
        Stretch("top round", at(axis, 0.0), at(axis, 2 * r), at(axis + r, r)),
        Stretch("back", at(axis, 2 * r), at(wrap, 2 * r)),
        Stretch("back end", at(wrap, 2 * r), at(wrap, back)),
        Stretch("inside back", at(wrap, back), at(axis, back)),
        Stretch("inside round", at(axis, back), at(axis, skin), at(axis + inner, r)),
        Stretch("inside face", at(axis, skin), at(low, skin)),
        Stretch("bottom", at(low, skin), at(low, 0.0)),
    )
    felt = (
        Stretch("front", at(step, skin), at(axis, skin)),
        Stretch("top round", at(axis, skin), meet, over((a0 + a1) / 2)),
        Stretch("rear", meet, ledge),
        Stretch("lower end", ledge, at(step, skin)),
    )
    wood = (
        Stretch("front", at(low, skin), at(step, skin)),
        Stretch("step", at(step, skin), ledge),
        Stretch("slope", ledge, meet),
        Stretch("top round", meet, at(axis, back), over(a1 / 2)),
        Stretch("back", at(axis, back), at(low, back)),
        Stretch("bottom", at(low, back), at(low, skin)),
    )
    return leather, felt, wood


def backcheck_wire(head: tuple[Point, ...], neck: Point, entry: Point, end: Point) -> tuple[Run | Bend, ...]:
    """The wire's path: up from the key to its knee, under the hammer head's tail (at rest) to the neck, and
    into the block along its middle. The knee stands BACKCHECK_UNDER under the head's lowest corner, or as much lower
    as the run back from it needs to pass the head that far off (a strike point further back brings the head over the
    wire), and never under BACKCHECK_LOW over the key."""
    x, top = BACKCHECK_FOOT, key_top(BACKCHECK_FOOT)
    knee = min(c[1] for c in head) - BACKCHECK_UNDER
    if neck[0] > x:
        off = BACKCHECK_UNDER + BACKCHECK_WIRE / 2  # the run's centre line from a corner
        for c in head:
            slope = math.atan2(neck[1] - c[1], neck[0] - c[0]) + math.asin(min(1.0, off / math.dist(neck, c)))
            knee = min(knee, neck[1] - math.tan(slope) * (neck[0] - x))
    knee = max(knee, top + BACKCHECK_LOW)

    def p3(p: Point) -> Vec3:
        return p[0], p[1], 0.0

    foot, k, n, e = p3((x, top)), p3((x, knee)), p3(neck), p3(entry)
    half = (math.dist(k, n) - BACKCHECK_STRAIGHT) / 2
    first = rounded(foot, k, n, min(knee - top - BACKCHECK_STRAIGHT, half))
    second = rounded(k, n, e, min(BACKCHECK_NECK - BACKCHECK_STRAIGHT, half))
    b1, b2 = first.bend("knee bend"), second.bend("neck bend")
    return (
        Run("in the key", p3((x, top - BACKCHECK_IN_KEY)), foot),
        Run("up from the key", foot, b1.at(0)),
        b1,
        Run("under the hammer", b1.at(1), b2.at(0)),
        b2,
        Run("to the block", b2.at(1), e),
        Run("in the block", e, p3(end)),
    )


def rounded(q: Vec3, p: Vec3, s: Vec3, room: float) -> Corner:
    """The wire's corner at p on the way from q to s, rounded BACKCHECK_BEND, or less if its arc would start more than
    room before the corner."""
    before, after = unit(sub(p, q)), unit(sub(s, p))
    turned = math.acos(max(-1.0, min(1.0, dot(before, after))))
    return Corner(p, before, after, min(BACKCHECK_BEND, room / math.tan(turned / 2)), turned)


def backcheck_shapes(b: Backcheck) -> tuple[Poly, Poly, Poly, Line]:
    """The leather, the cushion, the wood (their rounds in chords) and the wire (likewise) as the section's shapes."""
    pts: list[Point] = []
    for s in b.path:
        steps = 8 if isinstance(s, Bend) else 1
        pts += [s.at(j / steps)[:2] for j in range(0 if not pts else 1, steps + 1)]
    leather, felt, wood = (tuple(p for side in o for p in side.chords()) for o in (b.leather, b.felt, b.wood))
    return (Poly(leather, "leather"), Poly(felt, "felt_red"), Poly(wood, "maple"),
            Line(tuple(pts), BACKCHECK_WIRE, "steel"))  # fmt: skip


def front_rail(rig: Rig) -> dict[str, tuple[Shape, ...]]:
    """The front rail low enough that the punchings stop the key at its dip."""
    corner = turn(KEY_UNDERSIDE_FRONT, BALANCE, key_angle(DIP))
    top = corner[1] - PUNCHING - PAPER
    return {
        "3": (Rect(35.6, FRAME_TOP, 83.2, top - FRAME_TOP, "maple"),),
        "4": (Rect(46.9, FRAME_TOP, 3.6, FRONT_PIN_TOP - FRAME_TOP, "steel"),),
        "5A": (Rect(35.0, top, 27.3, PAPER, "paper"),),
        "5": (Rect(35.0, top + PAPER, 27.3, PUNCHING, "felt_green"),),
    }


# Every part a press moves, by the rigid body it rides on. The hammer's parts are drawn by
# string_path, in the plate's frame; the rest in the keyboard's.
BODY: dict[str, str] = {
    **{i: "key" for i in (*ON_KEY, "21", "22", "23")},
    **{i: "wippen" for i in ("28", "29", "32", "32A", "33", "34", "36A", "37")},
    **{i: "jack" for i in ("30", "31")},
    **{i: "rep" for i in ("35", "36", "38", "39")},
    **{i: "hammer" for i in ("46", "46A", "47A", "47B", "47C", "48", "48A", "48B")},
}
BODY_PARENT: dict[str, str | None] = {"key": None, "wippen": None, "jack": "wippen", "rep": "wippen", "hammer": None}


def body_turns(rig: Rig, p: Pose) -> dict[str, tuple[Point, float]]:
    """Each body's pin (in its frame, at rest) and its turn in degrees (anticlockwise) from rest,
    relative to its parent body (BODY_PARENT). The hammer's pin is in the plate's frame."""
    wippen_pin, jack_pin, rep_pin = pins(rig)
    return {
        "key": (BALANCE, p.key),
        "wippen": (wippen_pin, p.wippen),
        "jack": (jack_pin, p.jack),
        "rep": (rep_pin, p.rep),
        "hammer": (rig.g.pivot, rig.g.swing - p.swing),  # a larger swing turns it down, clockwise
    }


def body_moves(rig: Rig, p: Pose) -> dict[str, Moves]:
    """Each body's moves from rest: its own turn, then its parent's."""
    turns = body_turns(rig, p)

    def moves(body: str) -> Moves:
        parent = BODY_PARENT[body]
        return (turns[body], *(moves(parent) if parent else ()))

    return {b: moves(b) for b in turns}


def parts(rig: Rig, p: Pose) -> dict[str, Part]:
    """The redrawn action parts, posed."""
    v = dict(rig.v)
    kx = rig.knuckle[0]
    bodies = body_moves(rig, p)
    key, wip, jack, rep = bodies["key"], bodies["wippen"], bodies["jack"], bodies["rep"]
    rep_pin = pins(rig)[2]

    def on(moves: Moves, *shapes: Shape) -> tuple[Shape, ...]:
        return tuple(moved_shape(s, moves) for s in shapes)

    def at(x: float, y: float) -> Point:
        return stack(rig, (x, y))

    wood, felt = rep_loops(rig)
    seat_x, seat_y = at(*SEAT_36A)
    screw_x = seat_x + 2.5
    screw_top = rep_top(rig, screw_x + 1.5) - CLOTH + 1.0
    spring_bottom = (at(SPRING_X, 0)[0], at(0, SPRING_SEAT)[1] + 0.5)
    # Drawn as at rest and carried by the wippen: a rigid body, like every moving part (BODY).
    spring_top = (spring_bottom[0], rep_top(rig, spring_bottom[0]) - CLOTH - REP_WOOD - 0.5)
    spring = moved_shape(Line(zigzag(spring_bottom, spring_top), 1.0, "steel"), wip)
    post_x = rep_pin[0] - 4.0
    felt_x = at(REST_RAIL_X + 2.0, 0)[0]
    (ax, ay), (bx, by) = (hammer_at(rig, rig.g.swing, u, -v["shankThickness"] / 2) for u in (0.0, 100.0))
    rest_top = min(ay + (by - ay) * (x - ax) / (bx - ax) for x in (felt_x, felt_x + 12.0)) - REST_CLEAR
    lx, ly, lw, lh = LET_OFF_RAIL
    rail_x, rail_y = at(lx, ly)
    button_x = at(TENDER[0], 0)[0]
    px, py = rig.pivot
    bc_leather, bc_felt, bc_wood, wire = backcheck_shapes(backcheck(rig))
    drop = drop_screw_loop(rig)

    bracket = Poly(
        (
            (312.0, FRAME_TOP), (420.0, FRAME_TOP), (420.0, 672.0), at(436.3, 705.0), at(460.3, 705.0),
            at(460.3, 736.0), at(442.3, 746.0), at(432.3, 746.0), at(340.6, 776.5),
            (px - string_path.FLANGE_FRONT - 2.0, py - 10.0), (px - string_path.FLANGE_FRONT - 10.0, py - 10.0),
            (rail_x, rail_y + 6.0), (312.0, 760.0),
        ),
        "iron2",
    )  # fmt: skip
    out = {
        "25": part("25", (bracket,), "design", f"{OWNER}: a plate between two notes' actions, holding the rails."),
        "26": part("26", (Rect(*at(*WIPPEN_RAIL[:2]), *WIPPEN_RAIL[2:], "maple"),), "design", OWNER),
        "27": part("27", (Rect(*at(*WIPPEN_FLANGE[:2]), *WIPPEN_FLANGE[2:], "maple"),), "design", OWNER),
        "28": part("28", on(wip, Poly(tuple(at(x, y) for x, y in WIPPEN), "maple")), "design",
                   f"{OWNER}, refitted by the agent in steps 1.5a and 1.5b (the owner's delegation): its centre "
                   f"pin {SPREAD:g} mm from the hammer's in a straight line ({SPREAD_SRC}), "
                   f"{WIPPEN_DROP:g} mm below it ({DROP_SRC}), so {SPREAD_ALONG:.1f} mm behind it."),
        "29": part("29", on(wip, Poly(tuple(heel_loop(rig)), "felt")), "design", OWNER),
        "21": part("21", on(key, capstan_shape(rig)), "design",
                   f"{OWNER}: placed along the key so the hammer reaches let-off at the let-off depth; "
                   f"{rig.capstan_x - BALANCE[0]:.1f} mm behind the balance point."),
        "40": part("40", (Rect(felt_x, rest_top - 5.0, 12.0, 5.0, "felt_red"),
                          Rect(at(REST_RAIL_X, 0)[0], rest_top - 5.0 - REST_RAIL, 16.0, REST_RAIL, "maple")),
                   f"{PIO}, p. 178", f"{REST_CLEAR:.0f} mm under the shank at rest; on its own rail (design)."),
        "34": part("34", on(wip, Rect(post_x, at(0, POST_SEAT)[1], 8.0, rep_pin[1] + 3.0 - at(0, POST_SEAT)[1],
                                      "maple")), "design", OWNER),
        "35": part("35", on(rep, Poly(tuple(wood), "maple")), "design",
                   f"{OWNER}: its cloth parallel to the shank, under the knuckle."),
        "36": part("36", on(rep, Rect(screw_x, seat_y + 3.0, 3.0, screw_top - seat_y - 3.0, "steel")), "design",
                   OWNER),
        "36A": part("36A", on(wip, Rect(seat_x, seat_y, 8.0, 3.0, "felt")), "design", OWNER),
        "37": part("37", (spring,), "design", OWNER),
        "38": part("38", on(rep, Poly(tuple(felt), "felt")), "design", OWNER),
        "39": part("39", on(rep, Poly(tuple(cloth_loop(rig)), "cloth_red")), "design", OWNER),
        "30": part("30", on(jack, Poly(tuple(jack_loop(rig)), "maple")), "design",
                   f"{OWNER}: {JACK_CLEAR} mm under the knuckle at rest ({PIO}, p. 177)."),
        "31": part("31", on(jack, Poly(tuple(tender_loop(rig)), "felt_red")), "design", OWNER),
        "32": part("32", on(wip, Rect(kx + 5.0, at(0, JACK_SCREW_Y)[1], 2.8, 16.0, "steel")), "design", OWNER),
        "32A": part("32A", on(wip, Rect(kx + 3.0, at(0, TOE_TOP)[1], 2.6, 5.0, "felt")), "design", OWNER),
        "33": part("33", on(wip, Rect(*at(*SPOON[:2]), 5.0, SPOON[2], "steel")), "design",
                   f"{OWNER}: under the wippen's back; unused, since the key's tail lifts the damper."),
        "22": part("22", on(key, bc_leather, bc_felt, bc_wood), "design",
                   f"{OWNER}: {BACKCHECK_CLEAR:.0f} mm behind the hammer's tail at let-off ({PIO}, p. 368), and "
                   f"leaning to catch it with the crown {BACKCHECK_CATCH:g} mm under the string ({CHECKING}). A maple "
                   f"block with a round top, a red felt cushion on its face and one strip of leather over both, up the "
                   f"face, over the top and a little way down the back: the construction is {RENNER_BACKCHECKS}'s, "
                   f"every dimension the agent's design (#432; the materials: {BACKCHECK_LEATHERS})."),
        "23": part("23", on(key, wire), "design",
                   f"{OWNER}; its bends, and its {BACKCHECK_IN_KEY:g} mm in the key and {BACKCHECK_IN_BLOCK:g} mm in "
                   f"the block, the agent's (#432). WNG's wire is stouter, pressed into a hole of about 3 mm drilled "
                   f"nearly to the key's underside ({WNG_BACKCHECKS})."),
        "43": part("43", (Rect(px - string_path.FLANGE_FRONT - 14.0, py - 17.0, 14.0, 10.5, "maple"),), "design",
                   f"{OWNER}: in front of the flanges, which are screwed to its back, under the pinblock; 10.5 mm "
                   "tall (12 until #121 raised the strings, and the action with them, 1 mm above the plate), "
                   "its top 0.45 mm under the pinblock at the defaults."),
        "41": part("41", (Rect(rail_x, rail_y, lw, lh, "maple"),), "design", OWNER),
        "42": part("42", (Rect(button_x + 3.4, rig.button_y + 3.0, 3.2, rail_y + 2.0 - rig.button_y - 3.0,
                               "steel"),), "design", OWNER),
        "42A": part("42A", (Rect(button_x, rig.button_y, TENDER[1], 4.0, "felt_red"),), "design",
                    f"{OWNER}: set so the jack trips with the crown {LET_OFF} mm from the string ({PIO}, p. 171)."),
        "45": part("45", (Rect(drop[0][0], drop[0][1] - rig.rel, 3.6, drop[2][1] - drop[0][1], "steel"),), "design",
                   f"{OWNER}: set so the hammer drops {DROP} mm after let-off ({PIO}, p. 173).", "plate"),
    }  # fmt: skip
    return out


def posed(part: Part, rig: Rig, p: Pose, front: dict[str, tuple[Shape, ...]]) -> Part:
    """A ported part, turned with the key if it rides on it, or with its shapes redrawn (the front rail)."""
    if part.id in ON_KEY:
        return replace(part, shapes=tuple(moved_shape(s, body_moves(rig, p)["key"]) for s in part.shapes))
    if part.id in front:
        return replace(
            part,
            shapes=front[part.id],
            src="design",
            note=FRONT_NOTES[part.id],
        )
    return part


FRONT_NOTES = {
    "3": f"{OWNER}: low enough that the punchings stop the key at a {DIP:.0f} mm dip ({PIO}, p. 165).",
    "5": f"{OWNER}: on the paper punchings on the front rail.",
    "5A": f"{OWNER}: under the cloth punching, on the front rail.",
    "4": f"{OWNER}: standing in the front rail, down to the key frame.",
}
