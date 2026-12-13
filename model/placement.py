"""Where the ported parts sit across the keyboard, for 3D (steps 3.1 and 3.2).

Every part gets a band across the keyboard (z, mm from middle C's plane towards the treble). The
moving parts of middle C's key, action and dampers take one note's share; the rest of the inside (the
frame, the rails, the soundboard, the pedals) a slice three notes wide round middle C; the case's
cross members span the case. Parts that stand between notes in a real piano (the action's and the
sostenuto rod's brackets, the key stop rail's props, the plate's strut) sit beside middle C's note
instead. The rim, the lid and the back bottom are drawn in plan (shell.py); the legs, the key bed's
end blocks, the fallboard's flanges and the lyre's posts are copied to their places; and the parts at
the tail are fitted inside the rim, which crosses middle C's slice on a slant. All of it is estimate
or design until the parts' own steps. No two parts overlap unless they're a declared join (joins.py).
"""

import re
from dataclasses import replace
from itertools import pairwise

from model import shell
from model.section_types import Part
from model.shapes import Band, Path, Plan, Point, Poly, Shape, across, outlines, translated

NOTE_SHARE = 13.9  # mm across the keyboard per note at middle C's agraffes (Steinway D poster)
SLICE: Band = (-1.5 * NOTE_SHARE, 1.5 * NOTE_SHARE)  # three notes: the inside's slice round middle C
ONE_NOTE: Band = (-NOTE_SHARE / 2 + 0.5, NOTE_SHARE / 2 - 0.5)  # a moving part, 1 mm clear of the next
BESIDE: Band = (ONE_NOTE[1] + 1.0, SLICE[1])  # beside middle C's note, towards the treble, 1 mm clear of it
# The lyre stands under the middle of the keyboard, between E4 and F4 (design): its pedals PEDAL_PITCH
# apart, so the soft (left) pedal is about under middle C.
LYRE_Z = (shell.KEYS_BASS + shell.KEYS_TREBLE) / 2
PEDAL_PITCH = 60.0  # mm between the pedals' middles (design)
PEDAL_Z = {"left": LYRE_Z - PEDAL_PITCH, "middle": LYRE_Z, "right": LYRE_Z + PEDAL_PITCH}
STRUT: Band = (9.2, SLICE[1])  # the plate's strut, 1 mm clear of middle C's treble tuning pin (design)
CASE_INSIDE: Band = (shell.BASS_SIDE + shell.RIM + shell.INNER_RIM, shell.TREBLE_SIDE - shell.RIM - shell.INNER_RIM)
CASE_OUTSIDE: Band = (shell.BASS_SIDE, shell.TREBLE_SIDE)
KEYBOARD: Band = (shell.KEYS_BASS, shell.KEYS_TREBLE)

