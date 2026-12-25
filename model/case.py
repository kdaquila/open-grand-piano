"""The case's beams and belly rails (step 1.4).

The belly rail runs across the case behind the action, in two laminations as Steinway's Model M section
names them, spruce in front of birch, standing on the key bed; the soundboard's front edge is glued
down on it (Igrec, p. 20), so its top follows the board's underside. Its thickness front to back and
the spruce's height are the prototype's (estimates); the front belly rail, a maple strip in front of
the board's edge, stays as the prototype drew it (section_parts.py).

The beams are the braces under the soundboard, drawn in plan.

A Steinway D has five solid spruce braces, 2,907 cubic inches together (Steinway's specification).
They run from the belly rail back to the rim and carry the strings' pull from the front of the plate
to the rim at the back (Igrec, pp. 20-21, 27-28). Their layout and section are designs, since no maker
publishes them: they follow the plate's struts, so each of its nose bolts screws into one (#450). Four
start side by side behind the belly rail, to the bass of middle C, and fan out, two to the tail and two
to the bent side; a shorter one runs to the bent side in the treble. A short brace, not one of the five,
lies across the front bass corner. Each starts against the belly rail's back face and stops against the
inner rim's face. Their tops are flat, under the soundboard's
ribs, their feet at the rim's foot; their width makes the five together about Steinway's volume.
Sources: docs/research/shell.md.
"""

import math
from itertools import pairwise

from model import placement, shell, soundboard
from model.section_types import Part
from model.shapes import Plan, Point, Poly

STEINWAY_D_BRACES = (
    "Steinway & Sons, Model D, specifications (5 solid spruce braces, 2,907 cu in). "
    "https://www.steinway.com/pianos/steinway/grand/model-d (read 2026-12-13)"
)
IGREC = "M. Igrec, Pianos Inside Out, Mountain Thunder Publishing, 2013, pp. 20-21, 27-28"
STEINWAY_M = (
    "Steinway & Sons UK, Model M-170, its section's legend (belly rails in spruce and birch), read from a "
    "search excerpt only (2026-12-13)"
)

# The belly rail: (front face, back face, foot) of each lamination along x (the prototype's).
SPRUCE_RAIL = (552.4, 602.9, 738.3)
BIRCH_RAIL = (602.9, soundboard.BELLY_RAIL, 651.6)  # on the key bed's top

BRACES_VOLUME = 2907 * 25.4**3  # mm³, the five together (Steinway D)
VOLUME_WITHIN = 0.02  # the five beams' volume within this share of it (design)
FRONT = BIRCH_RAIL[1]  # the birch belly rail's back face, where the beams start
FOOT = 669.7  # the beams' feet: the rim's foot (the prototype's 692.0, lowered 22.3 mm with the strings in 1.5a)
CLEAR = 5.0  # the beams' tops below the lowest rib over them (design)
WIDTH = 80.0  # across (design: the five together come to about Steinway's volume)
BACK = 1.0  # each beam's end short of the inner rim's face (design: doweled to it, not let in)

Beam = tuple[float, Point]  # where it starts across the keyboard (z, its middle, at the belly rail); a point it aims at
# The five beams, bass to treble: each runs from the belly rail through the point it aims at (x, z) and on to the inner
# rim. Three aim at the plate's nose bolts (plate.NOSE_AT: the bolts stand where the struts need them and the beams
# follow), two at a place on the rim, sharing out the room between. The four long ones start side by side, 85 mm apart,
# so they never overlap as they fan out. A design, on the pattern of a Steinway D's (docs/research/shell.md).
LAYOUT: tuple[Beam, ...] = (
    (-385.0, (1800.0, -438.0)),  # under the bass struts' crossing, to the tail
    (-300.0, (2636.0, -190.0)),  # to the tail
    (-215.0, (1424.0, -81.1)),  # under the middle strut's foot, to the bent side
    (-130.0, (1750.0, 204.0)),  # to the bent side
    (105.0, (844.0, 215.8)),  # the short treble one, under the first treble strut's foot, to the bent side
)
# The brace across the front bass corner, from the belly rail to the spine: no beam ends on the spine now, so it ties
# the rim's longest straight side to the belly rail, square. It isn't one of the five.
CORNER: Beam = (-484.0, (866.0, -619.0))


def hit(p: Point, d: Point, pts: list[Point]) -> tuple[float, int]:
    """How far along the direction d (a unit vector) from p the line first meets the polyline pts, and
    the index of the segment it meets."""
    best, where = math.inf, -1
    for i, ((x0, z0), (x1, z1)) in enumerate(pairwise(pts)):
        ex, ez = x1 - x0, z1 - z0
        den = d[0] * ez - d[1] * ex
        if abs(den) < 1e-12:
            continue
        t = ((x0 - p[0]) * ez - (z0 - p[1]) * ex) / den
        u = ((x0 - p[0]) * d[1] - (z0 - p[1]) * d[0]) / den
        if 0 < t < best and 0 <= u <= 1:
            best, where = t, i
    if where < 0:
        raise ValueError("a beam doesn't reach the rim")
    return best, where


