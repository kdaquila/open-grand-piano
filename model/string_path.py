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

from model import agraffe, frame, hammer_shape, plate, soundboard
from model.agraffe import AGRAFFE_HOLE
from model.placement import NOTE_SHARE, ONE_NOTE, SLICE
from model.section_types import Part
from model.shapes import Band, Circle, Point, Poly, Rect, Shape, Vec3

__all__ = ["AGRAFFE_X", "PARAMS", "PLATE_Y", "Geometry", "Param", "defaults", "geometry", "parts"]

Kind = Literal["sourced", "designed"]

# The citations the parameters use, by the short keys of docs/research/c4-shopping-list.md.
RT425 = "J. Chabassier, M. Duruflé, Physical parameters for piano modeling, INRIA RT-0425, 2012, app. A"
PIO = "M. Igrec, Pianos Inside Out, Inside Out Publishing, 2013"
POSTER = "Steinway Model D poster, yost.com/art/steinway (measured, read 2026-12-09)"
OWNER = "the owner's design, 2026-12-11"
OWNER_HAMMER = "the owner's design, 2026-12-22"
RENNER_CAT = "Renner USA, Master catalog 2026, rennerusa.com/renner-usa-master-catalog-2026.pdf (read 2026-12-10)"
RENNER_2025 = "Renner USA, Piano Action Parts & Tools Catalog, 2025"
RENNER_DIAGRAM = (
    "Renner USA, Selecting Replacement Hammers, grand hammer diagram, rennerusa.com/?p=290 (measured, read 2026-12-10)"
)
PATENT_DAIN = "R. J. Dain, US patent 7,807,906 B2, 2010, background (read 2026-12-13)"
PTG_SEATING = "Piano Technicians Guild forum, Seating strings (forum; search excerpt only, 2026-12-13)"
PIANO_WORLD = "Piano World forum, Treble bridge pin location (forum; search excerpt only, 2026-12-13)"
STEINWAY_UK_BRIDGES = "Steinway & Sons UK, What makes a Steinway different: bridges, steinway.co.uk (read 2026-12-13)"
OVERS = "R. Overs, 1998 lecture, overspianos.com.au/98lect.html (read 2026-12-13)"
HEXAGRIP = "Steinway & Sons, The Steinway Hexagrip pinblock, steinway.com (read 2026-12-13)"
WNG_PINBLOCK = "Wessell, Nickel & Gross, Single panel 7-ply pinblock, 1.625 in (read 2026-12-13)"
BOYCE_PINBLOCK = (
    "D. Boyce, The Owner's Guide to Piano Repair, wrestplank replacement, "
    "https://www.slideshare.net/slideshow/promo-15-wrestplank-replacement/12245098 (read 2026-12-13)"
)
CONKLIN_PIN = (
    "H. A. Conklin Jr., US patent 4,920,847, Tuning pin for pianos, 1990, background, on conventional pins, "
    "https://patents.google.com/patent/US4920847A/en (read 2026-12-23)"
)
LARUDEE_PIN = (
    "P. S. Larudee, US patent 6,114,615, Stepped tuning pin, on the standard pin, "
    "https://patents.google.com/patent/US6114615A/en (read 2026-12-23)"
)
JIS_PIANO = (
    "Japanese Industrial Standard JIS S 8507-1992, Piano, 5 (6), as transcribed at "
    "https://kikakurui.com/s/S8507-1992-01.html (read 2026-12-23)"
)
SHOP_PIN = (
    "COOPHYA piano tuning pins, a seller's listing, "
    "https://www.walmart.com/ip/COOPHYA-5Pcs-Plated-Silver-Piano-Tuning-Pins-Replace-Parts-Strong-Hardness-Easy-Use-"
    "Tools/21392967039 (the sizes marked on its picture, read 2026-12-23, the page itself not opened): one generic "
    "pin, 7 by 63.5 mm, a 1.2 mm hole, 5.81 and 5.86 mm across its two pairs of flats, where along them not said"
)
SHOP_NOSE = (
    "a seller's product picture of a tuning pin, https://m.media-amazon.com/images/W/"
    "BW_MEDIAX_AVIF_MEASUREMENT_1306696-T4/images/I/51Zr1nJkqML._AC_SL1000_.jpg (read 2026-12-23): marked 63 mm long, "
    "6.95 to 7.50 mm across; its nose scaled off the picture, about ±0.5 mm"
)
HESS_PINBLOCK = "J. N. Hess, Steinway D 411101: fitting pinblock, Hess Piano blog, 2012 (read 2026-12-13)"
PTG_DOWNBEARING = "Piano Technicians Guild forum, downbearing targets (read 2026-12-09)"
DAIN_PINS = "R. J. Dain, US patent 7,884,271, 2011, background (read 2026-12-14)"
CHUPP = "Chupp's Pianos, Piano bridge, chuppspianos.com/services/piano-bridge (read 2026-12-14)"
PTG_PIN_ANGLE = "Piano Technicians Guild forum, bridge pin angle, 2008 (forum; read 2026-12-14)"
TROY_D = "Troy University, Davis Theatre, Steinway & Sons concert grand Model D, technical details (read 2026-12-14)"
STEINWAY_BUSHING = (
    "Steinway & Sons, US patent 3,942,403, bushing for a piano action, 1976, "
    "patents.google.com/patent/US3942403A/en (read 2026-12-22)"
)
STANWOOD = (
    "D. C. Stanwood, US patent 5,125,309, adjustable friction grand piano action, 1992, "
    "patents.google.com/patent/US5125309 (read 2026-12-22)"
)
V_BAR = (
    "H. A. Conklin Jr., US patent 3,477,331, forward termination means for piano strings, 1969, column 2, "
    "patents.google.com/patent/US3477331A (read 2026-12-22)"
)
PTG_AGRAFFE = (
    "T. Wright, PTG forum, 2026-07-30, my.ptg.org/discussion/agraffe-reaming-tools-discovered (read 2026-12-22)"
)
WNG_PINS = "Wessell, Nickel & Gross, FAQ, store.wessellnickelandgross.com/a/faq (read 2026-12-22)"
YUN = "Yun's Piano Tuning & Repair, Bridge notching practice, 2024, and Bridge notching note, 2025 (read 2026-12-22)"