# Middle C's own moving parts: its key and what rides on it, its action, its damper.
MOVING = {
    "15", "15A", "19", "20", "18", "21", "24",  # the key, its lead, button, bushings, capstan, end felt
    "22", "23", "27", "28", "29", "30", "31", "32", "32A", "33", "34", "35", "36", "36A", "37", "38", "39",
    "53", "53A", "52", "54", "55", "56", "58", "60", "61",  # the damper: underlever, wire, tab, head, felts
}  # fmt: skip
PER_NOTE = {"42", "42A"}  # middle C's let-off screw and button, which don't move
BANDS: dict[str, Band] = {
    "16": (-11.25, 11.25),  # middle C's white key top: a white key's share, 1 mm clear of the next
    "17": (8.0, 18.0),  # C sharp's black key top, beside it (estimate)
    # The lyre, wide enough for three pedals (design; the pedals themselves are placed in pedals.py).
    "86": (LYRE_Z - 115.0, LYRE_Z + 115.0),
    "87": (LYRE_Z - 115.0, LYRE_Z + 115.0),
    "87B": (LYRE_Z - 110.0, LYRE_Z + 110.0),
    "87C": (LYRE_Z - 113.0, LYRE_Z + 113.0),
    "87E": (LYRE_Z - 85.0, LYRE_Z + 85.0),
    "88": (LYRE_Z - 110.0, LYRE_Z + 110.0),
    # The underlever tray, reaching across to the sustain pedal's pitman dowel (design), and its cushion
    # over the dowel.
    "49": (SLICE[0], PEDAL_Z["right"] + 15.0),
    "49A": (SLICE[0], PEDAL_Z["right"] + 15.0),
    "49B": (SLICE[0], PEDAL_Z["right"] + 15.0),
    "51": (PEDAL_Z["right"] - 8.0, PEDAL_Z["right"] + 8.0),
    "1": CASE_OUTSIDE,  # the key bed, under the whole case
    "101": (-25.0, 25.0),  # a beam 50 mm wide (design)
    "67": KEYBOARD,  # the key slip and the fallboard, between the end blocks
    "69": KEYBOARD,
    "25": BESIDE,  # the action's bracket, between two notes' actions
    "66": BESIDE,  # the sostenuto rod's bracket
    "50": BESIDE,  # the tray's spring and its punching, beside middle C's underlever
    "50A": BESIDE,
    "12": BESIDE,  # the key stop rail's prop, between two keys
    "12A": BESIDE,
    "73A": STRUT,  # the plate's strut beside middle C's strings, and its nose bolt
    "74": STRUT,
    "108": (-20.0, 0.0),  # the lid's two props side by side on one hinge (design)
    "108C": (-20.0, 0.0),
    "108A": (0.0, 20.0),
    "108B": (0.0, 20.0),
    "106A": (10.0, 30.0),  # the music rack's frame stop and its prop, apart along the desk (design)
    "107C": (-30.0, -10.0),
}
# Across the case, between the rims: the fallboard's stretcher, the belly rails, the lock bar, the
# front lid's hinge, the music desk.
SPAN_CASE = {"70", "70A", "83", "84", "85", "104", "104A", "104B", "102B", "105", "106", "107", "107A", "107B"}

# Parts copied to several places across: the key bed's end blocks either side of the keyboard; the
# fallboard's flanges, let into them, and its pivot pins, from the flanges into its ends; the lyre's
# two posts and the braces behind them (design).
FLANGE = 6.0  # the fallboard flange's thickness across (estimate)
PIN_IN = 10.0  # how far the fallboard's pivot pin reaches into the fallboard (estimate)
LYRE_SIDES: list[Band] = [(LYRE_Z - 110.0, LYRE_Z - 85.0), (LYRE_Z + 85.0, LYRE_Z + 110.0)]
COPIES: dict[str, list[Band]] = {
    "68": [(CASE_INSIDE[0], KEYBOARD[0]), (KEYBOARD[1], CASE_INSIDE[1])],
    "69B": [(KEYBOARD[0] - FLANGE, KEYBOARD[0]), (KEYBOARD[1], KEYBOARD[1] + FLANGE)],
    "69A": [(KEYBOARD[0] - FLANGE, KEYBOARD[0] + PIN_IN), (KEYBOARD[1] - PIN_IN, KEYBOARD[1] + FLANGE)],
    "87A": LYRE_SIDES,
    "87D": LYRE_SIDES,
}

# The legs: copied from the ported (tail) leg to the case's two front corners and its tail.
LEGS = {"98": 60.0, "96": 60.0, "96A": 60.0, "97": 45.0, "95A": 50.0, "95B": 50.0, "95": 42.0, "94A": 35.0, "94": 20.0}
LEG_X = 1571.5  # the ported leg's middle, along x
LEG_PLACES: list[tuple[float, float]] = [  # (x, z) of each leg's middle (design)
    (420.0, shell.BASS_SIDE + 120.0),
    (420.0, shell.TREBLE_SIDE - 120.0),
    (2350.0, shell.BASS_SIDE + 260.0),
]
# The ported leg hangs under the back bottom; the front legs hang under the key bed, lower, so they're
# that much shorter: everything above the leg's column moves down, and the column's top with it.
LEG_TOP = 668.3  # the top of the leg's support block ("98"), under the back bottom
KEY_BED_UNDERSIDE = 613.6  # the key bed's underside ("1")
COLUMN_TOP = 518.6  # the top of the leg's column ("95")
FLOOR_PARTS = {"94", "94A", "95"}  # the caster, its socket and the column, which stand on the floor

