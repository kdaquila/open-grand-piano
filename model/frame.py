"""The plate in middle C's plane behind its front web, and the bolts and dowels that hold the plate: parts 74, 75
and 76, one shape for each boss they pass through (plate.py, which has the whole plate in plan, its strength and
its mass).

No source gives a plate's sections, so these are designed to fit the assembly (the owner's choice, 2026-12-13),
within what the sources give: the WNG retrofit guide's 6.4 mm under the plate, the dowels and bolts that hold it.
Sources: docs/research/frame-soundboard.md.

Imported by string_path.py, which passes in where the string path puts things (plate.FrameAt), so this module
needs nothing from it.
"""

from model import plate, soundboard
from model.placement import PLATE_TAIL
from model.plate import FrameAt
from model.section_types import Part
from model.shapes import Plan, Point, Poly, Rect, Shape, disc

WNG_PLATE = "Wessell, Nickel & Gross, Adjustable Plate System Instructions, 2009, pp. 1, 2, 4, 7 (read 2026-12-13)"
HESS_DOWELS = "J. N. Hess, Steinway O plate suspension dowels, Hess Piano blog, 2009 (read 2026-12-13)"
PTG_NOSE = "PTG forum, Nosebolts, P. Grey, E. Foote, W. Truitt, 2023 (forum; read 2026-12-13)"

MIN_CLEAR = 6.4  # mm: the plate no closer to the soundboard than 1/4 in (WNG, pp. 2, 7)

# The bolts' heads and nuts, high (mm); the rest of their sizes are in plate.py, with the bosses.
BOLT_HEAD_H = 5.5  # a 5/16 in bolt's (estimate)
NUT_H = 8.3  # a 3/8 in hex nut's
NOSE_PAST = plate.NOSE_BOLT_OVER - NUT_H  # the nose bolt's end above its nut

OFF_CUT = {"74"}  # none of the nose bolts stands in middle C's plane


def casting(at: FrameAt) -> tuple[Shape, ...]:
    """The plate in middle C's plane behind the web: the bar over the strings; the hitch plate, the sloped step up to
    the tail's panel and down again to the rim flange, one piece; and the rim flange's pad."""
    bar = plate.bar_x(0.0)
    low = at.string_y + plate.BAR_OVER
    over = Rect(bar - plate.BAR_WIDE / 2, low, plate.BAR_WIDE, plate.FRAME_TOP - low, "iron")

    front = at.hitch_x - plate.HITCH_BEFORE
    top, panel = at.hitch_top, at.hitch_top + plate.PANEL_UP
    s0, s1 = (plate.step_x(0.0) + side * plate.STEP_WIDE / 2 for side in (-1, 1))
    tail, end = plate.tail_front(), PLATE_TAIL
    wall, thick = plate.PANEL_THICK, plate.RIM_THICK
    upper: list[Point] = [
        (front, top), (s0, top), (s1, panel), (tail, panel), (tail, plate.rim_under(tail) + thick),
        (end, plate.rim_under(end) + thick),
    ]  # fmt: skip
    under: list[Point] = [
        (end, plate.rim_under(end)), (tail - wall, plate.rim_under(tail - wall)), (tail - wall, panel - wall),
        (s1, panel - wall), (s0, top - plate.HITCH_THICK), (front, top - plate.HITCH_THICK),
    ]  # fmt: skip
    pads = [b for b in plate.bosses(at) if b.family == plate.ON_RIM and b.at[1] == 0.0]
    return (
        over,
        Poly((*upper, *under), "iron"),
        *(Plan(disc(*b.at, b.pad / 2), b.under, b.seat, "iron") for b in pads),
    )


def parts(at: FrameAt) -> dict[str, Part]:
    """The nose bolts, the plate bolts and the support dowels, by number."""
    every = plate.bosses(at)
    noses = [b for b in every if b.family == plate.ON_STRUTS]
    rim = [b for b in every if b.family == plate.ON_RIM]
    dowel_foot = soundboard.rim_top() - plate.DOWEL_IN
    return {
        "74": Part(
            "74", "Nose bolt", "", "strings", "plate",
            "Bolt down through a boss on the plate and the soundboard into a beam, with a nut on the boss; ties the "
            "plate down inside its edge.",
            tuple(
                shape
                for b in noses
                for shape in (
                    Plan(disc(*b.at, b.bolt / 2), b.end, b.seat + NUT_H + NOSE_PAST, "steel"),
                    Plan(disc(*b.at, b.head / 2), b.seat, b.seat + NUT_H, "steel"),
                )
            ),
            PTG_NOSE,
            f"{len(noses)}: where the two bass struts cross (PTG), and where the middle and the first treble strut "
            "meet the hitch plate, each between two ribs; the beams follow them (#450). Their size "
            f"({plate.NOSE_BOLT:g} mm, 3/8 in) and places are designs; their nuts are drawn round.",
        ),
        "75": Part(
            "75", "Plate bolt", "", "strings", "plate",
            "Bolt that fixes the plate to the rim, down through a support dowel.",
            tuple(
                shape
                for b in rim
                for shape in (
                    Plan(disc(*b.at, b.bolt / 2), b.end, b.seat, "steel"),
                    Plan(disc(*b.at, b.head / 2), b.seat, b.seat + BOLT_HEAD_H, "steel"),
                )
            ),
            WNG_PLATE,
            f"About {plate.BOLT:g} mm (WNG), {len(rim)} round the rim flange (a design). Each goes down its dowel's "
            "middle into the inner rim, as the prototype drew it (a design); its head's size is an estimate.",
        ),
        "76": Part(
            "76", "Plate support dowel", "", "strings", "plate",
            "Dowel in the rim that the plate rests on; sets the plate's height.",
            tuple(Plan(disc(*b.at, plate.DOWEL / 2), dowel_foot, b.under, "maple") for b in rim),
            HESS_DOWELS,
            f"One under each plate bolt, set into the inner rim through the soundboard and cut to the plate's height "
            f"(Hess), about {plate.CLEAR:g} mm above the board. Its diameter ({plate.DOWEL:g} mm, 5/8 in) is a "
            "design.",
        ),
    }  # fmt: skip
