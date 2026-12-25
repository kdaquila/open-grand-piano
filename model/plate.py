"""The whole plate in plan (#67): its outline, the struts, the bar across it, the bosses its fasteners pass
through, its strength and its mass. One casting of grey iron.

No maker publishes a plate's dimensions, so every size here is a design, made to fit our own rim, strings
and beams, within what the sources give: the strings' load, the plate's mass, a tested plate's margin
against buckling and the fasteners' sizes. The layout follows the owner's own model of a plate (kept out of the
repository), itself drawn with a Steinway D's plan and photos of a Steinway B's plate open beside it; both
are linked in .claude/rules/frame-soundboard.md, and nothing is measured off or traced from either.

Plan axes: x along the strings, from the key slip's front face towards the tail; z across the keyboard from
middle C's plane, towards the treble. Heights (y) are the section's, the plate as drawn.

From front to tail:
- the **web**, thin iron over the pinblock, with a flange up along its front edge and down the pinblock's front, and
  the pinblock lip under it, down the pinblock's rear, which the strings' pull presses the block against;
- the **bar** across the whole plate, above the strings: plain in the bass and middle, the capo bar in the treble;
- five **struts** from the bar back over the soundboard, a slim rib on a wider foot, each carried forward over the
  web to the front flange as a rib;
- the **hitch plate** along the curved side, with a row of round openings, where the strings are hitched;
- the **tail panel**, raised, where the overstrung bass strings will be hitched, behind an opening for their bridge;
- the **rim flange** round the edge, which rests on the support dowels.

Only middle C is laid out yet, so the bass's and the treble's places and heights are provisional until every
note is (#65): BAR, STRUTS, EDGE and OPEN_* are the ones to revise. The front web along middle C's string is
in string_path.py; the section in middle C's plane and the bolts are in frame.py.

Imported by frame.py and string_path.py, which pass in what follows the strings (FrameAt).
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cache, partial
from itertools import pairwise

from model import case, shell, soundboard
from model.placement import PLATE_TAIL, TAIL_CLEAR, rim_inside
from model.shapes import Band, Point, disc

Knot = tuple[float, ...]  # a cast curve's knot: x, y and, where it isn't level there, its slope (ease)

CONKLIN = (
    "H. A. Conklin, The cast iron frame, in A. Askenfelt (ed.), Five Lectures on the Acoustics of the Piano, "
    "KTH, 1990 (read 2026-12-13)"
)
STRAND7 = "D. Clausen, B. Hughes, W. Stuart, Piano frame design, Strand7 case study (read 2026-12-13)"
SCHWEITZER = (
    "P. A. Schweitzer, Metallic Materials, CRC Press, 2003, p. 73, as tabulated in Wikipedia's Gray iron "
    "(read 2026-12-13)"
)
MATMATCH = (
    "Matmatch, ASTM A48 grade 40, density typical for grey cast iron, "
    "matmatch.com/materials/minfm55692-astm-a48-grade-40-a (search excerpt only, 2026-12-23)"
)

# The load case (the owner's choice, 2026-12-13): each strut is sized for a third of the strings' load, as if each of
# three struts (Strand7's Stuart & Sons plate) took all the pull of its third of the hitch plate. With five struts
# they can't all carry that at once; it covers the most any one takes if the load falls to the nearest strut (shares).
STRING_LOAD = 210_000.0  # N, a modern concert grand (Conklin)
STRUT_LOAD = STRING_LOAD / 3  # N
CROSS_LOAD = 45_000.0  # N: the crossing strut's own share, the strings nearest it at the bar (44.9 kN by shares()). An
# estimate until every note is laid out (#65). The plate worked out as a frame gives it at most 18 kN (`piano struts`,
# #452). It's shallow where the bass strings pass under it, and 70 kN, the third, was the criterion for a plate of three
# equal struts.
BUCKLING_MARGIN = 1.25  # the longest strut buckled first at 1.25 times the design tension (Strand7)
E_IRON = 96_500.0  # N/mm²: grey iron, ASTM A48 class 30, 14 Mpsi (Schweitzer); the plate's class is a design
MASS_STEP = 10.0  # mm: the slices the mass is summed in (within 0.1 % of 1 mm slices)
IRON_DENSITY = 7.15e-6  # kg/mm³, typical for grey cast iron (MATMATCH)
PLATE_MASS = (160.0, 180.0)  # kg, concert-size plates (Conklin)

# Heights and thicknesses. All designs, in mm.
CLEAR = 10.0  # the rim flange's underside above the drawn (flat) soundboard: frame.MIN_CLEAR, and room for the crown
# that isn't drawn yet (about 4 mm under the strings, docs/research/frame-soundboard.md S7)
WEB = 12.0  # the web, thin throughout
HITCH_THICK = 9.0  # the hitch plate (a hitch pin goes 6 mm into it, and 3 are left under it)
PANEL_THICK = 9.0  # the tail's raised panel, and the walls it steps up by

RIM_FLANGE = 70.0  # the flange round the edge, across
RIM_THICK = 10.0  # and thick; its pads stand RIM_PAD_UP proud
RIDGE_WIDE = 24.0  # the thicker ridge under the web where the agraffes stand, along the strings
RIDGE_UNDER = 6.0  # the iron left under an agraffe's hole there
FLANGE = 8.0  # the front flange, thick: up from the web and down the pinblock's front face
FLANGE_DOWN = 12.0  # how far it reaches down it
FLANGE_UP = 26.8  # its top above the web's raised flat: the foot of the felt on it (part 72), as the prototype drew it
FRONT = 231.7  # the plate's front face, where the prototype drew the pinblock's
# The pinblock lip (#466): a rib cast under the web, its front face flat on the pinblock's rear, so the strings' pull
# passes from the wood into the iron by plain pressing (model/pinblock.py has the sums). It hangs over the hammers'
# flanges, no lower than the block, so it takes no room of theirs. All designs, in mm.
BLOCK_LIP = 15.0, 7.0  # along the piano, at the web and at its tip: its front upright, its rear leaning in
BLOCK_LIP_DOWN = 21.5  # from the web's underside to its tip
BLOCK_LIP_Z = -592.0, 710.0  # its ends at the web, across: the strings' span and 40 more each way
BLOCK_LIP_ROOT, BLOCK_LIP_ROUND = 4.0, 2.0  # its rounds, along the web and along its own edges
BLOCK_RELIEF = 4.1  # the block's top rear edge is planed off this much at 45 degrees, clear of that root


def edge() -> list[Point]:
    """The plate's outside: TAIL_CLEAR inside the outer rim, from the bass front corner round to the treble one."""
    return [(FRONT, z) if x < FRONT else (x, z) for x, z in shell.inset(shell.RIM + TAIL_CLEAR)]


SPAN: Band = (edge()[0][1], edge()[-1][1])  # the plate's sides, bass and treble

# The two ridges, the web's bank and the bar, run straight from side to side, slanting back towards the treble. The
# web's rear edge, (x, z) from the bass side to the treble's, runs with its bank; both pass middle C where the string
# path has them.
WEB_REAR = 463.3
WEB_SLANT = 0.0235  # x for each mm of z: with the agraffes' line below, near the last draft's bends
WEB_EDGE: tuple[Point, ...] = tuple((WEB_REAR + WEB_SLANT * z, z) for z in SPAN)
BEND = 500.0  # the round at each bend of the struts and of the agraffes' line, in plan (rounds)
BANK_BEFORE = 84.0  # the middle of the bank up to the raised flat, in front of the web's rear edge (string_path.bank)
BANK_TO_FOOT = (
    77.2  # where the web's underside is down behind the pinblock, in front of the edge (string_path.web_section)
)
MIN_BLOCK_ROOM = 2.0  # from the pinblock's rear to where that starts down, at least (string_path.pinblock_rear)
# The agraffes' line, (x, z), as far as the capo: they stand where their strings need them in the low strip between the
# bank and the bar, a ridge of iron following them underneath. Only middle C's is known; the rest is provisional until
# every note is laid out (#65). At the default counterBearingAt it may come AGRAFFES_WANDER in front of the line
# through middle C's beside the bank, no more: an agraffe's collar would run up the bank's foot.
AGRAFFE_MIDDLE = 409.9  # middle C's (string_path.AGRAFFE_X)
AGRAFFES: tuple[Point, ...] = (
    (384.2, SPAN[0]), (390.0, -430.0), (394.5, -290.0), (AGRAFFE_MIDDLE, -60.0),
    (AGRAFFE_MIDDLE, 60.0), (AGRAFFE_MIDDLE + 2.0, 240.0),
)  # fmt: skip
AGRAFFES_WANDER = 10.0
RIDGE_BEFORE = 4.0  # in front of the bank's foot
RIDGE_FILLED = -180.0  # z: to the bass of this that ridge reaches forward into the bank, leaving no narrow slot
RIDGE_BACK = 60.0  # and in so much to the treble of it comes back to its own width

# The bar across the plate: (x, z) along its middle, from the bass strut to the treble side, in the open space
# between the agraffes and the damper heads. From the first treble strut on (capo_from), it's the capo bar.
BAR_MIDDLE, BAR_SLANT = 457.0, 0.025  # its middle at middle C (x), and x for each mm of z
BAR: tuple[Point, ...] = tuple((BAR_MIDDLE + BAR_SLANT * z, z) for z in (-650.0, SPAN[1]))
BAR_WIDE = 22.0
BAR_FLARE = 12.0  # a strut runs into the bar with its corners flared this much in plan, or to its foot's sides
BAR_OVER = 10.0  # its underside above the strings, in the bass and middle
CAPO_EDGE = 1.6  # the capo's edge, its radius: 1/16 in, the middle of a V-bar's 1/32-3/32 (string_path.V_BAR)
CAPO_DEEP = 18.0  # the V's height, from the bar's full width down to the edge
CAPO_ROUND = 8.0  # the round where each of the V's flanks turns up into the bar's upright side
SIDE_WIDE = 12.0  # the treble side's upright wall over the web, across
SIDE_BEHIND = 30.0  # and behind the bar, where it runs on along the plate's edge, bending in with it
SIDE_DOWN, SIDE_TO = (
    690.0,
    868.0,
)  # x: its top falls from the one, in one curve, to run into the rim flange's top at the other
SIDE_RUN = 0.26  # its slope there: it dives on under the flange's top, so no end of it stands up
SIDE_PAST = 37.0  # x: how far on it goes, inside the flange
SIDE_LANDS = 585.0  # x: and its lower edge comes down onto the flange's underside here, before the hitch plate starts
# Its lower edge (side_low): one curve from this far behind the pinblock's rear and above its top, so it comes out of
# the web at an angle with no feather edge, below all the web's underside, to its ridge's at the third (x); from the
# fourth it eases down to the rim flange's.
SIDE_LOW = (-4.0, 4.0, 392.0, 470.0)


