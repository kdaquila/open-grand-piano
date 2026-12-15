"""The lid's prop (step 1.4c): a Steinway-style two-stage prop near the front of the bent side, its
hinge, the rail and catch that hold it folded, and the cups in the lid that its sticks stand in.

A grand's prop is hinged near the front of the bent side and folds along the rim (Robjohns; dealers).
Steinway-style, the short stick is set into the long one and turns on the same pin (Steve's). The
sticks are sold overlong and cut on the piano so each meets the lid square, its end in a brass cup
let into the lid's underside, the short stick's cup nearer the lid's edge (Vintage Case Parts;
Howard; Forté). Here the long stick is the uncut 33¾ in blank of a two-stage prop, so where its pin
stands follows from it: square to the lid at 38°, a stick that long stands about 1,340 mm from the
spine hinges' pin, which puts its foot some 90 mm in from the bent side's inside face, over the
plate's edge (on which, folded, a stick rests: Steve's). The short stick is cut to meet the lid
square at 10°.

The stick stands across the case, square to the lid, but folds along the bent side, so its hinge
turns two ways: an upright pin swivels it out from the rim (48° here), and a pin across
it lifts it. Folded, it lies towards the tail, clear of the outer rim's inside face (the bent side
curves in here, and a straight stick lies along its chord), on a rail screwed to the rim, held by a
catch. On the short stick, both sticks swivel out; the long one stays down, lying across the plate,
and the short one lifts out of it.
Sources: docs/research/shell.md.
"""

import math

from model import case, frame, lid, placement, shell
from model.section_types import Part
from model.shapes import Plan, Point

STEVES_PROPS = (
    "Steve's Piano Service, piano music desks (a Steinway-style prop with a short stick set in; stock sticks "
    "30 by 2½ by ⅞ in and 22 by 2 by ⅞ in, maple; a rubber-headed tack on the stick where it rests on the "
    "plate). https://www.stevespianoservice.com/Online-Piano-Parts-Catalog/piano-music-desks.htm (read 2026-12-13)"
)
VINTAGE = (
    "Vintage Case Parts, Two-stage lid prop (the long stick 33¾ in, sold to be cut to meet the lid at 90°). "
    "http://www.vintagecaseparts.com/product/two-stage-lid-prop/ (read 2026-12-13)"
)
HOWARD_CUPS = (
    "Howard Piano Industries, Grand piano lid support cups (brass, 1 5/32 in across). "
    "https://www.howardpianoindustries.com/grand-piano-lid-support-cups/ (read 2026-12-13)"
)
FORTE = (
    "Forté Piano Gallery, Technical Tuesday: piano lid props, 2011 (dealer's blog: the short stick in the cup "
    "nearest the lid's edge). https://relativekeys.blogspot.com/2011/09/technical-tuesday-piano-lid-props.html "
    "(read 2026-12-13)"
)

INCH = 25.4
LONG = 33.75 * INCH  # the long stick, the two-stage prop's blank uncut (Vintage Case Parts)
WIDTH = 2.5 * INCH  # the long stick's section, 2½ by ⅞ in (Steve's stock stick)
THICK = 0.875 * INCH
SHORT_WIDTH = 1.25 * INCH  # the short stick, ⅞ in thick, narrowed to sit in a slot in the long one (design)
SLOT = 1.0  # the slot's clearance each side of the short stick (design)
FELT = 3.0  # the felt button on the long stick's end (design)
CUP = 1.15625 * INCH  # the cups, 1 5/32 in across (Howard)
CUP_DEEP = 3.0  # let flush into the lid's underside (design)

