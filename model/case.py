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
publishes them: one runs straight back under middle C, where the nose bolt under the plate's strut
screws into it, two fan out to the spine and two to the bent side; each starts against the belly
rail's back face and stops against the inner rim's face. Their tops are flat, under the soundboard's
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
FRONT = BIRCH_RAIL[1]  # the birch belly rail's back face, where the beams start
FOOT = 669.7  # the beams' feet: the rim's foot (the prototype's 692.0, lowered 22.3 mm with the strings in 1.5a)
CLEAR = 5.0  # the beams' tops below the lowest rib over them (design)
WIDTH = 88.9  # across, 3½ in (design: the five together come to about Steinway's volume)
BACK = 1.0  # each beam's end short of the inner rim's face (design: doweled to it, not let in)

# Each beam: where it starts across the keyboard (z, its middle, at the belly rail), and where it
# ends: ("spine", x) and ("bent", x) on the inner rim's face at that x, ("tail", 0) straight back.
# The layout is a design: one under middle C, two fanning to each side, 100 mm apart at the belly rail.
# The bent side runs nearly straight back, so the two beams that end on it meet it at a slant, their
# ends cut to lie along it.
LAYOUT: tuple[tuple[float, str, float], ...] = (
    (-200.0, "spine", 1600.0),
    (-100.0, "spine", 2450.0),
    (0.0, "tail", 0.0),
    (100.0, "bent", 2000.0),
    (200.0, "bent", 1150.0),
)


def inner_face() -> list[Point]:
    """The inner rim's inside face in plan, from the bass front corner round to the treble one."""
    return shell.offset(shell.outline(), shell.RIM_TOTAL)


def face_at(side: str, x: float) -> Point:
    """The point on the inner rim's face at x, on the spine or the bent side."""
    pts = inner_face()
    zs = [
        z0 + (z1 - z0) * (x - x0) / (x1 - x0)
        for (x0, z0), (x1, z1) in pairwise(pts)
        if min(x0, x1) <= x <= max(x0, x1) and x0 != x1
    ]
    return (x, min(zs) if side == "spine" else max(zs))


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


def outlines() -> list[tuple[Point, ...]]:
    """Each beam in plan: its front cut square across the case at FRONT, its sides parallel, its end
    following the inner rim's face, BACK short of it."""
    face = shell.offset(shell.outline(), shell.RIM_TOTAL + BACK)
    out: list[tuple[Point, ...]] = []
    for z0, side, x in LAYOUT:
        start = (FRONT, z0)
        end = (start[0] + 1.0, z0) if side == "tail" else face_at(side, x)
        dx, dz = end[0] - start[0], end[1] - start[1]
        n = math.hypot(dx, dz)
        d = (dx / n, dz / n)
        normal = (-d[1], d[0])
        fronts: list[Point] = []
        ends: list[tuple[Point, int]] = []
        for s in (-1.0, 1.0):
            # Each side of the beam, from where it crosses the front line to where it meets the rim.
            fronts.append((start[0], start[1] + s * WIDTH / 2 / d[0]))  # on x = FRONT
            q = (start[0] + s * WIDTH / 2 * normal[0], start[1] + s * WIDTH / 2 * normal[1])
            t, i = hit(q, d, face)
            ends.append(((q[0] + t * d[0], q[1] + t * d[1]), i))
        (e0, i0), (e1, i1) = ends
        # The face's points between where the two sides meet it, in order from the first side's.
        between = face[i0 + 1 : i1 + 1] if i0 <= i1 else face[i1 + 1 : i0 + 1][::-1]
        out.append((fronts[0], e0, *between, e1, fronts[1]))
    return out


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
    """The five beams' volume, mm³."""
    return sum(area(p) for p in outlines()) * (top(board) - FOOT)


def rail(x0: float, x1: float, foot: float, m: str, board: float) -> Poly:
    """A lamination of the belly rail from x0 to x1, from its foot up to the soundboard's underside (straight
    there: both ends are in the board's taper), the board board mm above its drawn height."""
    u0, u1 = soundboard.underside(x0) + board, soundboard.underside(x1) + board
    return Poly(((x0, foot), (x1, foot), (x1, u1), (x0, u0)), m)


def parts(board: float = 0.0) -> dict[str, Part]:
    """The belly rail's laminations and the beams, by number, their tops under the soundboard, which stands
    board mm above its drawn height (the Plate slider moves the board; the rails' and beams' feet stay)."""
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
            "is drawn to the board's underside, following it as the Plate slider moves it. Its thickness is the "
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
            f"Five, solid spruce (Steinway D). Their layout, one straight back under middle C and two fanning "
            f"to each side, is a design, as is their section: {WIDTH:g} mm wide, {y1 - FOOT:.0f} mm deep, their "
            f"tops {CLEAR:g} mm under the ribs and their feet at the rim's foot, which makes the five "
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