# The casting's rounds, their radii (cad/plate.py). All designs, sized to the iron they stand on: a 9 mm plate takes
# 4 mm in its roots and 2 on its edges and keeps a flat between them.
CORNER_IN = 6.0  # an upright inner corner
BAR_CORNER = 6.0  # and at the bar
# The raised level's outer edge, all round from the step to the bass corner: one broad shoulder. Measured in from the
# rim flange's inner edge, it leaves the level top SHOULDER_FROM in, turns down on a round to SHOULDER_SLOPE, runs
# straight, and turns out onto the flange on another. The hitch plate's low drop to the flange is the foot of the same
# surface: that round is higher than the whole drop, so one edge parts the two, not two that cross. The iron under it
# keeps the panel's thickness.
SHOULDER_FROM = 45.0
SHOULDER_ROUND = 38.0
SHOULDER_SLOPE = math.radians(68.0)
SHOULDER_FOOT = 32.0
ARCH = 10.0  # under a strut, where it turns down onto the hitch plate's front edge
ARCH_LOW = 5.0  # and under a treble one, whose underside is only 7.5 mm over the hitch plate's
TONGUE = 5.0  # there the hitch plate runs on under the foot this far past its edge, square to it, so the corner either
# side is as deep as the plate, with room for its round, and not the 1.5 mm its top stands over the foot's underside
WINDOW = 26.0  # the corners between the two bass struts at the panel's front
CORNER_BASS = 10.0  # the rim flange's corner at the bass
MEET_GAP = 7.5  # the round the gap between the crossing and the middle strut's ribs starts with, in plan
CROTCH = 5.0  # the sharp corner between the bass strut and the hitch plate's front edge
CROSS_ROUND, CROSS_GAP = 60.0, 7.0  # where the bass struts cross: beside the boss, and the end of the gap between two
ROOT = 4.0  # along the foot of a rib, a wall or a pad
WEB_ROOT = 3.0  # and of the web's ribs and flange, round the pads in the angle between them
SHORT_ROOT = 2.5  # and of the treble struts, whose foot is only SHORT.foot_thick deep
SHORT_EDGE = 0.8  # and along the edges of their feet, which stand only 4 mm out of the rib
BAR_ROOT = 2.0  # and where a strut meets the bar's underside
RIM_ROOT, RIM_EDGE = 1.5, 1.0  # a rim flange pad's, only RIM_PAD_UP high
EDGE_ROUND = 2.0  # along the outside edges, over and under
TOP_ROUND = 1.5  # along the level tops of the bar and the ribs that meet it
CORNER_OUT = 1.5  # an upright outer corner


@dataclass(frozen=True)
class Section:
    """A strut's section: a slim rib standing on a wider foot (mm)."""

    foot: float  # across
    foot_thick: float
    rib: float  # across
    depth: float  # foot and rib together

    @property
    def area(self) -> float:
        return self.foot * self.foot_thick + self.rib * (self.depth - self.foot_thick)

    @property
    def sideways(self) -> float:
        """The second moment of area for bending across the keyboard (mm⁴)."""
        return (self.foot_thick * self.foot**3 + (self.depth - self.foot_thick) * self.rib**3) / 12

    @property
    def vertical(self) -> float:
        """The second moment of area for bending up and down (mm⁴), about the section's own centre."""
        t, r = self.foot_thick, self.depth - self.foot_thick
        a, b = self.foot * t, self.rib * r
        mid = (a * t / 2 + b * (t + r / 2)) / (a + b)
        return self.foot * t**3 / 12 + a * (mid - t / 2) ** 2 + self.rib * r**3 / 12 + b * (t + r / 2 - mid) ** 2


LONG = Section(50.0, 16.0, 20.0, 50.0)  # the bass strut
WIDE = Section(56.0, 16.0, 20.0, 50.0)  # the crossing strut's ends; its rib is wider where it's shallow (CROSS_RIB)
MIDDLE = Section(36.0, 16.0, 18.0, 50.0)  # the long middle strut
SHORT = Section(26.0, 12.0, 18.0, 65.0)  # the two treble struts, short: no wider than the strings' break needs, and
# deep, reaching down towards the strings' pull so it bends them less (LOW)


# How a strut comes down onto the casting behind (profile). All designs.
LEAD = 40.0  # onto the hitch plate: its foot's top starts to fall this far behind the plate's front edge
RAMP = 80.0  # into the panel: its foot thins to the panel's thickness over this length, in front of it
TAPER, TAPER_ROUND = math.radians(35.0), 25.0  # where its foot ends, the foot's sides come in to its rib's at this
# angle in plan, off a round of this radius, while it's still level: only the rib runs on, so one curve ends in one nose
HEEL = 10.0, 50.0  # at the web its underside comes down to the web's own: level so far behind the web's rear edge, then
# up to its own height over so far, in one curve, so the web meets it in a whole corner and not a 3 mm step
NOSE = 8.0  # what's left standing where it ends, rounded in plan and over: a cast nose, not a feather edge


@dataclass(frozen=True)
class Strut:
    """A strut. line: its middle in plan, (x, z), from the front flange back to where its rib runs out. joints: the
    x of each place behind the bar where other iron holds it sideways, the last where it meets the casting behind.
    level: its underside and its top from the bar to `down`, (x, underside, top), above the bridge pins' tops, eased
    from each to the next; from `down` its top falls in one long curve to the casting at the line's end (profile).
    lead: onto the hitch plate, how far behind its edge the foot's top starts down; into the panel, how far in front of
    it the foot has the panel's own thickness, so the two are one plate there. bend: the rounds at its line's bends.
    onto: what it comes down onto: the "hitch" plate, the tail's "panel", or the "step" between them, which it becomes.
    swell: its rib's width along it, (x, across), eased from each to the next, where it isn't the section's. load: the
    tension it's sized for, N. notched: it passes below the bridge pins' tops, through a notch in the bridge (LOW)."""

    name: str
    line: tuple[Point, ...]
    section: Section
    joints: tuple[float, ...]
    level: tuple[tuple[float, float, float], ...]
    down: float
    lead: float = LEAD
    bend: float = BEND
    onto: str = "hitch"
    swell: tuple[Knot, ...] = ()
    load: float = STRUT_LOAD
    notched: bool = False

    def z(self, x: float) -> float:
        return along(self.line, x)

    def rib(self, x: float) -> float:
        """Its rib's width at x."""
        return ease(self.swell, x) if self.swell else self.section.rib


# The lip along the bass strut's foot runs on past the web to the front corner, over the web's end (lip_line, lip_under,
# lip_top). All designs.
BLOCK_IN = 2.5  # the pinblock's bass end stands this far inside the lip's side, past the round of the lip's lower edge
LIP_BEHIND = 3.0  # its underside starts down this far behind the pinblock
LIP_UP = 10.0, 65.0  # and stays down this far behind the web's rear edge, then comes up over so far
LIP_DOWN = 365.0, 440.0  # x: its top falls to the one from the other
LIP_LOW = 4.0  # to this far under the web's raised flat
STRUT_OVER_PINS = 3.0  # a level strut's underside above the bridge pins' tops
RISE_FROM, RISE_TO = FRONT + FLANGE + 15.0, 392.0  # x: over the web a strut's rib climbs between these, from the
# front flange's top to the bar's (rise)
MIN_OVER_PINS = 2.0  # and never less than this
LEVEL = ((0.0, STRUT_OVER_PINS, STRUT_OVER_PINS + LONG.depth),)  # one that stays level all the way
# The two treble struts reach lower (#465): the strings pull under them, and the nearer their middle to that pull, the
# less it bends them. No bridge pin stands under a strut, so theirs pass below the pins' tops, through a notch in the
# bridge's top as deep as bridge_notch says. Both are designs; no source was found for how a real bridge passes a strut.
LOW = ((0.0, LEVEL[0][2] - SHORT.depth, LEVEL[0][2]),)  # their top level with the others'
NOTCH_AIR = 3.0  # between the notch and the iron, under it and at its sides
NOTCH_DEEPEST = 11.0  # about a third of the bridge's height: no deeper (the owner's pick of the trials)
LOW_FOOT = 10.0, 90.0  # at the web their foot's top stands over the web's, as a level strut's does; it falls to its
# own height between these, behind the web's rear edge
# The bass strings pass under the crossing strut, so its underside rises to let them: its top stays level with the other
# struts'. They aren't laid out yet (#65), so this is the room kept (bass_room), all estimates: a fan of strings, the
# highest starting just past the middle strut and the lowest just inside the bass one, each straight in plan and in
# height from its agraffe to where it leaves the bridge, BASS_OVER_PANEL over the panel's top; and over each its wire's
# radius and BASS_SWING for its swing.
BASS_FROM = -400.0, -610.0  # the highest's and the lowest's agraffe, across (z)
BASS_BRIDGE: tuple[Point, Point] = ((1900.0, -90.0), (2300.0, -220.0))  # and where each leaves the bridge
BASS_WIRE = 1.6, 3.0  # and its radius
BASS_OVER_PANEL = 6.5
BASS_SWING = 5.0
# The underside over the pins, where the first string comes under the strut and where the last leaves it: straight
# between them, along the strings, so the room is even.
UNDER_BASS = ((725.0, 25.0), (1536.0, 30.5))
CROSS_LEVEL = 645.0, 1690.0  # x: it rises from the one, and is down again, at its full depth, by the other
# Its rib swells to nearly its foot's width where it's shallow, to stand its load, and slims again right through the
# crossing, so there's no place where it jumps.
CROSS_RIB = (
    (485.0, 20.0), (800.0, 50.0), (1300.0, 50.0), (1560.0, 42.0, -0.0442), (2040.0, 20.8, -0.0442), (2078.0, 20.0),
)  # fmt: skip
STEP_BEND = 250.0  # the round where the middle strut's rib turns off along the step
CROSSING: Point = (1800.0, -438.0)  # where the two bass struts cross
MEETING: Point = (590.0, -286.0)  # where the crossing strut and the middle strut meet, just behind the bar
MEET = 150.0  # and the long round either side of them there, from the one's side into the other's, in plan

STRUTS: tuple[Strut, ...] = (
    Strut(
        "bass strut", ((FRONT, -652.4), CROSSING, (2400.0, -335.6)), LONG,
        (CROSSING[0], 2164.0), LEVEL, 2210.0, 85.0, onto="panel",
    ),
    Strut(
        "crossing strut", ((FRONT, -241.0), (2398.0, -513.1), (2505.0, -557.9)),
        WIDE, (MEETING[0], CROSSING[0], 2245.0),
        ((CROSS_LEVEL[0], *LEVEL[0][1:]), *((x, u, LEVEL[0][2]) for x, u in UNDER_BASS),
         (CROSS_LEVEL[1], *LEVEL[0][1:]), (2120.0, *LEVEL[0][1:]), (2200.0, *LEVEL[0][1:])),
        2245.0, 45.0, 750.0, "panel", CROSS_RIB, CROSS_LOAD,
    ),
    Strut(
        "middle strut", ((FRONT, -374.0), (1800.0, 11.27), (2004.9, 142.0)), MIDDLE,
        (MEETING[0], 1352.0), LEVEL, 1500.0, bend=STEP_BEND, onto="step",
    ),
    Strut("first treble strut", ((FRONT, 193.0), (850.0, 216.0), (1000.0, 221.75)), SHORT,
          (797.0,), LOW, 870.0, notched=True),
    Strut("second treble strut", ((FRONT, 493.0), (850.0, 511.0), (910.0, 514.0)), SHORT,
          (633.0,), LOW, 670.0, notched=True),
)  # fmt: skip

# The hitch plate's front edge, as it stands when the hitch pins are where the defaults put them: one Bézier curve on
# these control points, (x, z), from the treble side to under the bass strut. It bends one way all along, 0.3 to 5.8°
# every 60 mm, the most round the first treble strut's bolt, and runs behind the bridge, along its line at middle C. It
# follows the hitch pins near middle C (front_edge).
EDGE: tuple[Point, ...] = (
    (599.4, SPAN[1]), (595.3, 135.4), (1012.5, 72.2), (1012.1, 124.7), (984.4, -31.5), (2175.3, -356.4),
)  # fmt: skip
HITCH_BEFORE = 70.0  # the edge in front of middle C's hitch pin, along its string
EDGE_MOVES = 350.0  # how far across from middle C the edge still follows its hitch pins, less and less


