"""The sostenuto (step 2.4): the middle pedal turns the sostenuto rod, whose blade holds up the dampers
that were already up when it went down, pressed slowly, deterministically.

The rod runs across the action on a bracket screwed to the front belly rail (Igrec, Pianos Inside Out,
p. 186), in front of the dampers' top flanges. Each top flange carries a sostenuto tab, pinned so it
folds down and springs back (p. 325). At rest the rod's blade points almost straight down, clear of
every tab; the middle pedal turns it until it's horizontal (p. 187), its tip under the tabs. A tab that
was up when the blade came round is above it, and when its key rises the tab lands on the blade: the
damper is held up. A tab that was down is under it: when its key lifts it again, it meets the blade's
underside and folds, so the damper rises and falls as usual (pp. 186-187: no bleed-through).

Which side of the blade a tab is on is history: the same pedal and key can leave a damper held or not.
So a pose says it (Pose.held), and the drawing remembers it from the order the pedals and the key moved in
(held_after): the blade coming round under a raised tab holds it; the blade swinging back out from
under the tabs, about half way up the pedal's travel (p. 187), lets it go.

The middle pedal turns on its pin as the damper pedal does (pedals.py) and lifts its pedal rod into the
front of a rocker under the key bed, which turns on a shaft running across to beside the underlever
tray; its arm there lifts the sostenuto dowel through the key bed, under the lever on the rod's end, and
the lever turns the rod. The regulation, hardcoded to Igrec's figures: almost no lost motion at the
pedal (p. 188); the blade horizontal at full travel, which places the rocker's stop felt (p. 187); the
blade's tip just under 1.5 mm over an idle tab as it turns (p. 188), which places the rod's height; the
blade under half the tab's length (p. 188), which places it front to back.

Coordinates are the section's: the pedal and its rod in the floor's frame, the rocker and the dowel in
the key bed's, the sostenuto rod and the tab in the keyboard's. The chain's turns and lifts don't
depend on the anchors or the parameters; the rods are cut to length for them.
"""

from dataclasses import dataclass
from functools import lru_cache

from model import damper, pedals, placement
from model.action import OWNER, PIO, Pose, Rig, boundary, moved_loop, overlap, rect, top_over
from model.damper import DamperRig, Lift, LiftMoves, moved_part_shape
from model.section_types import Part
from model.shapes import Band, Circle, Line, Loop, Point, Poly, Rect, Shape

# The regulation (Igrec, Pianos Inside Out, 2013).
FREE_PLAY = 0.5  # mm at the pedal's front before the rod turns: lost motion eliminated "almost completely" (p. 188)
IDLE_CLEAR = 1.4  # mm: the blade's tip over an idle tab as the rod turns, just under 1.5 mm (p. 188)
BLADE_REST = 15.0  # degrees from straight down, towards the tabs: almost downward, under 20 (pp. 187-188)
TURN = 90.0 - BLADE_REST  # the rod's turn at full travel: the blade horizontal ("almost", p. 187)

# The rod, its blade and the tab: a design, as small as the damper's lift leaves room for. The tab
# reaches TAB_OUT in front of the top flange, and the blade under half of it (p. 188).
ROD_R = 2.5
BLADE_OUT = 1.2  # the blade, beyond the rod
BLADE_T = 0.5
TAB_OUT = 1.2
TAB_IN = 1.6  # into the top flange's slot, where it's pinned
TAB_H = 0.8
TAB_DOWN = 2.0  # the tab's top below the top flange's
REACH = ROD_R + BLADE_OUT  # the blade's tip, from the rod's axis
FLANGE_X = damper.FLANGE[0]
TAB_END = FLANGE_X - TAB_OUT
ROD_X = TAB_END + TAB_OUT / 2 - REACH  # the blade's tip under the middle of the tab, horizontal

# The lever on the rod's end, which the dowel turns, and the dowel: rod-relative, so the chain is the
# same whatever the rod's height.
LEVER_A = 5.0  # the lever's length from the rod's axis
LEVER_W = 2.0
LEVER_REST = -TURN / 2  # its angle at rest (degrees from the tail), so it ends as far above
DOWEL = 3.6  # mm across
DOWEL_DX = 4.85  # its middle behind the rod's axis

