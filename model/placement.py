"""Where the ported parts sit across the keyboard, for 3D: step 3.1's first cut.

Every part gets a band across the keyboard (z, mm from middle C's plane towards the treble). The
moving parts of middle C's key, action and dampers take one note's share; the rest of the inside (the
frame, the rails, the soundboard, the pedals) a slice three notes wide round middle C; the case's
cross members span the case. The rim and the lid are drawn in plan (shell.py), and the legs and the
key bed's end blocks are copied to their places. All of it is estimate or design until the parts'
own steps; overlapping parts are reported, not yet resolved (step 3.2).
"""

from dataclasses import replace

from model import shell
from model.section_types import Part
from model.shapes import Band, Plan, Point, Shape, across, outlines, translated

NOTE_SHARE = 13.9  # mm across the keyboard per note at middle C's agraffes (Steinway D poster)
SLICE: Band = (-1.5 * NOTE_SHARE, 1.5 * NOTE_SHARE)  # three notes: the inside's slice round middle C
ONE_NOTE: Band = (-NOTE_SHARE / 2 + 0.5, NOTE_SHARE / 2 - 0.5)  # a moving part, 1 mm clear of the next
CASE_INSIDE: Band = (shell.BASS_SIDE + shell.RIM + shell.INNER_RIM, shell.TREBLE_SIDE - shell.RIM - shell.INNER_RIM)
CASE_OUTSIDE: Band = (shell.BASS_SIDE, shell.TREBLE_SIDE)

# Middle C's own moving parts: its key and what rides on it, its action, its damper.
MOVING = {
    "15", "15A", "19", "20", "18", "21", "24",  # the key, its lead, button, bushings, capstan, end felt
    "22", "23", "27", "28", "29", "30", "31", "32", "32A", "33", "34", "35", "36", "36A", "37", "38", "39",
    "53", "53A", "52", "54", "55", "56", "58",  # the damper's underlever, wire and sostenuto tab
}  # fmt: skip
BANDS: dict[str, Band] = {
    "16": (-11.25, 11.25),  # middle C's white key top: a white key's share, 1 mm clear of the next
    "17": (8.0, 18.0),  # C sharp's black key top, beside it (estimate)
    "88A": (-12.5, 12.5),  # a pedal (estimate)
    "88B": (-12.5, 12.5),
    "88C": (-12.5, 12.5),
    "89": (-6.0, 6.0),  # its rod
    "89A": (-6.0, 6.0),
    "1": CASE_OUTSIDE,  # the key bed, under the whole case
}
# Across the case, between the rims: the key slip, the fallboard, the stretcher, the belly rails, the
# lock bar, the front lid's hinge, the music desk.
SPAN_CASE = {
    "67", "69", "69A", "69B", "70", "70A", "83", "84", "85", "104", "104A", "104B", "102B",
    "105", "106", "106A", "107", "107A", "107B", "107C",
}  # fmt: skip

# The legs: copied from the ported (tail) leg to the case's two front corners and its tail.
LEGS = {"98": 60.0, "96": 60.0, "96A": 60.0, "97": 45.0, "95A": 50.0, "95B": 50.0, "95": 42.0, "94A": 35.0, "94": 20.0}
LEG_X = 1571.5  # the ported leg's middle, along x
LEG_PLACES: list[tuple[float, float]] = [  # (x, z) of each leg's middle (design)
    (420.0, shell.BASS_SIDE + 120.0),
    (420.0, shell.TREBLE_SIDE - 120.0),
    (2350.0, shell.BASS_SIDE + 260.0),
]
END_BLOCKS: list[Band] = [  # the key bed's end blocks, either side of the keyboard
    (shell.BASS_SIDE + shell.RIM + shell.INNER_RIM, shell.KEYS_BASS),
    (shell.KEYS_TREBLE, shell.TREBLE_SIDE - shell.RIM - shell.INNER_RIM),
]


def system_band(system: str) -> Band:
    """A part's band when neither it nor its shapes give one."""
    return CASE_INSIDE if system == "case" else SLICE


def heights(part: Part) -> tuple[float, float]:
    """The lowest and highest y of a ported part's outlines."""
    ys = [y for s in part.shapes for loop in outlines(s) for _, y in loop]
    return min(ys), max(ys)


def clipped(pts: list[Point], x0: float) -> tuple[Point, ...]:
    """A plan polygon cut down to the part behind x = x0 (Sutherland and Hodgman, one edge)."""
    out: list[Point] = []
    for a, b in zip(pts, pts[1:] + pts[:1], strict=True):
        if a[0] >= x0:
            out.append(a)
        if (a[0] >= x0) != (b[0] >= x0):
            t = (x0 - a[0]) / (b[0] - a[0])
            out.append((x0, a[1] + t * (b[1] - a[1])))
    return tuple(out)


def drawn_in_plan(part: Part) -> tuple[Shape, ...] | None:
    """The rim's and the lid's shapes, drawn in plan; None for any other part."""
    pid = part.id
    y0, y1 = heights(part)
    m = part.shapes[0].m
    xs = [x for s in part.shapes for loop in outlines(s) for x, _ in loop]
    if pid in ("100", "100A"):
        d0, d1 = (0.0, shell.RIM) if pid == "100" else (shell.RIM, shell.RIM + shell.INNER_RIM)
        return (Plan(shell.wall(d0, d1), y0, y1, m),)
    if pid == "102":  # the lid, behind its front flap, overhanging the rim as the ported lid does
        return (Plan(clipped(shell.offset(shell.outline(), -(max(xs) - shell.TAIL_AT_C4)), min(xs)), y0, y1, m),)
    if pid == "102C":  # the lid's front flap, across the case
        x0, x1, b, t = min(xs), max(xs), shell.BASS_SIDE, shell.TREBLE_SIDE
        return (Plan(((x0, b), (x1, b), (x1, t), (x0, t)), y0, y1, m),)
    return None


def copied(part: Part) -> tuple[Shape, ...] | None:
    """The legs' and the end blocks' shapes, copied to their places; None for any other part."""
    if part.id in LEGS:
        half = LEGS[part.id]
        return tuple(across(translated(s, x - LEG_X), z - half, z + half) for x, z in LEG_PLACES for s in part.shapes)
    if part.id == "68":
        return tuple(across(s, z0, z1) for z0, z1 in END_BLOCKS for s in part.shapes)
    return None


def band(part_id: str) -> Band | None:
    """A part's own band, if it has one here."""
    if part_id in MOVING:
        return ONE_NOTE
    if part_id in SPAN_CASE:
        return CASE_INSIDE
    return BANDS.get(part_id)


def place(part: Part) -> Part:
    """The ported part, placed across the keyboard."""
    shapes = drawn_in_plan(part) or copied(part)
    if shapes is not None:
        return replace(part, shapes=shapes)
    own = band(part.id)
    return replace(part, across=own) if own else part
