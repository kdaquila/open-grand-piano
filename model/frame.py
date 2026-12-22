"""The plate's hitch-pin rail and tail flange, its strut beside middle C, the nose bolt, and the plate
bolt and support dowel at the tail, along middle C's slice (step 1.3b).

No source gives a plate's sections, so these are designed to fit the assembly (the owner's choice,
2026-12-13), within what the sources give: the load the plate carries, the WNG retrofit guide's 6.4 mm
under the plate, the Strand7 study's struts and margin, the dowels and bolts that hold it. In middle
C's plane the plate is three pieces, open over the soundboard between them: the front web over the
pinblock (drawn with the string path, string_path.py), the hitch-pin rail and the tail flange. The
strut, in its own band beside middle C's strings, ties them together: the strings pull the rail
towards the keys, and the strut carries that back to the web in compression. Sources:
docs/research/frame-soundboard.md.

Imported by string_path.py, which passes in where the string path puts things (FrameAt), so this
module needs nothing from it.
"""

import math
from dataclasses import dataclass
from itertools import pairwise

from model import case, shell, soundboard
from model.placement import PLATE_TAIL, rim_inside
from model.section_types import Part
from model.shapes import Plan, Point, Poly, Rect

CONKLIN = (
    "H. A. Conklin, The cast iron frame, in A. Askenfelt (ed.), Five Lectures on the Acoustics of the Piano, "
    "KTH, 1990 (read 2026-12-13)"
)
STRAND7 = "D. Clausen, B. Hughes, W. Stuart, Piano frame design, Strand7 case study (read 2026-12-13)"
WNG_PLATE = "Wessell, Nickel & Gross, Adjustable Plate System Instructions, 2009, pp. 1, 2, 4, 7 (read 2026-12-13)"
HESS_DOWELS = "J. N. Hess, Steinway O plate suspension dowels, Hess Piano blog, 2009 (read 2026-12-13)"
PTG_NOSE = "PTG forum, Nosebolts, P. Grey, E. Foote, W. Truitt, 2023 (forum; read 2026-12-13)"
SCHWEITZER = (
    "P. A. Schweitzer, Metallic Materials, CRC Press, 2003, p. 73, as tabulated in Wikipedia's Gray iron "
    "(read 2026-12-13)"
)

# The load case (the owner's choice, 2026-12-13): the strut beside middle C carries a third of the
# strings' load, as if each of three struts (Strand7's Stuart & Sons plate) took all the pull of its
# third of the hitch-pin rail. The plate's rim carries much of it in fact, so this overstates it.
STRING_LOAD = 210_000.0  # N, a modern concert grand (Conklin)
STRUTS = 3  # Stuart & Sons' concert grand (Strand7)
STRUT_LOAD = STRING_LOAD / STRUTS  # N
BUCKLING_MARGIN = 1.25  # the longest strut buckled first at 1.25 times the design tension (Strand7)
E_IRON = 96_500.0  # N/mm²: grey iron, ASTM A48 class 30, 14 Mpsi (Schweitzer); the plate's class is a design
MIN_CLEAR = 6.4  # mm: the plate no closer to the soundboard than 1/4 in (WNG, pp. 2, 7)

# Designs. All in mm.
CLEAR = 10.0  # the plate's underside above the drawn (flat) soundboard: MIN_CLEAR, and room for the crown
# that isn't drawn yet (about 4 mm under the strings, docs/research/frame-soundboard.md S7)
STRUT_GAP = 1.0  # the strut's bass side, clear of middle C's note (its share's edge, or its tuning pins if further)
STRUT_WIDTH = 26.0  # across the keyboard: wide enough for the margin sideways (measured)
STRUT_DEPTH = 35.0  # up and down: its top over the bridge where the prototype drew it, about 895 mm
STRUT_FRONT_UP = 4.0  # its top above the plate's where it leaves the web, so it clears the damper guide rail
STRUT_OVER_PINS = 3.0  # its underside above the bridge pins' tops, over the bridge
STRUT_PAST_BRIDGE = 40.0  # and level this far in front of and behind the bridge
STRUT_BEFORE_RAIL = 10.0  # at least this far from the bridge's level stretch down to the hitch-pin rail
RAIL_FLANGE = 10.0  # the hitch-pin rail's top flange, thick (the hitch pin goes 6 mm into it)
RAIL_RIB = 30.0  # the rib under it, along the string, centred under the hitch pin
TAIL_FLANGE = 70.0  # the plate's flange at the tail, along the string
TAIL_THICK = 15.0  # and thick
DOWEL = 15.9  # the support dowel's diameter, 5/8 in (Hess gives none)
DOWEL_IN = 25.0  # how far it's set into the inner rim, under the soundboard (as the prototype drew it)
BOLT = 8.0  # the plate bolt, about 8 mm (WNG, p. 4), down the dowel's middle into the rim
BOLT_IN = 30.0  # past the dowel's foot, into the rim
BOLT_HEAD, BOLT_HEAD_H = 13.0, 5.5  # its head, across and high: a 5/16 in bolt's (estimate)
NOSE_BOLT = 9.5  # 3/8 in (PTG gives no size); square in the drawing, as the bridge pins are
NOSE_IN_STRUT = 7.8  # its middle across, in from the strut's bass side: over the beam under middle C (case.py)
NOSE_IN = 50.0  # how far it's screwed into the beam
NUT, NUT_H = 14.3, 8.3  # its nut, across the flats and high (a 3/8 in hex nut)
NOSE_PAST = 2.0  # the bolt's end above its nut
EDGE = 1.0  # the dowel's side from the soundboard's end (and the plate's)


