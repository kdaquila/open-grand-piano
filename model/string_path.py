"""Middle C's string path, drawn from parameters: the string from its tuning pin to its hitch pin,
and the parts it touches.

The heights are measured from the plate's flat top along the string's front (the plate anchor in
section.py), and the lengths along the string from where it leaves the agraffe. Every parameter
says what kind of value it is:

- sourced: read from a cited source (a book, a maker's specification, a measured photo);
- designed: chosen for this piano, inside what the sources allow, with the reason in its note.

The research behind each value, and the gaps the designs fill, are in
docs/research/c4-shopping-list.md. The shapes are drawn where the plate anchor's drawn height puts
them (PLATE_Y); the anchor moves them with the rest of the strings.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

from model import agraffe, bake, frame, soundboard
from model.agraffe import AGRAFFE_HOLE
from model.placement import NOTE_SHARE, ONE_NOTE
from model.section_types import Part
from model.shapes import Circle, Line, Mesh, Plan, Point, Poly, Rect, Rod, Shape, Vec3, across

__all__ = ["AGRAFFE_X", "PARAMS", "PLATE_Y", "Geometry", "Param", "defaults", "geometry", "parts"]

Kind = Literal["sourced", "designed"]

# The citations the parameters use, by the short keys of docs/research/c4-shopping-list.md.
RT425 = "J. Chabassier, M. Duruflé, Physical parameters for piano modeling, INRIA RT-0425, 2012, app. A"
PIO = "M. Igrec, Pianos Inside Out, Inside Out Publishing, 2013"
POSTER = "Steinway Model D poster, yost.com/art/steinway (measured, read 2026-12-09)"
OWNER = "the owner's design, 2026-12-11"
RENNER_CAT = "Renner USA, Master catalog 2026, rennerusa.com/renner-usa-master-catalog-2026.pdf (read 2026-12-10)"
RENNER_DIAGRAM = (
    "Renner USA, Selecting Replacement Hammers, grand hammer diagram, rennerusa.com/?p=290 (measured, read 2026-12-10)"
)
PATENT_DAIN = "R. J. Dain, US patent 7,807,906 B2, 2010, background (read 2026-12-13)"
PTG_SEATING = "Piano Technicians Guild forum, Seating strings (forum; search excerpt only, 2026-12-13)"
PIANO_WORLD = "Piano World forum, Treble bridge pin location (forum; search excerpt only, 2026-12-13)"
CAP = 22.0  # the bridge cap's thickness: deep enough to hold the pins' 21 mm (design; Overs: at least 20 mm)
STEINWAY_UK_BRIDGES = "Steinway & Sons UK, What makes a Steinway different: bridges, steinway.co.uk (read 2026-12-13)"
OVERS = "R. Overs, 1998 lecture, overspianos.com.au/98lect.html (read 2026-12-13)"
HEXAGRIP = "Steinway & Sons, The Steinway Hexagrip pinblock, steinway.com (read 2026-12-13)"
WNG_PINBLOCK = "Wessell, Nickel & Gross, Single panel 7-ply pinblock, 1.625 in (read 2026-12-13)"
HESS_PINBLOCK = "J. N. Hess, Steinway D 411101: fitting pinblock, Hess Piano blog, 2012 (read 2026-12-13)"
PTG_DOWNBEARING = "Piano Technicians Guild forum, downbearing targets (read 2026-12-09)"


@dataclass(frozen=True)
class Param:
    """A parameter of the string path, and its slider in the Piano tab's String path folder.

    unit: "mm" for a length, "deg" for an angle. kind: sourced or designed (see the module's
    docstring); src: the citation, or for a design the sources it was chosen within.
    """

    key: str
    label: str
    value: float
    lo: float
    hi: float
    unit: Literal["mm", "deg"]
    kind: Kind
    src: str
    note: str = ""


PARAMS: list[Param] = [
    Param("speakingLength", "Speaking length", 657, 500, 800, "mm", "sourced", RT425, "Steinway D, C4"),
    Param("wireDiameter", "Wire diameter", 1.006, 0.8, 1.3, "mm", "sourced", RT425, "Steinway D, C4; plain steel"),
    Param(
        "frontLength", "Front segment, to the tuning pins", 122.5, 115, 200, "mm", "designed", POSTER,
        "the middle of the pin field's four rows, 65 mm deep: 90-155 mm on a Steinway D (its three pins), "
        "115-160 on a Bösendorfer 290 and 105-145 on a Yamaha S7. At least 115 mm, so the nearest row stays "
        "behind the understring felt at its farthest",
    ),
    Param(
        "coilHeight", "Coil above the plate", 5, 2, 10, "mm", "sourced", f"{PIO}, p. 427",
        "the restringing target, 4-6 mm: its middle",
    ),
    Param(
        "agraffeHeight", "String above the plate at the agraffe", 8, 5, 12, "mm", "designed",
        f"{PIO}, p. 439; Pianos Bolduc, Steinway agraffes, part 4053-S07 (measured photo); the owner (2026-12-16)",
        "the owner's choice: the agraffe seats on its collar, which first put the hole's top 6.5-7.5 mm up; "
        "raised 1 mm (the owner, 2026-12-16) for the target's holes, 3.9 mm above the notches' floors",
    ),
    Param(
        "agraffeBearingRound", "Agraffe: its holes' bearing edges, rounded", 0.3, 0.15, 0.5, "mm", "designed",
        "design; the owner's target (2026-12-16) for where it's rounded",
        "where each bore meets its countersinks, the edge the wire rides over: eased so it can't cut the wire; "
        "no source gives a radius. From 0.15 mm (a smaller round's facets would be slivers against the bore's "
        "16, for the FEM's triangles) to 0.5 (it and the rim's round stay inside the countersink's slant)",
    ),
    Param(
        "agraffeRimRound", "Agraffe: its countersinks' rims, rounded", 0.3, 0.25, 0.4, "mm", "designed",
        "design; the owner's target (2026-12-16) for where it's rounded",
        "where each countersink meets its flat, eased as a deburred edge. From 0.25 mm (a smaller round's "
        "facets would be slivers) to 0.4 (its rim keeps room inside the hole's cell on the flat), for the "
        "FEM's triangles",
    ),
    Param(
        "agraffeArchRise", "Agraffe: its arched top's rise", 0.65, 0.4, 0.9, "mm", "designed",
        "the owner's target (2026-12-16): its crown 0.65 mm above the flats' tops",
        "the crown above where the top meets the flats, along the string; a cylinder's arc across the "
        "keyboard. Up to 0.9 mm: a steeper arch's last facets make slivers on the sides, for the FEM's triangles",
    ),
    Param(
        "counterBearingAt", "Counter-bearing, in front of the agraffe", 40, 20, 70, "mm", "designed",
        f"{PIO}, pp. 452, 498",
        "under the understring felt, between the agraffe and the tuning pin, where Igrec places it",
    ),
    Param(
        "counterBearingHeight", "String above the plate at the counter-bearing", 8, 5, 15, "mm", "designed",
        f"{PIO}, pp. 439, 452",
        "level with the agraffe's hole and above the coil: the wire climbs to it from the pin (as Igrec "
        "describes), then bears on the hole's top; about 1 mm above the agraffe's height it would bear on the "
        "bottom. Raised with the agraffe (2026-12-16), so the wire's turn there stays about 1.5°",
    ),
    Param("feltFrom", "Understring felt, from", 15, 5, 35, "mm", "sourced", POSTER, "in front of the agraffe"),
    Param("feltTo", "Understring felt, to", 60, 40, 75, "mm", "sourced", POSTER, "in front of the agraffe"),
    Param(
        "damperAt", "Damper, behind the agraffe", 115, 95, 200, "mm", "designed", POSTER,
        "clear of the hammer's head at the default strike point (79 mm, plus half its 30 mm; it doesn't follow "
        "the strikePoint slider), inside the photographed "
        "50-170 mm",
    ),
    Param(
        "damperLength", "Damper felt's length", 25, 10, 40, "mm", "designed", "estimate",
        "along the string; the wedge felt is 9.5 mm wide across the strings (Renner)",
    ),
    Param(
        "bridgePinSpacing", "Bridge pins, front to back", 20, 10, 30, "mm", "sourced", POSTER, "Steinway D, C4"
    ),
    Param("bridgeWidth", "Bridge width", 38, 25, 45, "mm", "sourced", f"{PIO}, p. 36", "a usual width"),
    Param(
        "sideBearing", "Side bearing at the bridge pins", 13.0, 0.0, 20.0, "deg", "designed",
        f"{PATENT_DAIN}; {PTG_SEATING}; {PIANO_WORLD}",
        "each string's turn at each of its two pins; the accounts give 8-15° and none is measured, so the middle "
        "of them (13°, also a rebuilder's jig's), a design",
    ),
    Param(
        "bridgeHeight", "Bridge height", 35, 25, 45, "mm", "designed",
        "J. Ege, treble bridges 3-4 cm high (see the shopping list)",
        "the middle of the usual treble range; the hitch pin's height follows from it and the downbearing",
    ),
    Param(
        "downbearing", "Downbearing (composite)", 1.0, 0.0, 2.5, "deg", "sourced",
        f"{PIO}, pp. 48-49, 418; {PTG_DOWNBEARING}",
        "front plus rear bend at the bridge; 0.5° in the tenor to 1.5° in the treble, about 1° on average",
    ),
    Param(
        "strikePoint", "Strike point, behind the agraffe", 79, 50, 120, "mm", "sourced", RT425,
        "app. A (Steinway D, C4): 1/8.3 of the speaking length, inside Igrec's 1/8-1/15 for the middle "
        f"({PIO}, p. 73)",
    ),
    Param(
        "blowDistance", "Blow distance, the hammer at rest", 47.6, 40, 55, "mm", "sourced",
        "Steinway & Sons, Technical Reference Guide: Grand Regulation (search excerpt only, 2026-12-13): "
        f"1 7/8 in on the C and D, 1 3/4 in on smaller Steinways; {PIO}, pp. 170-172 (Table 6)",
        "from the crown to the string's underside, 45-48 mm in grands (Igrec; Kawai's manual gives 46 mm); "
        "Steinway's 1 7/8 in since step 1.5a",
    ),
    Param(
        "hammerDistance", "Hammer, out along the shank", 131.5, 115, 150, "mm", "sourced",
        f"{PIO}, pp. 170-172 (Table 6)",
        "the flange's centre pin to the head's axis (the molding's middle)",
    ),
    Param(
        "bore", "Hammer bore, crown to the shank", 54, 46, 57, "mm", "sourced", f"{RENNER_CAT}, p. 21",
        "Hamburg-style hammers for the Steinway C and D: 46-55 mm in the treble set, so near its top at C4",
    ),
    Param(
        "shankThickness", "Hammer shank, square", 12.7, 8, 16, "mm", "designed", OWNER,
        "1/2 inch square, edges rounded over; soft maple",
    ),
    Param(
        "headLength", "Hammer head, length", 54, 51, 80, "mm", "designed", OWNER,
        "rear face to the end's tip, so the bore comes out at the sourced 54 mm with the shank's centre 9.5 mm "
        "above the rear face (trimmed from 2 1/2 inches to bring the head and felt near the sources' 8.3-8.7 g)",
    ),
    Param(
        "headThickness", "Hammer head, thickness along the string", 9.5, 8, 16, "mm", "designed", OWNER,
        "3/8 inch (trimmed from 1/2 inch for the mass); its striking end is a half-round of half this",
    ),
    Param(
        "feltThickness", "Hammer felt, thickness", 9.5, 7, 15, "mm", "designed", OWNER,
        "3/8 inch, before it's wrapped; with the head's half-round end it gives the crown a 14.2 mm radius, "
        "blunter than the about 11 mm of commercial hammers",
    ),
    Param(
        "feltLength", "Hammer felt, length before the wrap", 42, 30, 90, "mm", "designed", OWNER,
        "along the felt's middle: round the end, then about 6 mm down both sides of the head (trimmed from "
        "2 1/2 inches for the mass)",
    ),
    Param(
        "rearLength", "Rear segment, to the hitch pin", 130, 50, 300, "mm", "designed", POSTER,
        "the rear bridge pin to the hitch pin: about 180 mm on a Steinway D (a tuned duplex), 110-170 mm on a "
        "Bösendorfer 290, about 100 mm on a Yamaha S7 (muted); muted here, so between them",
    ),
]  # fmt: skip

# The plate anchor's drawn height (section.ANCHORS: the key bed's 651.6 mm plus the plate's 211.5),
# from the floor: the flat top of the plate along the string's front, in the drawing. validate.py
# checks the two agree.
PLATE_Y = 863.1
AGRAFFE_X = 409.9  # mm: where the string leaves the agraffe, as the prototype drew it (estimate)

# Values not worth a slider. All in mm.
TUNING_PIN = 7.10  # diameter: size 2/0, American originals (Igrec p. 525)
TUNING_PIN_UP = 20.0  # how far the pin stands above the plate (estimate: room for the tuning hammer)
TUNING_PIN_LENGTH = 64.0  # Igrec p. 421
TUNING_PIN_TILT = 5.0  # degrees back, away from the strings (Igrec p. 452)
UNISON = 4.6  # between middle C's three strings at the bridge: its 13.9 mm share split evenly (design;
# the Steinway D poster reads about 4.7 mm there)
STRINGS = (-UNISON, 0.0, UNISON)  # the three strings' places across at the bridge, z; the middle one is the section's
# Between the holes of the agraffe: the poster reads about 3 mm, and the owner's photo of a three-hole agraffe
# 3.0 mm (±0.3). So the unison narrows from the bridge to the agraffe.
AGRAFFE_SPACING = 3.0
HOLES = (-AGRAFFE_SPACING, 0.0, AGRAFFE_SPACING)  # the three holes' places across, z
# The tuning pins: a lattice of four rows (PIN_ROWS), which repeats every four notes across the keyboard. Each
# string leaves its pin's treble side (Chang, Fundamentals of Piano Practice, ch. 2.5), so a string can't pass the
# pin of the string on its treble side, which must stand farther from the agraffe. So through the pin field the
# strings run in lanes, in groups of four (one per row, nearest row first), each group as wide as four strings'
# share (4 x 13.9 / 3 mm): its lanes close together, and a wide gap (LANE_GAP) before the next group, whose
# nearest pin stands there. Pins stay 18.5 mm apart at least (Conklin, US 4,920,847: as close as about 19 mm),
# and every string at least 0.5 mm clear of every other pin's coil (pin_field). The four rows span the Steinway
# D's 65 mm (the poster: middle C's pins 90-155 mm in front of the agraffe), round frontLength. All a design
# (see the step's research, docs/research/string-supports.md).
PIN_ROWS = 4
PIN_APART = 18.0  # mm: the closest two tuning pins' centres may be, a little under Conklin's "about 19 mm"
ROW_SPAN = 65.0  # from the nearest row to the farthest, along the string (Steinway D poster)
LANE_GAP = 12.8  # between groups of lanes: room for a pin (7.1 mm), its coil and its own string, with room either side
LANE_SHIFT = -2.1  # the lanes' place across against the holes: with LANE_GAP, the smallest fan (2.7° at most) that
# keeps every string 0.5 mm or more clear of every other string's coil
CYCLE_NOTE = 1  # middle C's place in the four-note cycle: the one whose three pins span all 65 mm, as on the poster
TENSION = 741.0  # N, middle C on a Steinway D (RT-425); only for the report's bearing force
BRIDGE_PIN = 2.44  # No. 8, the tenor (Igrec p. 477)
BRIDGE_PIN_LENGTH = 25.0  # European pins of about this diameter are 24-25 mm long (Igrec p. 525)
BRIDGE_PIN_UP = 4.0  # above the cap: technicians give 3-4 mm (PTG, "Bridge pin height"; Yun's shop notes)
BRIDGE_PIN_LEAN = 7.5  # degrees away from the bridge's middle: Igrec's 5-10° (p. 477); sideways 20-30° in 3D
HITCH_PIN = 3.0  # diameter (measured on the Steinway D poster)
FELT = 3.0  # the understring felt's thickness (estimate)
REAR_FELT = 30.0  # the rear felt's length along the string, woven through it mid-segment (design)
RIDGE = 24.0  # the counter-bearing rib's width at the plate, a rounded hump the felt lies over (estimate)
WEB_BEFORE = 40.0  # the plate's hitch-pin rail starts this far in front of the hitch pin (design)
WEB_AFTER = 40.0  # and ends this far behind it (design)
DAMPER_FELT_UP = 8.0  # the damper felt's height above the string (estimate)
# The hammer, the owner's design (2026-12-11): a soft-maple shank, square with rounded edges, with a
# bridle-joint yoke on the centre pin at one end and a tenon glued into a mortise in the head at the
# other, pinned across; the head a rectangular block of soft maple, its edges rounded over, its
# striking end a half-round; the felt a strip wrapped round that end in a U and glued on.
EDGE_ROUND = 1.6  # every edge of the head and shank rounded over (1/16 inch; estimate)
YOKE_END = 9.5  # the shank's yoke end, beyond the centre pin (3/8 inch; estimate)
CROSS_PIN = 1.6  # the steel pin across the tenon, its diameter (1/16 inch; estimate)
# The head's width and the densities give the head and felt's mass (in the report):
MAPLE_DENSITY = 0.60  # g/cm³, red (soft) maple at 12% moisture: SG 0.54 x 1.12 (USDA Wood Handbook, Table 5-3a)
FELT_DENSITY = 1.0  # g/cm³, hammer felt as pressed in a hammer (Stulov and Kartofelev)
# For the 3D step (the section is cut through the middle, so these don't show in it yet, save the width's
# part in the mass):
HEAD_WIDTH = 12.0  # the head across the strings: concert hammers are up to 12 mm (PIO p. 73), and the soft
# pedal needs no more, so the shifted head clears the next note's left string too (shift.py)
SHANK_WIDTH = 12.7  # the shank across the strings: the owner's square shank, 1/2 inch (shankThickness's default)
MORTISE_WIDTH = 4.8  # across the head (3/16 inch); its length, along the head, is the shank's thickness
# The knuckle's radius: Igrec's model's 10.5 mm across (PIO Table 6; 10-11 mm "work in most actions", p. 313).
KNUCKLE = 10.5 / 2
# The knuckle distance, measured straight from the centre pin to the knuckle's core, as Igrec measures it
# (PIO Table 6: 16.0 mm in his model; 15-19 mm on WNG's shanks, and Steinway's moved from about 15.5 to
# 17 mm, Hamburg in the 1970s and New York in 1984, pp. 312-313). 18.5 mm, a design (step 1.5c): where the
# prototype's knuckle stood (16 mm along the shank, 9.35 below its axis), which gives Igrec's shank stage at rest
# (the hammer turning 5.8 times the wippen, his 5.78) with the rigid regulation's lower leverage; his 16 or
# Steinway's 17 would need the capstan further from the wippen still (docs/research/keys.md, K12).
KNUCKLE_DISTANCE = 18.5
KNUCKLE_DOWN = 3.0  # how far its centre sits below the shank's underside (estimate)
# The knuckle distance is held as the shank's thickness changes, so a thicker shank brings the core nearer the
# pin along it (17.1 mm along at 8 mm, 14.9 at 16), as a shank of another size would be glued to the same spec.


def knuckle_at(shank: float) -> tuple[float, float]:
    """The knuckle's core in the hammer's (u, n) about the centre pin: KNUCKLE_DOWN under the shank's
    underside, and KNUCKLE_DISTANCE from the pin in a straight line."""
    n = shank / 2 + KNUCKLE_DOWN
    return math.sqrt(KNUCKLE_DISTANCE**2 - n**2), -n


FLANGE_FRONT = 20.0  # the hammer flange reaches this far in front of its centre pin (as the prototype drew it)
FLANGE_HALF = 7.7  # and this far above and below it
# The pinblock (step 1.3b): 7 plies of hard maple crossed at 45-90° (Steinway's Hexagrip), 39.2 mm thick
# as the prototype drew it, within the 35-41 mm of sold blanks (the 41.3 mm WNG blank planed to fit), its
# top under the plate's web and its front behind the plate's flange.
PLATE_FRONT = 231.7  # the plate's front face, where the prototype drew the pinblock's (design)
FLANGE = 8.0  # the plate's flange down the pinblock's front face: thick (design)
FLANGE_DOWN = 12.0  # and how far it reaches down it (design)
PINBLOCK_FRONT, PINBLOCK_Y, PINBLOCK_TOP = PLATE_FRONT + FLANGE, 812.0, 851.2
PLIES = 7
WEB_REAR = 463.3  # the plate's front web's rear face, as the prototype drew it
PLATE_CLEAR = 2.0  # between the plate and pinblock and the hammer's flange and shank (design)


# The parts drawn here, as the prototype named them: (name, also called, system, what it does).
NAMES: dict[str, tuple[str, str, str, str]] = {
    "80": ("Bridge", "", "strings", "Hardwood rail glued to the soundboard; carries string vibration into it."),
    "80A": (
        "Bridge cap", "", "strings",
        "Solid maple strip on top of the bridge that the strings bear on; holds the bridge pins.",
    ),
    "73": (
        "Plate", "", "strings", "The cast-iron frame that takes the strings' combined tension (around 20 tons)."
    ),
    "71": ("Pinblock", "Wrest plank", "strings", "Laminated hardwood block that grips the tuning pins."),
    "77": ("Hitch pin", "", "strings", "Pin in the plate that anchors the back end of the string."),
    "62": (
        "String", "", "strings", "Steel music wire, stretched from the hitch pin over the bridge to the tuning pin."
    ),
    "62A": (
        "Understring felt", "", "strings",
        "Felt under the strings between the tuning pins and the agraffe that mutes the front segment.",
    ),
    "63": ("Agraffe", "", "strings", "Brass stud that sets the string's front speaking point and height."),
    "64": ("Tuning pin", "", "strings", "Steel pin in the pinblock that the string winds around; turned to tune."),
    "79": (
        "Bridge pin", "", "strings",
        "Pins in the bridge that hold each string in place and pass its vibration to the bridge.",
    ),
    "44": ("Hammer shank flange", "", "action", "Hinge that holds each hammer shank to the hammer rail."),
    "46": ("Hammer shank", "", "action", "Wooden stick joining the hammer head to its flange."),
    "47": (
        "Knuckle", "", "action", "Leather-covered roller under the shank; the jack and repetition lever push on it."
    ),
    "48": (
        "Hammer head", "", "action",
        "Soft-maple block, half-round at its striking end, glued and pinned onto the shank's tenon; carries the felt.",
    ),
    "48A": (
        "Hammer felt", "", "action", "Felt strip wrapped round the head's end in a U and glued on; strikes the strings."
    ),
}  # fmt: skip


def defaults() -> dict[str, float]:
    """Each parameter at its default."""
    return {p.key: float(p.value) for p in PARAMS}


@dataclass(frozen=True)
class Geometry:
    """Where the string path's points fall, in the section's axes (mm), with the plate at PLATE_Y.

    Points are on the middle string's centre line, in middle C's plane: T at its tuning pin (the
    pin's axis where it meets the plate, at the coil's height; the pin field is in `lane`), C at
    the counter-bearing, A at the agraffe, F and R at the front and rear bridge pins, H at the hitch
    pin. plate_hitch: the plate's top under the hitch pin; cap: the bridge's top; soundboard: the
    soundboard's top under the bridge's middle.
    """

    T: Point
    C: Point
    A: Point
    F: Point
    R: Point
    H: Point
    r: float
    plate_hitch: float
    cap: float
    soundboard: float
    pivot: Point  # the hammer flange's centre pin
    swing: float  # the hammer's turn from rest up to the string, in degrees
    slope: float  # the speaking length's slope, in radians (up towards the tail)

    def hammer(self, u: float, n: float) -> Point:
        """A point of the hammer at rest, given where it is at the strike: u along the string (towards the
        tail) and n square to it (up), from the flange's centre pin."""
        t = math.radians(self.swing)
        u, n = u * math.cos(t) + n * math.sin(t), -u * math.sin(t) + n * math.cos(t)
        c, s = math.cos(self.slope), math.sin(self.slope)
        return (self.pivot[0] + u * c - n * s, self.pivot[1] + u * s + n * c)

    @property
    def turn(self) -> float:
        """The wire's turn at the agraffe in radians: positive when it bends down onto the hole's top."""
        (xC, yC), (xA, yA), (xF, yF) = self.C, self.A, self.F
        return math.atan2(yA - yC, xA - xC) - math.atan2(yF - yA, xF - xA)

    @property
    def hole_slope(self) -> float:
        """The agraffe hole's axis, in radians (up towards the tail): halfway between the wire's two
        directions, so the wire bears on the hole's edge at the middle and clears it at both faces."""
        (xC, yC), (xA, yA), (xF, yF) = self.C, self.A, self.F
        return (math.atan2(yA - yC, xA - xC) + math.atan2(yF - yA, xF - xA)) / 2

    @property
    def hole_y(self) -> float:
        """The agraffe hole's centre height at A: the wire touches its top (or its bottom, if it turns up)."""
        gap = (AGRAFFE_HOLE / 2 - self.r) * (-1 if self.turn >= 0 else 1)
        return self.A[1] + gap

    def front_y(self, x: float) -> float:
        """The string's centre height between the tuning pin and the agraffe."""
        (x0, y0), (x1, y1) = (self.T, self.C) if x <= self.C[0] else (self.C, self.A)
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

    def speaking_y(self, x: float) -> float:
        """The string's centre height along the speaking length."""
        return self.A[1] + (self.F[1] - self.A[1]) * (x - self.A[0]) / (self.F[0] - self.A[0])

    def rear_y(self, x: float) -> float:
        """The string's centre height between the rear bridge pin and the hitch pin."""
        return self.R[1] + (self.H[1] - self.R[1]) * (x - self.R[0]) / (self.H[0] - self.R[0])


