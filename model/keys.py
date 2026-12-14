"""Middle C's key, its key tops and C sharp's, drawn in step 1.5b under the action stack of step 1.5a.

The key keeps the prototype's length, its underside and its balance point; what changes is its height.
The prototype's key stood 80.8 mm above the key bed at its front, as tall as the wippen's centre pin,
so its top had to step down 21 mm behind the key top to leave the capstan room under the wippen. Now
its top is one straight line, from 62 mm above the key bed at the front (the White keys anchor, a design
between the 60 mm the Model M section in Igrec's Pianos Inside Out, pp. 22-23, shows, read off the
drawing and scaled by its hammer's centre pin, and the "about 64 mm standard" a forum gives) down to the
prototype's tail, which lifts the damper. The key thins from 28.5 mm at its front to 16.4 mm at its
tail, as the Model M's does.

Its balance point stays where the prototype had it, 219.9 mm behind the touch point, which with the
capstan where the regulation puts it gives a key ratio of 0.465, Igrec's model action's 0.47 (K8). The
wippen's heel is lowered so the balance point, the capstan's contact and the wippen's centre pin lie on
one line at half the key's travel: Igrec's magic line (K9; action.HEEL).

Coordinates are the section's, in the keyboard anchor's frame as drawn: x from the key slip's face (at
5.9, a leftover of the prototype), y up from the floor; the key bed's top is at 651.6.
"""

import math

from model.shapes import Band, Point, Poly, Rect

PIO = "M. Igrec, Pianos Inside Out, Inside Out Publishing, 2013"
STEVE = (
    "Steve's Piano Service, piano keys keytops, "
    "https://www.stevespianoservice.com/Online-Piano-Parts-Catalog/piano-keys-keytops.htm (read 2026-12-14)"
)
STEINGRAEBER = "Steingraeber & Söhne, Schmale Klaviaturen 6.0 und 5.5 Zoll, press release, 2023 (read 2026-12-13)"

KEY_BED = 651.6  # the key bed's top, as drawn
KEY_TOP_HEIGHT = 62.0  # mm: the white key's top at its front, above the key bed (the White keys anchor)

# The key stick: its front and tail (the prototype's: the tail is where the damper is designed round it).
FRONT = 35.6
TAIL = 511.6
TOP_THICK = 2.0  # mm: the natural's key top (an estimate: no source gives it; Steve's say only "thicker")
STICK_TOP: tuple[Point, Point] = ((FRONT, KEY_BED + KEY_TOP_HEIGHT - TOP_THICK), (TAIL, 694.7))
# The key's underside: the prototype's, through its balance point; 0.02 mm under the bearing's top at the
# balance point moved in step 1.5c, as drawn.
UNDERSIDE: tuple[Point, Point] = ((FRONT, 683.13), (TAIL, 678.27))
# The balance rail bearing's top, where the key rocks: the prototype's 268.5 moved 2.5 mm back in step 1.5c, so the
# key ratio is Igrec's 0.47 measured as he measures it, straight along the magic line (action.stack_report).
BALANCE: Point = (271.0, 680.75)

# The white key top: one piece with its front (Steve's, Steingraeber's). Its head is a white key's whole
# width; its tail, between the sharps, only C's share of it.
HEAD = 50.0  # mm: Steingraeber's and Steve's 50 mm heads (52 also sold)
TOP_LENGTH = 6.0 * 25.4  # mm: 6 in overall (Steve's)
FRONT_THICK = 2.0  # mm: the front, down the key's front face (as the top: an estimate)
FRONT_ABOVE = 1.0  # mm: the front stops this far above the key's underside, clear of the punching
HEAD_BAND: Band = (-11.25, 11.25)  # middle C's white key, 1 mm clear of the next (placement.py)
SHARP_BAND: Band = (8.0, 18.0)  # C sharp beside it (an estimate, as before)
TAIL_BAND: Band = (HEAD_BAND[0], SHARP_BAND[0] - 1.0)  # C's tail, 1 mm clear of C sharp

# C sharp's key top, on its own key (not drawn), whose stick is assumed to stand as middle C's.
SHARP_HEIGHT = 0.595 * 25.4  # mm: Steve's taller grand sharp, 0.595 in (the other is 0.550 in)
SHARP_LENGTH = 3.75 * 25.4  # mm: 3 3/4 in along its bottom (Steve's; 3 1/2 in also sold)
SHARP_GAP = 1.5  # mm: its front behind the naturals' heads (a design)
SHARP_FRONT = FRONT + HEAD + SHARP_GAP
SHARP_SLOPE = 8.0  # mm: how far its top's front edge stands back from its bottom's, the front face slanted (design)
SHARP_CLEAR = 1.5  # mm: held down, a sharp should still stand about this much or more above the naturals (PIO p. 165)


def stick_top(x: float) -> float:
    """The key stick's top at x, at rest."""
    (x0, y0), (x1, y1) = STICK_TOP
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def underside(x: float) -> float:
    (x0, y0), (x1, y1) = UNDERSIDE
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def key() -> Poly:
    return Poly(((TAIL, stick_top(TAIL)), (FRONT, stick_top(FRONT)), (FRONT, underside(FRONT)),
                 (TAIL, underside(TAIL))), "basswood")  # fmt: skip


def on_top(x0: float, x1: float, h: float, m: str, z: Band | None) -> Poly:
    """A piece lying on the stick's top from x0 to x1, h thick."""
    return Poly(((x0, stick_top(x0)), (x1, stick_top(x1)), (x1, stick_top(x1) + h), (x0, stick_top(x0) + h)), m, z)


