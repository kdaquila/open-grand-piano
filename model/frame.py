"""The plate in middle C's plane behind its front web, and what holds the plate down: its bolts, screws and support
dowels, one in every boss (74, 75, 75A, 75B and 76), and the holes they need in the wood under it. Where each stands,
and its diameter, are plate.py's, which has the whole plate in plan, its strength and its mass.

No source gives a plate's sections, so these are designed to fit the assembly (the owner's choice, 2026-12-13),
within what the sources give: the WNG retrofit guide's 6.4 mm under the plate, the dowels and bolts that hold it.
Sources: docs/research/frame-soundboard.md.

Imported by string_path.py, which passes in where the string path puts things (plate.FrameAt), so this module
needs nothing from it.
"""

import math
from dataclasses import dataclass

from model import case, plate, soundboard
from model.placement import PLATE_TAIL
from model.plate import FrameAt
from model.section_types import Part
from model.shapes import Plan, Point, Poly, Rect, Shape, disc

WNG_PLATE = "Wessell, Nickel & Gross, Adjustable Plate System Instructions, 2009, pp. 1, 2, 4, 7 (read 2026-12-13)"
HESS_DOWELS = "J. N. Hess, Steinway O plate suspension dowels, Hess Piano blog, 2009 (read 2026-12-13)"
PTG_NOSE = "PTG forum, Nosebolts, P. Grey, E. Foote, W. Truitt, 2023 (forum; read 2026-12-13)"

MIN_CLEAR = 6.4  # mm: the plate no closer to the soundboard than 1/4 in (WNG, pp. 2, 7)

HEX_BOLT = (
    "M8 hex head bolts to ISO 4014 and DIN 931, McMaster-Carr, mcmaster.com/products/din-931-cap-screws (search "
    "excerpt only, 2026-12-25)"
)
HEX_NUT = (
    "3/8 in hex nuts to ASME B18.2.2, Fastener SuperStore, fastenersuperstore.com/product_specs/Nutsfinishedgr5-8 "
    "(search excerpt only, 2026-12-25)"
)
WOOD_SCREW = (
    "ANSI B18.6.1 wood screws, Fair Wind Fasteners, fairwindfasteners.com/blogs/news/ansi-wood-screw-standards-b18-6-1 "
    "(read 2026-12-25)"
)

# The fasteners' own shapes (mm); their diameters, widths across the flats and places are in plate.py, with the bosses.
BOLT_HEAD_H = 5.3  # a bolt's hex head, high: an M8 hex bolt's, 13 mm across the flats (HEX_BOLT)
NUT_H = 8.3  # a 3/8 in hex nut's, 21/64 in (HEX_NUT: 0.320-0.337 in, 0.551-0.562 across the flats)
NOSE_PAST = plate.NOSE_BOLT_OVER - NUT_H  # the nose bolt's end above its nut
HEX_FACE = 0.95  # a head's round top face, of its width across the flats; its corners are chamfered down from there
HEX_CHAMFER = 30.0  # degrees below level (both designs, as hex heads are commonly made)
BOLT_CHAMFER = 1.0  # a bolt's blunt end: flat, its edge chamfered this much at 45 degrees (the owner, 2026-12-25)
POINT = 1.0  # the web screw ends in a cone this long, of its diameter (design)
POINT_TIP = 0.25  # and this wide at its flat tip, of its diameter (design)
SCREW_SLOT = (2.0, 1.5)  # the web screw's slot, wide (design) and deep (WOOD_SCREW: a No. 14's, 0.046-0.070 in)
DOWEL_BORE = plate.BOLT_HOLE  # the dowel's bore: the iron's clearance hole carried straight on down (design)
# The nose bolt's hole in the soundboard, 3/4 in: the board must move and never touch the bolt, or it buzzes, so there's
# 4.75 mm all round. A design; no source gives a size.
BOARD_HOLE = 19.0

NOSE, RIM, FRONT_EDGE, WEB, DOWEL = "74", "75", "75A", "75B", "76"
FAMILY = {NOSE: plate.ON_STRUTS, RIM: plate.ON_RIM, FRONT_EDGE: plate.FRONT_EDGE, WEB: plate.ON_WEB,
          DOWEL: plate.ON_RIM}  # fmt: skip
OFF_CUT = {NOSE, FRONT_EDGE, WEB}  # none of these stands in middle C's plane


@dataclass(frozen=True)
class Fastener:
    """One of the plate's fasteners, upright in its boss (mm)."""

    boss: str  # the boss's name (plate.bosses)
    at: Point  # (x, z)
    seat: float  # where its head or nut bears on the iron; a dowel's, the iron's underside that rests on it
    wood: float  # where the wood that holds it starts: from here down it's held
    end: float  # its lower end