@dataclass(frozen=True)
class FrameAt:
    """Where the string path puts what the frame fits to, in the section's axes (mm)."""

    plate_y: float  # the plate's flat top along the string's front
    web_rear: float  # the front web's rear face
    bridge: tuple[
        float, float
    ]  # the bridge's front and rear faces, where middle C's middle string crosses them (z = 0)
    bridge_run: float  # how far the bridge's line runs towards the keyboard (-x) per mm across towards the treble
    pins_top: float  # the bridge pins' tops
    bridge_x: float  # the bridge's middle, where a rib passes under it
    rail: tuple[float, float]  # the hitch-pin rail's front and rear faces
    hitch_x: float  # the hitch pin
    rail_top: float  # the rail's top: the plate under the hitch pin
    note_side: float  # middle C's treble side across the keyboard (z): its share's edge, or its pins' if further


@dataclass(frozen=True)
class Frame:
    """The frame's shapes in the section, and the polylines along their undersides (for the clearance)."""

    rail: Poly
    rail_under: tuple[Point, ...]
    tail: Poly
    strut: Poly
    strut_under: tuple[Point, ...]
    strut_mid: tuple[Point, ...]  # its centre line from the web to the rail
    nose_x: float  # the nose bolt's middle along x
    nose_top: float  # the strut's top under the nose bolt's nut


def interp(pts: tuple[Point, ...], x: float) -> float:
    """A polyline's y at x (straight on past its ends)."""
    for (x0, y0), (x1, y1) in pairwise(pts):
        if x <= x1 or (x1, y1) == pts[-1]:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def tail_x() -> float:
    """The tail flange's front face."""
    return PLATE_TAIL - TAIL_FLANGE


def tail_under() -> float:
    """The tail flange's underside: CLEAR above the board, highest at its front (the board falls to the tail)."""
    return soundboard.top(tail_x()) + CLEAR


def strut_band(at: FrameAt) -> tuple[float, float]:
    """The strut's band across the keyboard, STRUT_GAP clear of middle C's note."""
    z0 = at.note_side + STRUT_GAP
    return z0, z0 + STRUT_WIDTH


def nose_z(at: FrameAt) -> float:
    """The nose bolt's middle across the keyboard."""
    return strut_band(at)[0] + NOSE_IN_STRUT


def frame(at: FrameAt) -> Frame:
    """The hitch-pin rail, the tail flange and the strut."""
    x0, x1 = at.rail
    top = at.rail_top
    flange = top - RAIL_FLANGE
    r0, r1 = at.hitch_x - RAIL_RIB / 2, at.hitch_x + RAIL_RIB / 2
    rib = max(soundboard.top(r0), soundboard.top(r1)) + CLEAR
    if rib < flange - 1.0:  # room for a rib under the flange
        under: tuple[Point, ...] = ((x0, flange), (r0, flange), (r0, rib), (r1, rib), (r1, flange), (x1, flange))
    else:
        under = ((x0, flange), (x1, flange))
    rail = Poly(((x0, top), (x1, top), *reversed(under)), "iron")

    tx, tu = tail_x(), tail_under()
    tail = Poly(((tx, tu), (PLATE_TAIL, tu), (PLATE_TAIL, tu + TAIL_THICK), (tx, tu + TAIL_THICK)), "iron")

    # The strut: level over the bridge, sloping down to the web in front and onto the rail's top behind,
    # then tapering down onto the tail flange. The bridge runs diagonally under it, so the level stretch reaches
    # from its front edge at the strut's treble side (furthest towards the keyboard) to its rear edge at the bass side.
    over = at.pins_top + STRUT_OVER_PINS
    z0, z1 = strut_band(at)
    front, rear = at.bridge[0] - z1 * at.bridge_run, at.bridge[1] - z0 * at.bridge_run
    a = front - STRUT_PAST_BRIDGE
    b = min(max(rear, min(rear + STRUT_PAST_BRIDGE, x0 - STRUT_BEFORE_RAIL)), x0)
    d = STRUT_DEPTH
    front_top = at.plate_y + STRUT_FRONT_UP
    strut_under = ((at.web_rear, front_top - d), (a, over), (b, over), (x0, top), (x1, top), (tx, tu))
    strut_top = (
        (at.web_rear, front_top), (a, over + d), (b, over + d), (x0, top + d), (x1, top + d), (tx, tu + TAIL_THICK)
    )  # fmt: skip
    strut = Poly((*strut_under, *reversed(strut_top)), "iron")
    mid = tuple((x, y + d / 2) for x, y in strut_under[:4])

    # The nose bolt, halfway along the strut's span from the web to the rail, moved to the middle of the
    # nearest gap between two ribs where it passes the board.
    nose_x = gap_between_ribs((at.web_rear + x0) / 2, at.bridge_x, nose_z(at))
    nose_x = min(max(nose_x, at.web_rear + NUT), x0 - NUT)  # on the span, whatever the ribs' phase
    half = NUT / 2
    nose_top = max(interp(strut_top, nose_x - half), interp(strut_top, nose_x + half))
    return Frame(rail, under, tail, strut, strut_under, mid, nose_x, nose_top)