# The rocker under the key bed (in the key bed's frame), and where the middle pedal's chain runs.
SHAFT: Point = (622.0, 597.5)
SHAFT_R = 3.5
ARM_Y, ARM_H = 591.0, 7.0  # the rocker's arms: underside and depth
ARM_TOP = ARM_Y + ARM_H
ARM_FRONT = 451.0
ARM_REAR = SHAFT[0] + 5.0
LEATHER = (457.4, ARM_Y - 3.6, 17.8, 3.6)  # under the front arm, where the pedal rod's nut pushes
STOP_FELT = (453.0, 38.0)  # on the front arm: x and length; its thickness is solved
DOWEL_X = ROD_X + DOWEL_DX
Z_PEDAL = placement.PEDAL_Z["middle"]
Z_LINK: Band = (146.0, 158.0)  # the rocker's rear arm, the dowel and the rod's lever: past the tray
Z_ROD: Band = (placement.SLICE[0], Z_LINK[1])
Z_BLADE: Band = (placement.SLICE[0], placement.BESIDE[0] - 0.45)  # clear of the bracket beside middle C
KEY_BED_UNDERSIDE = placement.KEY_BED_UNDERSIDE
DEPTH_MAX = pedals.DEPTH_MAX


# The rod's blade and lever, rod-relative (its axis at the origin), turned by a from rest.


def blade_loop(a: float) -> Loop:
    """The blade at rest pointing BLADE_REST from straight down towards the tabs, turned by a."""
    t = BLADE_T / 2
    return moved_loop(rect(-t, -REACH, 2 * t, REACH - ROD_R / 2), (((0.0, 0.0), BLADE_REST + a),))


def lever_loop(a: float) -> Loop:
    w = LEVER_W / 2
    return moved_loop(rect(-1.0, -w, LEVER_A + 1.0, 2 * w), (((0.0, 0.0), LEVER_REST + a),))


def bottom_over(loop: Loop, x0: float, x1: float) -> float:
    """The lowest point of an outline over x0..x1."""
    return -top_over([(x, -y) for x, y in loop], x0, x1)


def reaches(loop: Loop, x: float) -> bool:
    return max(px for px, _ in loop) > x + 1e-9


@lru_cache(maxsize=1)
def sweep_low() -> float:
    """The lowest the blade comes over a tab as the rod turns (below its axis, rod-relative): where the
    idle tab's clearance is measured (p. 188)."""
    x0, x1 = TAB_END - ROD_X, FLANGE_X - ROD_X
    blades = [blade_loop(i * TURN / 2000) for i in range(2001)]
    return min(bottom_over(b, x0, x1) for b in blades if reaches(b, x0))


@lru_cache(maxsize=1)
def dowel_top() -> float:
    """The dowel's top at rest, rod-relative: on the lever."""
    x = DOWEL_DX - DOWEL / 2
    return boundary(lambda y: overlap(rect(x, y - 10.0, DOWEL, 10.0), lever_loop(0.0)), -20.0, 0.0)[0]


@lru_cache(maxsize=1)
def catch_turn() -> float:
    """The rod's turn where its blade's tip comes under a tab: past this a tab is above or below it."""
    return boundary(lambda a: reaches(blade_loop(a), TAB_END - ROD_X), 0.0, TURN)[1]


# The middle pedal's chain.


@dataclass(frozen=True)
class Chain:
    """Where a press of the middle pedal leaves its chain: turns in degrees (anticlockwise), lifts in mm."""

    pedal: float
    rod: float  # the pedal rod's lift
    rocker: float
    dowel: float
    turn: float  # the sostenuto rod's


REST = Chain(0.0, 0.0, 0.0, 0.0, 0.0)


def nut_loop(gap: float, lift: float) -> Loop:
    x, w, h = pedals.NUT
    return rect(x, LEATHER[1] - gap - h + lift, w, h)


def rocker_angle(nut: Loop) -> float:
    """The rocker at rest, or turned front up (clockwise) where the pedal rod's nut pushes it."""
    leather = rect(*LEATHER)

    def clear(a: float) -> bool:
        return not overlap(moved_loop(leather, ((SHAFT, a),)), nut)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, -20.0)[1]