@dataclass(frozen=True)
class WoodHole:
    """A round upright hole in one of the wooden parts under the plate, for one of the plate's fasteners (mm), its
    heights in the plate's frame as drawn. The inner rim and the beams hang from the key bed, not the plate, so in
    their own frame each is the plate's lift lower (section.lifts: -23.2 mm)."""

    host: str  # the part it's in, by number
    by: str  # the fastener's part
    boss: str
    at: Point  # (x, z)
    r: float
    top: float
    floor: float  # flat; where the hole goes right through, the part's underside


def dowel_foot() -> float:
    return soundboard.rim_top() - plate.DOWEL_IN


def fasteners(number: str, at: FrameAt) -> tuple[Fastener, ...]:
    """Every one of part `number` (74, 75, 75A, 75B or 76), one in each boss of its family, from the bass."""
    wood = {NOSE: case.top(), RIM: dowel_foot(), DOWEL: soundboard.rim_top()}.get(number, at.pinblock[2])
    every = [
        Fastener(b.name, b.at, b.under, wood, dowel_foot()) if number == DOWEL
        else Fastener(b.name, b.at, b.seat, wood, b.end)
        for b in plate.bosses(at) if b.family == FAMILY[number]
    ]  # fmt: skip
    return tuple(sorted(every, key=lambda f: (round(f.at[1], 6), round(f.at[0], 6))))


def wood_holes(at: FrameAt) -> tuple[WoodHole, ...]:
    """The holes the plate's fasteners need in the wood under it, by host: the pinblock (71), the soundboard (81), the
    inner rim (100A) and the beams (101). A hole that holds its fastener is the fastener's own diameter, as every seat
    here is; the soundboard's round a nose bolt is BOARD_HOLE, so they never touch. The pinblock's are cut
    (cad/pinblock.py); the others wait for their parts (#324)."""
    out = [
        WoodHole("71", number, f.boss, f.at, wide / 2, f.wood, f.end)
        for number, wide in ((FRONT_EDGE, plate.BOLT), (WEB, plate.WEB_SCREW))
        for f in fasteners(number, at)
    ]
    dowels, rim = fasteners(DOWEL, at), fasteners(RIM, at)
    noses = fasteners(NOSE, at)
    boards = ((DOWEL, plate.DOWEL, dowels), (NOSE, BOARD_HOLE, noses))
    for number, wide, those in boards:
        out += [WoodHole("81", number, f.boss, f.at, wide / 2, soundboard.top(f.at[0]), soundboard.underside(f.at[0]))
                for f in those]  # fmt: skip
    out += [WoodHole("100A", DOWEL, f.boss, f.at, plate.DOWEL / 2, f.wood, f.end) for f in dowels]
    out += [WoodHole("100A", RIM, f.boss, f.at, plate.BOLT / 2, f.wood, f.end) for f in rim]
    out += [WoodHole("101", NOSE, f.boss, f.at, plate.NOSE_BOLT / 2, f.wood, f.end) for f in noses]
    return tuple(out)


def casting(at: FrameAt) -> tuple[Shape, ...]:
    """The plate in middle C's plane behind the web: the bar over the strings; the hitch plate, the step up to
    the tail's panel and down again to the rim flange, one piece; and the rim flange's pad."""
    bar = plate.bar_x(0.0)
    low = at.string_y + plate.BAR_OVER
    over = Rect(bar - plate.BAR_WIDE / 2, low, plate.BAR_WIDE, plate.frame_top(at) - low, "iron")

    front = at.hitch_x - plate.HITCH_BEFORE
    top, panel = at.hitch_top, plate.panel_top(at)
    step = plate.step_x(0.0)
    tail, end = plate.tail_front(), PLATE_TAIL
    wall, thick = plate.PANEL_THICK, plate.RIM_THICK
    upper: list[Point] = [
        (front, top), (step, top), (step, panel), (tail, panel), (tail, plate.rim_under(tail) + thick),
        (end, plate.rim_under(end) + thick),
    ]  # fmt: skip
    under: list[Point] = [
        (end, plate.rim_under(end)), (tail - wall, plate.rim_under(tail - wall)), (tail - wall, panel - wall),
        (step + wall, panel - wall), (step + wall, top - plate.HITCH_THICK), (front, top - plate.HITCH_THICK),
    ]  # fmt: skip
    pads = [b for b in plate.bosses(at) if b.family == plate.ON_RIM and b.at[1] == 0.0]
    return (
        over,
        Poly((*upper, *under), "iron"),
        *(Plan(disc(*b.at, b.pad / 2), b.under, b.seat, "iron") for b in pads),
    )


