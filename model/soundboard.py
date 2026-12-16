"""The soundboard and its ribs along middle C's slice (step 1.3a).

The board is flat (its crown, a few millimetres over the whole board, waits for its real outline), its
top where the prototype drew it, so the bridge and the string path stand where they did. It is 9 mm
thick in the middle and thins to 6 mm at its edges, as Steinway gives for the D. The ribs run across the
board's grain, diagonally under the strings, so they are drawn in plan: bars 25 mm wide and 20 mm high,
127 mm apart (the D's mean), one passing under the bridge where middle C's string crosses it. The slice
is three notes wide, so each rib is cut to it; the section shows where middle C's plane cuts them, on
the slant. Sources: docs/research/frame-soundboard.md.
"""

import math

from model import shell
from model.placement import PLATE_TAIL, SLICE, clipped, clipped_before, rim_inside
from model.section_types import Part
from model.shapes import Plan, Point, Poly, plan_cut

STEINWAY_UK = "Steinway & Sons UK, Model D-274, steinway.co.uk/?p=1831 (read 2026-12-13)"
BOUTILLON = (
    "X. Boutillon, K. Ege, S. Paulello, Comparison of the vibroacoustical characteristics of different pianos, "
    "arXiv:1210.3948, 2012, Fig. 2, Table 1, sec. 7 note 1 (read 2026-12-13)"
)
PTG_GRAIN = "D. Erwin, Soundboard grain angle, Piano Technicians Guild forum, 2001-12-04 (forum; read 2026-12-13)"
EGE = "K. Ege, X. Boutillon, M. Rébillat, Vibroacoustics of the piano soundboard, J. Sound Vib., 2013, sec. 1"

# The board's top along middle C's string, as the prototype drew it: a straight line from its front
# edge at the belly rail towards the tail. It ends at the plate's end, inside the rim (placement.py).
FRONT = 552.4  # mm: the board's front edge, against the front belly rail
TOP_FRONT, TOP_AT, TOP_THERE = 822.7, 1650.1, 812.0  # its top there, and at x = TOP_AT
END = PLATE_TAIL
RIM_FACE = rim_inside(SLICE, shell.RIM_TOTAL)  # the inner rim's inside face, its nearest in the slice
BELLY_RAIL = 632.6  # the belly rail's back face (case.py): the ribs stop against it

THICK = 9.0  # mm, in the middle (Steinway D: Steinway UK; Boutillon et al., sec. 7 note 1)
THIN = 6.0  # mm, at the edges (the same)
TAPER = 250.0  # mm: how far in from each edge the board thins (design: no source gives where it starts)

RIB_WIDTH = 25.0  # mm (Ege et al., sec. 1: about 25 mm)
RIB_HEIGHT = 20.0  # mm: the middle of Ege et al.'s 15-25 mm (lower towards the treble), for the middle C region
RIB_PITCH = 127.0  # mm between the ribs, square to them: the Steinway D's mean (Boutillon et al., Table 1)
# The ribs run square to the grain, which on a Steinway D runs about 40° off the spine (a technician,
# PTG_GRAIN); middle C's strings run about along the spine, so the ribs cross them at about 50°, from
# the front on the bass side to the back on the treble side (a design: no maker gives it).
RIB_ANGLE = 50.0  # degrees between the ribs and middle C's string, in plan
RIB_MIN = 1.0  # mm²: a rib's cut smaller than this, at the slice's corners, is left out


def top(x: float) -> float:
    """The board's top at x."""
    return TOP_FRONT + (TOP_THERE - TOP_FRONT) * (x - FRONT) / (TOP_AT - FRONT)


def thickness(x: float) -> float:
    """The board's thickness at x: THICK in the middle, falling straight to THIN at each edge."""
    edge = min(x - FRONT, END - x)
    return THIN + (THICK - THIN) * min(max(edge / TAPER, 0.0), 1.0)


def underside(x: float) -> float:
    """The board's underside at x."""
    return top(x) - thickness(x)