def outline(beam: Beam) -> tuple[Point, ...]:
    """A beam in plan: its front cut square across the case at FRONT, its sides parallel, its end following the inner
    rim's face, BACK short of it."""
    face = shell.inset(shell.RIM_TOTAL + BACK)
    z0, aim = beam
    dx, dz = aim[0] - FRONT, aim[1] - z0
    n = math.hypot(dx, dz)
    d = (dx / n, dz / n)
    normal = (-d[1], d[0])
    fronts: list[Point] = []
    ends: list[tuple[Point, int]] = []
    for s in (-1.0, 1.0):
        # Each side of the beam, from where it crosses the front line to where it meets the rim.
        fronts.append((FRONT, z0 + s * WIDTH / 2 / d[0]))
        q = (FRONT + s * WIDTH / 2 * normal[0], z0 + s * WIDTH / 2 * normal[1])
        t, i = hit(q, d, face)
        ends.append(((q[0] + t * d[0], q[1] + t * d[1]), i))
    (e0, i0), (e1, i1) = ends
    # The face's points between where the two sides meet it, in order from the first side's.
    between = face[i0 + 1 : i1 + 1] if i0 <= i1 else face[i1 + 1 : i0 + 1][::-1]
    return (fronts[0], e0, *between, e1, fronts[1])


def outlines() -> list[tuple[Point, ...]]:
    """The five beams in plan, bass to treble, then the corner brace."""
    return [outline(b) for b in (*LAYOUT, CORNER)]


def top(board: float = 0.0) -> float:
    """The beams' tops: CLEAR below the lowest point of the ribs' undersides over them (the board's
    underside, less a rib's height, along middle C's string), with the board board mm above its drawn
    height (the plate anchor's move from the key bed's: section.board_offset)."""
    xs = (soundboard.FRONT, soundboard.FRONT + soundboard.TAPER, soundboard.END - soundboard.TAPER, soundboard.END)
    return min(soundboard.underside(x) for x in xs) - soundboard.RIB_HEIGHT - CLEAR + board


def area(pts: tuple[Point, ...]) -> float:
    """A polygon's area (the shoelace formula)."""
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1], strict=True))) / 2


def volume(board: float = 0.0) -> float:
    """The five beams' volume, mm³, without the corner brace."""
    return sum(area(outline(b)) for b in LAYOUT) * (top(board) - FOOT)


def rail(x0: float, x1: float, foot: float, m: str, board: float) -> Poly:
    """A lamination of the belly rail from x0 to x1, from its foot up to the soundboard's underside (straight
    there: both ends are in the board's taper), the board board mm above its drawn height."""
    u0, u1 = soundboard.underside(x0) + board, soundboard.underside(x1) + board
    return Poly(((x0, foot), (x1, foot), (x1, u1), (x0, u0)), m)


def parts(board: float = 0.0) -> dict[str, Part]:
    """The belly rail's laminations and the beams, by number, their tops under the soundboard, which stands
    board mm above its drawn height (the Plate anchor moves the board; the rails' and beams' feet stay)."""
    y1 = top(board)
    if not (SPRUCE_RAIL[0] >= soundboard.FRONT and BIRCH_RAIL[1] <= soundboard.FRONT + soundboard.TAPER):
        raise ValueError("the belly rail must stand under the soundboard's front taper")
    return {
        "85": Part(
            "85", "Belly rail, birch", "", "case", "keyBed",
            "Birch part of the belly rail, standing on the key bed; the soundboard's front edge is glued on it.",
            (rail(*BIRCH_RAIL, "birch", board),),
            f"{STEINWAY_M}; {IGREC}",
            "Birch behind spruce (Steinway M's section); the soundboard is glued on it (Igrec, p. 20), so its top "
            "is drawn to the board's underside, following it as the Plate anchor moves it. Its thickness is the "
            "prototype's estimate.",
            across=placement.CASE_INSIDE,
        ),
        "84": Part(
            "84", "Belly rail, spruce", "", "case", "keyBed",
            "Spruce part of the belly rail, in front of the birch; the soundboard's front edge is glued on it.",
            (rail(*SPRUCE_RAIL, "spruce", board),),
            f"{STEINWAY_M}; {IGREC}",
            "Spruce in front of birch (Steinway M's section); the soundboard is glued on it (Igrec, p. 20), so its "
            "top follows the board's underside. Its section is the prototype's estimate.",
            across=placement.CASE_INSIDE,
        ),
        "101": Part(
            "101", "Beam", "Brace", "case", "keyBed",
            "Spruce braces under the soundboard, from the belly rail to the rim; they carry the strings' pull "
            "from the front of the plate to the back of the rim.",
            tuple(Plan(p, FOOT, y1, "beam") for p in outlines()),
            f"{STEINWAY_D_BRACES}; {IGREC}",
            "Five, solid spruce (Steinway D), and a short brace across the front bass corner. Their layout is a "
            "design: four fan out from side by side behind the belly rail, two to the tail and two to the bent side, "
            "and a shorter one runs to the bent side in the treble, so that each of the plate's nose bolts screws "
            f"into one. So is their section: {WIDTH:g} mm wide, {y1 - FOOT:.0f} mm deep, their tops {CLEAR:g} mm "
            "under the ribs and their feet at the rim's foot, which makes the five "
            f"{volume(board) / 1e3:,.0f} cm³ against Steinway's {BRACES_VOLUME / 1e3:,.0f}. Each starts against "
            "the belly rail and is doweled to the inner rim at its end.",
        ),
    }  # fmt: skip


def report(board: float = 0.0) -> list[list[object]]:
    """What the shell works out to, as [label, value, unit] rows, the board board mm above its drawn
    height."""
    return [
        [
            "Rim's outside, where middle C's plane meets it, behind the key slip",
            shell.TAIL_AT_C4 - shell.KEY_SLIP_X,
            "mm",
        ],
        ["Beams: the five together (Steinway D's: 47,637 cm³)", volume(board) / 1e3, "cm³"],
    ]