def rear_arm() -> Loop:
    return rect(DOWEL_X - 8.0, ARM_Y, ARM_REAR - DOWEL_X + 8.0, ARM_H)


def dowel_lift(rocker: float) -> float:
    """The dowel standing on the rocker's rear arm, lifted as far as the arm pushes it."""
    arm = moved_loop(rear_arm(), ((SHAFT, rocker),))
    x = DOWEL_X - DOWEL / 2

    def clear(q: float) -> bool:
        return not overlap(arm, rect(x, ARM_TOP + q, DOWEL, 10.0))

    return 0.0 if clear(0.0) else boundary(clear, 0.0, 30.0)[1]


def rod_turn(dowel: float) -> float:
    """The rod turned (anticlockwise) as far as the dowel pushes its lever."""
    top = rect(DOWEL_DX - DOWEL / 2, dowel_top() - 10.0 + dowel, DOWEL, 10.0)

    def clear(a: float) -> bool:
        return not overlap(lever_loop(a), top)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, 120.0)[1]


def chain_from_rod(gap: float, rod: float, pedal: float = 0.0) -> Chain:
    rocker = rocker_angle(nut_loop(gap, rod))
    dowel = dowel_lift(rocker)
    return Chain(pedal, rod, rocker, dowel, rod_turn(dowel))


@lru_cache(maxsize=256)
def chain(gap: float, depth: float) -> Chain:
    if depth == 0.0:
        return REST
    a = pedals.pedal_angle(depth)
    return chain_from_rod(gap, pedals.rod_lift(a), a)


@dataclass(frozen=True)
class SostenutoRig:
    """The middle pedal's chain at rest, regulated: the same whatever the parameters' values."""

    nut_gap: float  # mm between the rod's nut and the rocker's leather at rest
    travel: float  # mm at the pedal's front, down to the stop felt
    stop_felt: float


@lru_cache(maxsize=1)
def rig() -> SostenutoRig:
    start = boundary(lambda r: chain_from_rod(0.0, r).turn > 0.0, 0.0, 30.0)[1]
    gap = pedals.rod_lift(pedals.pedal_angle(FREE_PLAY)) - start
    travel = boundary(lambda s: chain(gap, s).turn >= TURN, FREE_PLAY, DEPTH_MAX)[1]
    rocker = chain(gap, travel).rocker
    x, length = STOP_FELT

    def too_thick(t: float) -> bool:
        felt = moved_loop(rect(x, ARM_TOP, length, t), ((SHAFT, rocker),))
        return max(y for _, y in felt) > KEY_BED_UNDERSIDE

    return SostenutoRig(gap, travel, boundary(too_thick, 0.0, KEY_BED_UNDERSIDE - ARM_TOP)[0])


def travel() -> float:
    return rig().travel


def posed_chain(p: Pose) -> Chain:
    """Where the press p leaves the middle pedal's chain: its depth no further than the stop felt."""
    r = rig()
    return chain(r.nut_gap, min(max(p.sostenuto, 0.0), r.travel))


# The rod and the tab, placed for the damper.


def tab_top(d: DamperRig) -> float:
    """The tab's top at rest: TAB_DOWN under the top flange's."""
    _, _, fh = damper.FLANGE
    return d.bottom + damper.UNDER_THICK - 2.0 + fh - TAB_DOWN


def rod_axis(d: DamperRig) -> Point:
    """The rod's axis: IDLE_CLEAR over the idle tab's top, where the blade comes lowest over it."""
    return (ROD_X, tab_top(d) + IDLE_CLEAR - sweep_low())


def tab_loop(d: DamperRig) -> Loop:
    return rect(TAB_END, tab_top(d) - TAB_H, TAB_OUT + TAB_IN, TAB_H)


def tab_pin(d: DamperRig) -> Point:
    return (FLANGE_X + TAB_IN - 0.6, tab_top(d) - TAB_H / 2)


def blade_at(d: DamperRig, turned: float) -> Loop:
    rx, ry = rod_axis(d)
    return [(x + rx, y + ry) for x, y in blade_loop(turned)]


def under(turned: float) -> bool:
    """Whether the blade, the rod turned so far, is under the tabs' ends."""
    return turned >= catch_turn()