def white_top() -> tuple[Poly, Poly, Poly]:
    """The natural's top: its front, its head and its tail."""
    top = stick_top(FRONT) + TOP_THICK
    front = Poly(((FRONT - FRONT_THICK, underside(FRONT) + FRONT_ABOVE), (FRONT, underside(FRONT) + FRONT_ABOVE),
                  (FRONT, top), (FRONT - FRONT_THICK, top)), "ivory", HEAD_BAND)  # fmt: skip
    head = on_top(FRONT, FRONT + HEAD, TOP_THICK, "ivory", HEAD_BAND)
    tail = on_top(FRONT + HEAD, FRONT + TOP_LENGTH, TOP_THICK, "ivory", TAIL_BAND)
    return front, head, tail


def sharp() -> Poly:
    """C sharp's key top, at rest: its bottom on its stick, its front face slanted back."""
    x0, x1 = SHARP_FRONT, SHARP_FRONT + SHARP_LENGTH
    return Poly(((x0, stick_top(x0)), (x1, stick_top(x1)), (x1, stick_top(x1) + SHARP_HEIGHT),
                 (x0 + SHARP_SLOPE, stick_top(x0 + SHARP_SLOPE) + SHARP_HEIGHT)), "ebony")  # fmt: skip


def turned(p: Point, a: float) -> Point:
    """A point of a key turned by a degrees (anticlockwise) about the balance point."""
    t = math.radians(a)
    x, y = p[0] - BALANCE[0], p[1] - BALANCE[1]
    return (BALANCE[0] + x * math.cos(t) - y * math.sin(t), BALANCE[1] + x * math.sin(t) + y * math.cos(t))


def sharp_held(dip: float, touch_in: float) -> float:
    """C sharp held down, dip at its touch point (touch_in behind its top's front edge): how far its top's
    front edge still stands above the naturals' tops at rest (Igrec: SHARP_CLEAR or slightly more, p. 165).
    Its key is assumed to rock on the same balance rail as middle C's."""
    x = SHARP_FRONT + SHARP_SLOPE
    edge = (x, stick_top(x) + SHARP_HEIGHT)
    touch = (x + touch_in, stick_top(x + touch_in) + SHARP_HEIGHT)
    lo, hi = 0.0, 10.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if touch[1] - turned(touch, mid)[1] >= dip:
            hi = mid
        else:
            lo = mid
    down = turned(edge, hi)
    return down[1] - (stick_top(down[0]) + TOP_THICK)


# What sits on the key over the balance rail, and the key stop rail over the keys.
PIN = 0.146 * 25.4  # mm: the balance pin's diameter, the American standard 3.71 mm (WNG, research K4)
PIN_LENGTH = 54.0  # mm: the shorter American balance pin (WNG; 67 also sold)
PIN_FOOT = 654.2  # its foot, just inside the key frame's underside (654.0): driven through the rail into the frame
BUSHING = 2.4  # mm: the balance hole's cloth, thick
BUSHING_DEEP = 9.5  # mm: how far down the hole it lines, from the key's top
BUSHING_GAP = 1.2  # mm: between the pin and its cloth each side, room for the key's rock about the bearing below
# (the hole's top moves up to 1.0 mm sideways at the dip; in a real key the cloth gives instead)
BUTTON = (BALANCE[0] - 8.3, 16.6, 5.5)  # the key button: its front, length and height (design), over the pin's top
STOP_RAIL = (206.2, 35.6, 7.1)  # the key stop rail: its front, length and height, over its prop
STOP_CLEAR = 3.0  # mm: the key stop rail over the keys at rest, so they can lift a little (PIO p. 166)
PROP_X = 222.8  # the key stop rail prop's rod, between two keys
FRAME_RAIL_TOP = 677.8  # the balance rail's and the prop block's top


def button() -> Poly:
    x, w, h = BUTTON
    return on_top(x, x + w, h, "maple", None)


def bushings() -> tuple[Rect, Rect]:
    """The balance hole's cloth, either side of the pin, down from the key's top."""
    x0, x1 = BALANCE[0] - PIN / 2 - BUSHING_GAP - BUSHING, BALANCE[0] + PIN / 2 + BUSHING_GAP
    top = min(stick_top(x0 + BUSHING), stick_top(x1 + BUSHING))
    return (Rect(x0, top - BUSHING_DEEP, BUSHING, BUSHING_DEEP, "cloth_red"),
            Rect(x1, top - BUSHING_DEEP, BUSHING, BUSHING_DEEP, "cloth_red"))  # fmt: skip


def balance_pin() -> Rect:
    return Rect(BALANCE[0] - PIN / 2, PIN_FOOT, PIN, PIN_LENGTH, "steel")


def stop_rail() -> Rect:
    x, w, h = STOP_RAIL
    return Rect(x, stick_top(x) + STOP_CLEAR, w, h, "maple")


def stop_prop() -> tuple[Rect, Rect]:
    """The prop's rod up from its block, and the felt washer it carries the rail on."""
    rail = stop_rail()
    return (Rect(PROP_X, FRAME_RAIL_TOP, 2.4, rail.y - 3.0 - FRAME_RAIL_TOP, "steel"),
            Rect(PROP_X - 4.8, rail.y - 3.0, 12.0, 3.0, "felt"))  # fmt: skip
