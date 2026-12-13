"""The pedals (step 2.3): the lyre's three pedals and their rods, and the sustain pedal's chain to the
dampers, pressed slowly, deterministically.

The lyre stands under the middle of the keyboard (placement.py), so its left pedal, the soft pedal,
is under middle C, the sostenuto pedal beside it and the damper (sustain) pedal beside that. In
grands the pedals reach their mechanisms through the pedal rods and the trapwork, levers under the
key bed (Igrec, Pianos Inside Out, p. 76).

The sustain pedal turns on its pin in the lyre box: its front goes down and its back end lifts the
pedal rod, which pushes up the front of the trapwork lever, hinged at its back under the key bed. The
lever lifts the pitman dowel, through its hole in the key bed (p. 408), and the dowel turns the
underlever tray up on its end pin: the tray's felt lifts every underlever, and every damper rises
(damper.py). Each part rests on the one below it until that pushes it: the tray on the pitman, the
pitman on the lever, the lever on its hook.

The regulation, hardcoded to Igrec's figures: the pedal goes down FREE_PLAY at its front before any
damper lifts (3-4 mm, p. 179), which places the rod's nut; and held down it lifts the dampers as far
as the key does (p. 180), which places the lever's stop felt and so sets the pedal's travel. The
middle pedal works the sostenuto (sostenuto.py); the soft pedal is drawn idle until step 2.5.

Coordinates are the section's: the pedals and their rods in the floor's frame, the trapwork in the key
bed's, the tray in the keyboard's (damper.py). The chain's turns and lifts don't depend on the anchors;
the rod and the pitman dowel are cut to length for them, as a technician would set them.
"""

from dataclasses import dataclass
from functools import lru_cache

from model import action, damper, placement
from model.action import OWNER, PIO, Pose, Rig, boundary, moved_loop, overlap, rect, turn
from model.damper import Lift, LiftMoves, moved_part_shape
from model.section_types import Part
from model.shapes import Band, Circle, Line, Path, Point, Rect, Shape, across, translated

# The regulation (Igrec, Pianos Inside Out, 2013).
FREE_PLAY = 3.5  # mm at the pedal's front, before any damper lifts: 3-4 mm (p. 179)
TIPS_CLEAR = 1.5  # mm: the wedges' tips above the strings with the pedal held down, at least (p. 180)

# The pedal, as the prototype drew it, on its pin in the lyre box (a design).
PEDAL = Path("M 473.4,56.4 L 281.0,62.4 Q 273.8,58.8 276.2,52.9 L 473.4,48.1 Z", "brass")
PEDAL_PIN: Point = (380.0, 54.9)  # in the lyre box, half way up the pedal
FRONT: Point = (281.0, 62.4)  # the top of the pedal's front: where its travel is measured (p. 179)
FOOT: Point = (466.3, 67.1)  # the rod's foot, in its boot on the pedal's back end
BOOT = Rect(460.3, 55.2, 19.0, 13.1, "rubber", r=1.8)
REST_FELT = Rect(411.6, 41.0, 33.9, 4.8, "felt_red")
ROD_X = 466.3
ROD = 3.6  # mm, thick
NUT = (461.5, 9.5, 14.3)  # the rod's nut: its left side, width and height

# The trapwork, as ported, in the key bed's frame.
KEY_BED_UNDERSIDE = placement.KEY_BED_UNDERSIDE
LEVER = (447.3, 574.4, 273.2, 15.4)  # x, y, length, height
LEVER_PIN: Point = (718.7, 586.3)
LEVER_TOP = LEVER[1] + LEVER[3]
ROD_LEATHER = (457.4, 570.8, 17.8, 3.6)  # under the lever's front, where the rod's nut pushes
PITMAN_LEATHER = (damper.PITMAN_X - 7.7, LEVER_TOP, 15.4, 3.6)  # on the lever, under the pitman dowel
STOP_FELT = (451.4, 41.6)  # on the lever's front: x and length; its thickness is solved
PITMAN = 12.0  # mm: the pitman dowel, across (p. 408)
# The rest of the trapwork, as the prototype drew it; its hook raised so its foot meets the lever's
# underside, and the lever rests on it.
SPRING = Line(((607.7, 613.6), (614.8, 608.9), (600.5, 604.1), (614.8, 599.3), (600.5, 594.6), (607.7, 589.8)), 1.8,
              "steel")  # fmt: skip