def soundboard_top(x: float) -> float:
    """The soundboard's top at x."""
    return soundboard.top(x)


def bridge_x(v: dict[str, float]) -> float:
    """The bridge's middle along middle C's string: halfway between its front and rear pins."""
    return AGRAFFE_X + v["speakingLength"] + v["bridgePinSpacing"] / 2


@dataclass(frozen=True)
class SideBearing:
    """Where a string's two bridge pins stand across the keyboard, and how it runs between them, as
    offsets (mm, towards the treble) from the string's line along its speaking length. The string
    passes the front pin on its treble side and the rear pin on its bass side, turning towards each
    pin by the side-bearing angle: so between them it runs towards the bass, and behind the bridge it
    runs parallel to its speaking length again, offset to the bass."""

    front: float  # the front pin's centre
    rear: float  # the rear pin's centre
    leave: Point  # where the string leaves the front pin's side, (x past the pin, z)
    reach: Point  # where it reaches the rear pin's side, (x before the pin, z)
    after: float  # the string behind the bridge


def side_bearing(v: dict[str, float]) -> SideBearing:
    """The side bearing's offsets: each pin a wire's radius plus a pin's radius (rho) from the string's
    centre line where it touches, and the straight run between them tangent to both."""
    t = math.radians(v["sideBearing"])
    rho = v["wireDiameter"] / 2 + BRIDGE_PIN / 2
    front = -rho
    rear = front + 2 * rho / math.cos(t) - v["bridgePinSpacing"] * math.tan(t)
    leave = (rho * math.sin(t), front + rho * math.cos(t))
    reach = (-rho * math.sin(t), rear - rho * math.cos(t))
    return SideBearing(front, rear, leave, reach, rear - rho)