@dataclass(frozen=True)
class Param:
    """A parameter of the string path.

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
        "frontLength", "Front segment, to the tuning pins", 125, 121, 126, "mm", "designed", POSTER,
        "the middle of the pin field's six rows, 70 mm deep: middle C's own pins, in the nearer column, stand 90, 118 "
        "and 146 mm in front of the agraffe; 90-155 mm on a Steinway D (its three pins), 115-160 on a Bösendorfer "
        "290 and 105-145 on a Yamaha S7. From 121 mm: nearer, the nearest row has under 3 mm of the pinblock behind "
        "it (MIN_BY_PIN). To 126: farther, the farthest row's tops near 4 mm from the plate's front flange, where a "
        "tuning lever's socket must pass (a design) (#448)",
    ),
    Param(
        "coilHeight", "Coil above the plate", 5, 4, 10, "mm", "sourced", f"{PIO}, p. 427",
        "the restringing target, 4-6 mm: its middle; above the plate's raised flat under the pin field (BANK). From "
        "4 mm, the source's least: lower, the string would lie on the understring felt on the flat",
    ),
    Param(
        "agraffeHeight", "String above the plate at the agraffe", 8, 5, 12, "mm", "designed",
        f"{PIO}, p. 439; Pianos Bolduc, Steinway agraffes, part 4053-S07 (measured photo); the owner (2026-12-16)",
        "the owner's choice: the agraffe seats on its collar, which first put the hole's top 6.5-7.5 mm up; "
        "raised 1 mm (the owner, 2026-12-16) for the target's holes, 3.9 mm above the notches' floors",
    ),
    Param(
        "agraffeBearingRound", "Agraffe: its holes' bearing edges, rounded", 0.3, 0.15, 0.5, "mm", "designed",
        f"design; the owner's target (2026-12-16) for where it's rounded; {V_BAR}; {PTG_AGRAFFE}",
        "where each bore meets its countersinks, the edge the wire rides over: eased so it can't cut the wire. No "
        "source gives an agraffe's radius: a technician wants no sharp step there (forum), and a V-bar's edge, the "
        "treble's counterpart, is usually 0.8-2.4 mm, which the patent still calls rather sharp and prone to wear. So "
        "from 0.15 mm, half the default, a design: the solid builds down to 0.01, but that's a bare corner. To 0.5: it "
        "shares the countersink's slant with the rim's round, and with both at their most 0.05 mm of slant is left",
    ),
    Param(
        "agraffeRimRound", "Agraffe: its countersinks' rims, rounded", 0.3, 0.1, 0.4, "mm", "designed",
        "design; the owner's target (2026-12-16) for where it's rounded",
        "where each countersink meets its flat, eased as a deburred edge; no string bears on it. From 0.1 mm, a light "
        "deburring (a design: the solid builds down to 0.001). To 0.4: it shares the countersink's slant with the "
        "bearing edge's round, and with both at their most 0.05 mm of slant is left",
    ),
    Param(
        "agraffeArchRise", "Agraffe: its arched top's rise", 0.65, 0.2, 1.3, "mm", "designed",
        "the owner's target (2026-12-16): its crown 0.65 mm above the flats' tops",
        "the crown above where the top meets the flats, along the string; a cylinder's arc across the "
        "keyboard. From 0.2 mm, where the top still meets the flats 17° off square and reads as arched (a design: the "
        "solid builds at any rise over 0). To 1.3: at 1.37, half the head's thickness, the arch is a half circle, the "
        "edge where it meets the flats is gone, and it can rise no further",
    ),
    Param(
        "counterBearingAt", "Counter-bearing, in front of the agraffe", 40, 30, 60, "mm", "designed",
        f"{PIO}, pp. 452, 498",
        "the plate bank's rounded top edge (its round's centre), which the string bears on through the "
        "understring felt, between the agraffe and the tuning pin, where Igrec places it. From 30 mm: nearer, the "
        "bank's foot would reach the agraffe; to 60, where the felt still wraps the edge",
    ),
    Param(
        "feltFrom", "Understring felt, from", 15, 8, 35, "mm", "sourced", POSTER,
        "in front of the agraffe; at least 8 mm, so it ends 1 mm clear of the agraffe's 14 mm collar (#410)",
    ),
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
        "bridgePinSpacing", "Bridge pins, front to back", 20, 10, 24, "mm", "sourced", POSTER,
        "Steinway D, C4; the range was set where the unison's strings, swept by the side bearing, still passed "
        "beside the bridge's ribs with the side bearing to the bass (cell_across, BRIDGE_RIB)",
    ),
    Param("bridgeWidth", "Bridge width", 38, 35, 45, "mm", "sourced", f"{PIO}, p. 36",
          "a usual width, square to the bridge's line (BRIDGE_ANGLE to the strings); at least 35 mm, a range set "
          "when the bass front pin's hole, drifting across with its lean, came nearest the bridge's diagonal front"),
    Param(
        "sideBearing", "Side bearing at the bridge pins", 13.0, 6.0, 15.0, "deg", "designed",
        f"{PATENT_DAIN}; {PTG_SEATING}; {PIANO_WORLD}",
        "each string's turn at each of its two pins; the accounts give 8-15° and none is measured, so the middle "
        "of them (13°, also a rebuilder's jig's), a design; towards the treble, tuning pin to hitch pin, is the "
        "owner's decision from a photo (#461): no published statement of the direction was found; 6-15° keeps the "
        "unison's strings and its loaded pins' wood inside its cell on the bridge's top (cell_across)",
    ),
    Param(
        "bridgePinSideLean", "Bridge pins' sideways lean", 20.0, 15.0, 30.0, "deg", "designed",
        f"{PIO}, p. 477 (20-30°); {DAIN_PINS}; {CHUPP} (17°); {PTG_PIN_ANGLE} (15-20°)",
        "each pin's top leans over the string, towards the side it bears on (the front pin's to the bass, the "
        "rear's to the treble), seen square to the string; where Igrec's 20-30° and the technicians' 15-20° meet. "
        "Within 6.5° of halving the 13° wrap, not turned to halve it exactly",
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
        "strikePoint", "Strike point, behind the agraffe", 79, 75, 120, "mm", "sourced", RT425,
        "app. A (Steinway D, C4): 1/8.3 of the speaking length, inside Igrec's 1/8-1/15 for the middle "
        f"({PIO}, p. 73). From 75 mm: nearer, the hammer's flange pushes the pinblock's rear face to within 3 mm of "
        "the nearest tuning pin (MIN_BY_PIN, #448)",
    ),
    Param(
        "blowDistance", "Blow distance, the hammer at rest", 47.6, 40, 55, "mm", "sourced",
        "Steinway & Sons, Technical Reference Guide: Grand Regulation (search excerpt only, 2026-12-13): "
        f"1 7/8 in on the C and D, 1 3/4 in on smaller Steinways; {PIO}, pp. 170-172 (Table 6)",
        "from the crown to the string's underside, 45-48 mm in grands (Igrec; Kawai's manual gives 46 mm); "
        "Steinway's 1 7/8 in since step 1.5a",
    ),
    Param(
        "hammerDistance", "Hammer, out along the shank", 131.5, 115, 135, "mm", "sourced",
        f"{PIO}, pp. 170-172 (Table 6)",
        "the flange's centre pin to the head's axis (the molding's middle). To 135 mm: longer, the hammer's flange "
        "pushes the pinblock's rear face to within 3 mm of the nearest tuning pin (MIN_BY_PIN, #448)",
    ),
    Param(
        "bore", "Hammer bore, crown to the shank", 54, 52, 55.5, "mm", "sourced", f"{RENNER_CAT}, p. 21",
        "Hamburg-style hammers for the Steinway C and D: 46-55 mm in the treble set, so near its top at C4. From "
        "52 mm: shorter, the head's shoulder under the felt comes down onto the shank (#431)",
    ),
    Param(
        "shankThickness", "Hammer shank, thickness", 5.5, 5, 8, "mm", "designed", OWNER_HAMMER,
        "1/24 of the shank's 131.5 mm, the owner's ratio; the same all along it, and as wide as it's thick beyond the "
        "yoke. Soft maple. From 5 mm: thinner, the bushings' holes run into the yoke's rounded edges",
    ),
    Param(
        "headLength", "Hammer head, crown to tail", 75, 65, 85, "mm", "sourced", f"{RENNER_2025}, p. 21",
        "75 mm in the treble sets for the Steinway C and D, 85 mm in the bass. From 65 mm (a "
        "design): shorter, little tail is left under the shank for the backcheck",
    ),
    Param(
        "coreThickness", "Hammer head's wooden core, thickness in the felt", 5.5, 4.5, 7, "mm", "designed",
        OWNER_HAMMER, "the owner's, from about 1/11 of the core's length (65.5 mm, so 1/12); its end in the felt is a "
        "half-round of half this",
    ),
    Param(
        "feltWidth", "Hammer felt, its widest across the side view", 28, 22, 30, "mm", "designed", OWNER_HAMMER,
        "the owner's own profile (model/hammer_shape.py), its crown tightened, widened to about what "
        f"Renner's hammer 44 measures (scaled off the drawing in {RENNER_2025}, p. 20)",
    ),
    Param(
        "feltHeight", "Hammer felt, crown to its lower end", 41, 36, 43, "mm", "designed", OWNER_HAMMER,
        "the owner's own profile. To 43 mm: longer, the head's shoulder comes down onto the shank",
    ),
    Param(
        "rearLength", "Rear segment, to the hitch pin", 130, 110, 300, "mm", "designed", POSTER,
        "the rear bridge pin to the hitch pin: about 180 mm on a Steinway D (a tuned duplex), 110-170 mm on a "
        "Bösendorfer 290, about 100 mm on a Yamaha S7 (muted); muted here, so between them. From 110 mm: "
        "shorter, the rear felt no longer fits 0.5 mm clear of the bridge's diagonal top, which reaches furthest "
        "back at the felt's bass end, and the front-row strings' twists, at every bridgeWidth (#410, #408)",
    ),
]  # fmt: skip

# The plate anchor's drawn height (section.ANCHORS: the key bed's 651.6 mm plus the plate's 211.5),
# from the floor: the flat top of the plate along the string's front, in the drawing. validate.py
# checks the two agree.
PLATE_Y = 863.1
AGRAFFE_X = 409.9  # mm: where the string leaves the agraffe, as the prototype drew it (estimate)

# Values not worth a slider. All in mm.
TUNING_PIN = 7.10  # diameter: size 2/0, American originals (Igrec p. 525)
TUNING_PIN_LENGTH = 64.0  # Igrec p. 421
TUNING_PIN_TILT = 5.0  # degrees back, away from the strings (Igrec p. 452)
# The pin's shape (cad/tuning_pin.py). How far it stands above the plate isn't a number here: its eye is where the
# coil's end goes in, coilHeight and three turns up (wire_path.tuning_pins).
TUNING_PIN_FLATS = 16.0  # from its top down to where its four flats run out into the round, and to its eye's middle:
# flats about 0.63 in long, a hole at their lower end (CONKLIN_PIN), joining two of them where they start (LARUDEE_PIN)
TUNING_PIN_TAPER = 0.11  # how much narrower across its flats per mm towards the top (the owner's choice of look,
# 2026-12-23, by the strip of round pin left between two flats: 0.84 mm wide at the shoulder), inside JIS_PIANO's
# 10/100-14/100 (as we read a fraction its transcription scatters). It leaves 5.34 mm across the flats at the top and
# 5.57 at the shoulder; SHOP_PIN's 5.81 and 5.86 of 7 mm would be 5.89 and 5.94 here
TUNING_PIN_CROWN = 5.0  # the radius its top is domed to (design: the owner asked for a clearly domed top, 2026-12-23)
TUNING_PIN_SHOULDER = 1.4  # the round from the dome into its side, turned before the flats are cut (the owner's order,
# 2026-12-23; the size a design)
TUNING_PIN_NOSE = 5.5  # its lower end's cone, a lead-in for driving it: its length (design, guided by SHOP_NOSE's about
TUNING_PIN_TIP = 5.0  # 5-6 mm), and how wide it is where it would meet the end (design, about SHOP_NOSE's)
TUNING_PIN_TIP_ROUND = 1.2  # the round between the cone and the flat end, which stands on the hole's floor (design)
TUNING_PIN_EYE = 1.5  # the becket hole's diameter, square through the pin (about 0.06 in, CONKLIN_PIN)
TUNING_PIN_THREAD = 38.0  # the lower part that's threaded, nose included (about 1.5 in, CONKLIN_PIN; 30-35 mm,
# JIS_PIANO); a finish, not geometry: it's very shallow, and no source gives its pitch or depth
UNISON = 4.6  # between middle C's three strings at the bridge: its 13.9 mm share split evenly (design;
# the Steinway D poster reads about 4.7 mm there)
STRINGS = (-UNISON, 0.0, UNISON)  # the three strings' places across at the bridge, z; the middle one is the section's
# Between the holes of the agraffe: the poster reads about 3 mm, and the owner's photo of a three-hole agraffe
# 3.0 mm (±0.3). So the unison narrows from the bridge to the agraffe.
AGRAFFE_SPACING = 3.0
HOLES = (-AGRAFFE_SPACING, 0.0, AGRAFFE_SPACING)  # the three holes' places across, z
# The tuning pins: each note's three stand in one column, one behind the other (the owner's call, 2026-12-23, as on the
# Steinway D), the farthest from the agraffe the treble string's. Each string leaves its pin's treble side (Chang,
# Fundamentals of Piano Practice, ch. 2.5), so the column leans: each pin farther out stands PIN_LEAN to the treble, and
# its string runs down the treble side of the nearer pins without crossing any. Every other note's column stands half a
# pitch farther out, so across the keyboard the field is six staggered rows. On the poster (measured from the image,
# read 2026-12-23, scaled by the 13.9 mm note share, about ±1 mm): pins 28.0 mm apart in a column, 1.7 mm to the treble
# a pin, the next note's column half a pitch along (docs/research/string-supports.md, "The tuning pins and the fan").
PIN_PITCH = 28.0  # mm along the string between a column's pins (the poster's)
PIN_LEAN = 1.8  # mm to the treble from one pin of a column to the next one out (design, by the poster's 1.7): with
PIN_SHIFT = 0.6  # the column's place across, to the treble of its agraffe holes, where its strings leave it (design): a
# string passes the nearer pins' coils and the next note's by 0.65 mm at least, 0.34 at the 1.3 mm wire, and fans 1.2°
# at most
PIN_APART = 18.0  # mm: the closest two tuning pins' centres may be, a little under Conklin's "about 19 mm"
TENSION = 741.0  # N, middle C on a Steinway D (RT-425); only for the report's bearing force
BRIDGE_PIN = 2.44  # No. 8, the tenor (Igrec p. 477)
BRIDGE_PIN_LENGTH = 25.0  # European pins of about this diameter are 24-25 mm long (Igrec p. 525)
BRIDGE_PIN_UP = 4.0  # above the bridge's top: technicians give 3-4 mm (PTG, "Bridge pin height"; Yun's shop notes)
BRIDGE_PIN_LEAN = 7.5  # degrees away from the bridge's middle, seen in the section: Igrec's 5-10° (p. 477); the
# sideways lean, seen square to the string, is the bridgePinSideLean parameter
PIN_HOLE_PAST = 1.0  # each pin's hole is bored this far past the pin's end, flat bottomed (design)
# The bridge in plan: a parallelogram, its front and rear edges along the bridge's line, which crosses middle C's
# strings at BRIDGE_ANGLE (measured from an image: the Steinway D poster, yost.com/art/steinway, read 2026-12-22,
# the bridge's cells stepping about 27.7 px across and 48.8 px along per note round middle C, the bridge at about 28°
# to the spine and the strings at about 3°; ±3°). bridgeWidth is its width square to that line, so along middle C's
# string the bridge runs bridgeWidth / sin(BRIDGE_ANGLE) (90 mm at the defaults; the poster reads about
# 88 there).
BRIDGE_ANGLE = 25.0  # degrees, between the bridge's line and middle C's strings
# The bridge's top is notched in cells, one per unison (the owner's prototype, 2026-12-22, its structure; Igrec
# p. 41: "deep", with an "almost vertical edge at the bridge pins"; Chupp's Pianos' photos of a Steinway D's bridge,
# chuppspianos.com, read 2026-12-21). Each cell's notches are BRIDGE_SHARE across, square to its strings (the poster's
# note share at the bridge, about 16.8 mm round middle C; the 13.9 mm at
# the agraffes leaves no wood for the side bearing between neighbouring cells): its front notch in the front row, its
# rear notch in the rear row, BRIDGE_RIB to the treble of the front. Between its two pin rows the cell's top is a flat
# land at full height, the strings' rest, ending at each row's line of pin centres and spanning both rows across. Out
# from it, along the strings: a short steep facet NOTCH_FACET down to NOTCH_DEPTH, then a gentle slope NOTCH_SLOPE out
# to the bridge's diagonal edge, so cut along a string the top is a flat-topped roof. The land's edge is rounded
# NOTCH_ROUND (an exact cylinder). Each cell sits BRIDGE_SHARE / tan(BRIDGE_ANGLE) further along the strings than its
# treble neighbour (cell_step, 36.0 mm), a sawtooth along the bridge, each row's notches meeting at straight step
# walls, the ribs between the rows' lines (BRIDGE_RIB, below). Middle C's cell stands across (z) for the largest
# least margin of the wood beside its front treble pin's hole and its rear bass pin's (the sides the side bearing
# pushes them) and of its strings' wires inside its notches (cell_across).
BRIDGE_SHARE = 16.8  # mm across per note at the bridge (measured: the Steinway D poster, round middle C)
# The facet's depth below the land (design: the owner's prototype, 2.53 mm). One shop's notes give 2-2.5 mm, and 3 mm in
# the treble and 5 mm in the bass (YUN), neither naming the piano (#428).
NOTCH_DEPTH = 2.5
NOTCH_FACET = 37.0  # degrees below the land (design: the prototype, 36.6-37.5°)
NOTCH_SLOPE = 6.0  # degrees below the land, out to the bridge's edge (design: the prototype, 5.6-6.0°)
NOTCH_ROUND = 0.5  # the land's edge; no source gives a radius; it spares the FEM a sharp contact edge (design)
# The rear row of notches stands BRIDGE_RIB to the treble of the front row (the owner's drawing on #427,
# 2026-12-22), each row tiling the bridge at BRIDGE_SHARE with no gaps, so each land is BRIDGE_SHARE + BRIDGE_RIB
# across and two step walls run from each pair of cells' meeting: the front row's line from the front diagonal edge,
# the rear row's to the rear one. Where one cell's front notch lies beside its treble neighbour's rear notch, the
# stretch along the strings between the two cells' lands, the two lines run side by side and the strip between them
# is a rib of uncut wood at the land's height, joining the one land to the other; nowhere else (no rib out towards the
# bridge's diagonal edges, the owner on #427). There the two unisons' strings pass side by side (one's speaking length,
# the other's rear segment, swept round its staggered pins) and stand 2.5 mm from the rib each side at the defaults.
BRIDGE_RIB = 3.0  # mm across (the owner's number; their prototype's was 6)
# The bridge's line passes this far in front of the middle of middle C's land, square to the line (design, #461; 3.5 mm
# along the strings): through the middle itself its rear edge would stand 8.6 mm from the hitch plate, under
# plate.CLEAR, since the land follows the strings' step to the treble and carries the diagonal bridge nearer the plate.
BRIDGE_FORWARD = 1.5
HITCH_PIN = 3.0  # diameter (measured on the Steinway D poster)
# A forum figure, larger: one technician measured the original hitch pins on their project at 0.16 in (4.06 mm),
# replacements at 0.158 in (PTG forum, "hitch pin tightness", my.ptg.org/discussion/hitch-pin-tightness, read
# 2026-12-21; forum, one unnamed piano). At 4.06 mm, with the stagger and eye below and the twist, the eyes would
# clear by 1.06 mm at the defaults but by only 0.11 mm at the 1.3 mm wire, under EYE_CLEAR; a 17 mm stagger would
# keep 0.62 mm there (computed 2026-12-21, #409).
HITCH_PIN_UP = 4.5  # how far it stands above the plate's top (estimate: docs/research/frame-soundboard.md, P8)
HITCH_PIN_DEPTH = 6.0  # how far it's driven into the plate (design: inside its thickness, plate.HITCH_THICK)
# The pin's top: a flat striking face with its edge rounded (design, #409, 2026-12-21: the owner sees slightly domed
# tops in most photos of grands; the pin is driven in with a mallet or punch, so the flat takes the blow). The round
# leaves a flat 60% of the diameter across (1.8 mm of 3.0) and keeps the side a full cylinder to HITCH_PIN_UP less
# the round, well above the eye's wire (PIN_ABOVE_EYE).
HITCH_PIN_ROUND = 0.6
PIN_ABOVE_EYE = 1.0  # mm: the least the pin's full cylinder stands above its eye's wire, at the thickest (design)
# The two outer strings' hitch pins stand this much nearer the bridge than the middle one's, so the three ties (eye
# and twist) clear each other (design, #409): an eye round a 3 mm pin is 5 mm across, a twist 3 mm, and the strings
# 4.6 mm apart, so each string's twist must lie clear of the next row's loops, along the string. Real plates set
# their hitch pins in staggered rows. The rows alternate note by note across the keyboard, so a neighbour's outer
# string, beside one of ours, has its pin in the middle one's row. 8 mm (the owner's, for the FEM study) until the
# twist was modelled (the owner's call, 2026-12-21); 16 mm is the least whole millimetre, with the 8 mm eye, that
# keeps EYE_CLEAR at the 1.3 mm wire (0.51 mm with #411's twist).
HITCH_STAGGER = 16.0
# The eye: its loop wraps the pin's far side tight, its two legs meet the standing wire this far in front of the
# pin's centre, where the twist begins (design, #409; no source gives an eye's size). With the twist, a shorter eye
# needs less stagger (the stagger must be about EYE_LENGTH + 8 mm at the 1.3 mm wire): 8 mm, the legs closing at
# about 15° to the string at the defaults; 10 mm would need an 18 mm stagger.
EYE_LENGTH = 8.0
# The twist: the eye's tail wound round the standing wire, tight, from where the legs meet forward (the owner's
# call, 2026-12-21: modelled in CAD, cad/string.py; the FEM study's wire ends where it begins). Turns: a design
# within what technicians give: "typically 4 or 5 windings", more or less to clear neighbouring hitch pins, and
# "at least 3 or 4" for a tied string (Ed Howard, Olympic Piano Rebuilders, "Piano Restringing", a talk's notes for
# the Seattle PTG chapter, seattleptg.org/wp-content/uploads/2024/06/Restringing.pdf, 2024, read 2026-12-21); 3 neat
# coils (AA Piano Tuners UK, "Bechstein Refurb", aatuners.com/bechstein-refurb.html, read 2026-12-21; an upright's
# treble). Pitch and diameter: designs, as no source gives them: close-wound round a straight standing wire, each just
# over a touching wind's (one wire diameter a turn, three across), so the swept wire is a solid that doesn't touch
# itself (#411): at a pitch of one diameter a turn would cut into the next, as the turns lean 9°. At 1.3 mm wire the
# ties leave 0.51 mm to each other (EYE_CLEAR), so there's no room for looser ones.
TWIST_TURNS = 4
TWIST_PITCH = 1.035  # wire diameters per turn: 0.022 mm between turns at the defaults
TWIST_ACROSS = 3.05  # wire diameters: 0.025 mm between the tail and the standing wire at the defaults
EYE_CLEAR = 0.5  # mm: the least an eye or twist stands from its neighbours' eyes, twists and standing wires in plan
FELT = 3.0  # the understring felt's thickness (estimate)
# The rear felt (#410): a strip woven over and under the strings in their rear segment, alternating string by string,
# as stringing braid is woven "between the strings in the rear duplex section" (Schaff Piano Supply's cotton
# stringing braid, 5/8 or 3/4 in wide, Howard Piano Industries' listing, howardpianoindustries.com/cotton-piano-
# stringing-braid, read 2026-12-21; a seller's page, which gives no thickness and no pattern). Here felt, red.
REAR_FELT = 15.875  # its width along the string: 5/8 in, the braid's narrower width (sourced, above)
REAR_FELT_THICK = 1.5  # its thickness (estimate: no source gives one; under 3.3 mm, so it passes between wires)
# The plate's top along the string's front (the owner's reading of Igrec's cross-section of a Steinway M, PIO p. 23,
# 2026-12-21; #409): the agraffe stands on the low level (PLATE_Y); towards the tuning pins the plate rises in a
# sloped bank to a raised flat under the pin field, over the pinblock. The bank's top edge, rounded, is the
# counter-bearing: the understring felt lies over it, and the string bears on the felt where it wraps the edge
# (Igrec's "raised flange in ... the plate", PIO p. 498). Its sizes are designs (no source gives them): BANK lifts
# the string at the edge enough that it comes down into the agraffe and bears on its hole's top (a turn of about
# 6.4° at the defaults), BANK_SLOPE as steep as the figure draws it. The bank is one smooth S, as cast plates sweep
# (the owner's reading of photos of Steinway plates, 2026-12-21, #410: E. J. Buck Piano's Steinway B plate,
# ejbuckpiano.com/Charlie/Plate/Plate.html, and Chupp's Pianos' team photo, chuppspianos.com, both read
# 2026-12-21): a broad convex round at the top (BANK_ROUND, the counter-bearing the felt wraps), tangent into the
# face, and a concave fillet at its foot (BANK_FILLET) blending into the low level. Their sum is as large as the bank
# allows: at counterBearingAt's 30 mm the foot stays 0.86 mm clear of the agraffe's 14 mm collar; the fillet is
# larger than the felt is thick, so the felt's top over it (offset FELT) is still a concave arc.
BANK = 10.0  # the raised flat above the low level
BANK_SLOPE = 30.0  # degrees: the bank's face, falling towards the agraffe
BANK_ROUND = 8.0  # the bank's top edge's round, where the felt and the string bear: the counter-bearing
BANK_FILLET = 10.0  # the concave fillet where the bank's face meets the low level
PIN_PLATE = PLATE_Y + BANK  # the plate's top under the pin field, where the tuning pins stand
DAMPER_FELT_UP = 8.0  # the damper felt's height above the string (estimate)
# The hammer (the owner's design, 2026-12-22, replacing their square one of 2026-12-11): a straight, slender soft-maple
# shank whose front end widens, across the strings only, into a yoke on the centre pin; a shaped soft-maple core on its
# tenon, half-round at its end, pinned across; the felt round the core's upper part. Its curves are
# model/hammer_shape.py's. "Scaled": measured off RENNER_2025's drawings, so an estimate.
SHANK_ROUND = 1.0  # the shank's long edges rounded over (design: the bushings' holes stay clear of it)
CROSS_PIN = 1.6  # the steel pin across the tenon, its diameter (1/16 inch; estimate)
HEAD_THICK = 8.4  # the core where the shank goes through, and down to its tail (scaled, p. 20)
CORE_TIP_DOWN = 9.5  # its half-round end's top, below the crown: the felt's thickness there (the owner, 2026-12-22)
SHOULDER = (1.0, 7.0)  # where it widens, below the felt's end: two equal arcs, clear of the felt (design)
SHOULDER_CLEAR = 1.0  # the shoulder's end above the shank, at the least (design)
TAIL_CHAMFER = 1.0  # at the tail's front and rear corners (about; scaled, p. 20)
# The head's width and the densities give the head and felt's mass (in the report):
MAPLE_DENSITY = 0.60  # g/cm³, red (soft) maple at 12% moisture: SG 0.54 x 1.12 (USDA Wood Handbook, Table 5-3a)
FELT_DENSITY = 1.0  # g/cm³, hammer felt as pressed in a hammer (Stulov and Kartofelev)
HEAD_WIDTH = 12.0  # the head across the strings: concert hammers are up to 12 mm (PIO p. 73), and the soft
# pedal needs no more, so the shifted head clears the next note's left string too (shift.py)
YOKE_WIDTH = 12.7  # the shank's yoke across the strings (1/2 inch, the owner's)
YOKE_PAST = 6.0  # how far behind the knuckle's core it keeps that width (design)
NECK = 22.0  # and the length it then narrows over to the shank's own width, by two equal arcs (design; the drawings in
# RENNER_2025, p. 6, narrow in curves too)
# The hinge (#431): the shank is the fork and its flange the tongue between its arms. The centre pin is held fast in
# the tongue and turns in the bushings, one in each arm, which swing with the shank (STEINWAY_BUSHING, STANWOOD: both
# describe grand hammers so). No source found gives a wooden fork's widths, so these are designs. The arms' ends are
# half-round about the pin, as high as the shank (they replace a square end 9.5 mm past the pin, an estimate, whose
# corners swept 11 mm from it, towards the drop screw).
CENTRE_PIN = 1.27  # its diameter: No. 20, 0.050 in (WNG_PINS, whose own pins are for hard bushings, not cloth;
# STEINWAY_BUSHING's is 0.048 in, 1.22 mm). As long as the shank is wide, its ends flush with the arms' (design)
FORK_ARM = 3.2  # each arm's thickness across, and so its bushing's length (design; STEINWAY_BUSHING's plastic sleeve
# is 0.120 in, 3.05 mm, long)
FORK_SLOT = YOKE_WIDTH - 2 * FORK_ARM  # 6.3: between the arms
TONGUE_CLEAR = 0.4  # each side of the flange's tongue in the slot (design)
TONGUE = FORK_SLOT - 2 * TONGUE_CLEAR  # 5.5: the flange's tongue across, for part 44 (#433)
BUSHING = 2.5  # the cloth bushing's outside diameter, its hole's in the arm (design, near STEINWAY_BUSHING's 0.097 in,
# 2.46 mm, holes for a plastic sleeve); inside it is the pin's, so the cloth is 0.6 mm thick
SLOT_FLOOR = 8.7  # the slot's floor behind the centre pin: 5.2 mm past the tongue's round (design, #431, kept by #433;
# about 4 mm scaled off RENNER_2025, p. 6)
MIN_SLOT_WOOD = 1.0  # at least this much wood between the slot's floor and the strip's groove (design)
TENON_STEP = 0.25  # the round tenon's radius under half the shank's thickness: its shoulder (design)
# The knuckle: a round wooden core in a covering, hung from the shank by a flat strip that runs from the core's centre
# up through the covering and is glued into the shank (the owner, 2026-12-22, from RENNER_2025's drawings, pp. 6 and 8).
KNUCKLE = 10.0 / 2  # its covering's outside radius: 10 mm across (RENNER_2025, p. 24, which also sells 9.5 mm)
KNUCKLE_CORE = 5.8 / 2  # its core's radius (scaled)
STRIP_THICK = 1.9  # the strip along the shank (scaled)
STRIP_DEEP = 2.7  # and how far it reaches into the shank (scaled): 7.7 mm tall in all. All three are as wide as the
# yoke, so the strip's ends are flush with its sides (design)
# The knuckle distance, measured straight from the centre pin to the knuckle's core, as Igrec measures it
# (PIO Table 6: 16.0 mm in his model; 15-19 mm on WNG's shanks, and Steinway's moved from about 15.5 to
# 17 mm, Hamburg in the 1970s and New York in 1984, pp. 312-313; RENNER_2025, p. 8, sells 15.5, 16.2 and 17 mm).
# 17.75 mm, a design (#431): it keeps the core 16 mm out along the shank, as step 1.5c's 18.5 mm did under a thicker
# shank, and so Igrec's shank stage at rest (the hammer turning 5.8 times the wippen, his 5.78) with the rigid
# regulation's lower leverage (docs/research/keys.md, K12).
KNUCKLE_DISTANCE = 17.75
# It's held as the shank's thickness changes, so a thicker shank brings the core nearer the pin along it.


def knuckle_at(shank: float) -> tuple[float, float]:
    """The knuckle's core in the hammer's (u, n) about the centre pin: its covering's round touching the shank's
    underside, and KNUCKLE_DISTANCE from the pin in a straight line."""
    n = shank / 2 + KNUCKLE
    return math.sqrt(KNUCKLE_DISTANCE**2 - n**2), -n


def slot_floor() -> float:
    """How far behind the centre pin the shank's slot ends."""
    return SLOT_FLOOR