HOOK_UP = LEVER[1] - 561.3
HOOK = Path(
    "M 501.9,623.1 L 497.2,623.1 L 497.2,564.9 Q 497.2,561.3 492.4,561.3 L 485.3,561.3 L 485.3,556.6 "
    "L 493.6,556.6 Q 501.9,556.6 501.9,564.9 Z",
    "steel",
)
BLOCK = Rect(629.0, 572.0, 110.5, 39.2, "maple")
PIVOT_PIN = Circle(718.7, 586.3, 4.2, "steel")
WASHER = Circle(718.7, 586.3, 8.3, "brass")


@dataclass(frozen=True)
class PedalRig:
    """The sustain pedal's chain at rest, regulated."""

    nut_gap: float  # mm between the rod's nut and the lever's leather at rest
    travel: float  # mm at the pedal's front, down to the stop felt
    stop_felt: float  # the stop felt's thickness


@dataclass(frozen=True)
class Chain:
    """Where a press of the sustain pedal leaves its chain: turns in degrees (anticlockwise), lifts in
    mm."""

    pedal: float
    rod: float
    lever: float
    pitman: float
    tray: float


REST = Chain(0.0, 0.0, 0.0, 0.0, 0.0)


def pedal_angle(depth: float) -> float:
    """The pedal's turn on its pin with its front gone down by depth (anticlockwise: front down)."""
    return boundary(lambda a: FRONT[1] - turn(FRONT, PEDAL_PIN, a)[1] >= depth, 0.0, 45.0)[1]


def rod_lift(angle: float) -> float:
    return turn(FOOT, PEDAL_PIN, angle)[1] - FOOT[1]


def nut_loop(gap: float, lift: float) -> list[Point]:
    x, w, h = NUT
    return rect(x, ROD_LEATHER[1] - gap - h + lift, w, h)


def lever_angle(nut: list[Point]) -> float:
    """The lever resting on its hook, or turned front up (clockwise) where the rod's nut pushes it."""
    leather = rect(*ROD_LEATHER)

    def clear(a: float) -> bool:
        return not overlap(moved_loop(leather, ((LEVER_PIN, a),)), nut)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, -20.0)[1]


def pitman_lift(lever: float) -> float:
    """The pitman dowel resting on the lever's leather, lifted as far as the lever pushes it."""
    leather = moved_loop(rect(*PITMAN_LEATHER), ((LEVER_PIN, lever),))
    x = damper.PITMAN_X - PITMAN / 2

    def clear(q: float) -> bool:
        return not overlap(leather, rect(x, PITMAN_LEATHER[1] + PITMAN_LEATHER[3] + q, PITMAN, 10.0))

    return 0.0 if clear(0.0) else boundary(clear, 0.0, 30.0)[1]


def tray_angle(d: damper.DamperRig, pitman: float) -> float:
    """The tray resting on the pitman dowel, turned front up (clockwise) as far as the dowel pushes it."""
    under = min(y for _, y in damper.cushion(d))
    top = rect(damper.PITMAN_X - PITMAN / 2, under - 10.0 + pitman, PITMAN, 10.0)

    def clear(t: float) -> bool:
        return not overlap(moved_loop(damper.cushion(d), ((damper.tray_pin(d), t),)), top)

    return 0.0 if clear(0.0) else boundary(clear, 0.0, -30.0)[1]


def chain_from_rod(d: damper.DamperRig, gap: float, rod: float, pedal: float = 0.0) -> Chain:
    lever = lever_angle(nut_loop(gap, rod))
    pitman = pitman_lift(lever)
    return Chain(pedal, rod, lever, pitman, tray_angle(d, pitman))


@lru_cache(maxsize=256)
def chain(d: damper.DamperRig, gap: float, depth: float) -> Chain:
    if depth == 0.0:
        return REST
    a = pedal_angle(depth)
    return chain_from_rod(d, gap, rod_lift(a), a)


def lift_by(d: damper.DamperRig, c: Chain) -> float:
    """The damper's lift by the tray alone, the key at rest."""
    a = damper.underlever_angle(d, 0.0, c.tray)
    return moved_loop([d.hold], damper.under_moves(d, a, c.tray))[0][1] - d.hold[1]


LIFTED = 1e-4  # mm: a damper lifted less than this still rests on the strings (the solver's rounding)