@dataclass(frozen=True)
class Lane:
    """Where a string runs through the pin field: its tuning pin's distance in front of the agraffe, along
    the string (mm), and the string's place across (z) where it leaves the pin's coil."""

    front: float
    z: float


def lane(s: int, front: float) -> Lane:
    """String s's lane (0, 1 and 2 are middle C's bass, middle and treble strings; the others its
    neighbours', three to a note), with the pin field's middle front mm in front of the agraffe."""
    group = PIN_ROWS * NOTE_SHARE / 3
    close = (group - LANE_GAP) / (PIN_ROWS - 1)
    g, row = divmod(s + 3 * CYCLE_NOTE, PIN_ROWS)
    z = g * group + row * close + LANE_SHIFT - CYCLE_NOTE * NOTE_SHARE
    return Lane(front - ROW_SPAN / 2 + row * ROW_SPAN / (PIN_ROWS - 1), z)


def hole(s: int) -> float:
    """String s's place across at the agraffe (z): its note's share from middle C's, and its hole's."""
    n, k = divmod(s, 3)
    return n * NOTE_SHARE + HOLES[k]


def pin_z(s: int, front: float, wire: float) -> float:
    """String s's tuning pin's centre across (z): its string leaves the pin's treble side."""
    return lane(s, front).z - TUNING_PIN / 2 - wire / 2