# The two levels. The tenor's and treble's strings hitch on the hitch plate, the bass strings on the raised panel, and
# what parts the two is always a strut or the one step, and those are one edge: the middle strut's rib turns off along
# the diagonal to the rim flange, its treble side the step's face all the way, and sinks into the step's crest. On the
# bass side the bass strut parts them, where the hitch plate's narrow end, all low, meets it.
STEP_FROM = 1750.0  # x: from here on the panel stands behind that face
STEP_TO: Point = (2000.0, 149.6)  # where the step meets the rim flange
CREST_TO, CREST_UNDER = 1928.0, 4.6  # x: the rib's top falls to here, this far under the panel's own: it's gone in it
# at about x = 1845, before the shoulder

# The opening in the tail for the bass strings' bridge: a round front end beside the middle strut's foot, a straight
# side along the hitch plate's narrow end, a short corner where that end meets the bass strut, a side along that strut's
# foot, a round tail and a long arc back along the panel.
OPEN_FRONT = 1765.0, 45.0  # the front end's middle (x) and radius
OPEN_BITES = 2.0  # how far that end cuts into the strut's foot, so the two sides cross at an angle
OPEN_JOINT, OPEN_CORNER = 2255.0, 25.0  # x: where the narrow end's side would meet the strut's; and the round there
OPEN_TAIL = 2392.0, 75.0  # x where the tail end leaves the strut's side, and its radius
OPEN_TREBLE = 1150.0  # the long arc's radius
# The panel's front between the two bass struts, from one's line to the other's, and its bass border: one arc from the
# crossing strut's outer side, tangent to it, to the rim flange's corner.
PANEL_FRONT: tuple[Point, Point] = ((2240.0, -364.0), (2254.0, -496.0))
BORDER_FROM = 2262.0
BASS_CORNER: Point = (2628.8, -639.8)  # on the plate's edge
HOLLOW_FROM = 1790.0  # x: it starts here, square to the step, behind the opening's front end
HOLLOW_END = 12.0  # its corner there
# The round openings along the hitch plate: so many, this far in from the rim's
# outside, evenly spread between two places.
HOLES = 8
HOLES_IN = 185.0
HOLES_AT: Band = (940.0, 2400.0)  # x of the first and the last
HOLE_WIDE = 60.0
BASS_HOLE: tuple[Point, float] = ((2470.0, -455.0), 100.0)  # the large one in the tail's bass corner: middle, across

# The fasteners and their bosses.
DOWEL = 15.9  # the support dowel's diameter, 5/8 in (Hess gives none)
DOWEL_EDGE = 1.0  # its side from the soundboard's end (and the plate's)
BOLT = 8.0  # the plate bolt, about 8 mm (WNG, p. 4), down the dowel's middle into the rim
BOLT_HEAD = 13.0  # its head, across: a 5/16 in bolt's (estimate)
NOSE_BOLT = 9.5  # 3/8 in (PTG gives no size)
NUT = 14.3  # its nut, across the flats (a 3/8 in hex nut)
WEB_SCREW = 6.15  # the web's slotted screw: No. 14 (0.242 in), 1½ in long, a stock size (McMaster-Carr, oval-head wood
# screws, mcmaster.com/oval-head-wood-screws, search excerpt only, 2026-12-23); the size is a design
WEB_SCREW_HEAD = 11.1  # its head, 0.438 in (the same)
PIN_CLEAR = 0.5  # the web's hole round a tuning pin, each side: the pin is held by the pinblock alone (a design)
BOLT_HOLE, NOSE_HOLE, WEB_HOLE = 9.0, 10.3, 7.0  # their clearance holes in the iron (designs: 0.8-1.0 mm over)
WRENCH = 2.0  # a pad stands at least this far out round its head's corners
IRON_ROUND = 0.6  # the iron round a hole, at least this much of the hole's width each side (a boss about 2.2 holes
# across; design, over the twice a die caster gives: Dynacast, threaded fasteners, dynacast.com, search excerpt only)
MIN_COIL = 0.5  # a head no nearer a tuning pin's coil
BLOCK_LEFT = 5.0  # wood left in the pinblock under a screw's end


@dataclass(frozen=True)
class Boss:
    """One place a fastener passes through the casting, straight down: a thickened pad with a flat seat and a clearance
    hole. seat: the pad's top, where the head or nut bears; under: the iron's underside there; end: the fastener's
    lower end. into: the part it holds in, by number."""

    family: str
    name: str
    at: Point
    seat: float
    under: float
    hole: float
    pad: float  # across
    bolt: float  # the fastener's diameter
    head: float  # its head or nut, across the flats
    into: str
    end: float


def sink(b: Boss) -> float:
    """How deep a countersunk screw's cone goes, from its seat down to its clearance hole."""
    return (b.head - b.hole) / 2 / math.tan(math.radians(SINK_ANGLE / 2))


FRONT_EDGE, ON_STRUTS, ON_RIM, ON_WEB = "front edge", "strut", "rim flange", "web"
FAMILIES = (FRONT_EDGE, ON_STRUTS, ON_RIM, ON_WEB)
FRONT_PAD, FRONT_PAD_UP = 26.0, 6.0  # across, and how far its seat stands above the web's flat
NOSE_PAD, NOSE_PAD_UP = 40.0, -0.5  # flush with the iron round it, the seat spot-faced this far into it
NOSE_SEAT = 28.0  # the spot face, across
NOSE_ROUND = 8.0  # its strut's foot, widened to this much round it
RIM_PAD, RIM_PAD_UP = 30.0, 3.0
WEB_PAD = 17.0  # its seat countersunk flush with the web: the strings pass 5 mm over it
SINK_ANGLE = 82.0  # degrees: a wood screw's countersink, across (the American standard)
FRONT_BOLT_LONG = 45.0  # under its head
WEB_SCREW_LONG = 38.1
NOSE_BOLT_OVER = 10.3  # the nose bolt's nut (8.3 mm) and the 2 mm of its end above it
NOSE_IN = 50.0  # how far the nose bolt is screwed into the beam
DOWEL_IN = 25.0  # how far the dowel is set into the inner rim, under the soundboard (as the prototype drew it)
BOLT_IN = 30.0  # the plate bolt past the dowel's foot, into the rim
FRONT_X = FRONT + FLANGE + FRONT_PAD / 2 + 1.0  # the front pads' middles, in the angle behind the flange
FRONT_Z = (-626.0, -346.0, -265.0, 217.0, 517.0, 761.0)  # the corners, and beside each strut's line
RIM_BOLTS_TREBLE, RIM_BOLTS_BASS = 9, 2  # either side of the one nearest middle C's plane: twelve in all
RIM_BOLTS_FROM, RIM_BOLTS_TO = 905.0, -585.0  # the treble corner's place along x; the bass corner's across (z)
# The nose bolts stand where their struts need them, on the struts' own lines (within 0.1 mm): where the two bass
# struts cross, and just behind where the middle and the first treble strut meet the hitch plate, midway between two
# ribs.
NOSE_AT: tuple[tuple[str, Point], ...] = (("bass struts' crossing", CROSSING), ("middle strut's foot", (1424.0, -81.1)),
                                          ("first treble strut's foot", (844.0, 215.8)))  # fmt: skip
# The web's screws, (x, z), in the pin field's gaps and either side of the struts' ribs, over the pinblock.
WEB_AT: tuple[Point, ...] = (
    (300.0, -560.0), (300.0, -440.0), (300.0, -300.0), (323.7, -130.25), (323.7, -19.05), (323.7, 64.35),
    (323.7, 147.75), (300.0, 280.0), (300.0, 400.0), (300.0, 580.0), (300.0, 690.0),
)  # fmt: skip


@dataclass(frozen=True)
class FrameAt:
    """Where the string path puts what the plate fits to, in the section's axes (mm)."""

    plate_y: float  # the plate's flat top along the string's front
    pin_plate: float  # its raised flat, under the pin field
    pinblock: tuple[float, float, float]  # the pinblock's rear face (x), its underside and its top
    string_y: float  # the strings where they leave the agraffe
    pins_top: float  # the bridge pins' tops
    bridge_top: float  # and the bridge's
    bridge_x: float  # the bridge's middle, where a rib passes under it
    hitch_x: float  # the hitch pin
    hitch_top: float  # the plate's top under the hitch pins
    agraffe_deep: float  # how far an agraffe's shank goes into the web's ridge
    tuning_pins: tuple[Point, ...]  # each tuning pin's middle in plan, (x, z), across middle C's section (pin_section)
    tuning_pin: float  # a tuning pin with its string's coil round it, across


# Geometry helpers.


def along(line: tuple[Point, ...], x: float) -> float:
    """A polyline's second coordinate at x (straight on past its ends)."""
    for (x0, y0), (x1, y1) in pairwise(line):
        if x <= x1 or (x1, y1) == line[-1]:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return line[-1][1]


def bezier(control: tuple[Point, ...], n: int = 240) -> list[Point]:
    """Points along a Bézier curve, evenly spread in its parameter."""
    k = len(control) - 1

    def at(t: float) -> Point:
        w = [math.comb(k, j) * (1 - t) ** (k - j) * t**j for j in range(k + 1)]
        return sum(a * p[0] for a, p in zip(w, control, strict=True)), sum(
            a * p[1] for a, p in zip(w, control, strict=True)
        )

    return [at(j / n) for j in range(n + 1)]


def arc(a: Point, m: Point, b: Point, step: float = 10.0) -> list[Point]:
    """Points about `step` apart along the arc from a through m to b, both among them."""
    (ax, az), (mx, mz), (bx, bz) = a, m, b
    d = 2 * (ax * (mz - bz) + mx * (bz - az) + bx * (az - mz))
    p, q, r = ax * ax + az * az, mx * mx + mz * mz, bx * bx + bz * bz
    c = ((p * (mz - bz) + q * (bz - az) + r * (az - mz)) / d, (p * (bx - mx) + q * (ax - bx) + r * (mx - ax)) / d)
    first, mid, last = (math.atan2(z - c[1], x - c[0]) for x, z in (a, m, b))
    way = 2 * math.pi
    turn, part = (last - first) % way, (mid - first) % way
    if part > turn:
        turn -= way
    size = math.dist(c, a)
    n = max(2, math.ceil(abs(turn) * size / step))
    inner = [first + turn * j / n for j in range(1, n)]
    return [a, *((c[0] + size * math.cos(t), c[1] + size * math.sin(t)) for t in inner), b]


def straight(a: Point, m: Point, b: Point) -> bool:
    """Whether three points lie on one line."""
    return abs((m[0] - a[0]) * (b[1] - a[1]) - (m[1] - a[1]) * (b[0] - a[0])) < 1e-6


def trace(a: Point, m: Point, b: Point) -> list[Point]:
    """Points along a line or an arc from a through m to b."""
    return [a, b] if straight(a, m, b) else arc(a, m, b)


def rounds(line: tuple[Point, ...], r: float = BEND) -> list[tuple[Point, Point, Point]]:
    """The round at each inner corner of a polyline: the arc's start, middle and end, tangent to both its sides."""
    out: list[tuple[Point, Point, Point]] = []
    for a, b, c in zip(line, line[1:], line[2:], strict=False):
        u, w = ((q[0] - b[0], q[1] - b[1]) for q in (a, c))
        (m, n) = (math.hypot(*u), math.hypot(*w))
        u, w = (u[0] / m, u[1] / m), (w[0] / n, w[1] / n)
        half = math.acos(max(-1.0, min(1.0, u[0] * w[0] + u[1] * w[1]))) / 2  # half the angle between the sides
        run = r / math.tan(half)
        if run > min(m, n) / (2 if len(line) > 3 else 1):
            raise ValueError(f"a round of {r:g} mm doesn't fit the corner at {b}")
        s = (u[0] + w[0], u[1] + w[1])
        k = (r / math.sin(half) - r) / math.hypot(*s)
        out.append(((b[0] + u[0] * run, b[1] + u[1] * run), (b[0] + s[0] * k, b[1] + s[1] * k),
                    (b[0] + w[0] * run, b[1] + w[1] * run)))  # fmt: skip
    return out