def gap_between_ribs(x: float, bridge_x: float, z: float) -> float:
    """The middle, along x at the nose bolt's place across, of the gap between ribs nearest x."""
    a = math.radians(soundboard.RIB_ANGLE)
    along = soundboard.RIB_PITCH / math.sin(a)
    shift = z / math.tan(a)  # the ribs' centre lines move back towards the treble
    k = round((x - bridge_x - shift) / along - 0.5)
    return bridge_x + shift + (k + 0.5) * along


def beam_top(x: float) -> float:
    """The beam's top under the nose bolt: flat (case.py)."""
    return case.top()


def disc(cx: float, cz: float, r: float, n: int = 24) -> tuple[Point, ...]:
    """A circle in plan, (x, z), as a polygon."""
    return tuple((cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n))


def dowel_range() -> tuple[float, float]:
    """Where the dowel's middle may stand along x, on middle C's plane, EDGE inside the inner rim's
    inside face (which crosses the slice on a slant) and the soundboard's end."""
    r = DOWEL / 2 + EDGE
    face = max(
        rim_inside((r * math.sin(t), r * math.sin(t)), shell.RIM + shell.INNER_RIM) - r * math.cos(t)
        for t in (2 * math.pi * i / 72 for i in range(72))
    )
    return face, PLATE_TAIL - r


def dowel_x() -> float:
    """The dowel's middle along x: halfway along its room (dowel_range)."""
    lo, hi = dowel_range()
    return (lo + hi) / 2


def parts(at: FrameAt) -> dict[str, Part]:
    """The strut, the nose bolt, the plate bolt and the support dowel, by number."""
    f = frame(at)
    rim_top = soundboard.rim_top()
    dx = dowel_x()
    tu = tail_under()
    dowel_foot = rim_top - DOWEL_IN
    bolt_foot = dowel_foot - BOLT_IN
    nz = nose_z(at)
    nb0, nb1 = nz - NOSE_BOLT / 2, nz + NOSE_BOLT / 2
    nut_top = f.nose_top + NUT_H
    foot = beam_top(f.nose_x) - NOSE_IN
    return {
        "73A": Part(
            "73A", "Plate strut", "Crossbar", "strings", "plate",
            "Bar cast into the plate beside middle C's strings, tying the hitch-pin rail to the front web.",
            (f.strut,),
            "design",
            f"Solid, {STRUT_WIDTH:g} mm wide and {STRUT_DEPTH:g} mm deep, sized against buckling under a third of "
            f"the strings' {STRING_LOAD / 1000:g} kN ({CONKLIN}) with a {BUCKLING_MARGIN:g} margin ({STRAND7}), in "
            f"grey iron class 30 ({SCHWEITZER}). It arches over the bridge, rests on the hitch-pin rail and tapers "
            "onto the tail flange. The strings' break round it, which moves C sharp's strings towards the treble, "
            "waits for the plan view.",
            across=strut_band(at),
        ),
        "74": Part(
            "74", "Nose bolt", "", "strings", "plate",
            "Bolt down through the strut and the soundboard into a beam, with a nut on the strut; ties the plate "
            "down in its middle.",
            (
                Rect(f.nose_x - NOSE_BOLT / 2, foot, NOSE_BOLT, nut_top + NOSE_PAST - foot, "steel", z=(nb0, nb1)),
                Rect(f.nose_x - NUT / 2, f.nose_top, NUT, NUT_H, "steel", z=(nz - NUT / 2, nz + NUT / 2)),
            ),
            PTG_NOSE,
            f"Down through the soundboard into the beam under the strut (PTG). Its size ({NOSE_BOLT:g} mm, 3/8 in) "
            "is a design, drawn square; it stands halfway along the strut's span, braces it against buckling "
            "upwards and downwards, and passes the board between two ribs.",
        ),
        "75": Part(
            "75", "Plate bolt", "", "strings", "plate",
            "Bolt that fixes the plate to the rim, down through the support dowel.",
            (
                Plan(disc(dx, 0.0, BOLT / 2), bolt_foot, tu + TAIL_THICK, "steel"),
                Plan(disc(dx, 0.0, BOLT_HEAD / 2), tu + TAIL_THICK, tu + TAIL_THICK + BOLT_HEAD_H, "steel"),
            ),
            WNG_PLATE,
            f"About {BOLT:g} mm (WNG). Down the dowel's middle into the inner rim, as the prototype drew it (a "
            "design); its head's size is an estimate.",
        ),
        "76": Part(
            "76", "Plate support dowel", "", "strings", "plate",
            "Dowel in the rim that the plate rests on; sets the plate's height.",
            (Plan(disc(dx, 0.0, DOWEL / 2), dowel_foot, tu, "maple"),),
            HESS_DOWELS,
            f"Set into the inner rim through the soundboard and cut to the plate's height (Hess), here {CLEAR:g} mm "
            f"above the board. Its diameter ({DOWEL:g} mm, 5/8 in) is a design.",
        ),
    }  # fmt: skip