def fan(s: int, front: float) -> float:
    """String s's sideways angle in plan from its pin to its agraffe hole, in degrees: positive when it
    leaves its pin to the treble of its hole."""
    ln = lane(s, front)
    return math.degrees(math.atan2(ln.z - hole(s), ln.front))


def pin_field(v: dict[str, float], notes: int = 8) -> tuple[float, float]:
    """The pin field's tightest places, notes either side of middle C: the least clearance in plan between a
    string and any tuning pin's coil but its own (the pin wrapped in a wire's thickness), and the least
    distance between two pins' centres (mm). The pins' tilt back (5°, 0.4 mm at the coil) and where a string
    leaves its coil as it fans (0.2 mm) are left out."""
    front, wire = v["frontLength"], v["wireDiameter"]
    ss = range(-3 * notes, 3 * notes + 3)
    lanes = {s: lane(s, front) for s in ss}
    pins = {s: (lanes[s].front, pin_z(s, front, wire)) for s in ss}
    clear = apart = math.inf
    for p, (xp, zp) in pins.items():
        for s, ln in lanes.items():
            if s == p:
                continue
            for i in range(21):  # round the coil's near and far sides, where the string passes
                t = -1 + i / 10
                x = xp + t * (TUNING_PIN / 2 + wire)
                if 0 <= x <= ln.front:
                    z = hole(s) + (ln.z - hole(s)) * x / ln.front
                    coil = TUNING_PIN / 2 + wire
                    clear = min(clear, abs(zp - z) - coil * math.sqrt(1 - t * t) - wire / 2)
        apart = min([apart, *(math.dist(pins[p], q) for s, q in pins.items() if s > p)])
    return clear, apart


def unison_at(v: dict[str, float], d: float) -> float:
    """The unison's spacing d mm behind the agraffe, along the speaking length: AGRAFFE_SPACING at the
    agraffe, widening straight to UNISON at the front bridge pin."""
    return AGRAFFE_SPACING + (UNISON - AGRAFFE_SPACING) * d / v["speakingLength"]


def geometry(v: dict[str, float]) -> Geometry:
    """The string path's points, from the parameters."""
    r = v["wireDiameter"] / 2
    A = (AGRAFFE_X, PLATE_Y + v["agraffeHeight"])
    T = (AGRAFFE_X - lane(1, v["frontLength"]).front, PLATE_Y + v["coilHeight"])
    C = (AGRAFFE_X - v["counterBearingAt"], PLATE_Y + v["counterBearingHeight"])
    xF = AGRAFFE_X + v["speakingLength"]
    xR = xF + v["bridgePinSpacing"]
    soundboard = soundboard_top((xF + xR) / 2)
    cap = soundboard + v["bridgeHeight"]
    yB = cap + r  # the string rests on the cap
    # The front segment arrives at the bridge at angle a1 (up towards the tail when positive); the
    # rear leaves bent down by the composite downbearing.
    a1 = math.atan2(yB - A[1], v["speakingLength"])
    a2 = a1 - math.radians(v["downbearing"])
    xH = xR + v["rearLength"]
    yH = yB + math.tan(a2) * v["rearLength"]
    # The hammer: at the strike its head stands square to the string, its crown on the string's
    # underside, so the flange's centre pin is hammerDistance back along the string and bore below it.
    # At rest it has turned down about the pin until the crown is blowDistance below the string.
    D, B = v["hammerDistance"], v["bore"]
    xS = A[0] + v["strikePoint"]
    yS = A[1] + math.tan(a1) * v["strikePoint"] - r / math.cos(a1)
    c, s = math.cos(a1), math.sin(a1)
    pivot = (xS - D * c + B * s, yS - D * s - B * c)
    reach = math.hypot(D, B)
    if not 0 < v["blowDistance"] < B + reach:
        raise ValueError("the hammer can't reach that blow distance")
    swing = math.degrees(math.acos((B - v["blowDistance"]) / reach) - math.atan2(D, B))
    return Geometry(T, C, A, (xF, yB), (xR, yB), (xH, yH), r, yH - r, cap, soundboard, pivot, swing, a1)


