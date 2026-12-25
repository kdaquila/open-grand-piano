"""How the strings' pull gets from the pinblock (part 71) into the plate (73), worked out by hand (#466).

The tuning pins hold the strings and only the block holds the pins, so the block is pulled to the tail with the whole
of the strings' load. Its rear face presses flat on the iron lip the plate has there (plate.block_lip), and the
lip, a short bracket, carries that up into the web. The strings pull above the lip, so the pull also tips the block:
its rear wants down, its front up. The web's screws and the front edge's bolts hold it against that, with the wood's
friction on the iron, and take next to none of the pull itself.

strength/pinblock.py works the same out as a frame, to say what each screw takes and how the web bends.

Millimetres, newtons and N/mm²."""

import math
from dataclasses import dataclass
from functools import cache

from model import plate, shell, string_path, wire_path

HANDBOOK = "Forest Products Laboratory, Wood Handbook, FPL-GTR-282, 2021"
READ = "read 2026-12-25"
STRENGTH = f"{HANDBOOK}, ch. 5, table 5-3a, p. 5-5, sugar maple at 12 % moisture ({READ})"
SCREWS = f"{HANDBOOK}, ch. 8, eq. 8-10a and 8-13 ({READ})"
RUBBING = f"{HANDBOOK}, ch. 4, pp. 4-19 and 4-20 ({READ})"

ALONG_GRAIN = 54.0  # crushing strength along the grain (STRENGTH)
ACROSS_GRAIN = 10.1  # across the grain, where it starts to dent for good (STRENGTH)
LASTING = 0.6  # the share of a short test's strength wood keeps for ten years (the same handbook, p. 5-40, read mostly
# off bending tests; for crushing along the grain an estimate)
DENSE = 0.63  # sugar maple's specific gravity (the same, table 5-3a)
FRICTION = 0.3, 0.5  # smooth dry wood sliding on a hard smooth surface (RUBBING)
STEEL_SIDE = 1.25  # a screw through a metal plate holds this much more sideways (the same handbook, ch. 8)
WOOD_STIFF = 12_600.0, 1_250.0  # E along the grain, and across it a tenth (the same, table 5-1: 0.132 and 0.065 of it
# the two ways across, whose mean this is)

IRON_LIMIT = 70.0  # the most tension allowed in the plate's iron (the owner's limit): a third of class 30's 207
UNEVEN = 1.25  # the hardest-pulled stretch against the average (estimate, until every note is laid out, #65)


@dataclass(frozen=True)
class Load:
    """What the pinblock's joint with the plate carries. Pulls are per mm along the block."""

    pull: float  # the average
    peak: float  # and the hardest-pulled stretch's
    contact: float  # how high the wood's flat bearing on the lip is
    end_grain: float  # and how much of that is plies whose grain runs along the strings
    bearing: float  # the pressure on the lip, shared evenly over it, the average pull
    ends: float  # the pressure on those plies' end grain alone, at the peak: the wood's stiffer way takes nearly all
    lip: float  # the lip's bending tension just under its root's round, at the peak
    root: float  # and where it joins the web, the round left out
    arm: float  # how far above the lip's middle the strings pull
    friction: float  # the friction on the lip that alone would hold the block's rear up
    pulled: float  # what is left for each web screw to hold, pulled out of the wood, at the least friction (N)
    screw: float  # what each web screw would carry sideways with no lip, sharing evenly with the front bolts
    holds: float  # and what one can: its proportional limit sideways


def bearing(at: plate.FrameAt) -> tuple[float, float]:
    """The heights the block's rear lies flat on the lip between: from the tip's round up to the block's planed edge."""
    (_, web), (_, tip), *_ = plate.block_lip(at)
    return tip + plate.BLOCK_LIP_ROUND, web - plate.BLOCK_RELIEF


def end_grain(at: plate.FrameAt) -> float:
    """How much of that height is plies whose grain runs along the strings (string_path.parts: the odd ones)."""
    lo, hi = bearing(at)
    _, bottom, top = at.pinblock
    ply = (top - bottom) / string_path.PLIES
    odd = [(bottom + k * ply, bottom + (k + 1) * ply) for k in range(1, string_path.PLIES, 2)]
    return sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in odd)