def clearance(at: FrameAt) -> float:
    """The plate's underside (the rail's, the tail flange's, the strut's) above the soundboard's top, at
    its closest over the board."""
    f = frame(at)
    unders = (f.rail_under, ((tail_x(), tail_under()), (PLATE_TAIL, tail_under())), f.strut_under)
    lo, hi = soundboard.FRONT, soundboard.END
    gaps = [
        y - soundboard.top(x)
        for line in unders
        for x, y in (*line, *((x, interp(line, x)) for x in (lo, hi)))
        if lo <= x <= hi and line[0][0] <= x <= line[-1][0]
    ]
    return min(gaps)


def path_length(pts: tuple[Point, ...]) -> float:
    return sum(math.dist(a, b) for a, b in pairwise(pts))


@dataclass(frozen=True)
class Buckling:
    sideways: float  # N, the strut's Euler load buckling across the keyboard, pinned at the web and the rail
    vertical: float  # N, buckling up or down, braced also at the nose bolt

    @property
    def margin(self) -> float:
        return min(self.sideways, self.vertical) / STRUT_LOAD


def buckling(at: FrameAt) -> Buckling:
    """The strut's Euler loads: a straight bar loaded along its axis, pinned at its ends (the cast-in ends
    would hold it better), its length measured along its centre line, arch and all."""
    f = frame(at)
    length = path_length(f.strut_mid)
    xs = [x for x, _ in f.strut_mid]
    before = tuple(p for p in f.strut_mid if p[0] < f.nose_x)
    after = tuple(p for p in f.strut_mid if p[0] > f.nose_x)
    at_nose = (f.nose_x, interp(f.strut_mid, f.nose_x))
    braced = xs[0] < f.nose_x < xs[-1]
    span = max(path_length((*before, at_nose)), path_length((at_nose, *after))) if braced else length
    w, d = STRUT_WIDTH, STRUT_DEPTH
    side = math.pi**2 * E_IRON * (d * w**3 / 12) / length**2
    vert = math.pi**2 * E_IRON * (w * d**3 / 12) / span**2
    return Buckling(side, vert)


def measured(at: FrameAt) -> list[list[object]]:
    """What the frame works out to, as [label, value, unit] rows."""
    bk = buckling(at)
    lo, hi = dowel_range()
    return [
        ["Plate support dowel: its room along middle C's plane, on the inner rim", hi - lo, "mm"],
        ["Plate's underside above the soundboard, at its closest (rail, tail flange, strut)", clearance(at), "mm"],
        [f"Plate strut: its design load, a share of the strings' {STRING_LOAD / 1000:g} kN", STRUT_LOAD / 1000, "kN"],
        ["Plate strut: its buckling load sideways (pinned at the web and the rail)", bk.sideways / 1000, "kN"],
        ["Plate strut: its buckling load up or down (braced at the nose bolt too)", bk.vertical / 1000, "kN"],
        [
            f"Plate strut: its buckling load over its design load (Strand7's margin: {100 * BUCKLING_MARGIN:g} %)",
            100 * bk.margin,
            "%",
        ],
    ]