def strings_3d(v: dict[str, float]) -> tuple[tuple[Vec3, Vec3, Vec3, Vec3], ...]:
    """Middle C's three strings in 3D (x, y, z), bass first, from their coils to the front bridge pin: where
    each leaves its tuning pin's coil (on the pin's treble side, in its lane), crosses the counter-bearing,
    bears in its agraffe hole, and reaches the front bridge pin's line. In plan each runs straight from its
    coil to its hole (the counter-bearing's felt is flat across), then on to its place at the bridge."""
    g = geometry(v)
    tilt = math.tan(math.radians(TUNING_PIN_TILT))
    out = []
    for k in range(3):
        ln = lane(k, v["frontLength"])
        x_coil = AGRAFFE_X - ln.front - tilt * (g.T[1] - PLATE_Y)  # the pin leans back, so its coil is in front
        z_c = HOLES[k] + (ln.z - HOLES[k]) * (g.A[0] - g.C[0]) / (g.A[0] - x_coil)
        out.append(((x_coil, g.T[1], ln.z), (*g.C, z_c), (*g.A, HOLES[k]), (*g.F, STRINGS[k])))
    return tuple(out)


def hole_in_plan(path: tuple[Vec3, Vec3, Vec3, Vec3]) -> tuple[float, float]:
    """A string's agraffe hole in plan: its place across, and its axis's angle (radians), halfway between
    the wire's directions in plan before and after it, as in the section (Geometry.hole_slope)."""
    _, (xc, _, zc), (xa, _, za), (xf, _, zf) = path
    return za, (math.atan2(za - zc, xa - xc) + math.atan2(zf - za, xf - xa)) / 2


COIL_TURNS = 3  # the coil round the tuning pin: about three turns (estimate)


def coil(x: float, z: float, y: float, wire: float) -> Plan:
    """A string's coil round its tuning pin, whose axis is at (x, z) at the coil's height y: a ring a wire
    thick round the pin, COIL_TURNS wires high, drawn solid (the pin fills it)."""
    rad, n = TUNING_PIN / 2 + wire, 24
    ring = tuple((x + rad * math.cos(2 * math.pi * i / n), z + rad * math.sin(2 * math.pi * i / n)) for i in range(n))
    return Plan(ring, y - COIL_TURNS * wire / 2, y + COIL_TURNS * wire / 2, "steel")


def tilted_pin(x: float, y: float, up: float, down: float, width: float, tilt: float) -> Poly:
    """A pin through (x, y) on its axis, standing up above it and down below, its top leaning
    back (towards the keys) by tilt degrees."""
    ax, ay = -math.sin(math.radians(tilt)), math.cos(math.radians(tilt))  # along the axis, upwards
    nx, ny = ay * width / 2, -ax * width / 2  # across it
    top, bottom = (x + ax * up, y + ay * up), (x - ax * down, y - ay * down)
    return Poly(
        ((bottom[0] - nx, bottom[1] - ny), (bottom[0] + nx, bottom[1] + ny), (top[0] + nx, top[1] + ny),
         (top[0] - nx, top[1] - ny)),
        "steel",
    )  # fmt: skip


def hump(x: float, centre: float, w: float, h: float) -> float:
    """A smooth rib's height at x: h at the centre, falling to 0 (with no step or kink) w/2 either side."""
    d = abs(x - centre)
    return h * (1 + math.cos(math.pi * d / (w / 2))) / 2 if d < w / 2 else 0.0


def samples(x0: float, x1: float, keep: tuple[float, ...] = (), step: float = 1.0) -> list[float]:
    """Points from x0 to x1 about step apart, plus any in keep that fall between them."""
    n = max(1, math.ceil((x1 - x0) / step))
    return sorted({x0 + (x1 - x0) * i / n for i in range(n + 1)} | {k for k in keep if x0 < k < x1})


def band(f: Callable[[float], float], xs: list[float], below: float, above: float, m: str) -> Poly:
    """A strip following the string through the points xs (its ends and any bend between them),
    from below to above its centre line, as f gives it."""
    return Poly((*((x, f(x) - below) for x in xs), *((x, f(x) + above) for x in reversed(xs))), m)


def like(part_id: str, shapes: tuple[Shape, ...], src: str, note: str, parent: str = "") -> Part:
    """A part the prototype drew, drawn from parameters now: the same number, names and system."""
    name, aka, system, desc = NAMES[part_id]
    return Part(part_id, name, aka, system, "plate", desc, shapes, src, note, parent)


def arc(cx: float, cy: float, r: float, a0: float, a1: float, n: int = 12) -> list[Point]:
    """Points along a circle's arc from angle a0 to a1 (degrees, anticlockwise from +u)."""
    return [
        (
            cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
        )
        for i in range(n + 1)
    ]


@dataclass(frozen=True)
class HammerProfile:
    """The hammer head's and felt's sizes along its axis, at the strike, in n above the shank's axis."""

    radius: float  # the head's half-round end
    felt: float  # the felt's thickness
    centre: float  # the half-round's centre
    rear: float  # the head's rear face
    leg: float  # how far the felt runs down each side of the head, below the half-round's centre


def hammer_profile(v: dict[str, float]) -> HammerProfile:
    """The head and felt, placed so the crown (the felt's top) is the bore above the shank's axis."""
    R, F, S = v["headThickness"] / 2, v["feltThickness"], v["shankThickness"]
    centre = v["bore"] - F - R
    rear = centre + R - v["headLength"]
    leg = (v["feltLength"] - math.pi * (R + F / 2)) / 2  # the felt's middle is the length it was cut to
    if leg < 0:
        raise ValueError("the hammer felt is too short to wrap round the head's end")
    if centre - leg < rear:
        raise ValueError("the hammer felt runs past the head's rear face")
    if not rear + S / 2 <= 0 <= centre - S / 2:
        raise ValueError("the hammer shank doesn't fit in the head's straight part")
    return HammerProfile(R, F, centre, rear, leg)


def frame_at(v: dict[str, float]) -> frame.FrameAt:
    """Where the string path puts what the plate's rail, its strut and its bolts fit to (frame.py)."""
    g = geometry(v)
    xc, w = (g.F[0] + g.R[0]) / 2, v["bridgeWidth"]
    xH = g.H[0]
    return frame.FrameAt(
        plate_y=PLATE_Y,
        web_rear=WEB_REAR,
        bridge=(xc - w / 2, xc + w / 2),
        pins_top=g.cap + BRIDGE_PIN_UP,
        bridge_x=bridge_x(v),
        rail=(xH - WEB_BEFORE, xH + WEB_AFTER),
        hitch_x=xH,
        rail_top=g.plate_hitch,
        note_side=note_side(v),
    )


def soft_shift() -> float:
    """The soft pedal's shift (a regulation, set once, at the defaults): half a note's share less the unison's
    spacing where the hammer strikes, which centres the head between middle C's left string and C sharp's."""
    d = defaults()
    return NOTE_SHARE / 2 - unison_at(d, d["strikePoint"])