def bent(line: tuple[Point, ...], r: float = BEND) -> tuple[Point, ...]:
    """A polyline with its corners rounded, through each round's ends and middle."""
    return (line[0], *(p for arc in rounds(line, r) for p in arc), line[-1])


def bar_x(z: float) -> float:
    """The bar's middle at z."""
    return along(tuple((q, x) for x, q in bent(BAR)), z)


def beside(line: Sequence[Point], d: float) -> list[Point]:
    """A polyline moved d to one side (from x towards z, as it runs), mitred at its corners."""
    if d == 0:
        return list(line)
    normals = [(-(b[1] - a[1]) / math.dist(a, b) * d, (b[0] - a[0]) / math.dist(a, b) * d) for a, b in pairwise(line)]
    out = [(line[0][0] + normals[0][0], line[0][1] + normals[0][1])]
    for p, n, m in zip(line[1:-1], normals[:-1], normals[1:], strict=True):
        k = d * d / (d * d + n[0] * m[0] + n[1] * m[1])
        out.append((p[0] + (n[0] + m[0]) * k, p[1] + (n[1] + m[1]) * k))
    return [*out, (line[-1][0] + normals[-1][0], line[-1][1] + normals[-1][1])]


def step_x(z: float) -> float:
    """The step up onto the tail's panel, at z: the middle strut's foot's treble side, then the step's own line."""
    (x0, z0), *_ = beside(STRUTS[2].line, STRUTS[2].section.rib / 2)
    return along(((z0, x0), *((q, x) for x, q in step_line()[1:])), z)


def beside_foot(s: Strut, x: float, side: int) -> Point:
    """On the straight line along a strut's foot, to its treble (side 1) or its bass (-1), at x."""
    a, b = next(((p, q) for p, q in pairwise(s.line) if x <= q[0]), s.line[-2:])
    return x, s.z(x) + side * s.section.foot / 2 * math.dist(a, b) / (b[0] - a[0])


def step_line() -> tuple[Point, Point, Point]:
    """The step, the treble side of the middle strut's rib: along the strut, then the diagonal to the rim flange (its
    corner STEP_BEND round)."""
    s = STRUTS[2]
    first, turn, last = beside(((STEP_FROM, s.z(STEP_FROM)), *s.line[1:]), s.section.rib / 2)
    return first, turn, last


@cache
def opening() -> tuple[tuple[Point, Point, Point], ...]:
    """The opening for the bass bridge, round from its front end's bass side: each side's start, middle and end, a line
    or an arc, each tangent to the next but where the front end cuts the middle strut's foot."""
    bass, middle = STRUTS[0], STRUTS[2]
    (x0, r), (x2, q) = OPEN_FRONT, OPEN_TAIL
    (ax, az), (bx, bz) = middle.line[:2]
    away = middle.section.foot / 2 + r - OPEN_BITES
    c = (x0, middle.z(x0) - away * math.dist((ax, az), (bx, bz)) / (bx - ax))
    joint, last = beside_foot(bass, OPEN_JOINT, 1), beside_foot(bass, x2, 1)
    long = math.dist(joint, last)
    n = (-(last[1] - joint[1]) / long, (last[0] - joint[0]) / long)  # square to the strut, to the treble
    d = (last[0] + n[0] * q, last[1] + n[1] * q)
    # The narrow end's side: from the joint, tangent to the front end on its bass side.
    way = math.atan2(c[1] - joint[1], c[0] - joint[0]) + math.asin(r / math.dist(c, joint))
    run = math.sqrt(math.dist(c, joint) ** 2 - r * r)
    first = (joint[0] + run * math.cos(way), joint[1] + run * math.sin(way))
    ((e, f, g),) = rounds((first, joint, last), OPEN_CORNER)
    # The long arc's middle: OPEN_TREBLE - r from the front end's, OPEN_TREBLE - q from the tail's.
    far = math.dist(c, d)
    u = ((d[0] - c[0]) / far, (d[1] - c[1]) / far)
    a, b = OPEN_TREBLE - r, OPEN_TREBLE - q
    s = (a * a - b * b + far * far) / (2 * far)
    h = math.sqrt(a * a - s * s)
    m = (c[0] + u[0] * s + u[1] * h, c[1] + u[1] * s - u[0] * h)

    def on(p: Point, by: float, start: Point) -> Point:
        """From m on through p: `by` from `start`."""
        k = by / math.dist(m, p)
        return start[0] + (p[0] - m[0]) * k, start[1] + (p[1] - m[1]) * k

    p, t = on(c, r, c), on(d, q, d)
    half = ((p[0] + t[0]) / 2, (p[1] + t[1]) / 2)
    back, nose = (d[0] + u[0] * q, d[1] + u[1] * q), (c[0] - u[0] * r, c[1] - u[1] * r)
    return (
        (first, ((first[0] + e[0]) / 2, (first[1] + e[1]) / 2), e), (e, f, g),
        (g, ((g[0] + last[0]) / 2, (g[1] + last[1]) / 2), last), (last, back, t),
        (t, on(half, OPEN_TREBLE, m), p), (p, nose, first),
    )  # fmt: skip


def levels() -> tuple[Point, ...]:
    """What parts the plate's two levels, the raised one to its right all the way: along the bass strut's treble side to
    where the opening starts, over the opening, round the middle strut's end and along the step (step_line)."""
    bass = STRUTS[0]
    on, nose = opening()[1][2], opening()[-1]
    b = beside_foot(bass, OPEN_JOINT, 1)
    long = math.dist(b, on)
    into = (on[0] - (on[1] - b[1]) / long * 40.0, on[1] + (on[0] - b[0]) / long * 40.0)
    middle = ((nose[0][0] + nose[2][0]) / 2, (nose[0][1] + nose[2][1]) / 2)
    return beside_foot(bass, 1950.0, 1), on, into, middle, *step_line()


def at_bar(strut: Strut) -> float:
    """Where a strut's line crosses the bar's middle (x)."""
    x = BAR[0][0]
    for _ in range(20):
        x = bar_x(strut.z(x))
    return x


def capo_from() -> float:
    """Where the bar becomes the capo bar (z): at the first treble strut, where the agraffes end."""
    return STRUTS[3].z(at_bar(STRUTS[3]))


def inside(p: Point, loop: list[Point] | tuple[Point, ...]) -> bool:
    """Whether p is inside a closed polygon."""
    x, z = p
    hits = [
        x0 + (x1 - x0) * (z - z0) / (z1 - z0) > x
        for (x0, z0), (x1, z1) in zip(loop, [*loop[1:], loop[0]], strict=True)
        if (z0 > z) != (z1 > z)
    ]
    return bool(sum(hits) % 2)


def off(p: Point, line: list[Point] | tuple[Point, ...], closed: bool = True) -> float:
    """How far p is from a polygon's sides (or an open polyline)."""
    x, z = p
    best = math.inf
    for (x0, z0), (x1, z1) in pairwise([*line, line[0]] if closed else line):
        dx, dz = x1 - x0, z1 - z0
        n = dx * dx + dz * dz
        t = 0.0 if n == 0 else min(max(((x - x0) * dx + (z - z0) * dz) / n, 0.0), 1.0)
        best = min(best, math.hypot(x - x0 - t * dx, z - z0 - t * dz))
    return best


def margin(p: Point, loop: list[Point] | tuple[Point, ...]) -> float:
    """How far p is inside a polygon's sides; negative outside it."""
    d = off(p, loop)
    return d if inside(p, loop) else -d


def ribbon(line: tuple[Point, ...], wide: float) -> tuple[Point, ...]:
    """A polyline drawn wide across, mitred at its corners, as a polygon."""
    left: list[Point] = []
    right: list[Point] = []
    for i, (x, z) in enumerate(line):
        a, b = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]
        n = math.dist(a, b)
        dx, dz = (b[0] - a[0]) / n * wide / 2, (b[1] - a[1]) / n * wide / 2
        left.append((x - dz, z + dx))
        right.append((x + dz, z - dx))
    return (*left, *reversed(right))


def rib_plan(s: Strut, x0: float, x1: float) -> tuple[Point, ...]:
    """A strut's rib in plan between two x, as wide as it is at each."""
    line = cut_line(s.line, x0, x1)
    if not s.swell:
        return ribbon(line, s.section.rib)
    n = math.ceil((x1 - x0) / MASS_STEP)
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    lean = math.dist(*s.line[:2]) / (s.line[1][0] - s.line[0][0])
    left, right = ([(x, s.z(x) + k * s.rib(x) / 2 * lean) for x in xs] for k in (1, -1))
    return (*left, *reversed(right))


def cut_line(line: tuple[Point, ...], x0: float, x1: float) -> tuple[Point, ...]:
    """The stretch of a polyline between two x."""
    return ((x0, along(line, x0)), *(p for p in line if x0 < p[0] < x1), (x1, along(line, x1)))


# The outlines in plan.


def pin_section() -> Band:
    """The strings' section middle C is in, across the keyboard: between the crossing strut's rib and the first treble
    strut's, over the pinblock. The pin field is known only here; past the struts the strings aren't laid out (#65)."""
    bass, treble = STRUTS[1], STRUTS[3]
    x = FRONT + FLANGE
    return bass.z(x) + bass.section.rib / 2, treble.z(x) - treble.section.rib / 2


def lip_line(x1: float) -> tuple[Point, Point, Point]:
    """The outside of the lip along the bass strut's foot, from the front corner to x1: along the plate's edge until the
    foot's own side comes in from it."""
    s = STRUTS[0]
    (x0, z0), (x2, z2) = beside_foot(s, FRONT, -1), beside_foot(s, x1, -1)
    return (FRONT, SPAN[0]), (x0 + (SPAN[0] - z0) * (x2 - x0) / (z2 - z0), SPAN[0]), (x2, z2)


def lip_end() -> float:
    """Where that lip is the strut's foot again, underneath too (x)."""
    return web_rear(STRUTS[0]) + LIP_UP[0] + LIP_UP[1]


def lip_under(at: FrameAt) -> tuple[Point, ...]:
    """Its underside, (x, y), the strut's own behind the web's ridge: level on the pinblock's top, down behind the block
    to the ridge's underside, so it covers the web's end, level under the web's rear edge, and up to the foot's."""
    s, ridge = STRUTS[0], at.plate_y - at.agraffe_deep - RIDGE_UNDER
    block = at.pinblock[2]
    x = bank_foot(SPAN[0]) - RIDGE_BEFORE - 3.0  # in front of the ridge, filled there up to the bank
    behind = min(at.pinblock[0] + LIP_BEHIND, x - 20.0)  # a strikePoint of 120 pushes the block back into the web
    back = web_rear(s) + LIP_UP[0]
    return (FRONT, block), (behind, block), (x, ridge), (back, ridge), (lip_end(), at.pins_top + STRUT_OVER_PINS)