def support(d: DamperRig, turned: float) -> float:
    """How far a tab resting on the blade, the rod turned so far, holds its damper up."""
    blade = blade_at(d, turned)
    return top_over(blade, TAB_END, FLANGE_X) - (tab_top(d) - TAB_H)


def free_lift(rig_: Rig, p: Pose, tray: float) -> float:
    """The damper's lift by its key and the tray alone."""
    return damper.pose(rig_, p, tray).lift


def held_after(rig_: Rig, before: Pose | None, now: Pose, tray: float) -> bool:
    """Whether the damper is held after the pose changes from before to now (Pose.held: whether it was
    held before; None if there was no before): the blade coming round under its raised tab catches it,
    and keeps it until it swings back out from under the tab. With no before (a fresh build, or the key
    and the pedal set down together), the key counts as down first: a raised tab is caught."""
    if not under(posed_chain(now).turn):
        return False
    if before is not None and under(posed_chain(before).turn):
        return before.held
    d = damper.damper_of(rig_)
    lifted = tab_top(d) - TAB_H + free_lift(rig_, now, tray)
    return lifted >= top_over(blade_at(d, posed_chain(now).turn), TAB_END, FLANGE_X) - 1e-9


def floor(rig_: Rig, p: Pose) -> float:
    """How far the blade holds the damper up (0 if it isn't held)."""
    turned = posed_chain(p).turn
    return support(damper.damper_of(rig_), turned) if p.held and under(turned) else 0.0


def hull(pts: list[Point]) -> Loop:
    """The convex hull of the points, anticlockwise."""
    pts = sorted(set(pts))

    def half(seq: list[Point]) -> list[Point]:
        out: list[Point] = []
        for p in seq:
            while (
                len(out) >= 2
                and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]))
                <= 0
            ):
                out.pop()
            out.append(p)
        return out

    lower, upper = half(pts), half(pts[::-1])
    return lower[:-1] + upper[:-1]


def fold(rig_: Rig, p: Pose, lift: float) -> float:
    """The tab's fold on its pin (anticlockwise: its end down): none, unless the blade is out and the
    tab isn't held, when it folds as far as it must to stay under the blade."""
    turned = posed_chain(p).turn
    if p.held or not under(turned):
        return 0.0
    d = damper.damper_of(rig_)
    blade = blade_at(d, turned)
    above = hull(blade + [(x, y + 20.0) for x, y in blade])  # the blade and the space over it
    pin = tab_pin(d)
    pin = (pin[0], pin[1] + lift)
    tab = [(x, y + lift) for x, y in tab_loop(d)]

    def clear(a: float) -> bool:
        return not overlap(moved_loop(tab, ((pin, a),)), above)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, 90.0)[1]


# The regulation, as met.


def measured(rig_: Rig) -> dict[str, float]:
    d = damper.damper_of(rig_)
    r = rig()
    start = boundary(lambda s: chain(r.nut_gap, s).turn > 0.0, 0.0, r.travel)[1]
    drop = boundary(lambda s: under(chain(r.nut_gap, s).turn), 0.0, r.travel)[1]
    held = damper.measured(rig_)["lift"]
    blade = blade_at(d, TURN)
    return {
        "freePlay": start,
        "travel": r.travel,
        "idleClear": rod_axis(d)[1] + sweep_low() - tab_top(d),
        "heldClear": tab_top(d) - TAB_H + held - top_over(blade, TAB_END, FLANGE_X),
        "heldLift": support(d, TURN),
        "drop": drop / r.travel,
    }


def report(rig_: Rig) -> list[list[object]]:
    """The sostenuto's regulation as met, for the Measured panel: rows of label, value, unit."""
    m = measured(rig_)
    return [
        ["Sostenuto pedal: its free play before the rod turns, at its front", m["freePlay"], "mm"],
        ["Sostenuto pedal: its travel at its front", m["travel"], "mm"],
        ["Sostenuto rod: its blade's tip over an idle tab as it turns", m["idleClear"], "mm"],
        ["Sostenuto rod: a tab held up by its key, over the blade", m["heldClear"], "mm"],
        ["Sostenuto: a held damper's lift, resting on the blade", m["heldLift"], "mm"],
        ["Sostenuto pedal let up: the dampers drop with this much of its travel left", m["drop"] * 100, "%"],
    ]