def rods(those: tuple[Fastener, ...], wide: float, over: float = 0.0) -> tuple[Plan, ...]:
    """Each one's round shank, from its end to `over` its seat."""
    return tuple(Plan(disc(*f.at, wide / 2), f.end, f.seat + over, "steel") for f in those)


def heads(those: tuple[Fastener, ...], wide: float, high: float) -> tuple[Plan, ...]:
    """Each one's head or nut, drawn round, as wide as its flats."""
    return tuple(Plan(disc(*f.at, wide / 2), f.seat, f.seat + high, "steel") for f in those)


def parts(at: FrameAt) -> dict[str, Part]:
    """The plate's bolts, screws and support dowels, by number. Their points, chamfers, slots and bores are
    cad/fasteners.py's, from the numbers above."""
    noses, rim, front, web, dowels = (fasteners(n, at) for n in (NOSE, RIM, FRONT_EDGE, WEB, DOWEL))
    sink = (plate.WEB_SCREW_HEAD - plate.WEB_SCREW) / 2 / math.tan(math.radians(plate.SINK_ANGLE / 2))
    return {
        NOSE: Part(
            NOSE, "Nose bolt", "", "strings", "plate",
            "Bolt down through a boss on the plate and the soundboard into a beam, with a nut on the boss; ties the "
            "plate down inside its edge.",
            (*rods(noses, plate.NOSE_BOLT, plate.NOSE_BOLT_OVER), *heads(noses, plate.NUT, NUT_H)),
            f"{PTG_NOSE}; the nut: {HEX_NUT}",
            f"{len(noses)}: where the two bass struts cross (PTG), and where the middle and the first treble strut "
            "meet the hitch plate, each between two ribs; the beams follow them. Their size "
            f"({plate.NOSE_BOLT:g} mm, 3/8 in) and places are designs; the bolt and its nut are one solid.",
        ),
        RIM: Part(
            RIM, "Plate bolt", "", "strings", "plate",
            "Bolt that fixes the plate to the rim, down through a support dowel.",
            (*rods(rim, plate.BOLT), *heads(rim, plate.BOLT_HEAD, BOLT_HEAD_H)),
            f"{WNG_PLATE}; the head: {HEX_BOLT}",
            f"About {plate.BOLT:g} mm (WNG), {len(rim)} round the rim flange (a design). Each goes down its dowel's "
            "middle into the inner rim, as the prototype drew it (a design).",
        ),
        FRONT_EDGE: Part(
            FRONT_EDGE, "Front edge bolt", "", "strings", "plate",
            "Bolt down through a boss behind the plate's front flange into the pinblock.",
            (*rods(front, plate.BOLT), *heads(front, plate.BOLT_HEAD, BOLT_HEAD_H)),
            f"design; the head: {HEX_BOLT}",
            f"{len(front)}, each 5/16 in (drawn {plate.BOLT:g} mm) and {plate.FRONT_BOLT_LONG:g} mm long under its "
            "head: at the two front corners and beside the struts.",
        ),
        WEB: Part(
            WEB, "Web screw", "", "strings", "plate",
            "Slotted screw down through the plate's web into the pinblock, its head flush with the iron so the strings "
            "pass over it.",
            (*rods(web, plate.WEB_SCREW),
             *(Plan(disc(*f.at, plate.WEB_SCREW_HEAD / 2), f.seat - sink, f.seat, "steel") for f in web)),
            f"design; the slot's depth: {WOOD_SCREW}",
            f"{len(web)}: No. 14 by 1 1/2 in, a stock size, its flat head countersunk {plate.SINK_ANGLE:g} degrees and "
            "drawn here as wide all the way down.",
        ),
        DOWEL: Part(
            DOWEL, "Plate support dowel", "", "strings", "plate",
            "Dowel in the rim that the plate rests on; sets the plate's height.",
            tuple(Plan(disc(*f.at, plate.DOWEL / 2), f.end, f.seat, "maple") for f in dowels),
            HESS_DOWELS,
            f"One under each plate bolt, set into the inner rim through the soundboard and cut to the plate's height "
            f"(Hess), about {plate.CLEAR:g} mm above the board. Its diameter ({plate.DOWEL:g} mm, 5/8 in) and its "
            f"{DOWEL_BORE:g} mm bore are designs; its top is cut to the slope of the iron on it.",
        ),
    }  # fmt: skip