# The flange (part 44, #433), its screw (44B), its drop screw (45) and the rail under it (43): the foot lies on the
# rail and one screw goes down through both, as in RENNER_2025's drawings (pp. 6-11). Distances are from the centre pin.
FLANGE_FRONT = 20.0  # the rail's rear face, in front of it; the flange's foot goes on over the rail (the prototype's)
FLANGE_ROOM = 7.7  # the plate's nose stays PLATE_CLEAR over this height: the room for the flange and its drop screw
TONGUE_HALF = (
    3.5  # the tongue's half-round about the pin, and the flange's level top: 7 mm tall, a little over the shank's
)
# 5.5 (design; about 6.6 mm scaled, RENNER_2025, p. 6). 2.9 mm of wood round the pin
SHOULDER_GAP = 1.0  # the body's rear face, in front of the fork's half-round ends (design)
RAIL_WIDE = 14.0  # the rail along the string, its rear face FLANGE_FRONT in front of the pin; the foot covers it all
RAIL_BOTTOM = 17.0  # its underside below the pin, 1.2 mm over the let-off rail
RAIL_TOP = (
    6.5  # its top, the foot's seat, below the pin: the foot is 10 mm thick (design; about 8.2 mm scaled,
    # RENNER_2025, p. 6)
)
FLANGE_SCREW = 4.5  # its screw's diameter (RENNER_2025, p. 24: 4.5 by 17 mm); no thread drawn, the holes its own size
SCREW_HEAD, SCREW_HEAD_HIGH = 9.0, 2.5  # its flat head (design; about 9.4 by 3.3 mm scaled, p. 24), its top flush with
# the flange's in a recess, as on p. 6: standing proud it would meet the pinblock
SCREW_RECESS = 9.5  # the recess across (scaled, p. 6)
SCREW_SLOT = (1.2, 1.2)  # its slot, wide and deep (design)
SCREW_IN_RAIL = 2.0  # the wood left in the rail under its end (design): 16 mm under its head, 8.5 of it in the rail
DROP_SCREW_AT = 4.25  # the drop screw's axis, in front of the centre pin: down through the tongue's root (the owner's
# call, #433; about 4.2 mm scaled, RENNER_2025, p. 6, #913 001; 5 to 6 on p. 9's)
DROP_SCREW = 2.8  # the drop screw's diameter (about 2.7 mm scaled, p. 6): 1.35 mm of the tongue either side of it
RELIEF = 12.0  # from this far in front of the pin to the shoulder, the body's underside is up at the tongue's, so the
# drop screw comes out of the flange there (about 12 mm scaled, p. 6)
DROP_SCREW_UP = 2.0  # how far it stands above the body, for a screwdriver to reach (design)
DROP_SCREW_SLOT = (1.0, 1.0)  # its slot, wide and deep (design)
# The pinblock (step 1.3b): 7 plies of hard maple crossed at 45-90° (Steinway's Hexagrip), 37.6 mm thick
# (design: the 41.3 mm WNG blank planed to fit, within the 35-38 mm a forum calls common, from a search
# excerpt only), its
# top under the plate's web and its front behind the plate's flange.
# The pinblock rides up with the raised flat (#409), keeping its thickness and the plate's over it.
PINBLOCK_FRONT, PINBLOCK_TOP = plate.FRONT + plate.FLANGE, 851.2 + BANK
PINBLOCK = 37.6  # its thickness, where the hammer's flange leaves room (pinblock_bottom)
MIN_UNDER_PIN = 0.5  # mm of the pinblock under a tuning pin's hole, at the least (design)
MIN_BY_PIN = 3.0  # mm of the pinblock between a tuning pin's hole and its front or rear face, at the least (design)
PLIES = 7
PLATE_CLEAR = 2.0  # between the plate and pinblock and the hammer's flange and shank (design)