def lip_top(at: FrameAt) -> tuple[Point, ...]:
    """Its top, (x, y): the foot's, coming down in one curve to run out level at the front corner."""
    foot = panel_top(at)
    return (LIP_DOWN[0], min(foot, at.pin_plate - LIP_LOW)), (LIP_DOWN[1], foot)


def bank_foot(z: float) -> float:
    """Where the web's underside comes down off the pinblock behind the bank, at z (x)."""
    return WEB_REAR - BANK_TO_FOOT + WEB_SLANT * z


def web_rear(s: Strut) -> float:
    """The web's rear edge where a strut leaves it (x)."""
    return along(tuple((z, e) for e, z in WEB_EDGE), s.z(at_bar(s)))


def web() -> list[Point]:
    """The web: the plate's front edge, its sides, the bass strut's lip the bass one, and the rear edge."""
    _, corner, on = lip_line(web_rear(STRUTS[0]))
    return [(FRONT, SPAN[0]), corner, on, WEB_EDGE[1], (FRONT, SPAN[1])]


def pinblock(at: FrameAt) -> tuple[Point, ...]:
    """The pinblock's outline: the web's whole width, from the front flange back to in front of the hammers' flanges,
    which stand in one straight line across the keyboard. Its bass end follows the bass strut's lip over it, BLOCK_IN
    inside the lip's side."""
    x0, x1 = FRONT + FLANGE, at.pinblock[0]
    _, corner, on = lip_line(x1)
    lip = [corner, on] if corner[0] < x1 else [(x1, SPAN[0])]
    bass = [(x, z + BLOCK_IN) for x, z in ((x0, SPAN[0]), *lip)]
    return (*bass, (x1, SPAN[1]), (x0, SPAN[1]))


def block_lip(at: FrameAt) -> tuple[Point, Point, Point, Point]:
    """The pinblock lip's section with sharp edges, (x, y): its front face at the web and at the tip, then its rear."""
    x, _, y = at.pinblock
    root, tip = BLOCK_LIP
    return (x, y), (x, y - BLOCK_LIP_DOWN), (x + tip, y - BLOCK_LIP_DOWN), (x + root, y)


def block_lip_problems(at: FrameAt) -> list[str]:
    """Where the pinblock lip doesn't fit: it may reach no lower than the block, which already stands clear of what the
    hammer hangs from. (That the web is level over all of it is cad/plate_check.py's: the bank is the string path's.)"""
    found: list[str] = []
    z0, z1 = BLOCK_LIP_Z
    _, tip, _, rear = block_lip(at)
    if tip[1] < at.pinblock[1]:
        found.append(f"the pinblock lip hangs {at.pinblock[1] - tip[1]:.1f} mm lower than the pinblock")
    if BLOCK_RELIEF <= BLOCK_LIP_ROOT:
        found.append("the pinblock's planed edge doesn't clear the root of the lip behind it")
    wall = beside_foot(STRUTS[0], rear[0], 1)[1]
    if z0 - wall < 2 * BLOCK_LIP_ROOT or SPAN[1] - SIDE_WIDE - z1 < 2 * BLOCK_LIP_ROOT:
        found.append("the pinblock lip's ends run into the iron beside them")
    return found


def front_edge(at: FrameAt) -> list[Point]:
    """The hitch plate's front edge, from the treble side to the bass strut: HITCH_BEFORE in front of middle C's
    hitch pin, wherever that is, the edge moving with it less and less away from middle C, evenly."""
    line = bezier(EDGE)
    moved = at.hitch_x - HITCH_BEFORE - along(tuple((z, x) for x, z in reversed(line)), 0.0)

    def share(z: float) -> float:
        return math.cos(math.pi / 2 * min(1.0, abs(z) / EDGE_MOVES)) ** 2

    return [(x + moved * share(z), z) for x, z in line]


def border() -> tuple[Point, Point, Point]:
    """The panel's bass border: one arc's start, middle and end, from the crossing strut's outer side, tangent to it, to
    the rim flange's corner."""
    s = STRUTS[1]
    (x0, z0), (x1, z1) = s.line[:2]
    n = math.dist(s.line[0], s.line[1])
    t = ((x1 - x0) / n, (z1 - z0) / n)
    a = (BORDER_FROM + t[1] * s.section.foot / 2, s.z(BORDER_FROM) - t[0] * s.section.foot / 2)
    b = BASS_CORNER
    w = (b[0] - a[0], b[1] - a[1])
    size = (w[0] ** 2 + w[1] ** 2) / (2 * (w[0] * t[1] - w[1] * t[0]))  # its centre lies this far to the bass
    c = (a[0] + t[1] * size, a[1] - t[0] * size)
    half = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1])
    k = abs(size) / math.hypot(*half)
    return a, (c[0] + half[0] * k, c[1] + half[1] * k), b


def hitch_plate(at: FrameAt) -> list[Point]:
    """The outline of all the iron behind the soundboard's open field, less its openings: the hitch plate, the tail's
    panel and the rim flange."""
    front = front_edge(at)
    rim = [p for p in edge() if p[0] > front[0][0]][::-1]  # from the treble side round the tail
    corner = next(i for i, (x, z) in enumerate(rim) if z < BASS_CORNER[1])
    return [front[0], *rim[:corner], *arc(*border())[::-1], *PANEL_FRONT[::-1], *front[:0:-1]]


def rim_line() -> list[Point]:
    """The rim flange's inner edge."""
    return shell.inset(shell.RIM + TAIL_CLEAR + RIM_FLANGE)


def panel(at: FrameAt) -> list[Point]:
    """The raised panel's outline, inside the rim flange; it runs on over the opening, which is cut out of it."""
    (first, turn, last), path = step_line(), levels()
    step = [first, *(p for a in rounds((first, turn, last), STEP_BEND) for p in arc(*a)), last]
    inner = [p for p in rim_line()[::-1] if p[0] > last[0]]
    corner = next(i for i, (_, z) in enumerate(inner) if z < -590.0)
    joint = beside_foot(STRUTS[0], STRUTS[0].joints[-1], 1)
    return [*step, *inner[:corner], *arc(*border())[::-1], *PANEL_FRONT[::-1], joint, *path[1:4]]


def side_wall(wide: float, x0: float, x1: float) -> tuple[Point, ...]:
    """The treble side's wall in plan between two x, along the plate's edge, bending in with it."""
    out = [p for p in edge()[::-1] if p[1] > 500.0]
    inner = [p for p in shell.inset(shell.RIM + TAIL_CLEAR + wide)[::-1] if p[1] > 500.0]
    lines = [[(x, z) for x, z in cut_line(tuple(line), x0, x1)] for line in (out, inner)]
    return (*lines[0], *reversed(lines[1]))


def round_holes() -> tuple[tuple[Point, float], ...]:
    """The hitch plate's round openings, (middle, across): in a row HOLES_IN from the rim's outside, evenly spaced along
    it; and the large one in the tail's bass corner."""
    line = stretch(shell.inset(HOLES_IN)[::-1], *HOLES_AT)
    return (*((p, HOLE_WIDE) for p in spaced(line, HOLES)), BASS_HOLE)


def openings() -> list[tuple[Point, ...]]:
    """Every opening through the hitch plate and the tail, as polygons."""
    return [tuple(p for a in opening() for p in trace(*a)[:-1]), *(disc(*p, d / 2, 48) for p, d in round_holes())]


def stretch(line: list[Point], x0: float, x1: float) -> list[Point]:
    """A curve that runs from the treble towards the tail, between where it first passes x0 and first passes x1."""
    i = next(i for i, p in enumerate(line) if p[0] >= x0)
    j = next(j for j, p in enumerate(line) if p[0] >= x1)
    first = (x0, along((line[i - 1], line[i]), x0))
    return [first, *line[i:j], (x1, along((line[j - 1], line[j]), x1))]


def spaced(line: list[Point], n: int) -> list[Point]:
    """n points along a polyline, its ends among them, evenly spaced."""
    lengths = [0.0]
    for a, b in pairwise(line):
        lengths.append(lengths[-1] + math.dist(a, b))
    out: list[Point] = []
    for k in range(n):
        s = lengths[-1] * k / (n - 1)
        i = min(max(next(j for j, t in enumerate(lengths) if t >= s - 1e-9), 1), len(line) - 1)
        w = (s - lengths[i - 1]) / (lengths[i] - lengths[i - 1])
        (x0, z0), (x1, z1) = line[i - 1], line[i]
        out.append((x0 + (x1 - x0) * w, z0 + (z1 - z0) * w))
    return out


# The heights.


def rim_under(x: float) -> float:
    """The rim flange's underside: CLEAR above the board, which falls to the tail, at the flange's edge nearest the
    keys. A plane, so every support dowel is about as tall."""
    return soundboard.top(x - (dowel_x() - tail_front())) + CLEAR


def tail_front() -> float:
    """The rim flange's front edge along middle C's plane, at the tail."""
    return PLATE_TAIL - RIM_FLANGE


@cache
def dowel_range() -> tuple[float, float]:
    """Where the support dowel's middle may stand along x, on middle C's plane, DOWEL_EDGE inside the inner rim's
    inside face (which crosses the slice on a slant) and the soundboard's end."""
    r = DOWEL / 2 + DOWEL_EDGE
    face = max(
        rim_inside((r * math.sin(t), r * math.sin(t)), shell.RIM_TOTAL) - r * math.cos(t)
        for t in (2 * math.pi * i / 72 for i in range(72))
    )
    return face, PLATE_TAIL - r


def dowel_x() -> float:
    """The dowel's middle along x, on middle C's plane: halfway along its room (dowel_range)."""
    lo, hi = dowel_range()
    return (lo + hi) / 2


def ease(knots: Sequence[Knot], x: float) -> float:
    """A height at x along a cast curve: through every knot, (x, y), level there or at the slope it gives, and level
    past its ends, one smooth curve from each knot to the next (a cubic, 3t² - 2t³ between two level ones:
    cad/plate.py draws it exactly)."""
    for a, b in pairwise(knots):
        if x <= b[0]:
            long = b[0] - a[0]
            t = 0.0 if long == 0 else min(max((x - a[0]) / long, 0.0), 1.0)  # two knots at one x: a step
            y = a[1] + (b[1] - a[1]) * t * t * (3 - 2 * t)
            return y + long * t * (1 - t) * (slope(a) * (1 - t) - slope(b) * t)
    return knots[-1][1]


def slope(knot: Knot) -> float:
    """A knot's slope: level, unless it gives one."""
    return knot[2] if len(knot) > 2 else 0.0


def lifted(knots: Sequence[Knot], up: float) -> tuple[Knot, ...]:
    """A cast curve moved up."""
    return tuple((k[0], k[1] + up, *k[2:]) for k in knots)


def side_low(at: FrameAt) -> tuple[Knot, ...]:
    """The treble wall's lower edge, (x, y): from just behind the pinblock down below the web and its ridge, level, then
    eased into the plane of the rim flange's underside, which it's in from there on."""
    ridge = at.plate_y - at.agraffe_deep - RIDGE_UNDER
    x = SIDE_LANDS
    back, up, level, on = SIDE_LOW
    start = at.pinblock[0] + back, at.pinblock[2] + up
    return start, (level, ridge), (on, ridge), (x, rim_under(x), rim_under(x + 1.0) - rim_under(x))


def side_top(at: FrameAt) -> tuple[Knot, ...]:
    """The treble wall's top behind the bar, (x, y): level with it, then down in one curve into the rim flange, and on
    inside it as far as 0.6 of its thickness."""
    top, deep = rim_under(SIDE_TO) + RIM_THICK, 0.6 * RIM_THICK
    return (SIDE_DOWN, frame_top(at)), (SIDE_TO, top, -SIDE_RUN), (SIDE_TO + deep / SIDE_RUN, top - deep, -SIDE_RUN)