def bending(at: plate.FrameAt, pull: float, y: float) -> float:
    """The lip's bending tension in its front face at a height, `pull` a mm along it pressing evenly on its bearing."""
    lo, hi = bearing(at)
    (_, web), _, _, _ = plate.block_lip(at)
    root, tip = plate.BLOCK_LIP
    thick = root - (root - tip) * (web - y) / plate.BLOCK_LIP_DOWN
    under = max(0.0, min(y, hi) - lo)
    moment = pull / (hi - lo) * under * (y - lo - under / 2)
    return 6 * moment / thick**2


@cache
def load(at: plate.FrameAt) -> Load:
    lo, hi = bearing(at)
    pull = plate.STRING_LOAD / shell.KEYBOARD
    peak = UNEVEN * pull
    odd = end_grain(at)
    stiff, soft = WOOD_STIFF
    share = stiff * odd / (stiff * odd + soft * (hi - lo - odd))  # the plies are squeezed alike, so by stiffness
    (_, web), *_ = plate.block_lip(at)
    # The middle string leaves its coil here. The block tips until its front bears up on the web, about under the front
    # edge's pads; from there back to the lip is the lever its rear is held up by.
    strings = wire_path.wire_paths(string_path.defaults())[1].named("to the counter-bearing")[0].at(0.0)[1]
    arm = strings - (lo + hi) / 2
    screws = [b for b in plate.bosses(at) if b.into == "71"]
    web_screws = [b for b in screws if b.family == plate.ON_WEB]
    ahead = at.pinblock[0] - plate.FRONT_X
    left = plate.STRING_LOAD * max(0.0, arm - FRICTION[0] * ahead)
    return Load(
        pull, peak, hi - lo, odd, pull / (hi - lo), share * peak / odd,
        bending(at, peak, web - plate.BLOCK_LIP_ROOT), bending(at, peak, web), arm, arm / ahead,
        left / sum(b.at[0] - plate.FRONT_X for b in web_screws),
        plate.STRING_LOAD / len(screws), STEEL_SIDE * 44.13 * plate.WEB_SCREW**2,
    )  # fmt: skip


def draw_out(b: plate.Boss) -> float:
    """What pulls a web screw straight out of the block's face (N, a short test's), by SCREWS' eq. 8-10a."""
    return 108.25 * DENSE**2 * b.bolt * (b.under - b.end)


def problems(at: plate.FrameAt) -> list[str]:
    """Where the lip, or the wood on it, is loaded past what it can stand for good."""
    x, found = load(at), list[str]()
    pulls_out = min(draw_out(b) for b in plate.bosses(at) if b.family == plate.ON_WEB)
    for what, got, most in (
        ("the pinblock lip bends to", x.root, IRON_LIMIT),
        ("the pinblock's end grain is pressed on its lip to", x.ends, ALONG_GRAIN * LASTING),
        ("each web screw is pulled out of the pinblock by (N)", x.pulled, pulls_out * LASTING),
    ):
        if got > most:
            found.append(f"{what} {got:.2f}, over {most:g}")
    return found


def rows(at: plate.FrameAt) -> list[list[object]]:
    """The joint's figures, as [label, value, unit] rows."""
    x = load(at)
    return [
        ["Pinblock: the strings' pull on its lip, average", x.pull, "N/mm"],
        ["Pinblock: the same where they pull hardest (estimate)", x.peak, "N/mm"],
        ["Pinblock: how high it bears on the lip", x.contact, "mm"],
        ["Pinblock: its end grain pressed on the lip, at the most", x.ends, "MPa"],
        ["Pinblock lip: its bending tension at the web, at the most", x.root, "MPa"],
        ["Pinblock lip: the friction that alone holds the block's rear up", x.friction, ""],
        ["Pinblock: each fastener's share of the pull if there were no lip", x.screw / 1000, "kN"],
        ["Pinblock: what is left for each web screw to hold up, at the least friction", x.pulled / 1000, "kN"],
    ]


def margins(at: plate.FrameAt) -> dict[str, float]:
    """How many times over the lip and the wood could carry what they do."""
    x = load(at)
    screw = min(draw_out(b) for b in plate.bosses(at) if b.family == plate.ON_WEB)
    return {
        "iron": IRON_LIMIT / x.root,
        "end grain": ALONG_GRAIN * LASTING / x.ends,
        "screws": screw * LASTING / x.pulled if x.pulled else math.inf,
    }
