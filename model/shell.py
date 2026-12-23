"""The case in plan (step 1.4): the rim's outline, its thickness, and where middle C's plane runs across
the keyboard and the case.

Plan axes: x along the strings, as in the section (from the key slip's front face); z across the
keyboard from middle C's plane, towards the treble. The outline is one fair curve, a design drawn near a
few stations measured on a top-down photo of a Steinway D, scaled so the closed lid, which overhangs it,
has Steinway's published length and width: the spine runs straight back to the tail, the tail turns round,
the bent side runs in towards the treble and swings out to the treble side, which runs straight to the
front. It passes within the readings' tolerance of the stations, not through them: through every one, the
readings' errors show as waves (#459). It's not a tracing.
Middle C's strings run straight back, parallel to the spine, and its plane meets the rim at the tail:
the bass strings cross over it there.
Sources: docs/research/shell.md.
"""

import math
from bisect import bisect_left
from functools import cache
from itertools import accumulate, pairwise

from model.shapes import Point

STEINWAY_D = (
    "Steinway & Sons, Model D, specifications (length 274 cm, width 156 cm; the rim 3¼ in thick, 17 layers "
    "of hard rock maple). https://www.steinway.com/pianos/steinway/grand/model-d (read 2026-12-13)"
)
YOST = (
    "D. Yost, Steinway master poster (a Steinway D from above), 2010, measured 2026-12-13. "
    "https://yost.com/art/steinway/Steinway-master2010-poster-fullrez.jpg"
)

KEY_SLIP_X = 5.9  # the key slip's front face in the drawing (section_parts.py)
LENGTH = 2740.0  # overall, the key slip's front to the closed lid's tail (Steinway D)
WIDTH = 1560.0  # overall, across the closed lid (Steinway D)
# The published size is the closed lid's: Yamaha measures a grand from the key slip to the very end of the
# lid, and dealers measure to the tail with the lid closed (an inch or so more than to the rim). Width is
# taken the same way (no source says). The lid overhangs the rim's outside all round by ¾ in, the middle of
# the ½-1 in reported (design); the rim is the lid's outline moved in by that much.
YAMAHA = (
    "Yamaha Corporation of America, What's the Best Piano for Your Room? (a grand's length is measured from "
    "the key slip to the very end of the lid). https://hub.yamaha.com/?p=35036 (read 2026-12-13)"
)
LIVING_PIANOS = (
    "R. Estrin, How to measure your piano, part 1: grand pianos, Living Pianos, 2017 (dealer: measure to the "
    "tail with the lid closed; the lid hangs over the rim by about an inch). "
    "https://www.livingpianos.com/articles/how-to-measure-your-piano-part-1-grand-pianos/ (read 2026-12-13)"
)
LID_OVERHANG = 19.05  # ¾ in, all round (design)
RIM_LENGTH = LENGTH - LID_OVERHANG  # the key slip's front to the rim's outside at the tail
RIM_WIDTH = WIDTH - 2 * LID_OVERHANG  # across the rim's outsides
WHITE_KEY = 23.5  # one white key's share of the keyboard (estimate: 52 keys in about 1222 mm)
KEYBOARD = 52 * WHITE_KEY
# Middle C is the 24th white key from the bottom (A0, B0, then three octaves of seven): its middle
# is 23.5 white keys up the keyboard. The keyboard sits in the middle of the case (estimate; on the
# photo, its bass end is 159 mm from the spine's outside, against 169 mm here).
C4_FROM_BASS_END = 23.5 * WHITE_KEY
KEYS_BASS = -C4_FROM_BASS_END  # the keyboard's bass end, z
KEYS_TREBLE = KEYS_BASS + KEYBOARD
BASS_SIDE = KEYS_BASS - (RIM_WIDTH - KEYBOARD) / 2  # the rim's outside on the bass side (the spine), z
TREBLE_SIDE = BASS_SIDE + RIM_WIDTH

# The rim's thickness, outer and inner together: 3¼ in (Steinway D), bent as one piece. How it splits
# between the outer rim (the case) and the inner rim the soundboard is glued to is a design, in about
# the proportions of the Boston GP-163's, the one rim Steinway gives both for (23 and 38 mm).
RIM_TOTAL = 82.55
RIM = 31.75  # the outer rim, 1¼ in (design)
INNER_RIM = RIM_TOTAL - RIM  # the inner rim, 2 in (design)