X_PIN = 850.0  # the hinge's pin along x, where the bent side starts to curve in (design)
Y_PIN = lid.RIM_TOP - 40.0  # and its height: the folded stick under the rim's top, over the plate (design)
FOLD = 42.0  # the folded stick's heading, degrees from x towards the bass: along the bent side (design)
CLEAR = 15.0  # the folded stick at least this far from the outer rim's inside face (design)
BRACKET = (40.0, 10.0, 25.0)  # the hinge's bracket: along the stick, thick, and past the pin inwards (design)
RAIL = (44.5, 20.8)  # the rail, along the stick and high (the prototype's)
CATCH = (29.7, 2.5, 6.0)  # the catch: along the stick, its upright's thickness, its lip over the stick (design)
INTO_RIM = 3.0  # the bracket and the rail screwed into the outer rim's inside face (as drawn: design)
SAMPLES = 40  # points along the folded stick checked against the rim
SQUARE, MISS = 0.5, 1.0  # each stick, posed, within this of square to the lid (°) and of its cup (mm)

# The pin's distance across the case from the spine hinges' pin, for the long stick (with its felt)
# to meet the lid square at the long stick's angle.
_ZA, _YA = lid.AXIS
_C = lid.UNDERSIDE - _YA  # the lid's underside above the spine hinges' pin


def reach(theta: float, z: float) -> float:
    """How long a stick from the pin, square to the lid open theta degrees, is to meet its underside."""
    t = math.radians(theta)
    return _C + (z - _ZA) * math.sin(t) - (Y_PIN - _YA) * math.cos(t)


def pin_z() -> float:
    """Where the pin stands across the case: the long stick meets the lid square at the long angle."""
    t = math.radians(lid.ANGLES[lid.LONG])
    return _ZA + (LONG + FELT - _C + (Y_PIN - _YA) * math.cos(t)) / math.sin(t)


Z_PIN = pin_z()
SHORT = reach(lid.ANGLES[lid.SHORT], Z_PIN)  # the short stick, cut to meet the lid square on the short stick
PIN = (X_PIN, Y_PIN, Z_PIN)
# The folded stick's heading in plan (x, z), and outwards across it, towards the bent side.
_F = math.radians(FOLD)
ALONG: Point = (math.cos(_F), -math.sin(_F))
OUT: Point = (math.sin(_F), math.cos(_F))


def at(t: float, w: float) -> Point:
    """A point in plan (x, z), t along the folded stick from the pin and w out across it."""
    return (X_PIN + t * ALONG[0] + w * OUT[0], Z_PIN + t * ALONG[1] + w * OUT[1])


def quad(t0: float, t1: float, w0: float, w1: float) -> tuple[Point, ...]:
    return (at(t0, w0), at(t1, w0), at(t1, w1), at(t0, w1))


def face() -> list[Point]:
    """The outer rim's inside face in plan, above the inner rim, round the bent side."""
    return [p for p in shell.offset(shell.outline(), shell.RIM) if p[0] > X_PIN / 2]


def to_face(t: float, w: float) -> float:
    """How far out from the point (t, w) the outer rim's inside face is, across the stick."""
    return case.hit(at(t, w), OUT, face())[0]


def gap(t: float) -> float:
    """The folded stick's outer side from the rim's inside face, t along it."""
    return to_face(t, WIDTH / 2)


def closest() -> float:
    """Where along it the folded stick comes nearest the rim: the rail and the catch go there."""
    ts = [LONG * i / SAMPLES for i in range(SAMPLES + 1)]
    return min(ts, key=gap)


def swivel() -> float:
    """How far the hinge swivels, degrees, from folded to pointing straight across the case."""
    return 90.0 - FOLD


def lift(lid_pose: float) -> tuple[float, float]:
    """How far the long and the short stick lift, degrees from lying flat: square to the lid."""
    s = lid.stick(lid_pose)
    up = 90.0 - lid.ANGLES[s]
    return (up, 0.0) if s == lid.LONG else (0.0, up) if s == lid.SHORT else (0.0, 0.0)