# The parts at the tail, fitted inside the rim where it crosses middle C's slice on a slant (step 3.2).
TAIL_CLEAR = 1.0  # between the plate's and the soundboard's ends and the rim (design)
PORTED_PLATE_TAIL = 1670.9  # the plate's end as the prototype drew it; its bolt and dowel move with it
WITH_PLATE = {"75", "76"}  # the plate bolt and the plate support dowel


def system_band(system: str) -> Band:
    """A part's band when neither it nor its shapes give one."""
    return CASE_INSIDE if system == "case" else SLICE


def rim_inside(band: Band) -> float:
    """How far the outer rim's inside face comes forward across a band: the smallest x at which the
    bent side's inside crosses any z in the band."""
    inner = shell.offset(shell.outline(), shell.RIM)
    lo, hi = band

    def crossing(z: float) -> float:
        xs = [
            x0 + (x1 - x0) * (z - z0) / (z1 - z0)
            for (x0, z0), (x1, z1) in pairwise(inner)
            if min(z0, z1) <= z <= max(z0, z1) and z0 != z1
        ]
        return max(xs)

    return min([crossing(lo), crossing(hi), *(crossing(z) for _, z in inner if lo < z < hi)])


PLATE_TAIL = rim_inside(SLICE) - TAIL_CLEAR  # where the plate and the soundboard end, at middle C's slice


def heights(part: Part) -> tuple[float, float]:
    """The lowest and highest y of a ported part's outlines."""
    ys = [y for s in part.shapes for loop in outlines(s) for _, y in loop]
    return min(ys), max(ys)


def clipped(pts: list[Point], x0: float) -> tuple[Point, ...]:
    """A polygon cut down to the part behind x = x0 (Sutherland and Hodgman, one edge)."""
    out: list[Point] = []
    for a, b in zip(pts, pts[1:] + pts[:1], strict=True):
        if a[0] >= x0:
            out.append(a)
        if (a[0] >= x0) != (b[0] >= x0):
            t = (x0 - a[0]) / (b[0] - a[0])
            out.append((x0, a[1] + t * (b[1] - a[1])))
    return tuple(out)


def clipped_before(pts: list[Point], x1: float) -> tuple[Point, ...]:
    """A polygon cut down to the part in front of x = x1."""
    return tuple((-x, y) for x, y in clipped([(-x, y) for x, y in pts], -x1))


def lowest(part: Part, x: float) -> float:
    """The lowest point of a part's outlines at x (where its edges cross it)."""
    ys = [
        y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        for s in part.shapes
        for loop in outlines(s)
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1], strict=True)
        if min(x0, x1) <= x <= max(x0, x1) and x0 != x1
    ]
    return min(ys)


def drawn_in_plan(part: Part, soundboard: Part) -> tuple[Shape, ...] | None:
    """The rim's, the lid's and the back bottom's shapes, drawn in plan; None for any other part. The
    inner rim's top is the soundboard's underside where the soundboard ends."""
    pid = part.id
    if pid not in ("100", "100A", "99", "102", "102C"):  # the parts drawn below
        return None
    y0, y1 = heights(part)
    m = part.shapes[0].m
    xs = [x for s in part.shapes for loop in outlines(s) for x, _ in loop]
    if pid == "100":
        return (Plan(shell.wall(0.0, shell.RIM), y0, y1, m),)
    if pid == "100A":
        top = lowest(soundboard, PLATE_TAIL)
        return (Plan(shell.wall(shell.RIM, shell.RIM + shell.INNER_RIM), y0, top, m),)
    if pid == "99":  # the bottom board under the tail, out to the rim's outside
        return (Plan(clipped(shell.outline(), min(xs)), y0, y1, m),)
    if pid == "102":  # the lid, behind its front flap, overhanging the rim as the ported lid does
        return (Plan(clipped(shell.offset(shell.outline(), -(max(xs) - shell.TAIL_AT_C4)), min(xs)), y0, y1, m),)
    # 102C, the lid's front flap, across the case
    x0, x1, b, t = min(xs), max(xs), shell.BASS_SIDE, shell.TREBLE_SIDE
    return (Plan(((x0, b), (x1, b), (x1, t), (x0, t)), y0, y1, m),)