@lru_cache(maxsize=64)
def pedal_for(v_items: tuple[tuple[str, float], ...], rel: float) -> PedalRig:
    """The sustain pedal's chain for the string path's values and the anchors' difference, regulated."""
    rig = action.rig_for(v_items, rel)
    d = damper.damper_of(rig)
    # The nut: the rod's lift with the pedal FREE_PLAY down, less what it takes to start the dampers.
    start = boundary(lambda r: lift_by(d, chain_from_rod(d, 0.0, r)) > LIFTED, 0.0, 30.0)[1]
    gap = rod_lift(pedal_angle(FREE_PLAY)) - start
    # The travel: down until the dampers are as high as the key held down lifts them (p. 180).
    held = damper.measured(rig)["lift"]
    travel = boundary(lambda s: lift_by(d, chain(d, gap, s)) >= held, FREE_PLAY, 40.0)[1]
    # The stop felt, on the lever's front, meets the key bed's underside there.
    lever = chain(d, gap, travel).lever
    x, length = STOP_FELT

    def too_thick(t: float) -> bool:
        felt = moved_loop(rect(x, LEVER_TOP, length, t), ((LEVER_PIN, lever),))
        return max(y for _, y in felt) > KEY_BED_UNDERSIDE

    return PedalRig(gap, travel, boundary(too_thick, 0.0, KEY_BED_UNDERSIDE - LEVER_TOP)[0])


def pedal_of(rig: Rig) -> PedalRig:
    return pedal_for(rig.v, rig.rel)


def travel() -> float:
    """The sustain pedal's travel at the defaults."""
    return pedal_of(action.rig_of({}, 0.0)).travel


# The Pose slider's end: past the pedal's travel at any parameters' values (6-10.5 mm at their ends);
# the stop felt stops the pedal there, as a real one does.
DEPTH_MAX = 15.0


def posed_chain(rig: Rig, p: Pose) -> Chain:
    """Where the press p leaves the sustain pedal's chain: its depth no further than the stop felt."""
    pr = pedal_of(rig)
    return chain(damper.damper_of(rig), pr.nut_gap, min(max(p.sustain, 0.0), pr.travel))


def tray(rig: Rig, p: Pose) -> float:
    """The underlever tray's turn (damper.py) the press p leaves it at."""
    return posed_chain(rig, p).tray


# The regulation, as met.


def measured(rig: Rig) -> dict[str, float]:
    d = damper.damper_of(rig)
    pr = pedal_of(rig)
    start = boundary(lambda s: lift_by(d, chain(d, pr.nut_gap, s)) > LIFTED, 0.0, pr.travel)[1]
    front = (damper.TRAY_FRONT, damper.tray_top(d) - damper.TRAY_THICK)
    at_start = chain(d, pr.nut_gap, start).tray
    down = lift_by(d, chain(d, pr.nut_gap, pr.travel))
    return {
        "freePlay": start,
        "travel": pr.travel,
        "trayTravel": turn(front, damper.tray_pin(d), at_start)[1] - front[1],
        "lift": down,
        "tipsClear": down - damper.WEDGE_BELOW - 2 * rig.g.r,
    }


def report(rig: Rig) -> list[list[object]]:
    """The sustain pedal's regulation as met, for the Measured panel: rows of label, value, unit."""
    m = measured(rig)
    return [
        ["Sustain pedal: its free play before the dampers lift, at its front", m["freePlay"], "mm"],
        ["Sustain pedal: its travel at its front", m["travel"], "mm"],
        ["Underlever tray: its travel at its front before it lifts the damper", m["trayTravel"], "mm"],
        ["Sustain pedal held down: the damper's lift", m["lift"], "mm"],
        ["Sustain pedal held down: the wedges' tips above the strings", m["tipsClear"], "mm"],
    ]


# The bodies a press of the sustain pedal moves (the tray is damper.py's).

BODY: dict[str, str] = {
    **{i: "sustainPedal" for i in ("88A", "88C")},
    **{i: "sustainRod" for i in ("89", "89A")},
    **{i: "trapworkLever" for i in ("90", "90B", "90C", "90D")},
    "93": "pitman",
}
BODY_PARENT: dict[str, str | None] = {"sustainPedal": None, "sustainRod": None, "trapworkLever": None, "pitman": None}
BODY_ANCHOR = {"sustainPedal": "floor", "sustainRod": "floor", "trapworkLever": "keyBed", "pitman": "keyBed"}


def body_turns(rig: Rig, p: Pose) -> dict[str, tuple[Point, float]]:
    """Each body's pin and its turn (degrees, anticlockwise) from rest: the rod and the pitman don't
    turn."""
    c = posed_chain(rig, p)
    return {
        "sustainPedal": (PEDAL_PIN, c.pedal),
        "sustainRod": (FOOT, 0.0),
        "trapworkLever": (LEVER_PIN, c.lever),
        "pitman": ((damper.PITMAN_X, LEVER_TOP), 0.0),
    }