def bass_room(at: FrameAt, x: float) -> float:
    """How high the bass strings reach where they pass under the crossing strut's foot, at x, with their room: the
    highest of a fan of them, evenly spread between the first and the last (BASS_FROM and what follows it). None there:
    minus infinity."""
    s, up = STRUTS[1], panel_top(at) + BASS_OVER_PANEL - at.string_y
    agraffes = tuple((z, e) for e, z in AGRAFFES)
    best = -math.inf
    for i in range(41):
        z0, x1, z1, r = (a + (b - a) * i / 40 for a, b in (BASS_FROM, *zip(*BASS_BRIDGE, strict=True), BASS_WIRE))
        x0 = along(agraffes, z0)
        share = (x - x0) / (x1 - x0)
        if abs(z0 + (z1 - z0) * share - s.z(x)) < s.section.foot / 2 + r:
            best = max(best, at.string_y + up * share + r + BASS_SWING)
    return best


@dataclass(frozen=True)
class Profile:
    """A strut seen from the side, from the bar back: its foot's underside and top, and its rib's top, each a cast
    curve's knots (ease)."""

    under: tuple[Knot, ...]
    foot: tuple[Knot, ...]
    top: tuple[Knot, ...]

    @property
    def foot_end(self) -> float:
        return self.foot[-1][0]


def frame_top(at: FrameAt) -> float:
    """The bar's top, the level struts' too: one height, so they run into one another."""
    return at.pins_top + STRUT_OVER_PINS + LONG.depth


def rise(at: FrameAt) -> tuple[Point, Point]:
    """The top of every strut's rib over the web, and of the treble side's wall: from the front flange's up to the
    bar's (ease)."""
    return (RISE_FROM, at.pin_plate + FLANGE_UP), (RISE_TO, frame_top(at))


def panel_top(at: FrameAt) -> float:
    """The tail panel's top: the two bass struts' feet run into it level, one face with them."""
    return at.pins_top + STRUT_OVER_PINS + LONG.foot_thick


@cache
def profile(strut: Strut, at: FrameAt) -> Profile:
    """A strut's curves, level over the soundboard. Onto the hitch plate: its underside stays level to the plate's front
    edge, and turns down there (a step; cad/plate.py rounds it, ARCH), and its foot ends, level, a little on. A notched
    one's underside first comes down from the web's (HEEL), and its foot's top with it (LOW_FOOT). Into the
    tail's panel, whose top is its foot's: the foot thins to the panel's own thickness before it gets there. Onto the
    step: its foot runs on level, filled down to the hitch plate, until it's the panel's own tip. Its rib
    falls from `down` to the line's end, to a rounded nose NOSE high, or into the step's crest (CREST_TO)."""
    edge = strut.joints[-1]
    high, step = strut.onto == "panel", strut.onto == "step"
    casting = panel_top(at) if high or step else at.hitch_top
    level = [(x, at.pins_top + u, at.pins_top + t) for x, u, t in strut.level]
    y0, y1 = level[-1][1:]
    foot_top = y0 + strut.section.foot_thick
    under, foot, top = [list[Knot]() for _ in range(3)]
    if len(level) > 1:  # not level all the way: knots of its own
        under, top = [(x, u) for x, u, _ in level], [(x, t) for x, _, t in level]
        if strut.swell:  # straight along the strings between the second and the third
            (x0, u0), (x1, u1) = under[1][:2], under[2][:2]
            under[1:3] = [(x0, u0, (u1 - u0) / (x1 - x0)), (x1, u1, (u1 - u0) / (x1 - x0))]
        foot = [*lifted(under, strut.section.foot_thick)]
    if high:
        ends = edge - strut.lead
        thin = (ends, casting - PANEL_THICK)
        under = [*under[:-1], thin] if under else [(ends - RAMP, y0), thin]
        foot = foot or [(ends, foot_top)]
    else:
        if strut.notched:  # its foot leaves the web as deep as the web needs, and comes down in one curve
            x, web_foot = web_rear(strut), at.pins_top + STRUT_OVER_PINS + strut.section.foot_thick
            under = [(x + HEEL[0], at.plate_y - WEB), (x + sum(HEEL), y0)]
            foot = [(x + LOW_FOOT[0], web_foot), (x + LOW_FOOT[1], foot_top)]
        under += [(edge, y0), (edge, at.hitch_top - HITCH_THICK / 2)]
        bolts = [x for _, (x, z) in NOSE_AT if abs(strut.z(x) - z) < 1.0]
        on_hitch = max(bolts, default=edge + strut.lead)  # the round pad about its bolt is its end
        foot.append((STEP_FROM + 5.0 if step else on_hitch, foot_top))
    end = (CREST_TO, casting - CREST_UNDER) if step else (strut.line[-1][0], casting + NOSE)
    top += [(strut.down, y1), end]
    return Profile(tuple(under), tuple(foot), tuple(top))


def strut_heights(strut: Strut, at: FrameAt, x: float) -> Band:
    """A strut's underside and top at x, behind the bar."""
    p = profile(strut, at)
    return ease(p.under, x), ease(p.top, x)


def bridge_notch(strut: Strut, at: FrameAt) -> float:
    """How deep the bridge's top must be cut for a strut to pass, NOTCH_AIR under it (mm): none if it clears it."""
    return max(0.0, at.bridge_top - strut_heights(strut, at, strut.joints[-1] - 1.0)[0] + NOTCH_AIR)


# The strength.


def section_at(strut: Strut, at: FrameAt, x: float) -> Section:
    """A strut's section at x, behind the bar: as deep as it is there, and its rib as wide."""
    lo, hi = strut_heights(strut, at, x)
    s = strut.section
    return Section(s.foot, min(s.foot_thick, hi - lo), strut.rib(x), hi - lo)


def bass_spring() -> float:
    """How hard the bass strut holds the crossing strut up and down where they cross (N/mm): a bar from the front bar to
    the casting behind, free to turn at both. (The nose bolt there isn't counted.)"""
    bass = STRUTS[0]
    a, b = (math.dist(CROSSING, (x, bass.z(x))) for x in (at_bar(bass), bass.joints[-1]))
    return 3 * E_IRON * bass.section.vertical * (a + b) / (a * a * b * b)


def carried(strut: Strut, at: FrameAt, spring: float) -> float:
    """The load that buckles a strut whose depth changes, up or down (N): one bar from the front bar to the casting
    behind, held up and down at both, and by a spring (N/mm) where the two bass struts cross, free to turn at each, with
    its own section all along. (Where it meets the middle strut isn't counted as held, nor the web in front of the bar,
    which would keep it from turning.) Beam elements of 30 mm or so; the load is found by halving: under the lowest
    that buckles it, the bar's stiffness less the load's share of it stays positive."""
    a, b = at_bar(strut), strut.joints[-1]
    n = round((CROSSING[0] - a) / 30.0)
    xs = [a + (CROSSING[0] - a) * i / n for i in range(n + 1)]
    m = round((b - CROSSING[0]) / 30.0)
    xs += [CROSSING[0] + (b - CROSSING[0]) * i / m for i in range(1, m + 1)]
    bars = [(math.dist((p, strut.z(p)), (q, strut.z(q))), section_at(strut, at, (p + q) / 2).vertical)
            for p, q in pairwise(xs)]  # fmt: skip
    held = {0: 1e12, 2 * n: spring, 2 * (n + m): 1e12}

    def stands(load: float) -> bool:
        size = 2 * len(xs)
        k = [[0.0] * 4 for _ in range(size + 4)]  # the upper band: k[i][j] is row i, column i + j
        for e, (long, second) in enumerate(bars):
            c, g = E_IRON * second / long**3, load / (30 * long)
            whole = 12 * c - 36 * g, (6 * c - 3 * g) * long, (4 * c - 4 * g) * long**2, (2 * c + g) * long**2
            f, h, near, far = whole
            rows = ((f, h, -f, h), (near, -h, far), (f, -h), (near,))
            for i, row in enumerate(rows):
                for j, value in enumerate(row):
                    k[2 * e + i][j] += value
        for i, stiff in held.items():
            k[i][0] += stiff
        for i in range(size):
            if k[i][0] <= 0:
                return False
            for j in range(1, 4):
                share = k[i][j] / k[i][0]
                for q in range(j, 4):
                    k[i + j][q - j] -= share * k[i][q]
        return True

    lo, hi = 0.0, 100 * strut.load
    while hi - lo > 1.0:
        lo, hi = ((lo + hi) / 2, hi) if stands((lo + hi) / 2) else (lo, (lo + hi) / 2)
    return lo


@dataclass(frozen=True)
class Buckling:
    """A strut's Euler loads at its longest free length: a straight bar loaded along its axis, pinned where the bar,
    another strut or the casting behind holds it (the cast-in ends would hold it better). The crossing strut, shallow
    over most of its length, has its load up and down from `carried` instead."""

    strut: Strut
    free: float  # mm, its longest free length
    sideways: float  # N, buckling across the keyboard
    vertical: float  # N, buckling up or down
    share: float  # N, the strings' load that falls to it, each string's taken by the strut nearest it at the bar

    @property
    def margin(self) -> float:
        return min(self.sideways, self.vertical) / self.strut.load


def shares() -> tuple[float, ...]:
    """The strings' load, spread evenly over the keyboard's width, taken by whichever strut (or the treble side's wall)
    is nearest at the bar (N)."""
    places = sorted([(s.z(at_bar(s)), i) for i, s in enumerate(STRUTS)])
    ends = [shell.KEYS_BASS, *((a[0] + b[0]) / 2 for a, b in pairwise([*places, (SPAN[1] - SIDE_WIDE / 2, -1)]))]
    out = [0.0] * len(STRUTS)
    for (_, i), lo, hi in zip(places, ends, ends[1:], strict=False):
        out[i] = STRING_LOAD * (hi - lo) / shell.KEYBOARD
    return tuple(out)


def buckling(at: FrameAt) -> tuple[Buckling, ...]:
    """Each strut's buckling loads, in STRUTS' order."""
    out: list[Buckling] = []
    for s, share in zip(STRUTS, shares(), strict=True):
        ends = (at_bar(s), *s.joints)
        free = max(sum(math.dist(p, q) for p, q in pairwise(cut_line(s.line, a, b))) for a, b in pairwise(ends))
        euler = math.pi**2 * E_IRON / free**2
        up = carried(s, at, bass_spring()) if s.swell else euler * s.section.vertical
        out.append(Buckling(s, free, euler * s.section.sideways, up, share))
    return tuple(out)


# The bosses.


@cache
def rim_bolts() -> tuple[Point, ...]:
    """The plate bolts' places, over the middle of the inner rim, round the edge from the treble corner to the bass
    one: the one nearest middle C's plane where dowel_x puts it, the rest evenly spaced either side of it."""
    ring = shell.inset(shell.RIM + shell.INNER_RIM / 2)[::-1]  # from the treble side round the tail
    tail = (dowel_x(), 0.0)
    treble = [p for p in ring if p[0] >= RIM_BOLTS_FROM and p[1] > 0.0]
    first = (RIM_BOLTS_FROM, along(tuple(q for q in ring if q[1] > 0.0 and q[0] < 1000.0), RIM_BOLTS_FROM))
    bass = [p for p in ring if RIM_BOLTS_TO < p[1] < 0.0 and p[0] > 2000.0]
    last = (along(tuple((z, x) for x, z in sorted(ring, key=lambda p: p[1]) if x > 2580.0), RIM_BOLTS_TO), RIM_BOLTS_TO)
    return (*spaced([first, *treble, tail], RIM_BOLTS_TREBLE + 1), *spaced([tail, *bass, last], RIM_BOLTS_BASS + 1)[1:])