def note_side(v: dict[str, float]) -> float:
    """Middle C's treble side across the keyboard (z), which the plate's strut stands beyond: the soft pedal's
    hammer, shifted to centre it between middle C's left string and C sharp's where it strikes (shift.py), its
    note's share, or its tuning pins, whichever reaches furthest."""
    shifted = soft_shift() + HEAD_WIDTH / 2
    pins = max(pin_z(k, v["frontLength"], v["wireDiameter"]) for k in range(3)) + TUNING_PIN / 2
    return max(shifted, NOTE_SHARE / 2, pins)


def tuning_pin_end(v: dict[str, float]) -> float:
    """How far the tuning pin's lowest corner stands above the pinblock's bottom (it mustn't come through):
    its axis's end, less half its width where it tilts."""
    t = math.radians(TUNING_PIN_TILT)
    return PLATE_Y - (TUNING_PIN_LENGTH - TUNING_PIN_UP) * math.cos(t) - TUNING_PIN / 2 * math.sin(t) - PINBLOCK_Y


def parts(v: dict[str, float], swing: float | None = None) -> dict[str, Part]:
    """The string path's parts, by number, drawn from the parameters; the hammer at rest, or swung down
    from the strike by swing (degrees) where the action holds it."""
    g = geometry(v)
    gh = g if swing is None else replace(g, swing=swing)
    xA = g.A[0]
    xC, yC = g.C
    xF, xR, xH = g.F[0], g.R[0], g.H[0]
    r = g.r

    # Each string has its own pin, in the pin field's lattice (lane): the bass string's farthest from the agraffe.
    front, wire = v["frontLength"], v["wireDiameter"]
    pins = tuple(
        across(tilted_pin(AGRAFFE_X - lane(k, front).front, PLATE_Y, TUNING_PIN_UP, TUNING_PIN_LENGTH - TUNING_PIN_UP,
                          TUNING_PIN, TUNING_PIN_TILT), pin_z(k, front, wire) - TUNING_PIN / 2,
               pin_z(k, front, wire) + TUNING_PIN / 2)
        for k in range(3)
    )  # fmt: skip
    paths = strings_3d(v)

    # The counter-bearing: a rounded rib cast into the plate. The understring felt lies on the plate
    # and over the rib, and the string bears on the felt at the rib's crest.
    on_felt = v["feltFrom"] <= v["counterBearingAt"] <= v["feltTo"]
    rib_h = yC - r - (FELT if on_felt else 0.0) - PLATE_Y

    def plate_top(x: float) -> float:
        return PLATE_Y + hump(x, xC, RIDGE, rib_h)

    rib_x = samples(xC - RIDGE / 2, xC + RIDGE / 2, (xC,))
    rib = Poly(tuple((x, plate_top(x)) for x in rib_x), "iron")
    felt_x = samples(xA - v["feltTo"], xA - v["feltFrom"], (xC,))
    felt = Poly(
        (*((x, plate_top(x)) for x in felt_x), *((x, plate_top(x) + FELT) for x in reversed(felt_x))), "felt_red"
    )

    # The plate's nose behind the pinblock, where the agraffes stand, clears the hammer flange at rest
    # and the shank both at rest and at the strike.
    flange_x, flange_top = g.pivot[0] - FLANGE_FRONT, g.pivot[1] + FLANGE_HALF
    shank_top = max(
        pose.hammer(u, v["shankThickness"] / 2)[1]
        for pose in (g, replace(g, swing=0.0))
        for u in (-YOKE_END, v["hammerDistance"])
    )
    nose = max(flange_top, shank_top) + PLATE_CLEAR
    pinblock_end = flange_x - PLATE_CLEAR
    # The front web, over the pinblock, with its flange down the block's front face (chamfered on top).
    chamfer = 6.0
    plate_front = Poly(
        ((WEB_REAR, nose), (WEB_REAR, PLATE_Y), (PLATE_FRONT + chamfer, PLATE_Y), (PLATE_FRONT, PLATE_Y - chamfer),
         (PLATE_FRONT, PINBLOCK_TOP - FLANGE_DOWN), (PINBLOCK_FRONT, PINBLOCK_TOP - FLANGE_DOWN),
         (PINBLOCK_FRONT, PINBLOCK_TOP), (pinblock_end, PINBLOCK_TOP), (pinblock_end, nose)),
        "iron",
    )  # fmt: skip
    ply = (PINBLOCK_TOP - PINBLOCK_Y) / PLIES
    pinblock = tuple(
        Rect(PINBLOCK_FRONT, PINBLOCK_Y + i * ply, pinblock_end - PINBLOCK_FRONT, ply, "maple" if i % 2 else "maple_x")
        for i in range(PLIES)
    )
    # The hitch-pin rail, the tail flange, the strut and the bolts (frame.py).
    at = frame_at(v)
    fr = frame.frame(at)

    xc = (xF + xR) / 2
    w = v["bridgeWidth"]
    # Its cap is notched down past the pins, front and rear, where the string falls away from it.
    x_front, x_rear = xc - w / 2, xc + w / 2
    # A body of vertically laminated maple, standing on the soundboard, under a solid maple cap that holds
    # the pins.
    y_cap = g.cap - CAP
    bridge = Poly(
        ((x_front, soundboard_top(x_front)), (x_rear, soundboard_top(x_rear)), (x_rear, y_cap), (x_front, y_cap)),
        "maple_lam",
    )
    bridge_cap = Poly(
        ((x_front, y_cap), (x_rear, y_cap), (x_rear, min(g.cap, g.rear_y(x_rear) - r)), (xR, g.cap), (xF, g.cap),
         (x_front, min(g.cap, g.speaking_y(x_front) - r))),
        "maple",
    )  # fmt: skip
    # The bridge pins lean away from the bridge's middle: the front one towards the agraffe, the rear
    # one towards the hitch pin. Their axes cross the cap where the string's termination lies.
    # Across, each string runs between its two pins, turning round each by the side bearing (side_bearing);
    # the pins' sideways lean waits for a later step.
    sb = side_bearing(v)
    bridge_pins = tuple(
        across(tilted_pin(x, g.cap, BRIDGE_PIN_UP, BRIDGE_PIN_LENGTH - BRIDGE_PIN_UP, BRIDGE_PIN, lean),
               z + dz - BRIDGE_PIN / 2, z + dz + BRIDGE_PIN / 2)
        for z in STRINGS
        for x, lean, dz in ((xR, -BRIDGE_PIN_LEAN, sb.rear), (xF, BRIDGE_PIN_LEAN, sb.front))
    )  # fmt: skip
    # The string between the pins, in plan: straight from where it leaves the front pin to where it
    # reaches the rear one, carried on to the pins' centre lines so it meets the string either side.
    (u0, w0), (u1, w1) = sb.leave, sb.reach
    slope = (w1 - w0) / (xR + u1 - xF - u0)
    z_at_f, z_at_r = w0 - u0 * slope, w1 - u1 * slope
    half = r * math.hypot(1.0, slope)  # the wire's half-width across, measured along z
    yB = g.F[1]

    def between(z: float) -> Plan:
        return Plan(
            ((xF, z + z_at_f - half), (xR, z + z_at_r - half), (xR, z + z_at_r + half), (xF, z + z_at_f + half)),
            yB - r, yB + r, "steel",
        )  # fmt: skip

    # Each string: rods from its coil over the counter-bearing to its agraffe hole and on to the front bridge
    # pin; in plan round its bridge pins; then straight to its hitch pin.
    wires: list[Shape] = []
    for k, ((T, C, A, F), z) in enumerate(zip(paths, STRINGS, strict=True)):
        wires += [coil(T[0], pin_z(k, front, wire), T[1], wire)]
        wires += [Rod(p, q, wire, "steel") for p, q in ((T, C), (C, A), (A, F))]
        wires += [between(z), Line((g.R, g.H), v["wireDiameter"], "steel", z=(z + sb.after - r, z + sb.after + r))]

    x_rear_felt = (xR + xH) / 2
    rear_felt = band(g.rear_y, [x_rear_felt - REAR_FELT / 2, x_rear_felt + REAR_FELT / 2], r + 2.0, r + 2.0, "felt_red")

    # The hammer, drawn at the strike in (u, n) about the centre pin (the shank's axis is n = 0, the
    # head's axis u = D), then turned down to rest.
    hp = hammer_profile(v)
    D, R, S, E = v["hammerDistance"], hp.radius, v["shankThickness"], EDGE_ROUND

    def poly(pts: list[Point], m: str) -> Poly:
        return Poly(tuple(gh.hammer(u, n) for u, n in pts), m)

    head = poly(
        [
            *arc(D + R - E, hp.rear + E, E, -90, 0),
            *arc(D, hp.centre, R, 0, 180),
            *arc(D - R + E, hp.rear + E, E, 180, 270),
        ],
        "maple_soft",
    )
    hammer_felt = poly(
        [(D + R + hp.felt, hp.centre - hp.leg), *arc(D, hp.centre, R + hp.felt, 0, 180),
         (D - R - hp.felt, hp.centre - hp.leg), (D - R, hp.centre - hp.leg), *arc(D, hp.centre, R, 180, 0),
         (D + R, hp.centre - hp.leg)],
        "felt",
    )  # fmt: skip
    # The shank runs from its yoke end, past the centre pin, through the head's mortise to its far face.
    u0, u1 = -YOKE_END, D + R
    shank = poly(
        [*arc(u1 - E, -S / 2 + E, E, -90, 0), *arc(u1 - E, S / 2 - E, E, 0, 90), *arc(u0 + E, S / 2 - E, E, 90, 180),
         *arc(u0 + E, -S / 2 + E, E, 180, 270)],
        "maple_soft",
    )  # fmt: skip
    cross_pin = Circle(*gh.hammer(D, 0.0), CROSS_PIN / 2, "steel")
    kx, ky = gh.hammer(*knuckle_at(S))
    px, py = g.pivot

    return across_keyboard(
        {
            "44": like(
                "44",
                (Rect(px - FLANGE_FRONT, py - FLANGE_HALF, 28.5, 2 * FLANGE_HALF, "maple", 1.8),),
                "estimate",
                "The prototype's flange, moved to the centre pin the hammer swings on.",
            ),
            "46": like(
                "46",
                (shank,),
                "design",
                "The owner's design: square, soft maple, a bridle-joint yoke on the centre pin and a tenon glued and "
                f"pinned into the head. Its length follows the hammerDistance parameter ({PIO}, pp. 170-172, Table 6).",
            ),
            "47": like(
                "47",
                (Circle(kx, ky, KNUCKLE, "leather"),),
                "design",
                f"Its core {KNUCKLE_DISTANCE:g} mm from the centre pin in a straight line, a design within "
                f"the 15-19 mm of WNG's shanks (Igrec's model 16.0, Steinway's 17 since 1984: {PIO}, "
                f"Table 6 and pp. 312-313), where it gives Igrec's shank stage at rest; {2 * KNUCKLE:g} mm "
                "across (Table 6). How far it hangs below the shank is an estimate.",
                "46",
            ),
            "48": like(
                "48",
                (head, cross_pin),
                "design",
                "The owner's design, drawn at rest, swung down from the strike, where it stands square to the string. "
                "The section is cut through its middle; its width and the mortise are kept for the 3D step.",
                "46",
            ),
            "48A": like(
                "48A",
                (hammer_felt,),
                "design",
                "The owner's design: one felt, no underfelt, wrapped in a U round the head's end.",
                "46",
            ),
            "73": like(
                "73",
                (plate_front, fr.rail, fr.tail),
                "design",
                "In middle C's plane, three pieces open over the soundboard between them, tied by the strut beside "
                "it: the front web over the pinblock, its flange down the block's front; the hitch-pin rail, its "
                f"top where the string path puts the hitch pin, a rib under it; and the tail flange on its dowel. "
                f"Designed to fit (no source gives a plate's section), {frame.CLEAR:g} mm above the drawn soundboard: "
                f"the retrofit guide's {frame.MIN_CLEAR:g} mm ({frame.WNG_PLATE}) and room for the crown. The "
                "web's thickness over the block and its nose behind it are the prototype's. Its outline and mass "
                "(160-180 kg for a concert plate) wait for the rim's shape.",
            ),
            "71": like(
                "71",
                pinblock,
                f"{HEXAGRIP} (plies)",
                f"{PLIES} plies of hard maple, drawn alternately; {PINBLOCK_TOP - PINBLOCK_Y:.1f} mm thick, a design "
                f"(the prototype's), within the 35-41 mm of sold blanks ({WNG_PINBLOCK}: 41.3 mm). Fitted to the "
                "plate's web and its flange "
                f"({HESS_PINBLOCK}); it ends {PLATE_CLEAR:g} mm in front of the hammer's flange (a design).",
            ),
            "73B": Part(
                "73B",
                "Counter-bearing",
                "",
                "strings",
                "plate",
                "Raised ridge of the plate between the agraffe and the tuning pins that the string bears on, "
                "through the understring felt.",
                (rib,),
                "design",
                f"Its place and height are designs (see the counterBearing parameters), within {PIO}, pp. 452, 498.",
            ),
            "80": like(
                "80",
                (bridge,),
                f"{PIO}, p. 36 (width); {STEINWAY_UK_BRIDGES} (laminated maple)",
                "Its height is a design (the bridgeHeight parameter); it stands on the soundboard. Vertically "
                "laminated hard maple, as Steinway's; the treble bridge's narrower base is not drawn.",
            ),
            "80A": like(
                "80A",
                (bridge_cap,),
                OVERS,
                f"Quarter-sawn hard maple, {CAP:g} mm thick so it holds the pins (a design; Overs gives at least 20 mm "
                "for a concert grand's new caps), notched where the string leaves it.",
            ),
            "77": like(
                "77",
                tuple(
                    Rect(
                        xH - HITCH_PIN / 2,
                        g.plate_hitch - 6.0,
                        HITCH_PIN,
                        10.5,
                        "steel",
                        z=(z + sb.after - HITCH_PIN / 2, z + sb.after + HITCH_PIN / 2),
                    )
                    for z in STRINGS
                ),
                POSTER,
                f"Diameter measured on the poster; the string seats on the plate ({PIO}, p. 229).",
            ),
            "62": like(
                "62",
                tuple(wires),
                f"{RT425} (length, wire); {PIO} (heights, downbearing)",
                "Its heights at the counter-bearing and the agraffe are designs; see the string path's parameters. "
                "In plan each runs from its own tuning pin to its own agraffe hole (the pin field's lattice), then "
                "widens from 3.0 mm at the agraffe to 4.6 mm at the bridge.",
            ),
            "62A": like(
                "62A",
                (felt,),
                POSTER,
                f"Its span is measured on the poster; its thickness ({FELT:g} mm) is an estimate.",
            ),
            "62B": Part(
                "62B",
                "Rear felt",
                "",
                "strings",
                "plate",
                "Felt woven through the strings behind the bridge to mute the rear segment.",
                (rear_felt,),
                "design",
                "Muted rear segment (the owner's choice); its size is an estimate.",
                across=(ONE_NOTE[0] + sb.after, ONE_NOTE[1] + sb.after),
            ),
            "63": like(
                "63",
                (agraffe_body(v, xA),),
                f"{PIO}, p. 439; Pianos Bolduc, Steinway agraffes, part 4053-S07 (measured photo); the owner's "
                "target (2026-12-16)",
                "One turned brass body, 14 mm across (the owner's form and target): its collar seated on the "
                "plate, its 1/4 in shank screwed 15 mm into it, and its head milled from it, two flats 2.74 mm "
                "apart with the cylinder for sides and a top arched along the string, 8 mm high, after the "
                "owner's target. Three holes 3.0 mm apart (the Steinway D poster and the owner's photo), 3.9 mm "
                "above the collar; each string bears on its hole's top; the hole's size, its countersinks and "
                "every round are designs (the agraffe... sliders), its axis halves the wire's turn in the "
                "section and in plan.",
            ),
            "64": like(
                "64",
                pins,
                f"{PIO}, pp. 421, 427, 452, 525",
                "Where they stand is the pin field's lattice (a design, docs/research/string-supports.md); how far"
                " they stand up is an estimate.",
            ),
            "79": like(
                "79",
                bridge_pins,
                f"{PIO}, pp. 477, 525 (No. 8); {POSTER} (spacing)",
                "Staggered across for the side bearing (the sideBearing parameter, a design). Drawn square, "
                "leaning only along the string; their sideways lean waits for a later step.",
            ),
        }
        | frame.parts(at)
    )