def body_lifts(rig: Rig, p: Pose) -> dict[str, float]:
    c = posed_chain(rig, p)
    return {"sustainPedal": 0.0, "sustainRod": c.rod, "trapworkLever": 0.0, "pitman": c.pitman}


def body_moves(rig: Rig, p: Pose) -> dict[str, LiftMoves]:
    turns, lifts = body_turns(rig, p), body_lifts(rig, p)
    return {b: (turns[b], Lift(lifts[b])) for b in turns}


# The parts.

# The lyre's three pedals: the damper pedal's parts keep the section's numbers, the others' add the
# pedal's place, middle or left.
PEDALS = {"": "right", "-M": "middle", "-L": "left"}
NAMES: dict[str, tuple[str, str, str]] = {
    "88A": ("Damper pedal", "Sustain pedal, right pedal", "The right pedal, which lifts every damper."),
    "88A-M": ("Sostenuto pedal", "Middle pedal", "The middle pedal, which holds up the dampers already raised."),
    "88A-L": ("Soft pedal", "Una corda pedal, left pedal",
              "The left pedal, which shifts the action so each hammer misses one string."),
    "88B": ("Pedal rest felt", "", "Felt the pedal rests on when not pressed."),
    "88C": ("Pedal cup rubber boot", "", "Rubber cup at the foot of the pedal rod."),
    "88D": ("Pedal pin", "", "Pin the pedal turns on, in the lyre box."),
    "89": ("Pedal rod", "", "Rod that carries the pedal's motion up to the trapwork."),
    "89A": ("Pedal rod nut", "", "Nut on the pedal rod, which pushes the trapwork lever; turned to set the free play."),
    "90": ("Trapwork lever", "", "Lever under the key bed that turns the pedal rod's push into lift on the dampers."),
    "90A": ("Trapwork spring", "", "Spring that returns the trapwork lever and pedal."),
    "90B": ("Trapwork leather punching", "", "Leather washer where the pedal rod meets the trapwork lever."),
    "90C": ("Pitman dowel cushion leather", "", "Leather under the pitman dowel."),
    "90D": ("Trapwork lever stop felt", "", "Felt that stops the trapwork lever's travel."),
    "91": ("Trapwork hook", "", "Hook that holds the trapwork lever in place."),
    "92": ("Trapwork block", "", "Block under the key bed that the trapwork lever pivots in."),
    "92A": ("Trapwork pivot pin", "", "Pin the trapwork lever pivots on."),
    "92B": ("Trapwork washer", "", "Washer on the trapwork pivot."),
    "93": ("Pitman dowel", "Trapwork link", "Dowel through the key bed that pushes the damper underlever tray up."),
}  # fmt: skip

# The order they're drawn in (later over earlier), where the prototype drew its pedal.
DRAWN = (
    *(f"{i}{s}" for s in PEDALS for i in ("88A", "88C", "89", "89A")),
    "88B", "88D", "92", "90", "92B", "92A", "90A", "93", "90C", "91", "90D", "90B",
)  # fmt: skip


def part(part_id: str, shapes: tuple[Shape, ...], src: str, note: str, anchor: str, across: Band) -> Part:
    name, aka, desc = NAMES.get(part_id) or NAMES[part_id.split("-", maxsplit=1)[0]]
    return Part(part_id, name, aka, "pedals", anchor, desc, shapes, src, note, across=across)