@dataclass(frozen=True)
class Flange:
    """Where the hammer's flange, its screw and its rail stand in the section, the plate as drawn (mm)."""

    pivot: Point  # the centre pin
    front: float  # the foot's and the rail's front face
    rail_rear: float  # the rail's rear face, where the foot ends and the body begins
    relief: float  # where the body's underside comes up to the tongue's
    shoulder: float  # the body's rear face, where the tongue begins
    top: float  # the foot's, the body's and the tongue's: one level
    seat: float  # the foot's and the body's underside: the rail's top
    under: float  # the relief's and the tongue's underside
    rail_bottom: float

    @property
    def screw_x(self) -> float:
        """The flange screw's axis: the middle of the rail."""
        return (self.front + self.rail_rear) / 2

    @property
    def under_head(self) -> float:
        return self.top - SCREW_HEAD_HIGH

    @property
    def screw_end(self) -> float:
        return self.rail_bottom + SCREW_IN_RAIL


def flange(v: dict[str, float]) -> Flange:
    """The flange at parameters v: every height from its centre pin, so it's the same flange wherever the pin is (its
    body's rear face alone follows the shank's thickness). The pinblock makes room for it (pinblock_bottom)."""
    px, py = geometry(v).pivot
    rear = px - FLANGE_FRONT
    return Flange((px, py), rear - RAIL_WIDE, rear, px - RELIEF, px - v["shankThickness"] / 2 - SHOULDER_GAP,
                  py + TONGUE_HALF, py - RAIL_TOP, py - TONGUE_HALF, py - RAIL_BOTTOM)  # fmt: skip


def pinblock_bottom(v: dict[str, float]) -> float:
    """The pinblock's underside: PINBLOCK below its top, or planed higher where the hammer's flange (which follows the
    strings, as the pinblock doesn't) needs it to keep PLATE_CLEAR over its level top. The wood left under and beside
    the tuning pins there is wire_path.pinblock_problems'."""
    return max(PINBLOCK_TOP - PINBLOCK, geometry(v).pivot[1] + TONGUE_HALF + PLATE_CLEAR)


def pinblock_rear(v: dict[str, float]) -> float:
    """The pinblock's rear face: PLATE_CLEAR in front of the body of the hammer's flange, or MIN_BLOCK_ROOM in front of
    where the web's level underside ends and slopes down with the bank, if that comes first. The bank slants across the
    plate (WEB_SLANT) and the block doesn't, so that's at the bass end, where the bank stands nearest the front."""
    level = max(x for x, y in web_section(bank(v)).pts if y == PINBLOCK_TOP)
    bass = level + plate.WEB_SLANT * plate.SPAN[0] - plate.MIN_BLOCK_ROOM
    return min(geometry(v).pivot[0] - FLANGE_FRONT - PLATE_CLEAR, bass)