def column_shortened(shape: Shape, dy: float) -> Shape:
    """The leg's column with its top moved by dy (its foot stays on the caster)."""
    if not isinstance(shape, Path):
        raise TypeError("the leg's column is drawn as a path")

    def move(match: re.Match[str]) -> str:
        x, y = float(match[1]), float(match[2])
        return f"{x:.1f},{y + dy if y >= COLUMN_TOP else y:.1f}"

    return replace(shape, d=re.sub(r"(-?[\d.]+),(-?[\d.]+)", move, shape.d))


def leg_shapes(part: Part, x: float, z: float) -> list[Shape]:
    """One leg's copy of a leg part, at (x, z): a front leg hangs under the key bed."""
    half = LEGS[part.id]
    dy = KEY_BED_UNDERSIDE - LEG_TOP if x < LEG_X else 0.0
    out: list[Shape] = []
    for s in part.shapes:
        moved = translated(s, x - LEG_X)
        if dy and part.id == "95":
            moved = column_shortened(moved, dy)
        elif dy and part.id not in FLOOR_PARTS:
            moved = translated(moved, 0.0, dy)
        out.append(across(moved, z - half, z + half))
    return out


def copied(part: Part) -> tuple[Shape, ...] | None:
    """The shapes of a part copied to several places; None for any other part."""
    if part.id in LEGS:
        return tuple(s for x, z in LEG_PLACES for s in leg_shapes(part, x, z))
    if part.id in COPIES:
        return tuple(across(s, z0, z1) for z0, z1 in COPIES[part.id] for s in part.shapes)
    return None


def fitted_to_tail(part: Part) -> tuple[Shape, ...] | None:
    """The tail's parts, fitted inside the rim; None for any other part. The soundboard ends where the
    plate does; the beam runs to the rim's inside across its band; the plate's bolt and dowel move
    with the plate's end."""
    if part.id == "81":
        (s,) = part.shapes
        if not isinstance(s, Poly):
            raise TypeError("the soundboard is drawn as a polygon")
        return (replace(s, pts=clipped_before(list(s.pts), PLATE_TAIL)),)
    if part.id == "101":
        (s,) = part.shapes
        if not isinstance(s, Poly):
            raise TypeError("the beam is drawn as a polygon")
        return (replace(s, pts=clipped_before(list(s.pts), rim_inside(BANDS["101"]))),)
    if part.id in WITH_PLATE:
        return tuple(translated(s, PLATE_TAIL - PORTED_PLATE_TAIL) for s in part.shapes)
    return None


def band(part_id: str) -> Band | None:
    """A part's own band, if it has one here."""
    if part_id in MOVING or part_id in PER_NOTE:
        return ONE_NOTE
    if part_id in SPAN_CASE:
        return CASE_INSIDE
    return BANDS.get(part_id)


def place(part: Part, ported: dict[str, Part]) -> Part:
    """The ported part, placed across the keyboard (ported: every ported part, by number)."""
    fitted = fitted_to_tail(part)
    if fitted is not None:
        part = replace(part, shapes=fitted)
    shapes = drawn_in_plan(part, fitted_to_tail_part(ported["81"])) or copied(part)
    if shapes is not None:
        return replace(part, shapes=shapes)
    own = band(part.id)
    return replace(part, across=own) if own else part


def fitted_to_tail_part(part: Part) -> Part:
    """A part with its tail fitted (fitted_to_tail), or as it is."""
    fitted = fitted_to_tail(part)
    return replace(part, shapes=fitted) if fitted is not None else part