def parts(rig: Rig, p: Pose, moved: dict[str, float]) -> dict[str, Part]:
    """The pedals' parts, posed by the press p; moved: how far each anchor has moved from the drawing,
    which sets the rods' and the pitman dowel's lengths."""
    d = damper.damper_of(rig)
    pr = pedal_of(rig)
    bodies = body_moves(rig, p)

    def on(body: str, *shapes: Shape) -> tuple[Shape, ...]:
        return tuple(moved_part_shape(s, bodies[body]) for s in shapes)

    z = placement.PEDAL_Z
    out: dict[str, Part] = {}
    # The rods reach the trapwork, which hangs from the key bed: their nuts are set FREE_PLAY below it.
    nut_x, nut_w, nut_h = NUT
    nut_top = ROD_LEATHER[1] + moved["keyBed"] - pr.nut_gap
    for s, place in PEDALS.items():
        if place == "middle":
            continue  # the sostenuto's (sostenuto.py)
        zc = z[place]
        working = s == ""
        rod = Line(((ROD_X, nut_top - nut_h), FOOT), ROD, "steel")
        nut = Rect(nut_x, nut_top - nut_h, nut_w, nut_h, "steel", r=1.2)
        idle = "" if working else "; idle until step 2.5"
        out[f"88A{s}"] = part(
            f"88A{s}",
            on("sustainPedal", PEDAL) if working else (PEDAL,),
            "design",
            f"{OWNER}: the ported pedal, turning on its pin{idle}.",
            "floor",
            (zc - 12.5, zc + 12.5),
        )
        out[f"88C{s}"] = part(
            f"88C{s}",
            on("sustainPedal", BOOT) if working else (BOOT,),
            "estimate",
            "As ported.",
            "floor",
            (zc - 9.5, zc + 9.5),
        )
        out[f"89{s}"] = part(
            f"89{s}",
            on("sustainRod", rod) if working else (rod,),
            "design",
            f"{OWNER}: up to the trapwork lever{idle}.",
            "floor",
            (zc - 6.0, zc + 6.0),
        )
        if working:
            out[f"89A{s}"] = part(f"89A{s}", on("sustainRod", nut), f"{PIO}, p. 179",
                                  f"Set so the pedal goes down {FREE_PLAY} mm at its front before any damper lifts "
                                  "(3-4 mm).", "floor", (zc - 6.0, zc + 6.0))  # fmt: skip
        else:
            out[f"89A{s}"] = part(f"89A{s}", (nut,), "design", f"{OWNER}: level with the damper pedal's{idle}.",
                                  "floor", (zc - 6.0, zc + 6.0))  # fmt: skip
    bands = [(z[k] - 12.5, z[k] + 12.5) for k in PEDALS.values()]
    out["88B"] = part("88B", tuple(across(REST_FELT, *b) for b in bands), "estimate", "As ported.", "floor", bands[0])
    pins = [(z[k] - 16.0, z[k] + 16.0) for k in PEDALS.values()]
    out["88D"] = part("88D", tuple(across(Circle(*PEDAL_PIN, 2.5, "steel"), *b) for b in pins), "design",
                      f"{OWNER}: through each pedal, in the lyre box.", "floor", pins[0])  # fmt: skip
    # The sustain pedal's trapwork, behind its rod.
    zs = z["right"]
    lever_band = (zs - 10.0, zs + 10.0)
    x, y, length, height = LEVER
    felt_x, felt_len = STOP_FELT
    pitman_top = min(yy for _, yy in damper.cushion(d)) + moved["keyboard"] - moved["keyBed"]
    pitman_bottom = PITMAN_LEATHER[1] + PITMAN_LEATHER[3]
    lever_src = f"{PIO}, p. 180"
    out["90"] = part(
        "90",
        on("trapworkLever", Rect(x, y, length, height, "maple")),
        "estimate",
        "As ported; turns on its pivot pin.",
        "keyBed",
        lever_band,
    )
    out["90B"] = part(
        "90B", on("trapworkLever", Rect(*ROD_LEATHER, "leather")), "estimate", "As ported.", "keyBed", lever_band
    )
    out["90C"] = part(
        "90C",
        on("trapworkLever", Rect(*PITMAN_LEATHER, "leather")),
        "design",
        f"{OWNER}: on the lever, under the pitman dowel.",
        "keyBed",
        lever_band,
    )
    out["90D"] = part("90D", on("trapworkLever", Rect(felt_x, LEVER_TOP, felt_len, pr.stop_felt, "felt_green")),
                      lever_src, "Thick enough to stop the pedal where the dampers are as high as the key held "
                      "down lifts them.", "keyBed", lever_band)  # fmt: skip
    out["90A"] = part("90A", (SPRING,), "estimate", "As ported.", "keyBed", (zs - 3.0, zs + 3.0))
    out["91"] = part("91", (translated(HOOK, 0.0, HOOK_UP),), "design",
                     f"{OWNER}: the ported hook, its foot under the lever's front, which rests on it.", "keyBed",
                     (zs - 4.0, zs + 4.0))  # fmt: skip
    for i, shape, half in (("92", BLOCK, 20.0), ("92A", PIVOT_PIN, 20.0), ("92B", WASHER, 12.0)):
        out[i] = part(i, (shape,), "estimate", "As ported.", "keyBed", (zs - half, zs + half))
    out["93"] = part("93", on("pitman", Rect(damper.PITMAN_X - PITMAN / 2, pitman_bottom, PITMAN,
                                             pitman_top - pitman_bottom, "maple")),
                     f"{PIO}, p. 408", f"A {PITMAN:.0f} mm dowel; cut to reach the tray's cushion.", "keyBed",
                     (zs - PITMAN / 2, zs + PITMAN / 2))  # fmt: skip
    return out


__all__ = ["BODY", "BODY_ANCHOR", "BODY_PARENT", "DRAWN", "parts", "report", "travel", "tray"]