# Across the keyboard: the hammer as wide as its head, the agraffe as its head, middle C's felts and
# damper one note's share. The rest of the string path takes its system's slice (placement.py).
ACROSS = {
    "44": (-SHANK_WIDTH / 2, SHANK_WIDTH / 2), "46": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2),
    "47": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2), "48": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2),
    "48A": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2), "62A": ONE_NOTE,
}  # fmt: skip


def across_keyboard(parts: dict[str, Part]) -> dict[str, Part]:
    """The parts, given their bands across the keyboard (ACROSS)."""
    return {k: replace(p, across=ACROSS[k]) if k in ACROSS else p for k, p in parts.items()}


def hammer_mass(v: dict[str, float]) -> float:
    """The hammer head's and its felt's mass in grams (the shank's tenon counted as head), from the
    section's areas, the head's width and the densities."""
    hp = hammer_profile(v)
    r, length = hp.radius, v["headLength"]
    head = (length - r) * 2 * r + math.pi * r * r / 2
    felt = v["feltThickness"] * v["feltLength"]
    return (head * MAPLE_DENSITY + felt * FELT_DENSITY) * HEAD_WIDTH / 1000


def agraffe_rows(v: dict[str, float]) -> list[list[object]]:
    """Each string's tuning pin and its turns at the agraffe, as report rows: in plan (its fan from the pin, and
    on to its place at the bridge) and in 3D (with its turn down onto the hole's top), and the force."""
    rows: list[list[object]] = []
    for name, (_, C, A, F), k in zip(("Bass", "Middle", "Treble"), strings_3d(v), range(3), strict=True):
        before = [a - c for a, c in zip(A, C, strict=True)]
        after = [f - a for f, a in zip(F, A, strict=True)]
        sideways = math.atan2(after[2], after[0]) - math.atan2(before[2], before[0])
        cos = sum(p * q for p, q in zip(before, after, strict=True)) / math.hypot(*before) / math.hypot(*after)
        turn = math.acos(min(1.0, cos))
        front = v["frontLength"]
        rows += [
            [f"{name} string: its tuning pin, in front of the agraffe", lane(k, front).front, "mm"],
            [f"{name} string: its fan in plan, pin to agraffe (towards the bass: negative)", -fan(k, front), "°"],
            [f"{name} string: its turn in plan at the agraffe (to the treble: positive)", math.degrees(sideways), "°"],
            [f"{name} string: its whole turn at the agraffe (down and sideways)", math.degrees(turn), "°"],
            [
                f"{name} string: its force on its agraffe hole, at RT-425's tension",
                2 * TENSION * math.sin(turn / 2),
                "N",
            ],
        ]
    return rows