# The bodies a press of the middle pedal moves, and the tab, which folds on the damper.

BODY: dict[str, str] = {
    **{i: "sostenutoPedal" for i in ("88A-M", "88C-M")},
    **{i: "sostenutoPedalRod" for i in ("89-M", "89A-M")},
    **{i: "sostenutoRocker" for i in ("90-M", "90B-M", "90D-M")},
    "93-M": "sostenutoDowel",
    **{i: "sostenutoRod" for i in ("65", "65A", "65B")},
    "56": "sostenutoTab",
}
BODY_PARENT: dict[str, str | None] = {
    "sostenutoPedal": None, "sostenutoPedalRod": None, "sostenutoRocker": None, "sostenutoDowel": None,
    "sostenutoRod": None, "sostenutoTab": "damper",
}  # fmt: skip
BODY_ANCHOR = {
    "sostenutoPedal": "floor", "sostenutoPedalRod": "floor", "sostenutoRocker": "keyBed", "sostenutoDowel": "keyBed",
    "sostenutoRod": "keyboard", "sostenutoTab": "keyboard",
}  # fmt: skip


def body_turns(rig_: Rig, p: Pose, lift: float) -> dict[str, tuple[Point, float]]:
    """Each body's pin and its turn (degrees, anticlockwise) from rest, relative to its parent; lift:
    the damper's, which carries the tab."""
    c = posed_chain(p)
    d = damper.damper_of(rig_)
    return {
        "sostenutoPedal": (pedals.PEDAL_PIN, c.pedal),
        "sostenutoPedalRod": (pedals.FOOT, 0.0),
        "sostenutoRocker": (SHAFT, c.rocker),
        "sostenutoDowel": ((DOWEL_X, ARM_TOP), 0.0),
        "sostenutoRod": (rod_axis(d), c.turn),
        "sostenutoTab": (tab_pin(d), fold(rig_, p, lift)),
    }


def body_lifts(p: Pose) -> dict[str, float]:
    c = posed_chain(p)
    return {
        "sostenutoPedal": 0.0, "sostenutoPedalRod": c.rod, "sostenutoRocker": 0.0, "sostenutoDowel": c.dowel,
        "sostenutoRod": 0.0, "sostenutoTab": 0.0,
    }  # fmt: skip


def body_moves(rig_: Rig, p: Pose, lift: float, damper_moves: LiftMoves) -> dict[str, LiftMoves]:
    """Each body's moves from rest: its own, then (the tab) the damper's."""
    turns, lifts = body_turns(rig_, p, lift), body_lifts(p)
    out: dict[str, LiftMoves] = {b: (turns[b], Lift(lifts[b])) for b in turns}
    out["sostenutoTab"] = out["sostenutoTab"] + damper_moves
    return out


# The parts.

NAMES: dict[str, tuple[str, str, str, str]] = {
    "56": (
        "Sostenuto tab", "", "dampers",
        "Lip pinned in the damper's top flange: the sostenuto rod's blade holds it up, or it folds past the blade.",
    ),
    "65": ("Sostenuto rod", "", "dampers", "Rod turned by the middle pedal: its blade holds the dampers already up."),
    "65A": ("Sostenuto rod blade", "", "dampers", "Thin blade along the rod that the raised dampers' tabs rest on."),
    "65B": ("Sostenuto lever", "", "dampers", "Lever on the rod's end that the sostenuto dowel pushes to turn it."),
    "66": ("Sostenuto bracket", "", "dampers", "Bracket on the front belly rail that carries the sostenuto rod."),
    "90-M": ("Sostenuto rocker", "", "pedals",
             "Lever under the key bed on a shaft running across it: the pedal rod pushes one arm, the other lifts "
             "the sostenuto dowel."),
    "90B-M": ("Trapwork leather punching", "", "pedals", "Leather washer where the pedal rod meets the rocker."),
    "90D-M": ("Trapwork lever stop felt", "", "pedals", "Felt that stops the rocker, and the pedal, at full travel."),
    "92-M": ("Sostenuto rocker bracket", "", "pedals", "Brackets under the key bed that the rocker's shaft turns in."),
    "93-M": ("Sostenuto dowel", "Sostenuto linking dowel", "pedals",
             "Dowel through the key bed that pushes the sostenuto lever up."),
}  # fmt: skip