# Parts drawn wholly out of middle C's cut (validate.py): the prop is near the front of the bent side.
OFF_CUT = {"103", "103A", "103B", "108", "108A", "108B", "108C", "108D"}
# The bodies: the hinge's swivel; the long stick, on it; the short stick, on the long one (the same pin).
BODY: dict[str, str] = {"108": "prop", "108C": "prop", "108A": "propShort", "108D": "lid"}
BODY_PARENT: dict[str, str | None] = {"propSwivel": None, "prop": "propSwivel", "propShort": "prop"}
BODY_ANCHOR = {"propSwivel": "keyBed", "prop": "keyBed", "propShort": "keyBed"}


def turns(lid_pose: float) -> dict[str, lid.Turn]:
    """The prop's turns from folded: the swivel about the upright pin, then each stick's lift about the
    pin across it (as folded: the swivel turns it to run along x)."""
    open_ = lid.stick(lid_pose) != 0
    up_long, up_short = lift(lid_pose)
    across = (-ALONG[1], 0.0, ALONG[0])  # the folded stick's heading crossed with up: lifts it
    return {
        "propSwivel": (PIN, (0.0, 1.0, 0.0), swivel() if open_ else 0.0),
        "prop": (PIN, across, up_long),
        "propShort": (PIN, across, up_short),
    }


def cup_z(theta: float) -> float:
    """Where a stick standing square to the lid open theta degrees meets it: across the closed lid (z)."""
    t = math.radians(theta)
    return _ZA + (Z_PIN - _ZA) * math.cos(t) + (Y_PIN - _YA) * math.sin(t)


def check() -> None:
    """The folded prop clear of the rim and of middle C's slice; the cups under the lid."""
    if min(gap(LONG * i / SAMPLES) for i in range(SAMPLES + 1)) < CLEAR:
        raise ValueError("the folded prop is closer to the bent side's inside face than its clearance")
    end_z = min(z for _, z in quad(0.0, LONG + FELT, -WIDTH / 2, WIDTH / 2))
    if end_z < placement.SLICE[1]:
        raise ValueError("the folded prop reaches into middle C's slice")
    b, t = lid.lid_band()
    for theta in lid.ANGLES[1:]:
        if not b + CUP / 2 < cup_z(theta) < t - CUP / 2:
            raise ValueError(f"the cup for {theta:g}° isn't under the lid")
    for s in (lid.SHORT, lid.LONG):
        off, short_of, from_cup = fit(s)
        if off > SQUARE or abs(short_of) > MISS or from_cup > MISS:
            raise ValueError(f"the stick for pose {s} doesn't meet the lid square in its cup")


