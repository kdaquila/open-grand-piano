"""The case in plan, a placeholder until step 1.4: the rim's outline, and where middle C's plane runs
across the keyboard and the case.

Plan axes: x along the strings, as in the section (from the key slip's front face); z across the
keyboard from middle C's plane, towards the treble. The outline is a design round three facts: the
Steinway D's overall length and width, and the ported section's tail, which middle C's plane must
still meet where the section draws it.
"""

import math
from itertools import pairwise

from model.shapes import Point, bezier

STEINWAY_UK = (
    "Steinway & Sons UK, Model D (length 274 cm, width 156 cm). https://steinway.co.uk/?p=1831 (read 2026-12-12)"
)

KEY_SLIP_X = 5.9  # the key slip's front face in the drawing (section_parts.py)
LENGTH = 2740.0  # overall, the key slip's front to the tail (Steinway D)
WIDTH = 1560.0  # overall, across the case (Steinway D)
WHITE_KEY = 23.5  # one white key's share of the keyboard (estimate: 52 keys in about 1222 mm)
KEYBOARD = 52 * WHITE_KEY
# Middle C is the 24th white key from the bottom (A0, B0, then three octaves of seven): its middle
# is 23.5 white keys up the keyboard. The keyboard sits in the middle of the case (estimate).
C4_FROM_BASS_END = 23.5 * WHITE_KEY
KEYS_BASS = -C4_FROM_BASS_END  # the keyboard's bass end, z
KEYS_TREBLE = KEYS_BASS + KEYBOARD
BASS_SIDE = KEYS_BASS - (WIDTH - KEYBOARD) / 2  # the case's outside on the bass side, z
TREBLE_SIDE = BASS_SIDE + WIDTH

TAIL_AT_C4 = 1702.0  # the outer rim's outside where the section meets it (the ported drawing)
TAIL_RADIUS = 250.0  # the tail's half-round, at the bass side's end (design)
TREBLE_STRAIGHT = 800.0  # the treble side runs straight back this far before the bent side (design)
EASE = 600.0  # how far the bent side carries on straight back as it meets the treble side (design)
RIM = 28.0  # the outer rim's thickness (the ported drawing)
INNER_RIM = 33.0  # the inner rim's, inside it (the ported drawing)


def outline(steps: int = 48) -> list[Point]:
    """The rim's outside in plan, (x, z), from the bass front corner round the tail to the treble
    front corner: straight down the bass side, half round the tail, then the bent side as one curve,
    bowed in so it meets middle C's plane at TAIL_AT_C4."""
    x_tail = KEY_SLIP_X + LENGTH
    cx, cz = x_tail - TAIL_RADIUS, BASS_SIDE + TAIL_RADIUS
    tail = [
        (cx + TAIL_RADIUS * math.sin(a), cz - TAIL_RADIUS * math.cos(a)) for a in (math.pi * k / 24 for k in range(25))
    ]
    start, end = tail[-1], (KEY_SLIP_X + TREBLE_STRAIGHT, TREBLE_SIDE)

    def bent(pull: float) -> list[Point]:
        # Leaves the tail heading forward, and meets the treble side heading forward too.
        return bezier([start, (start[0] - pull, start[1]), (end[0] + EASE, end[1]), end], steps)

    def x_at_c4(pull: float) -> float:
        pts = bent(pull)
        for (x0, z0), (x1, z1) in pairwise(pts):
            if z0 <= 0 <= z1:
                return x0 + (x1 - x0) * (0 - z0) / (z1 - z0)
        raise ValueError("the bent side doesn't cross middle C's plane")

    lo, hi = 1.0, 2500.0  # a stronger pull brings the curve forward sooner
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if x_at_c4(mid) > TAIL_AT_C4 else (lo, mid)
    curve = bent((lo + hi) / 2)
    return [(KEY_SLIP_X, BASS_SIDE), *tail, *curve[1:], (KEY_SLIP_X, TREBLE_SIDE)]


def offset(pts: list[Point], d: float) -> list[Point]:
    """An open outline moved d inwards (to its left, as it runs from bass to treble), point by point
    along the average of its neighbours' normals."""
    out: list[Point] = []
    for i, (x, z) in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(tx, tz)
        out.append((x - tz / n * d, z + tx / n * d))
    return out


def wall(d0: float, d1: float) -> tuple[Point, ...]:
    """A band of the rim from d0 to d1 in from its outside, as one plan polygon."""
    pts = outline()
    return (*offset(pts, d0), *reversed(offset(pts, d1)))