def agraffe_measured(v: dict[str, float]) -> agraffe.Measured | None:
    """What part 63's head measures from its landmarks on its applied mesh (agraffe.measure, model/bake.py),
    its wires the strings' paths; None if there's no applied mesh to measure (the bake was skipped)."""
    g, paths = geometry(v), strings_3d(v)
    applied = bake.surface(agraffe_body(v, AGRAFFE_X))
    return agraffe.measure(applied, [path[1:] for path in paths], g.r) if applied is not None else None


def agraffe_form(v: dict[str, float]) -> agraffe.Form:
    """The agraffe's rounds and arch, from their sliders."""
    return agraffe.Form(v["agraffeBearingRound"], v["agraffeRimRound"], v["agraffeArchRise"])


def agraffe_body(v: dict[str, float], x: float) -> Mesh:
    """Part 63, at x along the section, on the plate: its holes on the strings' paths, its rounds and arch."""
    g, paths = geometry(v), strings_3d(v)
    holes = tuple(hole_in_plan(path) for path in paths)
    return agraffe.body(x, PLATE_Y, g.hole_y, g.hole_slope, holes, g.turn >= 0, agraffe_form(v))


def agraffe_mesh_rows(v: dict[str, float]) -> list[list[object]]:
    """The agraffe head's measurements, as report rows (not a number where it can't be measured)."""
    m = agraffe_measured(v)
    if m is None:
        nan = math.nan
        m = agraffe.Measured((nan,), (nan, nan), (nan,), (nan,), (nan, nan), (nan,))
    return [
        ["Agraffe: its holes apart, at its line (smallest)", min(m.spacing), "mm"],
        ["Agraffe: its holes' axes in the section, measured (up towards the tail; middle hole)", m.slope[1], "°"],
        ["Agraffe: the wires' gap to their holes' bearing lines (smallest; negative: overlap)", min(m.bearing), "mm"],
        ["Agraffe: its outer holes' walls (thinnest)", min(m.walls), "mm"],
        ["Agraffe: its holes' bearing edges' radius, measured (smallest)", min(m.edges), "mm"],
    ]


def measured(v: dict[str, float]) -> list[list[object]]:
    """What the string path's parameters work out to, as [label, value, unit] rows."""
    g = geometry(v)
    hp = hammer_profile(v)
    sb = side_bearing(v)

    def angle(a: Point, b: Point) -> float:
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

    return [
        ["Wire, coil up to the counter-bearing", angle(g.T, g.C), "°"],
        ["Wire, counter-bearing down to the agraffe", -angle(g.C, g.A), "°"],
        ["Wire's turn down onto the agraffe hole's top (negative: its bottom)", math.degrees(g.turn), "°"],
        ["Wire's force on the agraffe hole, at RT-425's tension", TENSION * math.sin(abs(g.turn)), "N"],
        ["Agraffe hole's axis (up towards the tail)", math.degrees(g.hole_slope), "°"],
        *agraffe_rows(v),
        *agraffe_mesh_rows(v),
        ["Unison's spacing at the agraffe", AGRAFFE_SPACING, "mm"],
        ["Unison's spacing at the strike point", unison_at(v, v["strikePoint"]), "mm"],
        ["Unison's spacing at the front bridge pin", UNISON, "mm"],
        ["Pin field: the closest a string passes another string's coil", pin_field(v)[0], "mm"],
        ["Pin field: the closest two tuning pins' centres", pin_field(v)[1], "mm"],
        ["Speaking length's slope (up towards the tail)", angle(g.A, g.F), "°"],
        ["Rear segment's slope (up towards the tail)", angle(g.R, g.H), "°"],
        ["String above the soundboard at the bridge", g.F[1] - g.soundboard, "mm"],
        ["Side bearing: the string's turn at each bridge pin", v["sideBearing"], "°"],
        ["Side bearing: the rear pin across from the front (towards the treble)", sb.rear - sb.front, "mm"],
        ["Side bearing: the string behind the bridge, across from its speaking length", sb.after, "mm"],
        ["Plate at the hitch pin, below its front", PLATE_Y - g.plate_hitch, "mm"],
        ["String, tuning pin to hitch pin (along x)", g.H[0] - g.T[0], "mm"],
        ["Hammer's swing, from rest up to the string", g.swing, "°"],
        ["Hammer shank's length, yoke end to the head's far face", YOKE_END + v["hammerDistance"] + hp.radius, "mm"],
        ["Hammer shank's centre, above the head's rear face", -hp.rear, "mm"],
        ["Hammer felt's legs, down the head's sides", hp.leg, "mm"],
        ["Hammer crown's radius (the felt's outside)", hp.radius + hp.felt, "mm"],
        ["Hammer head and felt, mass", hammer_mass(v), "g"],
        ["Hammer's centre pin, behind the key slip's face (x)", g.pivot[0], "mm"],
        ["Hammer's centre pin, below the plate's front top", PLATE_Y - g.pivot[1], "mm"],
        ["Tuning pin's end, above the pinblock's bottom", tuning_pin_end(v), "mm"],
        *frame.measured(frame_at(v)),
    ]