def parts() -> dict[str, Part]:
    """The prop, its hinge, its rail and catch, and the lid's cups, by number."""
    check()
    lo, hi = Y_PIN - THICK / 2, Y_PIN + THICK / 2  # the folded sticks, flat
    slot = SHORT_WIDTH / 2 + SLOT
    long_plan = (
        at(0.0, -WIDTH / 2), at(LONG, -WIDTH / 2), at(LONG, WIDTH / 2), at(0.0, WIDTH / 2),
        at(0.0, slot), at(SHORT + SLOT, slot), at(SHORT + SLOT, -slot), at(0.0, -slot),
    )  # fmt: skip
    bl, bt, bin_ = BRACKET
    bracket = (at(-bl / 2, -bin_), at(bl / 2, -bin_), at(bl / 2, to_face(bl / 2, 0.0) + INTO_RIM),
               at(-bl / 2, to_face(-bl / 2, 0.0) + INTO_RIM))  # fmt: skip
    tr = closest()
    rl, rh = RAIL
    r0, r1 = tr - rl / 2, tr + rl / 2
    rail_top = lo - FELT
    rail = (at(r0, -WIDTH / 2 - 5.0), at(r1, -WIDTH / 2 - 5.0), at(r1, to_face(r1, 0.0) + INTO_RIM),
            at(r0, to_face(r0, 0.0) + INTO_RIM))  # fmt: skip
    cl, ct, lip = CATCH
    c0, c1 = tr - cl / 2, tr + cl / 2
    out = WIDTH / 2 + 1.0
    cups = tuple(
        Plan(frame.disc(X_PIN, cup_z(theta), CUP / 2), lid.UNDERSIDE, lid.UNDERSIDE + CUP_DEEP, "brass")
        for theta in lid.ANGLES[1:]
    )
    gaps = f"{gap(tr):.0f} mm"
    return {
        "103": Part(
            "103",
            "Lid prop rail",
            "",
            "lid",
            "keyBed",
            "Rail that holds the folded lid prop.",
            (Plan(rail, rail_top - rh, rail_top, "maple"),),
            src="design",
            note=f"A block screwed to the outer rim's inside face where the folded prop comes nearest it ({gaps}); "
            "its size is the prototype's, its place a design.",
        ),
        "103A": Part(
            "103A",
            "Lid prop rail felt",
            "",
            "lid",
            "keyBed",
            "Felt on the lid prop rail.",
            (Plan(quad(r0, r1, -WIDTH / 2, WIDTH / 2), rail_top, lo, "felt_green"),),
            src="design",
            note="Under the folded stick: a design.",
        ),
        "103B": Part(
            "103B",
            "Lid catch",
            "",
            "lid",
            "keyBed",
            "Catch that holds the lid prop in place when stowed.",
            (
                Plan(quad(c0, c1, out, out + ct), rail_top, hi + 3.0, "brass"),
                Plan(quad(c0, c1, WIDTH / 2 - lip, out + ct), hi + 0.5, hi + 3.0, "brass"),
            ),
            src="design",
            note="A brass spring catch on the rail, its lip over the stick's outer edge; it lets the stick swivel "
            "out from under it. A design.",
        ),
        "108": Part(
            "108",
            "Lid prop",
            "Long stick",
            "lid",
            "keyBed",
            "The long stick that holds the lid open.",
            (Plan(long_plan, lo, hi, "lacquer2"),),
            f"{STEVES_PROPS}; {VINTAGE}; {lid.ROBJOHNS}",
            f"The two-stage prop's {LONG / INCH:g} in ({LONG:.0f} mm) blank uncut, {WIDTH / INCH:g} by "
            f"{THICK / INCH:g} in (Steve's stock section), slotted for the short stick. Its pin stands where it "
            f"meets the lid square at {lid.ANGLES[lid.LONG]:g}° (Robjohns), {Z_PIN - _ZA:.0f} mm across from the "
            "spine hinges' pin: a design.",
        ),
        "108C": Part(
            "108C",
            "Lid prop button",
            "",
            "lid",
            "keyBed",
            "Bumper on the lid prop.",
            (Plan(quad(LONG, LONG + FELT, -WIDTH / 2, WIDTH / 2), lo, hi, "felt"),),
            src="design",
            note=f"Felt on the long stick's end, {FELT:g} mm, where it meets its cup: a design.",
        ),
        "108A": Part(
            "108A",
            "Short lid prop",
            "",
            "lid",
            "keyBed",
            "The short stick, for holding the lid partly open.",
            (Plan(quad(0.0, SHORT, -SHORT_WIDTH / 2, SHORT_WIDTH / 2), lo, hi, "lacquer"),),
            f"{STEVES_PROPS}; {lid.ROBJOHNS}",
            f"Set into a slot in the long stick, on its pin (Steinway-style, Steve's). Cut to {SHORT:.0f} mm to "
            f"meet the lid square at {lid.ANGLES[lid.SHORT]:g}° (Robjohns), from the 22 in stock stick; "
            f"{SHORT_WIDTH / INCH:g} by {THICK / INCH:g} in, narrower than Steve's 2 in, to fit the slot: a design.",
        ),
        "108B": Part(
            "108B",
            "Lid prop hinge",
            "",
            "lid",
            "keyBed",
            "Hinge the lid props swing on.",
            (Plan(bracket, lo - 1.0 - bt, lo - 1.0, "brass"),),
            src="design",
            note="A brass bracket screwed to the outer rim's inside face, reaching in under the sticks' pin, which "
            f"turns two ways: an upright pin swivels the sticks {swivel():.0f}° out from the rim, and a pin across "
            "them lifts them (the pins are inside it, not drawn). A design: no source gives one.",
        ),
        "108D": Part(
            "108D",
            "Lid prop cup",
            "",
            "lid",
            "keyBed",
            "Brass cups in the lid's underside that the sticks stand in.",
            cups,
            f"{HOWARD_CUPS}; {FORTE}",
            f"Two, {CUP:.1f} mm across (Howard), let flush into the lid's underside where each stick meets it "
            "square, the short stick's nearer the lid's edge (Forté); their depth is a design.",
        ),
    }