@cache
def bosses(at: FrameAt) -> tuple[Boss, ...]:
    """Every place a fastener passes through the casting, by family."""
    block = at.pinblock[2]
    out = [
        Boss(FRONT_EDGE, f"front edge {i + 1}", (FRONT_X, z), at.pin_plate + FRONT_PAD_UP, block, BOLT_HOLE, FRONT_PAD,
             BOLT, BOLT_HEAD, "71", at.pin_plate + FRONT_PAD_UP - FRONT_BOLT_LONG)
        for i, z in enumerate(FRONT_Z)
    ]  # fmt: skip
    crossing, middle, treble = NOSE_AT
    tops = {crossing[0]: strut_heights(STRUTS[1], at, CROSSING[0])[1],
            middle[0]: strut_heights(STRUTS[2], at, middle[1][0])[1],
            treble[0]: strut_heights(STRUTS[3], at, treble[1][0])[1]}  # fmt: skip
    unders = {crossing[0]: strut_heights(STRUTS[0], at, CROSSING[0])[0]}
    out += [
        Boss(ON_STRUTS, name, p, tops.get(name, at.hitch_top) + NOSE_PAD_UP,
             unders.get(name, at.hitch_top - HITCH_THICK), NOSE_HOLE, NOSE_PAD, NOSE_BOLT, NUT, "101",
             case.top() - NOSE_IN)
        for name, p in NOSE_AT
    ]  # fmt: skip
    out += [
        Boss(ON_RIM, f"rim flange {i + 1}", p, rim_under(p[0]) + RIM_THICK + RIM_PAD_UP, rim_under(p[0]), BOLT_HOLE,
             RIM_PAD, BOLT, BOLT_HEAD, "100A", soundboard.rim_top() - DOWEL_IN - BOLT_IN)
        for i, p in enumerate(rim_bolts())
    ]  # fmt: skip
    out += [
        Boss(ON_WEB, f"web {i + 1}", p, at.pin_plate, block, WEB_HOLE, WEB_PAD, WEB_SCREW, WEB_SCREW_HEAD, "71",
             at.pin_plate - WEB_SCREW_LONG)
        for i, p in enumerate(WEB_AT)
    ]  # fmt: skip
    return tuple(out)


# The checks.


def rib_gap(p: Point, bridge_x: float) -> float:
    """How far p is from the nearest soundboard rib's side, in plan, the ribs carried on across the whole board as they
    run at middle C (soundboard.ribs)."""
    a = math.radians(soundboard.RIB_ANGLE)
    square = (p[0] - bridge_x) * math.sin(a) - p[1] * math.cos(a)  # from the rib under the bridge, square to it
    return abs(square - soundboard.RIB_PITCH * round(square / soundboard.RIB_PITCH)) - soundboard.RIB_WIDTH / 2


def uprights() -> list[tuple[str, tuple[Point, ...]]]:
    """The iron that stands up from the flat, in plan, with its name: the front flange, the struts' ribs, the treble
    side's wall and the bar."""
    (z0, z1), x1 = SPAN, FRONT + FLANGE
    ribs = [(f"the {s.name}'s rib", rib_plan(s, FRONT, s.line[-1][0])) for s in STRUTS]
    side = BAR[-1][0]
    wall = side_wall(SIDE_WIDE, FRONT, side)
    return [("the front flange", ((FRONT, z0), (x1, z0), (x1, z1), (FRONT, z1))), *ribs, ("the side wall", wall),
            ("the side wall behind the bar", side_wall(SIDE_BEHIND, side, SIDE_TO)),
            ("the bar", ribbon(BAR, BAR_WIDE))]  # fmt: skip


def boss_problems(at: FrameAt) -> list[str]:
    """What's wrong with the bosses: each needs enough iron round its hole, a seat its head and a wrench fit on, its pad
    inside the casting and clear of the others', its head clear of the upright iron and the tuning pins, and wood under
    it to hold in."""
    found: list[str] = []
    every = bosses(at)
    webs, plate, gaps = web(), hitch_plate(at), openings()
    block = pinblock(at)
    rims = (shell.inset(shell.RIM), shell.inset(shell.RIM_TOTAL))
    long_struts = [(ribbon(cut_line(s.line, at_bar(s), s.joints[-1]), s.section.foot), s) for s in STRUTS]
    for i, b in enumerate(every):
        x, z = b.at
        half = b.pad / 2

        def bad(text: str, name: str = b.name) -> None:
            found.append(f"the plate's boss '{name}' {text}")

        if (iron := (b.pad - b.hole) / 2) < IRON_ROUND * b.hole:
            bad(f"has {iron:.1f} mm of iron round its hole, under {IRON_ROUND * b.hole:.1f}")
        room = 0.0 if b.family == ON_WEB else WRENCH  # a slotted screw needs no wrench
        corner = b.head / 2 if b.family == ON_WEB else b.head / math.sqrt(3)
        if half < corner + room:
            bad(f"is {b.pad:g} mm across, too small for its head")
        if b.hole <= b.bolt:
            bad("has a hole no wider than its bolt")
        crossed = [s for poly, s in long_struts if inside(b.at, poly)]
        if b.family in (FRONT_EDGE, ON_WEB):
            inner = margin(b.at, webs) - half
        elif crossed:
            inner = min(s.section.foot / 2 - abs(s.z(x) - z) - half for s in crossed)
        else:
            inner = min(margin(b.at, plate) - half, *(-margin(b.at, g) - half for g in gaps))
        if inner < 0:
            bad(f"reaches {-inner:.1f} mm out of the casting")
        for s in crossed:
            net = (b.seat - b.under) * (b.pad**3 - b.hole**3) / 12
            if net < min(c.section.sideways for c in crossed):  # where two cross, either has the other's iron too
                bad(f"leaves the {s.name} weaker at its hole than along it")
        for name, iron_up in uprights():
            if inside(b.at, iron_up):
                if b.family != ON_STRUTS or not name.endswith("rib"):  # a nose bolt may go down through a strut
                    bad(f"stands in {name}")
            elif (gap := off(b.at, iron_up) - corner) < room:
                bad(f"leaves its head {gap:.1f} mm from {name}, under {room:g}")
        for c in every[i + 1 :]:
            if (gap := math.dist(b.at, c.at) - (b.pad + c.pad) / 2) < 0:
                bad(f"runs {-gap:.1f} mm into '{c.name}'")
        if b.family in (FRONT_EDGE, ON_WEB) and at.tuning_pins:
            gap = min(math.dist(b.at, p) for p in at.tuning_pins) - at.tuning_pin / 2 - corner
            if gap < MIN_COIL:
                bad(f"leaves its head {gap:.1f} mm from a tuning pin's coil")
        if b.into == "71":
            wood = margin(b.at, block)
            deep = b.end - at.pinblock[1]
            if deep < BLOCK_LEFT:
                bad(f"has a screw that ends {deep:.1f} mm above the pinblock's bottom, under {BLOCK_LEFT:g}")
        elif b.into == "101":
            if (gap := rib_gap(b.at, at.bridge_x) - b.bolt / 2) < 2.0:
                bad(f"has a bolt {gap:.1f} mm from a soundboard rib")
            continue  # its beam is beam_problems's
        else:  # the inner rim: the dowel wholly over it
            wood = min(off(b.at, rims[0], False), off(b.at, rims[1], False))
            if not inside(b.at, rims[0]) or inside(b.at, rims[1]):
                wood = -wood
            if wood < DOWEL / 2 + DOWEL_EDGE:
                bad(f"stands {wood:.1f} mm inside the inner rim, its dowel needing {DOWEL / 2 + DOWEL_EDGE:.1f}")
            continue
        if wood < b.bolt:
            bad(f"has only {wood:.1f} mm of wood beside its bolt")
    return found


def beam_wood(b: Boss) -> float:
    """How far a nose bolt's middle stands inside the nearest beam's sides (mm); negative beside it."""
    return max(margin(b.at, beam) for beam in case.outlines())


def beam_problems(at: FrameAt) -> list[str]:
    """Each nose bolt needs wood round it in a beam: at least its own width from its middle to the beam's side."""
    return [f"the plate's boss '{b.name}' has only {wood:.1f} mm of wood beside its bolt, under {b.bolt:g}"
            for b in bosses(at) if b.into == "101" and (wood := beam_wood(b)) < b.bolt]  # fmt: skip


def clearance(at: FrameAt) -> float:
    """The casting's underside above the soundboard's top, at its closest: the hitch plate's front edge, the rim flange
    and the struts, over the board."""
    front, back = soundboard.FRONT, soundboard.END
    hitch = min(at.hitch_top - HITCH_THICK - soundboard.top(x) for x, _ in front_edge(at) if x >= front)
    rim = min(rim_under(x) - soundboard.top(x) for x in (front, back))
    struts = min(
        strut_heights(s, at, x)[0] - soundboard.top(x) for s in STRUTS for x in (at_bar(s), s.joints[-1]) if x >= front
    )
    return min(hitch, rim, struts)


def tops(at: FrameAt) -> list[tuple[float, float, float]]:
    """The tops of the bar, the struts and the bosses on them, as points (x, z, y), for what lies over the plate."""
    out = [(bar_x(z), z, frame_top(at)) for z in (SPAN[0], -290.0, 0.0, 194.0, SPAN[1])]
    for s in STRUTS:
        bar = at_bar(s)
        for i in range(41):
            x = bar + (s.line[-1][0] - bar) * i / 40
            out.append((x, s.z(x), strut_heights(s, at, x)[1]))
    out += [(*b.at, b.seat + NOSE_BOLT_OVER) for b in bosses(at) if b.family == ON_STRUTS]
    return out


def problems(at: FrameAt) -> list[str]:
    """The plate's design checks."""
    found = boss_problems(at) + beam_problems(at) + block_lip_problems(at)
    for b in buckling(at):
        if b.margin < BUCKLING_MARGIN:
            found.append(f"the plate's {b.strut.name} has a margin against buckling of {b.margin:.2f}, under "
                         f"{BUCKLING_MARGIN:g}")  # fmt: skip
        if b.share > b.strut.load:
            found.append(f"the plate's {b.strut.name} takes {b.share / 1000:.0f} kN of the strings' load, over the "
                         f"{b.strut.load / 1000:g} kN it's sized for")  # fmt: skip
    for s in STRUTS:
        bar = at_bar(s)
        low = (
            min(strut_heights(s, at, bar + (s.joints[-1] - s.lead - bar) * i / 20)[0] for i in range(21)) - at.pins_top
        )
        if s.notched:
            if (deep := bridge_notch(s, at)) > NOTCH_DEEPEST + 1e-6:
                found.append(f"the plate's {s.name} needs a notch {deep:.1f} mm deep in the bridge, over "
                             f"{NOTCH_DEEPEST:g}")  # fmt: skip
        elif low < MIN_OVER_PINS:
            found.append(f"the plate's {s.name} is {low:.1f} mm over the bridge pins, under {MIN_OVER_PINS:g}")
    over = min(strut_heights(STRUTS[1], at, x)[0] - bass_room(at, x) for x in range(500, 1800, 20))
    if over < 0:
        found.append(f"the plate's crossing strut hangs {-over:.1f} mm into the room kept for the bass strings")
    ahead = max(AGRAFFE_MIDDLE + WEB_SLANT * z - x for x, z in AGRAFFES)
    if ahead > AGRAFFES_WANDER + 0.05:
        found.append(f"the agraffes' line comes {ahead:.1f} mm nearer the bank than middle C's agraffe, over "
                     f"{AGRAFFES_WANDER:g}")  # fmt: skip
    gaps = openings()
    for i, g in enumerate(gaps):
        for h in gaps[i + 1 :]:
            if (d := min(off(p, h) for p in g)) < HITCH_THICK:
                found.append(f"two of the plate's openings stand {d:.1f} mm apart")
        if (d := min(margin(p, hitch_plate(at)) for p in g)) < HITCH_THICK:
            found.append(f"an opening of the plate's stands {d:.1f} mm from its edge")
        if g is not gaps[0] and (d := min(off(p, step_line(), False) for p in g)) < PANEL_THICK + ROOT:
            found.append(f"a round opening of the plate's stands {d:.1f} mm from the step up to its panel")
    lo, hi = PLATE_MASS
    if not lo <= (m := mass(at)) <= hi:
        found.append(f"the plate weighs {m:.0f} kg, outside the sources' {lo:g}-{hi:g}")
    return found