DRAWN_ROD = ("65", "65A", "65B", "66")  # after the damper, as the prototype drew the rod
DRAWN_TRAPWORK = ("92-M", "90-M", "90B-M", "90D-M", "93-M")  # after the sustain pedal's trapwork


def part(part_id: str, shapes: tuple[Shape, ...], src: str, note: str, anchor: str, across: Band) -> Part:
    name, aka, system, desc = NAMES[part_id]
    return Part(part_id, name, aka, system, anchor, desc, shapes, src, note, across=across)


def parts(rig_: Rig, p: Pose, moved: dict[str, float], lift: float, damper_moves: LiftMoves) -> dict[str, Part]:
    """The sostenuto's parts, posed by the press p; moved: how far each anchor has moved from the
    drawing (the rods are cut to fit); lift and damper_moves: the damper's, which carry the tab."""
    d = damper.damper_of(rig_)
    r = rig()
    bodies = body_moves(rig_, p, lift, damper_moves)

    def on(body: str, *shapes: Shape) -> tuple[Shape, ...]:
        return tuple(moved_part_shape(s, bodies[body]) for s in shapes)

    out: dict[str, Part] = {}
    zc = Z_PEDAL
    # The middle pedal, its rod and nut: the damper pedal's, working the rocker.
    nut_x, nut_w, nut_h = pedals.NUT
    nut_top = LEATHER[1] + moved["keyBed"] - r.nut_gap
    rod = Line(((pedals.ROD_X, nut_top - nut_h), pedals.FOOT), pedals.ROD, "steel")
    nut = Rect(nut_x, nut_top - nut_h, nut_w, nut_h, "steel", r=1.2)
    out["88A-M"] = pedals.part(
        "88A-M",
        on("sostenutoPedal", pedals.PEDAL),
        "design",
        f"{OWNER}: the ported pedal, turning on its pin.",
        "floor",
        (zc - 12.5, zc + 12.5),
    )
    out["88C-M"] = pedals.part(
        "88C-M", on("sostenutoPedal", pedals.BOOT), "estimate", "As ported.", "floor", (zc - 9.5, zc + 9.5)
    )
    out["89-M"] = pedals.part(
        "89-M", on("sostenutoPedalRod", rod), "design", f"{OWNER}: up to the rocker.", "floor", (zc - 6.0, zc + 6.0)
    )
    out["89A-M"] = pedals.part(
        "89A-M",
        on("sostenutoPedalRod", nut),
        f"{PIO}, p. 188",
        f"Set so the pedal goes down only {FREE_PLAY} mm at its front before the rod turns "
        "(lost motion eliminated almost completely).",
        "floor",
        (zc - 6.0, zc + 6.0),
    )
    # The rocker: its front arm over the pedal rod, its shaft across to its rear arm beside the tray.
    front = (zc - 10.0, zc + 10.0)
    shaft_band = (front[0] - 4.0, Z_LINK[1] + 10.0)
    rocker = (
        Rect(ARM_FRONT, ARM_Y, ARM_REAR - ARM_FRONT, ARM_H, "maple", z=front),
        Circle(*SHAFT, SHAFT_R, "steel", z=shaft_band),
        Rect(DOWEL_X - 8.0, ARM_Y, ARM_REAR - DOWEL_X + 8.0, ARM_H, "maple", z=Z_LINK),
    )
    out["90-M"] = part(
        "90-M",
        on("sostenutoRocker", *rocker),
        "design",
        f"{OWNER}: its shaft carries the middle pedal's push across to beside the underlever tray, "
        "past the damper pedal's trapwork.",
        "keyBed",
        front,
    )
    out["90B-M"] = part(
        "90B-M",
        on("sostenutoRocker", Rect(*LEATHER, "leather")),
        "design",
        f"{OWNER}: under the rocker's front, over the pedal rod's nut.",
        "keyBed",
        front,
    )
    felt_x, felt_len = STOP_FELT
    out["90D-M"] = part(
        "90D-M",
        on("sostenutoRocker", Rect(felt_x, ARM_TOP, felt_len, r.stop_felt, "felt_green")),
        f"{PIO}, p. 187",
        "Thick enough to stop the pedal where the rod's blade is horizontal.",
        "keyBed",
        front,
    )
    brackets = tuple(
        Rect(SHAFT[0] - 6.0, SHAFT[1] - 6.0, 12.0, KEY_BED_UNDERSIDE - SHAFT[1] + 6.0, "maple", z=b)
        for b in ((shaft_band[0] - 2.0, shaft_band[0] + 4.0), (shaft_band[1] - 4.0, shaft_band[1] + 2.0))
    )
    out["92-M"] = part(
        "92-M",
        brackets,
        "design",
        f"{OWNER}: screwed under the key bed at the shaft's ends.",
        "keyBed",
        brackets[0].z or front,
    )
    # The dowel, cut to reach the lever on the rod.
    rx, ry = rod_axis(d)
    top = ry + dowel_top() + moved["keyboard"] - moved["keyBed"]
    out["93-M"] = part(
        "93-M",
        on("sostenutoDowel", Rect(DOWEL_X - DOWEL / 2, ARM_TOP, DOWEL, top - ARM_TOP, "maple")),
        f"{PIO}, p. 188",
        "Through its hole in the key bed (the sostenuto linking dowel); cut to reach the lever.",
        "keyBed",
        (sum(Z_LINK) / 2 - DOWEL / 2, sum(Z_LINK) / 2 + DOWEL / 2),
    )
    # The rod, its blade and lever, and its bracket.
    blade = Poly(tuple(blade_at(d, 0.0)), "steel")
    lever = Poly(tuple((x + rx, y + ry) for x, y in lever_loop(0.0)), "steel")
    out["65"] = part(
        "65",
        on("sostenutoRod", Circle(rx, ry, ROD_R, "steel")),
        f"{PIO}, pp. 187-188",
        f"Its blade's tip {IDLE_CLEAR} mm over an idle tab as it turns (just under 1.5 mm), and under "
        "half the tab's length, horizontal; the rod a design.",
        "keyboard",
        Z_ROD,
    )
    out["65A"] = part(
        "65A",
        on("sostenutoRod", blade),
        f"{PIO}, pp. 187-188",
        f"At rest {BLADE_REST:.0f}° from straight down, towards the tabs (under 20°); horizontal at full travel.",
        "keyboard",
        Z_BLADE,
    )
    lever_band = (Z_LINK[0] + 2.0, Z_LINK[1] - 2.0)
    out["65B"] = part(
        "65B",
        on("sostenutoRod", lever),
        "design",
        f"{OWNER}: clamped on the rod's end, over the sostenuto dowel.",
        "keyboard",
        lever_band,
    )
    rail = 525.7  # the front belly rail's face
    top = 800.0 + rig_.rel  # on the front belly rail, which hangs from the plate anchor
    bracket = Poly(((rx - 3.5, ry - 3.5), (rail, ry - 3.5), (rail, top), (rail - 4.0, top), (rail - 4.0, ry + 3.5),
                    (rx - 3.5, ry + 3.5)), "brass")  # fmt: skip
    out["66"] = part(
        "66",
        (bracket,),
        f"{PIO}, p. 186",
        "Screwed to the front belly rail; its shape a design.",
        "keyboard",
        placement.BESIDE,
    )
    # The tab, pinned in the top flange's slot.
    out["56"] = part(
        "56",
        on("sostenutoTab", Poly(tuple(tab_loop(d)), "brass")),
        f"{PIO}, pp. 186-188, 325",
        f"Pinned and sprung, so it folds under the blade (p. 325); {TAB_OUT} mm in front of the top "
        "flange, the blade under half of it (p. 188); its size a design.",
        "keyboard",
        placement.ONE_NOTE,
    )
    return out


__all__ = [
    "BODY", "BODY_ANCHOR", "BODY_PARENT", "DRAWN_ROD", "DRAWN_TRAPWORK", "floor", "held_after", "parts", "report",
    "travel",
]  # fmt: skip