# The parts drawn here, as the prototype named them: (name, also called, system, what it does).
NAMES: dict[str, tuple[str, str, str, str]] = {
    "80": (
        "Bridge", "", "strings",
        "Solid maple rail glued to the soundboard, its top notched where the strings bear on it; holds the bridge "
        "pins and carries string vibration into the board.",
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
    "44": (
        "Hammer shank flange", "", "action",
        "Hinge that holds each hammer shank to the hammer rail: a foot screwed down on the rail, and a tongue that "
        "grips the centre pin inside the shank's fork.",
    ),
    "44B": ("Hammer flange screw", "", "action", "Screw down through the flange's foot into the hammer rail."),
    "46": ("Hammer shank", "", "action", "Wooden stick joining the hammer head to its flange."),
    "44A": (
        "Hammer centre pin", "", "action",
        "Steel pin held fast in the flange's tongue; the shank swings on it.",
    ),
    "46A": (
        "Hammer shank bushing", "", "action",
        "Wool cloth lining the hole in each arm of the shank's fork, turning on the centre pin.",
    ),
    "48B": (
        "Hammer head pin", "", "action", "Steel pin across the head and the shank's tenon, holding them together.",
    ),
    "47A": ("Knuckle core", "", "action", "Round wooden heart of the knuckle; the jack pushes up under it."),
    "47B": (
        "Knuckle covering", "", "action",
        "Leather over felt, wrapped round the knuckle's core; the jack and repetition lever push on it.",
    ),
    "47C": (
        "Knuckle strip", "", "action",
        "Flat wooden strip from the knuckle's core up through its covering, glued into the shank.",
    ),
    "48": (
        "Hammer head", "", "action",
        "Shaped soft-maple core: thin and half-round at its end inside the felt, wider from the shank's tenon to "
        "its tail.",
    ),
    "48A": (
        "Hammer felt", "", "action",
        "Thick pear-shaped wool felt pressed and glued round the head's end; strikes the strings."
    ),
}  # fmt: skip


def defaults() -> dict[str, float]:
    """Each parameter at its default."""
    return {p.key: float(p.value) for p in PARAMS}


@dataclass(frozen=True)
class Geometry:
    """Where the string path's points fall, in the section's axes (mm), with the plate at PLATE_Y.

    Points are on the middle string's centre line, in middle C's plane: T at its tuning pin (the
    pin's axis where it meets the plate, at the coil's height; the pin field is in `pin_place`), C at
    the counter-bearing (the corner of the string's two straight lines either side of the bank's rounded edge,
    which it wraps through the felt: bank and bearing), A at the agraffe, F and R at the front and rear bridge
    pins, H where its line behind the bridge meets the hitch pin's axis (the wire turns down onto the plate in
    front of it, at the eye: model/wire_path.py). plate_hitch: the plate's top under the hitch pin; cap: the
    bridge's top; soundboard: the soundboard's top under the bridge's middle.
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
        """The wire's turn at the agraffe in radians: positive when it bends up, coming down from the counter-bearing
        and leaving along the speaking length less steeply, so its tension presses it up onto the hole's top."""
        (xC, yC), (xA, yA), (xF, yF) = self.C, self.A, self.F
        return math.atan2(yF - yA, xF - xA) - math.atan2(yA - yC, xA - xC)

    @property
    def hole_slope(self) -> float:
        """The agraffe hole's axis, in radians (up towards the tail): halfway between the wire's two
        directions, so the wire bears on the hole's edge at the middle and clears it at both faces."""
        (xC, yC), (xA, yA), (xF, yF) = self.C, self.A, self.F
        return (math.atan2(yA - yC, xA - xC) + math.atan2(yF - yA, xF - xA)) / 2

    @property
    def hole_y(self) -> float:
        """The agraffe hole's centre height at A: the wire touches its top (or its bottom, if it turns down)."""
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
    passes the front pin on its bass side and the rear pin on its treble side, turning towards each
    pin by the side-bearing angle: so between them it runs towards the treble, and behind the bridge it
    runs parallel to its speaking length again, offset to the treble (the owner's decision, #461)."""

    front: float  # the front pin's centre
    rear: float  # the rear pin's centre
    leave: Point  # where the string leaves the front pin's side, (x past the pin, z)
    reach: Point  # where it reaches the rear pin's side, (x before the pin, z)
    after: float  # the string behind the bridge


def pin_axis(v: dict[str, float], front: bool) -> Vec3:
    """A bridge pin's axis, a unit vector up it: its top leans away from the bridge's middle by BRIDGE_PIN_LEAN
    seen in the section (the front pin's towards the agraffe), and over the string by bridgePinSideLean seen
    square to it (the front pin's towards the bass, the rear's towards the treble)."""
    a, b = math.tan(math.radians(BRIDGE_PIN_LEAN)), math.tan(math.radians(v["bridgePinSideLean"]))
    d = (-a, 1.0, -b) if front else (a, 1.0, b)
    n = math.hypot(*d)
    return (d[0] / n, d[1] / n, d[2] / n)


def side_bearing(v: dict[str, float]) -> SideBearing:
    """The side bearing's offsets, at the wire's centre height. Where the wire touches a pin their axes stand
    a wire's radius plus a pin's radius (R) apart, so, seen in plan at that height, the wire's centre line is
    tangent to an ellipse round the pin's axis: R across the pin's lean, R / cos of its whole tilt along it (the
    leaning pin's wider section). Its support (how far it reaches along a normal n) is R·sqrt(1 + (n·h)²), h the
    axis's run in plan per unit up; along the string's square, R / cos(bridgePinSideLean). The two pins' ellipses
    are alike (their axes lean opposite ways), and the straight run between them is tangent to both."""
    t = math.radians(v["sideBearing"])
    big = v["wireDiameter"] / 2 + BRIDGE_PIN / 2
    ax, ay, az = pin_axis(v, front=True)
    hx, hz = ax / ay, az / ay

    def support(nx: float, nz: float) -> float:
        return big * math.sqrt(1 + (nx * hx + nz * hz) ** 2)

    def touch(nx: float, nz: float) -> Point:
        """Where the ellipse touches the line with normal n, from its centre: M·n / support(n)."""
        s, k = support(nx, nz), nx * hx + nz * hz
        return (big * big * (nx + k * hx) / s, big * big * (nz + k * hz) / s)

    nx, nz = math.sin(t), -math.cos(t)  # the run between the pins' normal, towards the bass
    front = support(0.0, -1.0)
    rear = front - 2 * support(nx, nz) / math.cos(t) + v["bridgePinSpacing"] * math.tan(t)
    dx, dz = touch(nx, nz)
    return SideBearing(front, rear, (dx, front + dz), (-dx, rear - dz), rear + support(0.0, 1.0))


@dataclass(frozen=True)
class BridgePin:
    """One of middle C's six bridge pins: its string (0 the bass), which end of the bridge, where its axis
    passes the wire's centre height (where the wire touches it, at side_bearing's offset), its axis, and where
    that axis crosses the bridge's top (the wire's radius lower)."""

    k: int
    end: Literal["front", "rear"]
    at: Vec3
    axis: Vec3
    cap: Vec3

    def on(self, s: float) -> Vec3:
        """The point s mm up its axis from where it crosses the bridge's top (negative: down into the bridge)."""
        (x, y, z), (dx, dy, dz) = self.cap, self.axis
        return (x + s * dx, y + s * dy, z + s * dz)


def bridge_pins(v: dict[str, float]) -> list[BridgePin]:
    """Middle C's bridge pins, string by string from the bass, each string's front pin then its rear one."""
    g, sb = geometry(v), side_bearing(v)
    out = []
    ends: tuple[tuple[Literal["front", "rear"], float, float], ...] = (("front", g.F[0], sb.front),
                                                                       ("rear", g.R[0], sb.rear))  # fmt: skip
    for k, z in enumerate(STRINGS):
        for end, x, dz in ends:
            d = pin_axis(v, end == "front")
            s = g.r / d[1]
            out.append(BridgePin(k, end, (x, g.F[1], z + dz), d, (x - s * d[0], g.cap, z + dz - s * d[2])))
    return out


def hole_above_base(v: dict[str, float]) -> float:
    """How far above the bridge's base (on the soundboard) the deepest of the bridge pins' holes reaches, at the
    least: the bridge's top less pin_depth, less the base's height where the hole is (the soundboard's crown)."""
    top = geometry(v).cap
    return min(top - pin_depth(v) - soundboard_top(p.cap[0]) for p in bridge_pins(v))


def pin_depth(v: dict[str, float]) -> float:
    """How far below the bridge's top a bridge pin's hole reaches at its lowest: its flat bottom's rim, the hole
    PIN_HOLE_PAST past the pin's end along the axis, tilted (every pin tilts alike)."""
    tilt = math.acos(pin_axis(v, True)[1])
    return (BRIDGE_PIN_LENGTH - BRIDGE_PIN_UP + PIN_HOLE_PAST) * math.cos(tilt) + BRIDGE_PIN / 2 * math.sin(tilt)


@dataclass(frozen=True)
class PinPlace:
    """Where a string leaves its tuning pin's coil: its pin's distance in front of the agraffe, along the string (mm),
    and the string's place across (z)."""

    front: float
    z: float


def pin_place(s: int, front: float) -> PinPlace:
    """String s's place at its tuning pin (0, 1 and 2 are middle C's bass, middle and treble strings; the others its
    neighbours', three to a note), with the pin field's middle front mm in front of the agraffe. Middle C's column is
    one of the nearer ones, its neighbours' half a pitch farther out."""
    n, k = divmod(s, 3)
    farther = PIN_PITCH / 2 if n % 2 else 0.0
    return PinPlace(front + (k - 1.25) * PIN_PITCH + farther, n * NOTE_SHARE + (k - 1) * PIN_LEAN + PIN_SHIFT)


def hole(s: int) -> float:
    """String s's place across at the agraffe (z): its note's share from middle C's, and its hole's."""
    n, k = divmod(s, 3)
    return n * NOTE_SHARE + HOLES[k]


def pin_z(s: int, front: float, wire: float) -> float:
    """String s's tuning pin's centre across (z): its string leaves the pin's treble side."""
    return pin_place(s, front).z - TUNING_PIN / 2 - wire / 2


def fan(s: int, front: float) -> float:
    """String s's sideways angle in plan from its pin to its agraffe hole, in degrees: positive when it
    leaves its pin to the treble of its hole."""
    p = pin_place(s, front)
    return math.degrees(math.atan2(p.z - hole(s), p.front))


def pin_field(v: dict[str, float], notes: int = 8) -> tuple[float, float]:
    """The pin field's tightest places, notes either side of middle C: the least clearance in plan between a
    string and any tuning pin's coil but its own (the pin wrapped in a wire's thickness), and the least
    distance between two pins' centres (mm). The pins' tilt back (5°, 0.4 mm at the coil) and where a string
    leaves its coil as it fans (0.2 mm) are left out."""
    front, wire = v["frontLength"], v["wireDiameter"]
    ss = range(-3 * notes, 3 * notes + 3)
    places = {s: pin_place(s, front) for s in ss}
    pins = {s: (places[s].front, pin_z(s, front, wire)) for s in ss}
    clear = apart = math.inf
    for p, (xp, zp) in pins.items():
        for s, own in places.items():
            if s == p:
                continue
            for i in range(21):  # round the coil's near and far sides, where the string passes
                t = -1 + i / 10
                x = xp + t * (TUNING_PIN / 2 + wire)
                if 0 <= x <= own.front:
                    z = hole(s) + (own.z - hole(s)) * x / own.front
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
    T = (AGRAFFE_X - pin_place(1, v["frontLength"]).front, PIN_PLATE + v["coilHeight"])
    C = bearing(v, T, A).corner
    xF = AGRAFFE_X + v["speakingLength"]
    xR = xF + v["bridgePinSpacing"]
    soundboard = soundboard_top((xF + xR) / 2)
    cap = soundboard + v["bridgeHeight"]
    yB = cap + r  # the string rests on the bridge's top
    # The front segment arrives at the bridge at angle a1 (up towards the tail when positive); the
    # rear leaves bent down by the composite downbearing.
    a1 = math.atan2(yB - A[1], v["speakingLength"])
    a2 = a1 - math.radians(v["downbearing"])
    xH = xR + v["rearLength"]
    yH = yB + math.tan(a2) * v["rearLength"]
    # The string's lowest part behind the bridge is its twist, whose end at the eye rests on the plate.
    plate_hitch = yH - math.tan(a2) * EYE_LENGTH - twist_radius(v)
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
    return Geometry(T, C, A, (xF, yB), (xR, yB), (xH, yH), r, plate_hitch, cap, soundboard, pivot, swing, a1)


def strings_3d(v: dict[str, float]) -> tuple[tuple[Vec3, Vec3, Vec3, Vec3], ...]:
    """Middle C's three strings in 3D (x, y, z), bass first, from their coils to the front bridge pin: where
    each leaves its tuning pin's coil (on the pin's treble side), crosses the counter-bearing,
    bears in its agraffe hole, and reaches the front bridge pin's line. In plan each runs straight from its
    coil to its hole (the counter-bearing's felt is flat across), then on to its place at the bridge."""
    g = geometry(v)
    tilt = math.tan(math.radians(TUNING_PIN_TILT))
    out = []
    for k in range(3):
        own = pin_place(k, v["frontLength"])
        x_coil = AGRAFFE_X - own.front - tilt * (g.T[1] - PIN_PLATE)  # the pin leans back, so its coil is in front
        z_c = HOLES[k] + (own.z - HOLES[k]) * (g.A[0] - g.C[0]) / (g.A[0] - x_coil)
        out.append(((x_coil, g.T[1], own.z), (*g.C, z_c), (*g.A, HOLES[k]), (*g.F, STRINGS[k])))
    return tuple(out)


def strings_behind(v: dict[str, float]) -> tuple[tuple[Vec3, Vec3, Vec3, Vec3], ...]:
    """Middle C's three strings on from their front bridge pins (strings_3d's last point), bass first: where each
    leaves its front pin and reaches its rear one (side_bearing, the run between them straight in plan at the
    wire's centre height), then its rear segment (rear_3d: its rear pin's line, and its hitch pin's axis, where it
    rests on the plate). Straight lines from corner to corner; the wire's bends and wraps are model/wire_path.py's."""
    g, sb = geometry(v), side_bearing(v)
    y = g.F[1]
    (lx, lz), (rx, rz) = sb.leave, sb.reach
    return tuple(((g.F[0] + lx, y, z + lz), (g.R[0] + rx, y, z + rz), *rear)
                 for z, rear in zip(STRINGS, rear_3d(v), strict=True))  # fmt: skip


def hole_in_plan(path: tuple[Vec3, Vec3, Vec3, Vec3]) -> tuple[float, float]:
    """A string's agraffe hole in plan: its place across, and its axis's angle (radians), halfway between
    the wire's directions in plan before and after it, as in the section (Geometry.hole_slope)."""
    _, (xc, _, zc), (xa, _, za), (xf, _, zf) = path
    return za, (math.atan2(za - zc, xa - xc) + math.atan2(zf - za, xf - xa)) / 2


@dataclass(frozen=True)
class HitchPin:
    """A string's hitch pin: its axis in plan (x along the string, z across) and the plate's top under it (y),
    where the string's eye and twist rest. It stands HITCH_PIN_UP above the plate and HITCH_PIN_DEPTH into it."""

    x: float
    z: float
    plate: float


def front_row(s: int) -> bool:
    """Whether string s's hitch pin stands in the front row, HITCH_STAGGER nearer the bridge (s as pin_place's: 0, 1 and
    2 middle C's, the others its neighbours', three to a note): a note's outer strings', and the rows alternate
    note by note, so a neighbour's outer string beside one of middle C's has its pin in the back row."""
    n, k = divmod(s, 3)
    return (k != 1) != (n % 2 == 1)


def hitch_pin(v: dict[str, float], s: int) -> HitchPin:
    """String s's hitch pin. Middle C's middle string's stands at g.H (rearLength behind its rear bridge pin), in
    the back row; each string's pin stands on its line behind the bridge (side_bearing's after). The plate's top,
    the hitch plate's, is level, so a front-row string's tie rests on it too, its rear segment shorter
    and steeper. The neighbours' pins stand where middle C's would (their own lengths aren't modelled)."""
    g, sb = geometry(v), side_bearing(v)
    n, k = divmod(s, 3)
    return HitchPin(g.H[0] - (HITCH_STAGGER if front_row(s) else 0.0), n * NOTE_SHARE + STRINGS[k] + sb.after,
                    g.plate_hitch)  # fmt: skip


def hitch_pins(v: dict[str, float]) -> tuple[HitchPin, ...]:
    """Middle C's three hitch pins, bass first."""
    return tuple(hitch_pin(v, k) for k in range(3))


def rear_line(v: dict[str, float], s: int) -> tuple[Vec3, Vec3]:
    """String s's rear segment (s as pin_place's: 0, 1 and 2 middle C's, -1 and 3 its neighbours'): its centre line
    from its rear bridge pin's line (x at the pin, on the bridge) to its hitch pin's axis, through its twist's end at
    the eye, where the twist rests on the plate.
    The neighbours' bridge pins stand where middle C's do (their own lengths aren't modelled)."""
    g, p, tip = geometry(v), hitch_pin(v, s), twist_tip(v, s)
    slope = (tip[1] - g.R[1]) / (tip[0] - g.R[0])
    return (g.R[0], g.R[1], p.z), (p.x, g.R[1] + slope * (p.x - g.R[0]), p.z)


def twist_radius(v: dict[str, float]) -> float:
    """The twist's radius (mm): the standing wire and the tail wound round it."""
    return TWIST_ACROSS * v["wireDiameter"] / 2


def twist_tip(v: dict[str, float], s: int) -> Vec3:
    """Where string s's standing wire leaves its twist for the eye (s as hitch_pin's), its centre: EYE_LENGTH in front
    of its pin, the twist round it resting on the plate."""
    p = hitch_pin(v, s)
    return p.x - EYE_LENGTH, p.plate + twist_radius(v), p.z


def rear_3d(v: dict[str, float]) -> tuple[tuple[Vec3, Vec3], ...]:
    """Each of middle C's strings' rear segment, bass first (rear_line)."""
    return tuple(rear_line(v, k) for k in range(3))


def rear_felt_at(v: dict[str, float]) -> float:
    """The rear felt's middle along the string (x): halfway along the strings' free run behind the bridge, from the
    bridge's rear edge where the strip's bass end crosses it (the bridge runs diagonally, BRIDGE_ANGLE to the strings,
    so it reaches furthest back there) to the front of the strings' twists (the front row's, the outer
    strings', HITCH_STAGGER nearer the bridge)."""
    z0 = ONE_NOTE[0] + side_bearing(v).after
    edge = bridge_ends(v)[1] - z0 / math.tan(math.radians(BRIDGE_ANGLE))
    ties = min(t.b[0] - t.rb for t in (twist(v, k) for k in range(3)))
    return (edge + ties) / 2


def downbearings(v: dict[str, float]) -> tuple[float, ...]:
    """Each string's composite downbearing at the bridge in degrees, bass first: the speaking length's slope less
    its rear segment's. The middle string's is the downbearing parameter; the outer strings', their pins in the
    front row, a little more."""
    g = geometry(v)
    return tuple(math.degrees(g.slope - math.atan2(b[1] - a[1], b[0] - a[0])) for a, b in rear_3d(v))


@dataclass(frozen=True)
class Taper:
    """A disc swept along a segment in plan, its radius changing evenly: from radius ra about a to rb about b (x
    along the string, z across, mm). Its outline is the two circles' convex hull: their arcs and the two lines
    tangent to both. An eye is one, from its loop to its tip; a standing wire one of even radius."""

    a: Point
    ra: float
    b: Point
    rb: float

    def at(self, t: float) -> tuple[float, float, float]:
        """The swept disc's centre and radius a share t of the way from a to b."""
        return (self.a[0] + t * (self.b[0] - self.a[0]), self.a[1] + t * (self.b[1] - self.a[1]),
                self.ra + t * (self.rb - self.ra))  # fmt: skip

    def outline(self, n: int = 48) -> list[Point]:
        """The outline, anticlockwise in (x, z): a's arc (on its far side from b), then b's, n points each."""
        dx, dz = self.b[0] - self.a[0], self.b[1] - self.a[1]
        d = math.hypot(dx, dz)
        if d <= abs(self.ra - self.rb):
            raise ValueError("a taper's one circle lies inside the other")
        back = math.atan2(-dz, -dx)  # from b towards a, beyond a
        half = math.pi / 2 + math.asin((self.ra - self.rb) / d)  # a's arc spans 2·half about `back`
        pts = [(self.a[0] + self.ra * math.cos(back + half * (2 * i / (n - 1) - 1)),
                self.a[1] + self.ra * math.sin(back + half * (2 * i / (n - 1) - 1))) for i in range(n)]  # fmt: skip
        rest = math.pi - half
        turns = [back + half + 2 * rest * i / (n - 1) for i in range(n)]
        return pts + [(self.b[0] + self.rb * math.cos(t), self.b[1] + self.rb * math.sin(t)) for t in turns]


def golden(f: Callable[[float], float], steps: int = 60) -> float:
    """A convex function's least value on [0, 1], by golden-section search."""
    k = (math.sqrt(5) - 1) / 2
    lo, hi = 0.0, 1.0
    a, b = hi - k * (hi - lo), lo + k * (hi - lo)
    fa, fb = f(a), f(b)
    for _ in range(steps):
        if fa <= fb:
            hi, b, fb = b, a, fa
            a = hi - k * (hi - lo)
            fa = f(a)
        else:
            lo, a, fa = a, b, fb
            b = lo + k * (hi - lo)
            fb = f(b)
    return min(fa, fb, f(0.0), f(1.0))


def gap(p: Taper, q: Taper) -> float:
    """The least distance between two tapers in plan (negative: they overlap, about that deep). Each is the union
    of its swept discs, so the gap is the least over both sweeps of the centres' distance less the radii: a
    convex function of the two shares, found by nested golden-section searches, exact to about 1e-9 mm."""

    def at(t: float) -> float:
        x, z, r = p.at(t)
        return golden(lambda u: math.hypot(x - q.at(u)[0], z - q.at(u)[1]) - r - q.at(u)[2])

    return golden(at)


def eye(v: dict[str, float], s: int) -> Taper:
    """String s's eye in plan (s as hitch_pin's): its loop wraps the far side of its hitch pin tight, a wire's
    thickness round it (radius HITCH_PIN/2 plus the wire), and its two legs run forward, tangent to the loop, to
    meet the standing wire EYE_LENGTH in front of the pin's centre, where the twist begins (twist). With the
    twist, the tie's footprint (tie), which cad/string.py's eye and twist stay within."""
    p, w = hitch_pin(v, s), v["wireDiameter"]
    return Taper((p.x, p.z), HITCH_PIN / 2 + w, (p.x - EYE_LENGTH, p.z), twist_radius(v))


def twist_length(v: dict[str, float]) -> float:
    """The twist's length along the string (mm): its turns at its pitch."""
    return TWIST_TURNS * TWIST_PITCH * v["wireDiameter"]


def twist(v: dict[str, float], s: int) -> Taper:
    """String s's twist in plan: the eye's tail wound round the standing wire, TWIST_ACROSS wire diameters across,
    from the eye's tip, where the legs meet, forward twist_length."""
    tip, r = eye(v, s).b, twist_radius(v)
    return Taper(tip, r, (tip[0] - twist_length(v), tip[1]), r)


def tie(v: dict[str, float], s: int) -> tuple[Taper, Taper]:
    """String s's tie at its hitch pin in plan, from the pin forward to the twist's end: its eye and its twist. The
    footprint is their union, which cad/string.py's sweep stays within."""
    return eye(v, s), twist(v, s)


def standing(v: dict[str, float], s: int) -> Taper:
    """String s's standing wire behind the bridge in plan, from its twist's end forward to its rear bridge pin's
    line."""
    end = twist(v, s).b
    w = v["wireDiameter"] / 2
    return Taper(end, w, (geometry(v).R[0], end[1]), w)


def eye_clearances(v: dict[str, float]) -> tuple[float, ...]:
    """Each of middle C's ties' (eye and twist) least gap in plan, bass first, to every other string's eye, twist
    and standing wire: middle C's own and its neighbours' beside it (B's treble string and C sharp's bass)."""
    others = range(-1, 4)
    return tuple(min(gap(mine, theirs) for s in others if s != k for mine in tie(v, k)
                     for theirs in (*tie(v, s), standing(v, s)))
                 for k in range(3))  # fmt: skip


def ties_inside(v: dict[str, float]) -> float:
    """How far inside the hitch plate's edge middle C's ties (eye and twist) stand, at the least, in plan (mm)."""
    iron = plate.hitch_plate(frame_at(v))
    return min(plate.margin(p, iron) - r for k in range(3) for t in tie(v, k) for p, r in ((t.a, t.ra), (t.b, t.rb)))


def bridge_to_plate(v: dict[str, float]) -> float:
    """The gap in plan from the bridge's rear edge, across the three notes' slice, to the hitch plate (mm)."""
    rear, run = bridge_ends(v)[1], 1 / math.tan(math.radians(BRIDGE_ANGLE))
    iron = plate.hitch_plate(frame_at(v))
    return min(-plate.margin((rear - run * z, z), iron) for z in (SLICE[0], 0.0, SLICE[1]))


@dataclass(frozen=True)
class Bank:
    """The plate's top along middle C's string, from the agraffe forward to the pin field, in middle C's plane (x
    along the string, towards the tail; y up; mm): the low level the agraffe stands on, a concave fillet (`fillet`)
    rising from it into the bank's face, which climbs towards the tuning pins at `slope`, and its top edge a convex
    round (the counter-bearing, centre (cx, cy), `radius`), tangent to the face and to the raised flat (`top`) that
    runs forward under the pin field: one smooth S, every piece tangent to the next."""

    cx: float
    cy: float
    radius: float
    slope: float  # radians
    low: float
    top: float
    fillet: float

    @property
    def fillet_centre(self) -> Point:
        """The fillet's centre, `fillet` above the low level and off the face's line: the same for every offset."""
        c = self.slope
        x1, y1 = self.cx + self.radius * math.sin(c), self.cy + self.radius * math.cos(c)  # the round meets the face
        y = self.low + self.fillet
        return (x1 + (self.fillet - math.cos(c) * (y - y1)) / math.sin(c), y)

    @property
    def foot(self) -> float:
        """Where the fillet meets the low level (x): the bank's foot."""
        return self.fillet_centre[0]

    def y(self, x: float, d: float = 0.0) -> float:
        """The plate's top at x, or the curve d off it along its normal (the felt's top, d its thickness): flat,
        round, face, fillet, low level, front to rear."""
        c, r, f = self.slope, self.radius + d, self.fillet - d
        fx, fy = self.fillet_centre
        x_face, y_face = self.cx + r * math.sin(c), self.cy + r * math.cos(c)
        if x <= self.cx:
            return self.top + d
        if x <= x_face:
            return self.cy + math.sqrt(max(r * r - (x - self.cx) ** 2, 0.0))
        if x <= fx - f * math.sin(c):
            return y_face - (x - x_face) * math.tan(c)
        if x <= fx:
            return fy - math.sqrt(max(f * f - (x - fx) ** 2, 0.0))
        return self.low + d

    def breaks(self, d: float = 0.0) -> tuple[float, ...]:
        """The x where y(x, d)'s pieces meet: the round's ends, the fillet's start and the foot."""
        c, fx = self.slope, self.foot
        return self.cx, self.cx + (self.radius + d) * math.sin(c), fx - (self.fillet - d) * math.sin(c), fx


def bank(v: dict[str, float]) -> Bank:
    """The plate's bank in front of the agraffe, its round's centre counterBearingAt in front of it."""
    top = PIN_PLATE
    return Bank(AGRAFFE_X - v["counterBearingAt"], top - BANK_ROUND, BANK_ROUND, math.radians(BANK_SLOPE), PLATE_Y,
                top, BANK_FILLET)  # fmt: skip


@dataclass(frozen=True)
class Bearing:
    """The string over the counter-bearing, in middle C's plane: its centre line wraps a circle round the bank's
    round (the round, the felt where it reaches and the wire's radius: `rho`), from the tangent point `front` (its
    line from the coil) to `rear` (its line to the agraffe). `corner` is where those two lines meet, the string
    path's C (a few hundredths of a millimetre above the arc)."""

    centre: Point
    rho: float
    front: Point
    rear: Point
    corner: Point


def tangent(p: Point, centre: Point, rho: float) -> Point:
    """The upper of the two points where a line from p touches the circle (centre, rho)."""
    dx, dz = p[0] - centre[0], p[1] - centre[1]
    d = math.hypot(dx, dz)
    if d <= rho:
        raise ValueError("the string's end lies inside the counter-bearing's round")
    a, b = math.atan2(dz, dx), math.acos(rho / d)
    pts = [(centre[0] + rho * math.cos(a + s * b), centre[1] + rho * math.sin(a + s * b)) for s in (1, -1)]
    return max(pts, key=lambda q: q[1])


def bearing(v: dict[str, float], T: Point, A: Point) -> Bearing:
    """The string's wrap over the counter-bearing, from the coil at T to the agraffe at A. It must bear on the
    round itself: both tangent points on the round, between its top (where the flat begins: nearer, the string
    would lie on the flat's felt) and the face, the rear one behind the front one."""
    b = bank(v)
    on_felt = v["feltFrom"] <= v["counterBearingAt"] <= v["feltTo"]
    rho = b.radius + (FELT if on_felt else 0.0) + v["wireDiameter"] / 2
    centre = (b.cx, b.cy)
    front, rear = tangent(T, centre, rho), tangent(A, centre, rho)
    if not centre[0] <= front[0] < rear[0] <= centre[0] + rho * math.sin(b.slope):
        raise ValueError("the string doesn't bear on the counter-bearing's round: it would lie on the flat's felt, "
                         "leave the round before the face, or not wrap it")  # fmt: skip
    # The two lines' corner.
    (x1, y1), (x2, y2) = T, front
    (x3, y3), (x4, y4) = A, rear
    m1, m2 = (y2 - y1) / (x2 - x1), (y4 - y3) / (x4 - x3)
    x = (y3 - y1 + m1 * x1 - m2 * x3) / (m1 - m2)
    return Bearing(centre, rho, front, rear, (x, y1 + m1 * (x - x1)))


COIL_TURNS = 3  # the coil round the tuning pin: about three turns (estimate)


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


def hammer_core(v: dict[str, float]) -> hammer_shape.Core:
    """The head's wooden core, in n above the shank's axis, the crown (the felt's top) the bore above it."""
    bore, half = v["bore"], v["shankThickness"] / 2
    felt_end, tail = bore - v["feltHeight"], bore - v["headLength"]
    shoulder = felt_end - SHOULDER[0], felt_end - SHOULDER[1]
    if shoulder[1] < half + SHOULDER_CLEAR - 1e-9:
        raise ValueError("the hammer head's shoulder comes down onto the shank")
    return hammer_shape.Core(
        bore - CORE_TIP_DOWN, felt_end, tail, v["coreThickness"] / 2, HEAD_THICK / 2, shoulder, TAIL_CHAMFER,
    )  # fmt: skip


def hammer_felt(v: dict[str, float]) -> hammer_shape.Outline:
    """The hammer felt's closed outline, in the core's axes: its outside, and its inside the core's upper part."""
    return hammer_shape.felt(hammer_core(v), v["bore"], v["feltWidth"], v["feltHeight"])


def neck(shank: float) -> tuple[float, float]:
    """Where along the shank its yoke narrows to the shank's own width, behind the centre pin."""
    start = knuckle_at(shank)[0] + YOKE_PAST
    return start, start + NECK


def bridge_along(v: dict[str, float]) -> float:
    """The bridge's length along middle C's string: bridgeWidth, square to the bridge's line, over the
    sine of the angle that line makes with the strings (BRIDGE_ANGLE)."""
    return v["bridgeWidth"] / math.sin(math.radians(BRIDGE_ANGLE))


def bridge_ends(v: dict[str, float]) -> tuple[float, float]:
    """The bridge's front and rear edges where middle C's middle string crosses them (x at z = 0). The bridge's
    line runs BRIDGE_FORWARD in front of the middle of middle C's land (cell_across), halfway between its pins along
    the strings, so the cell's land sits in the bridge's middle to within BRIDGE_FORWARD, square to the line, and the
    holes leaning out of it keep about as much wood to the bridge's front as to its rear."""
    g, cell = geometry(v), cell_across(v)
    a = math.radians(BRIDGE_ANGLE)
    middle = (g.F[0] + g.R[0]) / 2 + cell.middle / math.tan(a) - BRIDGE_FORWARD / math.sin(a)
    w = bridge_along(v)
    return middle - w / 2, middle + w / 2


def cell_step() -> float:
    """How much further along the strings each unison's cell on the bridge sits than its treble neighbour's: the cell's
    width over the tangent of the bridge's angle to the strings there, never a number of its own. Middle C's value
    (36.0 mm); the bridge's angle changes along its curve (the tenor's cells step much further than the treble's),
    so the whole keyboard (#65) takes it note by note from the bridge's local angle."""
    return BRIDGE_SHARE / math.tan(math.radians(BRIDGE_ANGLE))


def notch_depth(out: float) -> float:
    """How deep a cell's notch is, out along the strings from its land's edge (its round's edge, were it sharp)."""
    run = NOTCH_DEPTH / math.tan(math.radians(NOTCH_FACET))
    if out <= run:
        return out * math.tan(math.radians(NOTCH_FACET))
    return NOTCH_DEPTH + (out - run) * math.tan(math.radians(NOTCH_SLOPE))


@dataclass(frozen=True)
class Cell:
    """Middle C's cell on the bridge, across (z): its front notch's bass and treble sides (its rear notch's are
    BRIDGE_RIB to the treble of them, its land spans both), and its margins there: the wood of its land beside its
    front treble pin's hole and beside its rear bass pin's (the sides the side bearing pushes them), and the room from
    its strings' wires to its notches' sides."""

    bass: float
    treble: float
    wood: float
    room: float

    @property
    def middle(self) -> float:
        """Its land's middle across, halfway between its two notches'."""
        return (self.bass + self.treble + BRIDGE_RIB) / 2


def cell_across(v: dict[str, float]) -> Cell:
    """Middle C's cell: its notches BRIDGE_SHARE wide, the rear one BRIDGE_RIB to the treble of the front, placed so
    its least margin is as large as it can be. The strings run in the front notch from where they reach the bridge to
    their front pins, on the land between the pins, and in the rear notch behind their rear pins, side_bearing's
    offsets from their places (STRINGS): the speaking lengths' wires inside the front notch, the rear segments' inside
    the rear one. The side bearing pushes the front pins to the treble and the rear ones to the bass, so the wood that
    holds them is the land's, from the front treble pin's hole to the land's treble side and from the rear bass pin's to
    its bass side. Those sides are the walls of the neighbours' notches beside them: the treble neighbour's cell stands
    cell_step nearer the agraffe, so its rear notch lies beside middle C's front pins (the rear row's treble wall,
    BRIDGE_RIB past the front row's), and the bass neighbour's front notch beside the rear pins (the front row's bass
    wall). It's measured down the cell's top NOTCH_DEPTH (the facet's depth), which takes the push; a leaning hole
    drifts across as it goes down, and its section at a height is an ellipse, reaching sqrt(1 + lean²) pin radii
    across. (Below that the step wall goes on down to the neighbour's notch, where a hole at the pins' widest lean
    comes nearer to it.)"""
    pins, sb, r = bridge_pins(v), side_bearing(v), v["wireDiameter"] / 2
    k_hi = len(STRINGS) - 1
    front = next(p for p in pins if p.k == k_hi and p.end == "front")
    rear = next(p for p in pins if p.k == 0 and p.end == "rear")
    deep = NOTCH_DEPTH  # the wood the side bearing loads: down the cell's side as deep as the facet
    lean = abs(front.axis[2] / front.axis[1])
    reach = BRIDGE_PIN / 2 * math.hypot(1.0, lean)
    bass_hole = rear.cap[2] - deep * lean - reach  # the rear bass hole's furthest to the bass, down the wall
    treble_hole = front.cap[2] + deep * lean + reach  # the front treble hole's furthest to the treble
    in_front, behind = (0.0, sb.leave[1]), (sb.reach[1], sb.after)
    f_lo, f_hi = STRINGS[0] + min(in_front) - r, STRINGS[-1] + max(in_front) + r
    r_lo, r_hi = STRINGS[0] + min(behind) - r, STRINGS[-1] + max(behind) + r
    lows = (bass_hole, f_lo, r_lo - BRIDGE_RIB)  # each held above the front notch's bass side
    highs = (treble_hole - BRIDGE_RIB, f_hi, r_hi - BRIDGE_RIB)  # each held below its treble side
    hi = (max(highs) + min(lows) + BRIDGE_SHARE) / 2
    lo = hi - BRIDGE_SHARE
    wood = min(bass_hole - lo, hi + BRIDGE_RIB - treble_hole)
    room = min(f_lo - lo, hi - f_hi, r_lo - BRIDGE_RIB - lo, hi + BRIDGE_RIB - r_hi)
    return Cell(lo, hi, wood, room)


def frame_at(v: dict[str, float]) -> plate.FrameAt:
    """Where the string path puts what the plate and its bolts fit to (plate.py, frame.py)."""
    g = geometry(v)
    front, wire = v["frontLength"], v["wireDiameter"]
    lo, hi = plate.pin_section()
    reach = round(max(-lo, hi) / NOTE_SHARE * 3)
    pins = tuple((AGRAFFE_X - pin_place(k, front).front, pin_z(k, front, wire)) for k in range(-reach, reach))
    return plate.FrameAt(
        plate_y=PLATE_Y,
        pin_plate=PIN_PLATE,
        pinblock=(pinblock_rear(v), pinblock_bottom(v), PINBLOCK_TOP),
        string_y=g.A[1],
        pins_top=g.cap + BRIDGE_PIN_UP,
        bridge_x=bridge_x(v),
        hitch_x=g.H[0],
        hitch_top=g.plate_hitch,
        agraffe_deep=agraffe.SHANK_DEPTH,
        tuning_pins=tuple(p for p in pins if lo + TUNING_PIN / 2 < p[1] < hi - TUNING_PIN / 2),
        tuning_pin=TUNING_PIN + 2 * wire,
    )


def soft_shift() -> float:
    """The soft pedal's shift (a regulation, set once, at the defaults): half a note's share less the unison's
    spacing where the hammer strikes, which centres the head between middle C's left string and C sharp's."""
    d = defaults()
    return NOTE_SHARE / 2 - unison_at(d, d["strikePoint"])


def web_section(pb: Bank) -> Poly:
    """The plate's front web in middle C's plane: the flange up from it and down the pinblock's front, the raised flat
    over the pinblock, the bank and the low level, its underside following them WEB thick, and the ridge under the
    agraffe."""
    front, rear, low = plate.FRONT, plate.WEB_REAR, PLATE_Y - plate.WEB
    # The underside's slope: the bank's face, moved WEB in along its normal.
    x0, y0 = pb.cx + pb.radius * math.sin(pb.slope), pb.cy + pb.radius * math.cos(pb.slope)
    x0, y0 = x0 - plate.WEB * math.sin(pb.slope), y0 - plate.WEB * math.cos(pb.slope)
    high, foot = (x0 + (y0 - y) / math.tan(pb.slope) for y in (PINBLOCK_TOP, low))
    r0, r1 = AGRAFFE_X - plate.RIDGE_WIDE / 2, AGRAFFE_X + plate.RIDGE_WIDE / 2
    deep = PLATE_Y - agraffe.SHANK_DEPTH - plate.RIDGE_UNDER
    up, down = PIN_PLATE + plate.FLANGE_UP, PINBLOCK_TOP - plate.FLANGE_DOWN
    return Poly(
        ((rear, low), (rear, PLATE_Y), *((x, pb.y(x)) for x in reversed(samples(pb.cx, pb.foot, (), 0.25))),
         (PINBLOCK_FRONT, PIN_PLATE), (PINBLOCK_FRONT, up), (front, up), (front, down), (PINBLOCK_FRONT, down),
         (PINBLOCK_FRONT, PINBLOCK_TOP), (high, PINBLOCK_TOP), (foot, low), (r0, low), (r0, deep), (r1, deep),
         (r1, low)),
        "iron",
    )  # fmt: skip


def parts(v: dict[str, float], swing: float | None = None) -> dict[str, Part]:
    """The string path's parts, by number, drawn from the parameters; the hammer at rest, or swung down
    from the strike by swing (degrees) where the action holds it."""
    g = geometry(v)
    gh = g if swing is None else replace(g, swing=swing)
    xA = g.A[0]
    r = g.r

    # The counter-bearing: the plate bank's rounded top edge (bank). The understring felt lies on the plate, up the
    # bank's face, over the round and onto the raised flat; the string bears on it where it wraps the round.
    pb = bank(v)
    felt_x = samples(xA - v["feltTo"], xA - v["feltFrom"], (*pb.breaks(), *pb.breaks(FELT)), 0.25)
    felt = Poly((*((x, pb.y(x)) for x in felt_x), *((x, pb.y(x, FELT)) for x in reversed(felt_x))), "felt_red")

    # The plate's nose behind the pinblock, where the agraffes stand, clears the hammer flange at rest
    # and the shank both at rest and at the strike.
    flange_top = g.pivot[1] + FLANGE_ROOM
    half = v["shankThickness"] / 2
    shank_top = max(
        g.pivot[1] + half,  # its fork's half-round ends, whatever its turn
        *(pose.hammer(v["hammerDistance"], half)[1] for pose in (g, replace(g, swing=0.0))),
    )
    nose = max(flange_top, shank_top) + PLATE_CLEAR
    if (low := PLATE_Y - agraffe.SHANK_DEPTH - plate.RIDGE_UNDER) < nose:
        raise ValueError(f"the plate's ridge under the agraffe comes {nose - low:.1f} mm too low for the hammer")
    web = web_section(pb)
    bottom = pinblock_bottom(v)
    ply = (PINBLOCK_TOP - bottom) / PLIES
    pinblock = tuple(
        Rect(PINBLOCK_FRONT, bottom + i * ply, pinblock_rear(v) - PINBLOCK_FRONT, ply, "maple" if i % 2 else "maple_x")
        for i in range(PLIES)
    )
    at = frame_at(v)

    x_front, x_rear = bridge_ends(v)
    # One board of solid maple, standing on the soundboard, crossing the strings at BRIDGE_ANGLE, so cut along
    # middle C's string it runs bridge_along; its top (g.cap) is where the strings bear. Its profile is its block;
    # its top's cells (in front of the front pins and behind the rear ones, where the string leaves it), its
    # diagonal edges and the pins' holes are cut in cad/bridge.py from the BRIDGE_, NOTCH_ and PIN_HOLE_ numbers,
    # cell_across and the pins' axes (bridge_pins). The pins (79) are built there wholly.
    bridge = Poly(
        ((x_front, soundboard_top(x_front)), (x_rear, soundboard_top(x_rear)), (x_rear, g.cap), (x_front, g.cap)),
        "maple",
    )
    sb = side_bearing(v)
    x_rear_felt = rear_felt_at(v)
    pad = r + REAR_FELT_THICK  # the woven strip's reach above and below the wires, in the section
    rear_felt = band(g.rear_y, [x_rear_felt - REAR_FELT / 2, x_rear_felt + REAR_FELT / 2], pad, pad, "felt_red")

    # The hammer, drawn at the strike in (u, n) about the centre pin (the shank's axis is n = 0, the
    # head's axis u = D), then turned down to rest.
    core = hammer_core(v)
    D, S = v["hammerDistance"], v["shankThickness"]

    def poly(pts: list[Point], m: str) -> Poly:
        return Poly(tuple(gh.hammer(u, n) for u, n in pts), m)

    def head_poly(outline: hammer_shape.Outline, m: str) -> Poly:
        return poly([(D + x, n) for x, n in hammer_shape.samples(outline)[:-1]], m)

    head = head_poly(core.outline(), "maple_soft")
    felt_shape = head_poly(hammer_felt(v), "felt")
    # The shank runs from its yoke's half-round ends, about the centre pin, through the head to its far face, where its
    # tenon is flush. Its plan (hammer_shape.shank_side), slot, bushings' holes, groove and tenon, and the head's bore,
    # are cut in cad/hammer.py from the numbers beside YOKE_WIDTH.
    u1, half_head = D + HEAD_THICK / 2, D - HEAD_THICK / 2
    t = S / 2 - TENON_STEP
    shank = poly(
        [(half_head, -S / 2), (half_head, -t), (u1, -t), (u1, t), (half_head, t), (half_head, S / 2),
         *arc(0.0, 0.0, S / 2, 90, 270)],
        "maple_soft",
    )  # fmt: skip
    cross_pin = Circle(*gh.hammer(D, 0.0), CROSS_PIN / 2, "steel")
    ku, kn = knuckle_at(S)
    b, up = STRIP_THICK / 2, STRIP_DEEP - S / 2
    strip = poly([(ku - b, kn), (ku + b, kn), (ku + b, up), (ku - b, up)], "maple")
    # The core and the covering either side of the strip, each a round from one of its faces to the other.
    a_core, a_cover = (math.degrees(math.asin(b / r_)) for r_ in (KNUCKLE_CORE, KNUCKLE))
    knuckle_core = poly([(ku - b, kn), (ku + b, kn), *arc(ku, kn, KNUCKLE_CORE, 90 - a_core, -270 + a_core)], "maple")
    covering = poly(
        [*arc(ku, kn, KNUCKLE, 90 - a_cover, -270 + a_cover), *arc(ku, kn, KNUCKLE_CORE, -270 + a_core, 90 - a_core)],
        "leather",
    )
    px, py = g.pivot
    fl, half_tongue = flange(v), TONGUE / 2

    return across_keyboard(
        {
            "44": like(
                "44",
                (
                    Poly(
                        (
                            (fl.front, fl.seat),
                            (fl.relief, fl.seat),
                            (fl.relief, fl.under),
                            (fl.shoulder, fl.under),
                            (fl.shoulder, fl.top),
                            (fl.front, fl.top),
                        ),
                        "maple",
                    ),
                    Poly(
                        tuple(
                            (px + a, py + b)
                            for a, b in (
                                (fl.shoulder - px, -TONGUE_HALF),
                                *arc(0.0, 0.0, TONGUE_HALF, -90, 90),
                                (fl.shoulder - px, TONGUE_HALF),
                            )
                        ),
                        "maple",
                        z=(-half_tongue, half_tongue),
                    ),
                ),
                "design",
                "On top of the hammer rail, screwed down through its foot, with a tongue in the shank's fork: how the "
                f"flanges in {RENNER_2025}, pp. 6-11, are drawn. Its sizes are designs near ones scaled off those "
                "drawings; plain sharp edges, and none of their knurls, grooves or tapers.",
            ),
            "44B": like(
                "44B",
                (
                    Rect(
                        fl.screw_x - SCREW_HEAD / 2,
                        fl.under_head,
                        SCREW_HEAD,
                        SCREW_HEAD_HIGH,
                        "steel",
                        z=(-SCREW_HEAD / 2, SCREW_HEAD / 2),
                    ),
                    Rect(
                        fl.screw_x - FLANGE_SCREW / 2,
                        fl.screw_end,
                        FLANGE_SCREW,
                        fl.under_head - fl.screw_end,
                        "steel",
                        z=(-FLANGE_SCREW / 2, FLANGE_SCREW / 2),
                    ),
                ),
                f"{RENNER_2025}, p. 24",
                "4.5 mm across, as sold; 16 mm long under its head (sold at 17 mm; design, "
                "to leave 2 mm of the rail under it). Its head's sizes are designs near ones scaled off the drawing. "
                "No thread.",
                "44",
            ),
            "44A": like(
                "44A",
                (Circle(px, py, CENTRE_PIN / 2, "steel"),),
                WNG_PINS,
                "No. 20, 0.050 in; WNG's own pins are for hard bushings, not cloth. Steinway's patent 3,942,403 gives "
                "0.048 in (1.22 mm). As long as the shank is wide, its ends flush (design). Steel stands for "
                "nickel-plated steel or nickel silver.",
            ),
            "46A": like(
                "46A",
                tuple(Circle(px, py, BUSHING / 2, "cloth_red", z=z) for z in fork_arms()),
                "design",
                f"One in each arm of the fork, as long as the arm is thick. {STEINWAY_BUSHING} gives a plastic sleeve "
                "0.120 in long in a 0.097 in hole; for cloth these are designs.",
                "46",
            ),
            "46": like(
                "46",
                (shank,),
                "design",
                f"{OWNER_HAMMER}: soft maple, straight and as thick all along, 1/24 of its length, wide only across "
                "the strings, where it's the yoke on the centre pin (its fork either side of the flange's tongue, a "
                "bushing in each arm), with a round tenon glued and pinned into the head. The fork's sizes are "
                f"designs, its form as {STEINWAY_BUSHING} and {STANWOOD} describe grand hammers. Its length follows "
                f"the hammerDistance parameter ({PIO}, pp. 170-172, Table 6).",
            ),
            "47A": like(
                "47A",
                (knuckle_core,),
                "design",
                f"Its centre {KNUCKLE_DISTANCE:g} mm from the centre pin in a straight line, a design within "
                f"the 15-19 mm of WNG's shanks (Igrec's model 16.0, Steinway's 17 since 1984: {PIO}, "
                "Table 6 and pp. 312-313), where it gives Igrec's shank stage at rest. "
                f"{2 * KNUCKLE_CORE:g} mm across, scaled off the drawings in {RENNER_2025}, pp. 6 and 8. "
                "Wood, as Igrec says (p. 156); which one is an estimate.",
                "46",
            ),
            "47B": like(
                "47B",
                (covering,),
                f"{RENNER_2025}, p. 24",
                f"{2 * KNUCKLE:g} mm across outside. One solid stands for the leather and the felt under it "
                f"({PIO}, p. 156). It just reaches the shank's underside.",
                "46",
            ),
            "47C": like(
                "47C",
                (strip,),
                "design",
                f"{STRIP_THICK:g} mm thick, from the core's centre to {STRIP_DEEP:g} mm into the shank, scaled off the "
                f"drawings in {RENNER_2025}, pp. 6 and 8. Its wood is an estimate.",
                "46",
            ),
            "48": like(
                "48",
                (head,),
                "design",
                f"{OWNER_HAMMER}: a thin core, half-round at its end in the felt, wider where the shank goes through "
                "and plain from there to its chamfered tail. Its thickness there is scaled off the hammers in "
                f"{RENNER_2025}, p. 20, which also have a pointed end and a cove; the owner chose neither. Drawn at "
                "rest, swung down from the strike, where it stands square to the string.",
                "46",
            ),
            "48B": like(
                "48B",
                (cross_pin,),
                "design",
                "The owner's design (2026-12-11): across the head and the tenon, square to the strings, its ends "
                "flush. Its diameter, 1/16 inch, is an estimate.",
                "48",
            ),
            "48A": like(
                "48A",
                (felt_shape,),
                "design",
                f"{OWNER_HAMMER}: one pear-shaped felt, no underfelt, to the owner's own drawing, its two sides evened "
                "out; its inside is the core's end exactly.",
                "46",
            ),
            "73": like(
                "73",
                (web, *frame.casting(at)),
                "design",
                "One casting of grey iron, laid out whole in plan (model/plate.py): the web, the bar across it, five "
                "struts, the hitch plate, the raised panel at the tail and the flange round the rim. Drawn here where "
                "middle C's plane cuts it. No source gives a plate's sections, so every size is a design: "
                f"{plate.CLEAR:g} mm above the drawn soundboard, the retrofit guide's {frame.MIN_CLEAR:g} mm "
                f"({frame.WNG_PLATE}) and room for the crown; its struts are sized for a third of the strings' "
                f"{plate.STRING_LOAD / 1000:g} kN each ({plate.CONKLIN}), the crossing strut for its own share, "
                f"{plate.CROSS_LOAD / 1000:g} kN (an estimate until #65), with a {plate.BUCKLING_MARGIN:g} margin "
                f"against buckling ({plate.STRAND7}), in grey iron class 30 ({plate.SCHWEITZER}).",
            ),
            "71": like(
                "71",
                pinblock,
                f"{HEXAGRIP} (plies)",
                f"{PLIES} plies of hard maple, drawn alternately; {PINBLOCK_TOP - bottom:.1f} mm thick, a design "
                f"(a sold blank, {WNG_PINBLOCK}, is 41.3 mm, the thinnest 1 1/4 in, "
                f"{BOYCE_PINBLOCK}; planed), its underside at least {PLATE_CLEAR:g} mm over "
                "the hammer's flange. Fitted to the "
                "plate's web and its flange "
                f"({HESS_PINBLOCK}); it ends {PLATE_CLEAR:g} mm in front of the hammer's flange (a design), "
                "or where the web's level underside does.",
            ),
            "80": like(
                "80",
                (bridge,),
                f"{PIO}, p. 36 (width); {OVERS} (its top holding the pins); {TROY_D} (graphite)",
                "Its height is a design (the bridgeHeight parameter); it stands on the soundboard. One board of solid "
                f"hard maple (the owner's call, 2026-12-22: Steinway laminates its bridges vertically under a "
                f"separate cap, {STEINWAY_UK_BRIDGES}; a solid board works). Graphited on top where the strings bear. "
                f"Notched where the string leaves it ({PIO}, p. 41): the notches' sizes are designs (NOTCH_DEPTH and "
                f"the rest), their depth within what a shop cuts ({YUN}); each pin's hole is bored "
                "at its lean, the pin's own diameter, 1 mm past its end (a design). The treble bridge's narrower "
                "base is not drawn.",
            ),
            "77": like(
                "77",
                (),  # its solids are built in cad/hitch_pin.py
                f"{POSTER} (diameter); docs/research/frame-soundboard.md, P8 (height, an estimate)",
                f"One plain upright pin per string, {HITCH_PIN:g} mm across, standing {HITCH_PIN_UP:g} mm above the "
                f"rail's top and driven {HITCH_PIN_DEPTH:g} mm into it (a design), its top a flat striking face "
                f"with its edge rounded {HITCH_PIN_ROUND:g} mm (a design from the owner's look at photos of grands: "
                f"driven in, the flat takes the blow); each string ties to its own with an "
                f"eye ({PIO}, p. 224) and seats on the plate ({PIO}, p. 229). The outer strings' pins stand "
                f"{HITCH_STAGGER:g} mm nearer the bridge (a design), so the eyes clear each other.",
            ),
            "62": like(
                "62",
                (),  # its solids are built in cad/string.py, along model/wire_path.py's paths
                f"{RT425} (length, wire); {PIO} (heights, downbearing)",
                "Its heights at the counter-bearing and the agraffe are designs; see the string path's parameters. "
                "In plan each runs from its own tuning pin to its own agraffe hole (three pins to a column), then "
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
                "A felt strip woven over and under the strings behind the bridge to mute the rear segment.",
                (rear_felt,),
                "Howard Piano Industries, Schaff cotton stringing braid listing (read 2026-12-21)",
                "Muted rear segment (the owner's choice): a strip woven string by string, 5/8 in wide as the braid "
                f"is; its thickness ({REAR_FELT_THICK:g} mm) is an estimate. Drawn here as its reach above and below "
                "the wires.",
                across=(ONE_NOTE[0] + sb.after, ONE_NOTE[1] + sb.after),
            ),
            "63": like(
                "63",
                (),  # its solid is built in cad/agraffe.py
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
                (),  # its solids are built in cad/tuning_pin.py, on the axes wire_path.tuning_pins gives
                f"{PIO}, pp. 421, 427, 452, 525 (size, length, tilt); {CONKLIN_PIN} (flats, eye, thread); "
                f"{LARUDEE_PIN} (form); {JIS_PIANO} (taper)",
                f"Each note's three in one column, {PIN_PITCH:g} mm apart, the next note's half that farther out (the "
                "owner's call, as on the poster; docs/research/string-supports.md). Each stands "
                f"as high as its string's coil puts its eye, turned so the eye faces the coil's end. Its lower "
                f"{TUNING_PIN_THREAD:g} mm is threaded, a finish rather than geometry, and smooth above. Its "
                "domed top and shoulder, its taper (the owner's choice, within JIS's) and its nose are designs.",
            ),
            "79": like(
                "79",
                (),  # its solids are built in cad/bridge.py, on the axes bridge_pins gives
                f"{PIO}, pp. 41, 477, 525 (No. 8); {POSTER} (spacing)",
                "Staggered across for the side bearing (the sideBearing parameter, a design), each seated at its "
                f"lean in a hole in the bridge: {BRIDGE_PIN_LEAN:g}° away from the bridge's middle in the section, and "
                "over the string seen square to it (the bridgePinSideLean parameter, a design). Steel, brass-plated; "
                "the tops filed flat.",
            ),
        }
        | frame.parts(at)
    )


# Across the keyboard: the hammer as wide as its head, its shank's yoke and knuckle slightly wider, the agraffe as its
# head, middle C's felts and damper one note's share. The rest of the string path takes its system's slice
# (placement.py).
ACROSS = {
    "44": (-YOKE_WIDTH / 2, YOKE_WIDTH / 2), "44B": (-SCREW_HEAD / 2, SCREW_HEAD / 2),
    "46": (-YOKE_WIDTH / 2, YOKE_WIDTH / 2),
    "44A": (-YOKE_WIDTH / 2, YOKE_WIDTH / 2), "46A": (-YOKE_WIDTH / 2, YOKE_WIDTH / 2),
    **{i: (-YOKE_WIDTH / 2, YOKE_WIDTH / 2) for i in ("47A", "47B", "47C")}, "48": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2),
    "48A": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2), "48B": (-HEAD_WIDTH / 2, HEAD_WIDTH / 2), "62A": ONE_NOTE,
}  # fmt: skip