# Stations on the rim's outside, measured on the photo (YOST) at 0.632 mm a pixel (its length over
# Steinway's 274 cm), (mm behind the key slip's face, mm in from the spine's outside), then scaled to the
# rim's length and width (RIM_LENGTH over the photo's 2738 mm, RIM_WIDTH over its 1573 mm). Readings are good
# to about ±10 mm. From the spine's end round the tail, along the bent side, to the treble side's end. The outline
# is drawn from CONTROLS, not from these: they're what it's checked against (tests/test_shell.py).
PHOTO_WIDTH = 1573.0
STATIONS: tuple[Point, ...] = (
    (2600.0, 0.0),  # the spine's straight run ends; the tail starts to turn
    (2680.0, 55.0),
    (2738.0, 409.0),  # the tail's furthest point
    (2659.0, 813.0),
    (2547.0, 908.0),
    (2130.0, 980.0),
    (1523.0, 1059.0),  # the bent side runs in, nearly straight, from here to the tail
    (1220.0, 1169.0),
    (1068.0, 1306.0),
    (992.0, 1412.0),
    (841.0, 1562.0),
    (765.0, 1573.0),  # the treble side's straight run starts
)
FURTHEST = 2738.0  # the photo's furthest station, which is RIM_LENGTH

# The rim's outside between its two straight sides: the control points of a uniform cubic B-spline, (mm behind the
# key slip's face, mm in from the spine's outside), in the rim's own size. Designed (#459): fitted to the stations for
# the most even bend that keeps within 8 mm of each, then rounded. The curve doesn't pass through its control points,
# it follows them, with no jump in its bend anywhere; it turns one way round the tail, over once into the bent side and
# once more into the treble corner. The first three and the last three lie on the straight sides, so it leaves each
# with no bend. To change the shape, move a point and look at the bend, which tests/test_shell.py checks.
CONTROLS: tuple[Point, ...] = (
    (2375.0, 0.0), (2490.0, 0.0), (2600.0, 0.0),  # on the spine
    (2700.0, 74.0), (2730.7, 260.0), (2703.0, 763.0),  # round the tail: the second sets the furthest point
    (2491.0, 936.0), (2093.0, 943.0), (1616.0, 988.0), (1270.0, 1072.0),  # along the bent side
    (1081.0, 1228.0), (949.0, 1447.0),  # out towards the treble
    (819.0, RIM_WIDTH), (675.0, RIM_WIDTH), (495.0, RIM_WIDTH),  # on the treble side
)  # fmt: skip
SPLINE_STEPS = 200  # points worked out on each of the curve's spans, up to 2.5 mm apart
SPACING = 15.0  # and one kept about every 15 mm along it


def station(x: float, z: float) -> Point:
    """A station, (behind the key slip, in from the spine) on the photo, in the plan's axes."""
    return (KEY_SLIP_X + x * RIM_LENGTH / FURTHEST, BASS_SIDE + z * RIM_WIDTH / PHOTO_WIDTH)


def catmull_rom(pts: list[Point], steps: int) -> list[Point]:
    """A centripetal Catmull-Rom spline through pts[1:-1] (pts[0] and pts[-1] only steer its ends)."""

    def lerp(a: Point, b: Point, ta: float, tb: float, t: float) -> Point:
        w = (t - ta) / (tb - ta)
        return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w)

    out: list[Point] = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        t0 = 0.0
        t1 = t0 + math.dist(p0, p1) ** 0.5
        t2 = t1 + math.dist(p1, p2) ** 0.5
        t3 = t2 + math.dist(p2, p3) ** 0.5
        for k in range(steps):
            t = t1 + (t2 - t1) * k / steps
            a1, a2, a3 = lerp(p0, p1, t0, t1, t), lerp(p1, p2, t1, t2, t), lerp(p2, p3, t2, t3, t)
            b1, b2 = lerp(a1, a2, t0, t2, t), lerp(a2, a3, t1, t3, t)
            out.append(lerp(b1, b2, t1, t2, t))
    out.append(pts[-2])
    return out