PARENT = lid.BODY_PARENT | BODY_PARENT


def fit(s: int) -> tuple[float, float, float]:
    """How the stick the lid stands on in pose s meets it, posed by the bodies' turns (as Blender's
    pivots turn them, not as worked out above): its angle off square to the lid (degrees), its end's
    distance from the lid's underside (mm, + short of it), and from its cup's middle (mm)."""
    ts = lid.turns(s) | turns(s)
    body, length = ("prop", LONG + FELT) if s == lid.LONG else ("propShort", SHORT)
    foot = lid.carried(PIN, body, ts, PARENT)
    end = lid.carried(at3(length), body, ts, PARENT)
    d = [e - f for e, f in zip(end, foot, strict=True)]
    under = lid.carried((X_PIN, lid.UNDERSIDE, _ZA), "lid", ts, PARENT)
    up = [a - b for a, b in zip(lid.carried((X_PIN, lid.UNDERSIDE + 1.0, _ZA), "lid", ts, PARENT), under, strict=True)]
    off = math.degrees(math.acos(min(1.0, sum(a * b for a, b in zip(d, up, strict=True)) / math.hypot(*d))))
    short_of = sum((u - e) * n for u, e, n in zip(under, end, up, strict=True))
    cup = lid.carried((X_PIN, lid.UNDERSIDE, cup_z(lid.ANGLES[s])), "lid", ts, PARENT)
    return off, short_of, math.dist(end, cup)


def at3(t: float) -> lid.Vec3:
    """A point t along the folded sticks' middle, in 3D."""
    x, z = at(t, 0.0)
    return (x, Y_PIN, z)


def report(moved: dict[str, float]) -> list[list[object]]:
    """What the prop works out to, as [label, value, unit] rows, the anchors moved as the build's
    (section.anchor_offsets)."""
    ts = lid.turns(lid.LONG)
    corner = lid.carried((X_PIN, lid.TOP, lid.lid_band()[1]), "lid", ts, PARENT)  # the lid's treble edge, on top
    rows: list[list[object]] = [
        ["Lid prop's pin, across from the spine hinges' pin", Z_PIN - _ZA, "mm"],
        ["Long stick, with its felt (the 33¾ in blank)", LONG + FELT, "mm"],
        ["Short stick, cut square to the lid at 10°", SHORT, "mm"],
        ["Folded prop's closest to the bent side's inside face", gap(closest()), "mm"],
        ["Lid's treble edge on the long stick, above the floor", corner[1] + moved["keyBed"], "mm"],
    ]
    for s, name in ((lid.SHORT, "short"), (lid.LONG, "long")):
        off, short_of, from_cup = fit(s)
        rows += [
            [f"On the {name} stick: the stick off square to the lid", off, "°"],
            [f"On the {name} stick: its end short of the lid's underside", short_of, "mm"],
            [f"On the {name} stick: its end from its cup's middle", from_cup, "mm"],
        ]
    return rows