# The mass.


@dataclass(frozen=True)
class Solid:
    """A piece of the casting for its volume: an outline in plan, between two heights that may change along x."""

    outline: tuple[Point, ...]
    under: Callable[[float], float]
    top: Callable[[float], float]


def flat(y: float) -> Callable[[float], float]:
    return lambda _: y


def strut_line(strut: Strut, at: FrameAt, side: int, up: float = 0.0) -> Callable[[float], float]:
    """A strut's underside (side 0) or top (1) along x, moved up."""
    return lambda x: strut_heights(strut, at, x)[side] + up


def solids(at: FrameAt) -> list[Solid]:
    """Everything standing on or under the slabs: the flange, walls, bar, struts, ridge and pads, their heights as
    drawn. They may overlap; mass counts the iron once."""
    top = at.pin_plate + FLANGE_UP
    hitch, raised, deep = at.hitch_top, panel_top(at), at.hitch_top - HITCH_THICK
    side = BAR[-1][0]
    out = [
        Solid(((FRONT, SPAN[0]), (FRONT + FLANGE, SPAN[0]), (FRONT + FLANGE, SPAN[1]), (FRONT, SPAN[1])),
              flat(at.pinblock[2] - FLANGE_DOWN), flat(top)),
        Solid(side_wall(SIDE_WIDE, FRONT, side), flat(at.pinblock[2]), partial(ease, rise(at))),
        Solid(side_wall(SIDE_BEHIND, side, SIDE_TO), partial(ease, side_low(at)[1:]), partial(ease, side_top(at))),
        Solid(ribbon(step_line()[1:], PANEL_THICK), flat(deep), flat(raised)),
        Solid(ribbon((beside_foot(STRUTS[0], STRUTS[0].joints[-1], 1), levels()[1]), PANEL_THICK), flat(deep),
              flat(raised)),
    ]  # fmt: skip
    end = lip_end()
    lip = (*lip_line(end), (end, STRUTS[0].z(end)), (FRONT, STRUTS[0].z(FRONT)))
    out.append(Solid(lip, partial(ease, lip_under(at)), partial(ease, lip_top(at))))
    (x0, y0), (_, tip), (x1, _), (x2, _) = block_lip(at)
    z0, z1 = (
        z + k * BLOCK_LIP_DOWN / 2 for k, z in zip((1, -1), BLOCK_LIP_Z, strict=True)
    )  # its sloping ends' middles
    out.append(Solid(((x0, z0), (x2, z0), (x2, z1), (x0, z1)), lambda x: ease(((x1, tip), (x2, y0)), x), flat(y0)))
    line = [p for p in rim_line()[::-1] if p[0] > EDGE[0][0] and p[1] > border()[0][1]]
    for wall, up in (
        ([p for p in line if p[0] < STEP_TO[0]], hitch),
        ([p for p in line if p[0] > STEP_TO[0]], raised),
    ):
        out.append(Solid(ribbon(tuple(wall), PANEL_THICK), rim_under, flat(up)))
    capo = capo_from()
    across = tuple((z, x) for x, z in BAR)
    plain = tuple((x, z) for z, x in cut_line(across, SPAN[0], capo))
    v = tuple((x, z) for z, x in cut_line(across, capo, SPAN[1]))
    out.append(Solid(ribbon(plain, BAR_WIDE), flat(at.string_y + BAR_OVER), flat(frame_top(at))))
    out.append(Solid(ribbon(v, BAR_WIDE), flat(at.string_y + CAPO_DEEP), flat(frame_top(at))))
    out.append(Solid(ribbon(v, BAR_WIDE / 2 + CAPO_EDGE), flat(at.string_y), flat(at.string_y + CAPO_DEEP)))
    stand = tuple((z, x) for x, z in AGRAFFES)
    ridge = tuple((x, z) for z, x in cut_line(stand, SPAN[0], capo))
    out.append(Solid(ribbon(ridge, RIDGE_WIDE), flat(at.plate_y - at.agraffe_deep - RIDGE_UNDER), flat(at.plate_y)))
    for s in STRUTS:
        bar, sec = at_bar(s), s.section
        front = cut_line(s.line, FRONT + FLANGE, bar)
        p = profile(s, at)
        foot = cut_line(s.line, bar, p.foot_end)
        under, over = strut_line(s, at, 0), strut_line(s, at, 1)
        behind = rib_plan(s, bar, CREST_TO if s.onto == "step" else s.line[-1][0])
        out.append(Solid(ribbon(front, sec.rib), flat(at.plate_y), partial(ease, rise(at))))
        out.append(Solid(ribbon(foot, sec.foot), under, partial(ease, p.foot)))
        out.append(Solid(behind, under, over))
    out += [Solid(disc(*b.at, b.pad / 2), flat(b.under), flat(b.seat)) for b in bosses(at)]
    return out


@dataclass(frozen=True)
class Slabs:
    """The casting's flat iron. raised and low are the web, the raised one there where both are; behind the soundboard's
    open field the rim flange is there first, then the panel, then the hitch plate."""

    raised: Solid
    low: Solid
    rim: Solid
    panel: Solid
    hitch: Solid


def slabs(at: FrameAt) -> Slabs:
    """The casting's flat iron, each slab with its outline and heights."""
    rear = tuple((x - BANK_BEFORE, z) for x, z in WEB_EDGE)
    top, whole = at.hitch_top, tuple(hitch_plate(at))
    return Slabs(
        Solid(((FRONT, SPAN[0]), *rear, (FRONT, SPAN[1])), flat(at.pinblock[2]), flat(at.pin_plate)),
        Solid(tuple(web()), flat(at.plate_y - WEB), flat(at.plate_y)),
        Solid(whole, rim_under, lambda x: rim_under(x) + RIM_THICK),
        Solid(tuple(panel(at)), flat(panel_top(at) - PANEL_THICK), flat(panel_top(at))),
        Solid(whole, flat(top - HITCH_THICK), flat(top)),
    )


def slicer(loop: tuple[Point, ...] | list[Point]) -> Callable[[float], list[float]]:
    """A closed polygon's cuts by a line across the keyboard: from x, where its sides cross it (z)."""
    sides = [
        (min(a[0], b[0]), max(a[0], b[0]), a[1], (b[1] - a[1]) / (b[0] - a[0]), a[0])
        for a, b in zip(loop, [*loop[1:], loop[0]], strict=True)
        if a[0] != b[0]
    ]
    first, last = min(side[0] for side in sides), max(side[1] for side in sides)

    def cuts(x: float) -> list[float]:
        if not first <= x <= last:
            return []
        return [z + slope * (x - x0) for lo, hi, z, slope, x0 in sides if lo <= x < hi]

    return cuts


def filled(bands: list[Band]) -> float:
    """The height of iron in a stack of bands that may overlap."""
    total, reached = 0.0, -math.inf
    for lo, hi in sorted(bands):
        total += max(0.0, hi - max(lo, reached))
        reached = max(reached, hi)
    return total


def within(z: float, cuts: list[float]) -> bool:
    """Whether z is inside a polygon, given where a slice crosses its sides."""
    return sum(q < z for q in cuts) % 2 == 1


@cache
def mass(at: FrameAt) -> float:
    """The casting's mass (kg): its volume summed in slices across the keyboard, MASS_STEP apart, each exact across.
    Fillets, draft, lettering and the ribs under a real hitch plate are left out."""
    slab = slabs(at)
    webs = [(slicer(p.outline), p) for p in (slab.raised, slab.low)]
    hitch, panel_in, inner = slicer(slab.hitch.outline), slicer(slab.panel.outline), slicer(rim_line())
    pieces = [(slicer(p.outline), p) for p in solids(at)]
    holes = [slicer(h) for h in (*openings(), *(disc(*b.at, b.hole / 2) for b in bosses(at)))]
    volume, x = 0.0, FRONT + MASS_STEP / 2
    # Past PLATE_TAIL: the rim runs further back beside middle C.
    end = max(x for p in (slab.hitch, *solids(at)) for x, _ in p.outline)
    while x < end:
        stand = [(cuts(x), (p.under(x), p.top(x))) for cuts, p in pieces]
        web_cuts = [(cuts(x), (p.under(x), p.top(x))) for cuts, p in webs]
        behind = (hitch(x), inner(x), panel_in(x))
        gone = [cuts(x) for cuts in holes]
        every = sorted({z for zs in (*(c for c, _ in (*stand, *web_cuts)), *behind, *gone) for z in zs})
        for z0, z1 in pairwise(every):
            z = (z0 + z1) / 2
            if any(within(z, g) for g in gone):
                continue
            bands = [b for c, b in stand if within(z, c)]
            bands += [b for c, b in web_cuts if within(z, c)][:1]
            if within(z, behind[0]):
                p = slab.rim if not within(z, behind[1]) else slab.panel if within(z, behind[2]) else slab.hitch
                bands.append((p.under(x), p.top(x)))
            volume += (z1 - z0) * MASS_STEP * filled(bands)
        x += MASS_STEP
    return volume * IRON_DENSITY


def measured(at: FrameAt) -> list[list[object]]:
    """What the plate works out to, as [label, value, unit] rows."""
    lo, hi = dowel_range()
    rows: list[list[object]] = [
        ["Plate: its mass, the whole casting (concert-size plates weigh 160-180)", mass(at), "kg"],
        ["Plate support dowel: its room along middle C's plane, on the inner rim", hi - lo, "mm"],
        ["Plate's underside above the soundboard, at its closest", clearance(at), "mm"],
    ]  # fmt: skip
    for b in buckling(at):
        name = b.strut.name
        rows += [
            [f"Plate, {name}: its longest free length", b.free, "mm"],
            [f"Plate, {name}: the load it's sized for", b.strut.load / 1000, "kN"],
            [f"Plate, {name}: the strings' load nearest it at the bar", b.share / 1000, "kN"],
            [f"Plate, {name}: its margin against buckling (at least {BUCKLING_MARGIN:g})", b.margin, "x"],
        ]
    rows += [[f"Bridge: the notch the {s.name} needs in its top", bridge_notch(s, at), "mm"]
             for s in STRUTS if s.notched]  # fmt: skip
    every = bosses(at)
    for family in FAMILIES:
        rows.append([f"Plate: bosses, {family}", len([b for b in every if b.family == family]), ""])
    rows += [[f"Nose bolt, {b.name}: its middle inside its beam's side", beam_wood(b), "mm"]
             for b in every if b.into == "101"]  # fmt: skip
    return rows