def b_spline(pts: list[Point], steps: int) -> list[Point]:
    """A uniform cubic B-spline steered by pts, steps points on each span: its bend never jumps."""
    out: list[Point] = []
    spans = len(pts) - 3
    for k in range(spans * steps + 1):
        i = min(k // steps, spans - 1)
        t = k / steps - i
        w = ((1 - t) ** 3 / 6, (3 * t**3 - 6 * t**2 + 4) / 6, (-3 * t**3 + 3 * t**2 + 3 * t + 1) / 6, t**3 / 6)
        near = pts[i : i + 4]
        out.append((sum(a * x for a, (x, _) in zip(w, near, strict=True)),
                    sum(a * z for a, (_, z) in zip(w, near, strict=True))))  # fmt: skip
    return out


def thinned(pts: list[Point], step: float) -> list[Point]:
    """A closely drawn curve with a point kept about every step along it, both its ends among them: evenly spaced, so
    the faces moved in from it (offset) turn as evenly as it does."""
    run = [0.0, *accumulate(math.dist(a, b) for a, b in pairwise(pts))]
    n = round(run[-1] / step)
    return [pts[bisect_left(run, run[-1] * k / n)] for k in range(n + 1)]


def outline() -> list[Point]:
    """The rim's outside in plan, (x, z), from the bass front corner round the tail to the treble
    front corner: straight down the spine, along the curve (CONTROLS) round the tail and the bent
    side, then straight up the treble side."""
    return list(_outline())


@cache
def _outline() -> tuple[Point, ...]:
    """outline(), worked out once."""
    curve = thinned(b_spline([(KEY_SLIP_X + x, BASS_SIDE + z) for x, z in CONTROLS], SPLINE_STEPS), SPACING)
    # A point on each straight side just short of the curve, so the rim's faces (offset) run straight
    # along them up to the curve.
    start, end = (curve[0][0] - 100.0, BASS_SIDE), (curve[-1][0] - 100.0, TREBLE_SIDE)
    return (KEY_SLIP_X, BASS_SIDE), start, *curve, end, (KEY_SLIP_X, TREBLE_SIDE)


def tail_at(z: float, pts: list[Point] | None = None) -> float:
    """How far back the outline (or pts) crosses the line across the keyboard at z: its furthest crossing."""
    xs = [
        x0 + (x1 - x0) * (z - z0) / (z1 - z0)
        for (x0, z0), (x1, z1) in pairwise(pts or outline())
        if min(z0, z1) <= z <= max(z0, z1) and z0 != z1
    ]
    if not xs:
        raise ValueError(f"the outline doesn't cross z = {z}")
    return max(xs)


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
    return unlooped(out)


@cache
def inset_tuple(d: float) -> tuple[Point, ...]:
    return tuple(offset(outline(), d))


def inset(d: float) -> list[Point]:
    """The case's outline moved d inwards (offset(outline(), d)), worked out once per depth: the parts ask
    for the same few faces many times over."""
    return list(inset_tuple(d))


def crossing(a: Point, b: Point, c: Point, d: Point) -> Point | None:
    """Where the segments ab and cd cross each other, if they do (not at their ends)."""
    ex, ez, fx, fz = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    den = ex * fz - ez * fx
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * fz - (c[1] - a[1]) * fx) / den
    u = ((c[0] - a[0]) * ez - (c[1] - a[1]) * ex) / den
    return (a[0] + t * ex, a[1] + t * ez) if 0 < t < 1 and 0 < u < 1 else None


def unlooped(pts: list[Point]) -> list[Point]:
    """A polyline with its small loops cut off: where the rim bends tighter than it is thick, its inner
    face, moved in point by point, crosses itself; the loop between the crossing segments goes, and the
    crossing point stays."""
    out = list(pts)
    i = 0
    while i < len(out) - 1:
        for j in range(min(len(out) - 2, i + 40), i + 1, -1):  # loops span a few points, never the outline
            x = crossing(out[i], out[i + 1], out[j], out[j + 1])
            if x is not None:
                out[i + 1 : j + 1] = [x]
                break
        i += 1
    return out


def wall(d0: float, d1: float) -> tuple[Point, ...]:
    """A band of the rim from d0 to d1 in from its outside, as one plan polygon."""
    pts = outline()
    return (*offset(pts, d0), *reversed(offset(pts, d1)))


def lid_outline() -> list[Point]:
    """The closed lid's outside in plan: the rim's outside moved out by the overhang."""
    return offset(outline(), -LID_OVERHANG)


TAIL_AT_C4 = tail_at(0.0)  # the outer rim's outside where middle C's plane meets it
SPINE_END = outline()[2][0]  # where the spine's straight run ends and the tail starts to turn