def fork_arms() -> tuple[Band, Band]:
    """The bands across of the shank's two fork arms, bass first."""
    half = YOKE_WIDTH / 2
    return (-half, FORK_ARM - half), (half - FORK_ARM, half)


def across_keyboard(parts: dict[str, Part]) -> dict[str, Part]:
    """The parts, given their bands across the keyboard (ACROSS)."""
    return {k: replace(p, across=ACROSS[k]) if k in ACROSS else p for k, p in parts.items()}


def hammer_mass(v: dict[str, float]) -> float:
    """The hammer head's and its felt's mass in grams (the shank's tenon counted as head), from the
    section's areas, the head's width and the densities."""
    head = hammer_shape.area(hammer_core(v).outline())
    felt = hammer_shape.area(hammer_felt(v))
    return (head * MAPLE_DENSITY + felt * FELT_DENSITY) * HEAD_WIDTH / 1000


def agraffe_rows(v: dict[str, float]) -> list[list[object]]:
    """Each string's tuning pin and its turns at the agraffe, as report rows: in plan (its fan from the pin, and
    on to its place at the bridge) and in 3D (with its turn up onto the hole's top), and the force."""
    rows: list[list[object]] = []
    for name, (_, C, A, F), k in zip(("Bass", "Middle", "Treble"), strings_3d(v), range(3), strict=True):
        before = [a - c for a, c in zip(A, C, strict=True)]
        after = [f - a for f, a in zip(F, A, strict=True)]
        sideways = math.atan2(after[2], after[0]) - math.atan2(before[2], before[0])
        cos = sum(p * q for p, q in zip(before, after, strict=True)) / math.hypot(*before) / math.hypot(*after)
        turn = math.acos(min(1.0, cos))
        front = v["frontLength"]
        rows += [
            [f"{name} string: its tuning pin, in front of the agraffe", pin_place(k, front).front, "mm"],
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


def agraffe_form(v: dict[str, float]) -> agraffe.Form:
    """The agraffe's rounds and arch, from their parameters."""
    return agraffe.Form(v["agraffeBearingRound"], v["agraffeRimRound"], v["agraffeArchRise"])


def hitch_rows(v: dict[str, float]) -> list[list[object]]:
    """Each string's hitch pin, downbearing and eye, as report rows."""
    rows: list[list[object]] = []
    g = geometry(v)
    for name, p, down, clear in zip(("Bass", "Middle", "Treble"), hitch_pins(v), downbearings(v), eye_clearances(v),
                                    strict=True):  # fmt: skip
        rows += [
            [f"{name} string: its rear segment, rear bridge pin to hitch pin (along x)", p.x - g.R[0], "mm"],
            [f"{name} string: its downbearing at the bridge (composite)", down, "°"],
            [
                f"{name} string: its tie's (eye and twist) least gap to any other tie or standing wire, in plan",
                clear,
                "mm",
            ],
        ]
    rows.append(["Hitch pins' ties, inside the hitch plate's edge, at the least", ties_inside(v), "mm"])
    rows.append(["Bridge's rear edge to the hitch plate, in plan", bridge_to_plate(v), "mm"])
    return rows


def bridge_pin_rows(v: dict[str, float]) -> list[list[object]]:
    """Each bridge pin's lean (seen in the section and square to the string; every pin leans alike, mirrored front
    to rear), the side bearing's push on it and how hard its lean presses the string down on the bridge (and lifts
    the pin; a frictionless estimate: the sideways push times the tangent of the lean square to the string;
    friction is the FEM study's), and how deep its hole reaches into the bridge."""
    turn = math.radians(v["sideBearing"])
    side = 2 * TENSION * math.sin(turn / 2)
    lean = math.radians(v["bridgePinSideLean"])
    rows: list[list[object]] = []
    for p in bridge_pins(v):
        name = f"Bridge pin, {('bass', 'middle', 'treble')[p.k]} string's {p.end}"
        rows += [
            [f"{name}: its lean in the section, away from the bridge's middle", BRIDGE_PIN_LEAN, "°"],
            [f"{name}: its lean square to the string, over it", v["bridgePinSideLean"], "°"],
            [f"{name}: the string's push on it, sideways, at RT-425's tension", side, "N"],
            [
                f"{name}: the string pressed down on the bridge by its lean, the pin lifted as much (frictionless)",
                side * math.tan(lean),
                "N",
            ],
        ]
    rows += [
        ["Bridge pins: their whole tilt from upright", math.degrees(math.acos(pin_axis(v, True)[1])), "°"],
        ["Bridge pins: their holes' deepest point, below the bridge's top", pin_depth(v), "mm"],
        ["Bridge pins: their holes' deepest point, above the bridge's base", hole_above_base(v), "mm"],
    ]
    return rows


def measured(v: dict[str, float]) -> list[list[object]]:
    """What the string path's parameters work out to, as [label, value, unit] rows."""
    g = geometry(v)
    core = hammer_core(v)
    sb = side_bearing(v)

    def angle(a: Point, b: Point) -> float:
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

    return [
        ["Wire, coil to the counter-bearing (negative: down)", angle(g.T, g.C), "°"],
        ["Wire, counter-bearing down to the agraffe", -angle(g.C, g.A), "°"],
        ["Wire's turn up onto the agraffe hole's top (negative: down onto its bottom)", math.degrees(g.turn), "°"],
        ["Wire's force on the agraffe hole, at RT-425's tension", TENSION * math.sin(abs(g.turn)), "N"],
        ["Agraffe hole's axis (up towards the tail)", math.degrees(g.hole_slope), "°"],
        *agraffe_rows(v),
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
        ["Side bearing: the string behind the bridge, to the treble of its speaking length", sb.after, "mm"],
        *bridge_pin_rows(v),
        ["Plate at the hitch pin, below its front", PLATE_Y - g.plate_hitch, "mm"],
        *hitch_rows(v),
        ["String, tuning pin to hitch pin (along x)", g.H[0] - g.T[0], "mm"],
        ["Hammer's swing, from rest up to the string", g.swing, "°"],
        [
            "Hammer shank's length, its fork's ends to the head's far face",
            v["shankThickness"] / 2 + v["hammerDistance"] + HEAD_THICK / 2,
            "mm",
        ],
        ["Hammer shank, its distance to the head over its thickness", v["hammerDistance"] / v["shankThickness"], ""],
        ["Hammer shank's centre, above the head's tail", -core.tail, "mm"],
        ["Hammer head's core, its end in the felt to its tail", core.tip - core.tail, "mm"],
        ["Hammer head's core, its length over its thickness", (core.tip - core.tail) / v["coreThickness"], ""],
        ["Hammer felt at the crown, over the core's end", CORE_TIP_DOWN, "mm"],
        [
            "Hammer crown's radius (the felt's outside)",
            hammer_shape.FELT_CROWN,
            "mm",
        ],
        ["Hammer head and felt, mass", hammer_mass(v), "g"],
        ["Hammer's centre pin, behind the key slip's face (x)", g.pivot[0], "mm"],
        ["Hammer's centre pin, below the plate's front top", PLATE_Y - g.pivot[1], "mm"],
        ["Pinblock's thickness", PINBLOCK_TOP - pinblock_bottom(v), "mm"],
        ["Hammer flange's top, under the pinblock", pinblock_bottom(v) - flange(v).top, "mm"],
        *plate.measured(frame_at(v)),
    ]