def rim_top() -> float:
    """The inner rim's top: the board's underside where it's lowest over the rim, so the board rests on it."""
    return min(underside(RIM_FACE), underside(END))  # straight between them, both in the taper


def board() -> Poly:
    """The board's section: its top straight, its underside following the taper."""
    kinks = (FRONT, FRONT + TAPER, END - TAPER, END)
    return Poly(((FRONT, top(FRONT)), (END, top(END)), *((x, underside(x)) for x in reversed(kinks))), "spruce")


def ribs(bridge_x: float) -> tuple[Plan, ...]:
    """The ribs drawn in plan across the slice, one centred under bridge_x on middle C's string (z = 0)."""
    a = math.radians(RIB_ANGLE)
    along = RIB_PITCH / math.sin(a)  # one rib to the next, along the string
    half = RIB_WIDTH / 2 / math.sin(a)  # a rib's half-width, along the string
    run = 1 / math.tan(a)  # how far a rib's centre line moves along x per mm across, towards the treble
    z0, z1 = SLICE
    lo = math.floor((BELLY_RAIL - bridge_x) / along) - 1
    hi = math.ceil((END - bridge_x) / along) + 1
    out: list[Plan] = []
    for i in range(lo, hi + 1):
        c = bridge_x + i * along
        corners: list[Point] = [
            (c - half + z0 * run, z0), (c + half + z0 * run, z0), (c + half + z1 * run, z1), (c - half + z1 * run, z1)
        ]  # fmt: skip
        pts = clipped_before(list(clipped(corners, BELLY_RAIL)), RIM_FACE)  # between the belly rail and the inner rim
        if len(pts) < 3 or area(pts) < RIB_MIN:
            continue
        # Flat on top, at the board's underside where it's highest along middle C's cut through the rib, so
        # the section shows it glued flush; across the slice the sloping board leaves it let in a little at
        # one end and short of the board at the other (1.1 mm at most, measured in 3D; a drawn join, joins.py, until
        # the rib's remesh, #175, follows the board).
        cut = plan_cut(pts) or [(min(x for x, _ in pts), max(x for x, _ in pts))]
        reach = (min(a for a, _ in cut), max(b for _, b in cut))
        kinks = (k for k in (FRONT + TAPER, END - TAPER) if reach[0] < k < reach[1])
        y = max(underside(x) for x in (*reach, *kinks))
        out.append(Plan(pts, y - RIB_HEIGHT, y, "spruce"))
    return tuple(out)


def area(pts: tuple[Point, ...]) -> float:
    """A polygon's area (the shoelace formula)."""
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1], strict=True))) / 2


def parts(bridge_x: float) -> dict[str, Part]:
    """The soundboard and its ribs, by number; bridge_x: the bridge's middle along middle C's string."""
    return {
        "81": Part(
            "81", "Soundboard", "", "strings", "plate",
            "Thin spruce panel that turns string vibration into sound you hear.",
            (board(),),
            f"{STEINWAY_UK}; {BOUTILLON}",
            f"Steinway D: {THICK:g} mm in the middle, {THIN:g} mm at the rim; Sitka spruce, its grain along the "
            f"long bridge. Where it starts to thin ({TAPER:g} mm in from its edges) is a design; it is drawn flat, "
            "its crown (about 8 mm, half that under the strings) waiting for its real outline.",
        ),
        "82": Part(
            "82", "Soundboard rib", "", "strings", "plate",
            "Ribs glued across the soundboard's underside that stiffen it and keep its crown.",
            ribs(bridge_x),
            f"{EGE} (section); {BOUTILLON} (pitch)",
            f"{RIB_WIDTH:g} mm wide, {RIB_HEIGHT:g} mm high (Ege et al.'s 15-25 mm, lower towards the treble), "
            f"{RIB_PITCH:g} mm apart (the Steinway D's mean, of 17). Their angle to the string ({RIB_ANGLE:g}°) "
            "and their phase, one under the bridge at middle C, are designs: square to a grain about 40° off the "
            f"spine ({PTG_GRAIN}).",
        ),
    }  # fmt: skip
