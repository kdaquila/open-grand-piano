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
from dataclasses import dataclass
from typing import Literal

from model.section_parts import PARTS as PORTED
from model.section_types import Part
from model.shapes import Circle, Line, Path, Point, Poly, Rect, Shape, outlines

__all__ = ["AGRAFFE_X", "PARAMS", "PLATE_Y", "Geometry", "Param", "defaults", "geometry", "parts"]

Kind = Literal["sourced", "designed"]

# The citations the parameters use, by the short keys of docs/research/c4-shopping-list.md.
RT425 = "J. Chabassier, M. Duruflé, Physical parameters for piano modeling, INRIA RT-0425, 2012, app. A"
PIO = "M. Igrec, Pianos Inside Out, Inside Out Publishing, 2013"
POSTER = "Steinway Model D poster, yost.com/art/steinway (measured, read 2026-12-09)"
RENNER_CAT = "Renner USA, Master catalog 2026, rennerusa.com/renner-usa-master-catalog-2026.pdf (read 2026-12-10)"
RENNER_DIAGRAM = (
    "Renner USA, Selecting Replacement Hammers, grand hammer diagram, rennerusa.com/?p=290 (measured, read 2026-12-10)"
)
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
        "frontLength", "Front segment, to the tuning pin", 120, 100, 200, "mm", "designed", POSTER,
        "the middle of the unison's three pins; 90-160 mm on a Steinway D, Bösendorfer 290 and Yamaha S7. At "
        "least 100 mm, so the nearest pin stays behind the understring felt",
    ),
    Param(
        "coilHeight", "Coil above the plate", 5, 2, 10, "mm", "sourced", f"{PIO}, p. 427",
        "the restringing target, 4-6 mm: its middle",
    ),
    Param(
        "agraffeHeight", "String above the plate at the agraffe", 7, 5, 12, "mm", "designed",
        f"{PIO}, p. 439; Pianos Bolduc, Steinway agraffes, part 4053-S07 (measured photo)",
        "the owner's choice: the agraffe seats on its collar, which puts the hole's top 6.5-7.5 mm up",
    ),
    Param(
        "counterBearingAt", "Counter-bearing, in front of the agraffe", 40, 20, 70, "mm", "designed",
        f"{PIO}, pp. 452, 498",
        "under the understring felt, between the agraffe and the tuning pin, where Igrec places it",
    ),
    Param(
        "counterBearingHeight", "String above the plate at the counter-bearing", 9, 5, 15, "mm", "designed",
        f"{PIO}, p. 452",
        "above both the coil and the agraffe, so the wire climbs to it from the pin (as Igrec describes)",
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
        "blowDistance", "Blow distance, the hammer at rest", 47, 40, 55, "mm", "sourced",
        f"{PIO}, pp. 170-172 (Table 6); Kawai regulation manual, pp. 15-17 (46 mm)",
        "from the crown to the string, 45-48 mm in grands",
    ),
    Param(
        "hammerDistance", "Hammer, out along the shank", 131.5, 115, 150, "mm", "sourced",
        f"{PIO}, pp. 170-172 (Table 6)",
        "the flange's centre pin to the head's axis (the molding's middle)",
    ),
    Param(
        "bore", "Hammer bore, crown to the shank", 54, 46, 64, "mm", "sourced", f"{RENNER_CAT}, p. 21",
        "Hamburg-style hammers for the Steinway C and D: 46-55 mm in the treble set, so near its top at C4",
    ),
    Param(
        "hammerFelt", "Hammer felt at the crown", 12, 8, 16, "mm", "designed", RENNER_DIAGRAM,
        "top felt and underfelt; measured 10.5 mm at note 44 on Renner's to-scale drawing, nudged to note 40 "
        "and scaled 10% up for a concert grand",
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
PIN_STAGGER = 19.0  # between the unison's three tuning pins, along the string (as the prototype drew it)
BRIDGE_PIN = 2.44  # No. 8, the tenor (Igrec p. 477)
HITCH_PIN = 3.0  # diameter (measured on the Steinway D poster)
FELT = 3.0  # the understring felt's thickness (estimate)
REAR_FELT = 30.0  # the rear felt's length along the string, woven through it mid-segment (design)
COLLAR = 12.0  # the agraffe's round collar, across (estimate from the Bolduc photo)
HEAD = 10.5  # the agraffe's square head, across and high (measured on the Bolduc photo)
HOLE_UP = 3.5  # the agraffe's hole above the head's bottom, to the string's centre (Bolduc photo)
RIDGE = 24.0  # the counter-bearing rib's width at the plate, a rounded hump the felt lies over (estimate)
WEB_BEFORE = 40.0  # the plate's hitch-pin web starts this far in front of the hitch pin (estimate)
WEB_AFTER = 40.0  # and stays flat this far behind it (estimate)
DAMPER_FELT_UP = 8.0  # the damper felt's height above the string (estimate)
# The hammer (see the hammer parameters and docs/research/c4-shopping-list.md, item 13).
HEAD_LENGTH = 75.0  # crown to tail (Renner, treble set)
HEAD_BREADTH = 30.0  # across the felt at its widest, along the string (Renner's to-scale drawing, scaled);
# with WIDEST_AT this gives the crown its 11 mm radius (15 squared over 20), as on Renner's drawing
UNDERFELT = 2.5  # of the crown's felt (Renner's drawing)
# The profile, as hammer photos show it (the felt a teardrop, the molding a wedge inside it; estimates):
WIDEST_AT = 20.0  # the felt's widest, back from the crown
FELT_END = 50.0  # where the felt ends on the molding's tail, back from the crown
MOLDING_HALF = 6.0  # the molding's half-width at its widest, inside the felt (as wide as its tail)
MOLDING_WIDEST_AT = 30.0  # where the molding reaches its widest, back from the crown
TAIL_HALF = 6.0  # the tail's half-width, where the shank goes through
SHANK = 10.0  # the shank's thickness (estimate)
KNUCKLE = 5.3  # the knuckle's radius, as the prototype drew it
KNUCKLE_AT = 16.0  # the knuckle's centre, out along the shank from the centre pin (PIO Table 6)
KNUCKLE_DOWN = 8.0  # and below the shank's axis (estimate)


# The parts drawn here, as the prototype named them: (name, also called, system, what it does).
NAMES: dict[str, tuple[str, str, str, str]] = {
    "80": ("Bridge", "", "strings", "Hardwood rail glued to the soundboard; carries string vibration into it."),
    "73": (
        "Plate", "", "strings", "The cast-iron frame that takes the strings' combined tension (around 20 tons)."
    ),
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
    "48": ("Hammer", "", "action", "Felt-covered head that strikes the strings."),
    "60": ("Damper head", "", "dampers", "Wooden block that carries the damper felts."),
    "61": (
        "Damper felts", "", "dampers",
        "Felt that rests on the strings and stops them sounding when the key is released.",
    ),
}  # fmt: skip

# The damper head as the prototype drew it; its front bottom corner (487.1, 858.3) sits on the felt.
DAMPER_HEAD = "M 555.4,858.3 L 555.4,867.8 C 555.4,873.8 549.4,876.1 542.3,876.1 L 487.1,876.1 L 487.1,858.3 Z"


def defaults() -> dict[str, float]:
    """Each parameter at its default."""
    return {p.key: float(p.value) for p in PARAMS}


@dataclass(frozen=True)
class Geometry:
    """Where the string path's points fall, in the section's axes (mm), with the plate at PLATE_Y.

    Points are on the string's centre line: T where it leaves the middle tuning pin's coil, C at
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


def surface(part_id: str, x: float) -> float:
    """The top of a ported part's outlines at x (the highest crossing), in its drawn position."""
    part = next(p for p in PORTED if p.id == part_id)
    ys: list[float] = []
    for shape in part.shapes:
        for loop in outlines(shape):
            for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1], strict=True):
                if min(x0, x1) <= x <= max(x0, x1) and x0 != x1:
                    ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    if not ys:
        raise ValueError(f"part {part_id} doesn't reach x = {x:.1f} mm")
    return max(ys)


def geometry(v: dict[str, float]) -> Geometry:
    """The string path's points, from the parameters."""
    r = v["wireDiameter"] / 2
    A = (AGRAFFE_X, PLATE_Y + v["agraffeHeight"])
    T = (AGRAFFE_X - v["frontLength"], PLATE_Y + v["coilHeight"])
    C = (AGRAFFE_X - v["counterBearingAt"], PLATE_Y + v["counterBearingHeight"])
    xF = AGRAFFE_X + v["speakingLength"]
    xR = xF + v["bridgePinSpacing"]
    soundboard = surface("81", (xF + xR) / 2)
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


def like(part_id: str, shapes: tuple[Shape, ...], src: str, note: str) -> Part:
    """A part the prototype drew, drawn from parameters now: the same number, names and system."""
    name, aka, system, desc = NAMES[part_id]
    return Part(part_id, name, aka, system, "plate", desc, shapes, src, note)


def parts(v: dict[str, float]) -> dict[str, Part]:
    """The string path's parts, by number, drawn from the parameters."""
    g = geometry(v)
    xA, yA = g.A
    xT, yT = g.T
    xC, yC = g.C
    xF, xR, xH = g.F[0], g.R[0], g.H[0]
    r = g.r

    # The unison's three tuning pins, staggered along the string; the string leaves the middle one.
    pins = tuple(
        tilted_pin(xT + k * PIN_STAGGER, PLATE_Y, TUNING_PIN_UP, TUNING_PIN_LENGTH - TUNING_PIN_UP, TUNING_PIN,
                   TUNING_PIN_TILT)
        for k in (-1, 0, 1)
    )  # fmt: skip
    # Where the middle pin's axis is at the coil's height (it leans back).
    x_coil = xT - math.tan(math.radians(TUNING_PIN_TILT)) * (yT - PLATE_Y)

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

    x_web = xH - WEB_BEFORE
    plate_front = Poly(
        ((463.3, 820.3), (463.3, PLATE_Y), (245.3, PLATE_Y), (239.4, 852.4), (350.5, 851.2), (350.5, 820.3)), "iron"
    )
    plate_rear = Poly(
        ((x_web, g.plate_hitch - 14.0), (1670.9, 820.3), (1670.9, 832.2), (xH + WEB_AFTER, g.plate_hitch),
         (x_web, g.plate_hitch)),
        "iron",
    )  # fmt: skip

    xc = (xF + xR) / 2
    w = v["bridgeWidth"]
    bridge = Poly(
        ((xc - w / 2, surface("81", xc - w / 2)), (xc + w / 2, surface("81", xc + w / 2)), (xc + w / 2, g.cap),
         (xc - w / 2, g.cap)),
        "maple",
    )  # fmt: skip
    bridge_pins = tuple(Rect(x - BRIDGE_PIN / 2, g.cap - 8.0, BRIDGE_PIN, 13.0, "steel") for x in (xR, xF))

    x_rear_felt = (xR + xH) / 2
    rear_felt = band(g.rear_y, [x_rear_felt - REAR_FELT / 2, x_rear_felt + REAR_FELT / 2], r + 2.0, r + 2.0, "felt_red")

    # The damper: its felt sits on the string, its head (the prototype's shape) on the felt.
    xd = xA + v["damperAt"] - v["damperLength"] / 2
    yd = g.speaking_y(xA + v["damperAt"]) + r
    dx, dy = xd - 487.1, yd + DAMPER_FELT_UP - 858.3
    moved_head = Path(" ".join(shift(tok, dx, dy) for tok in DAMPER_HEAD.split()), "birch")

    # The hammer, drawn at the strike in (u, n) about the centre pin, then turned down to rest.
    D, B, hf = v["hammerDistance"], v["bore"], v["hammerFelt"]

    def head(pts: list[tuple[float, float]], m: str) -> Poly:
        """An outline of the head given as (down from the crown, half-width), mirrored about its axis."""
        side = [(D + w, B - a) for a, w in pts]
        other = [(D - w, B - a) for a, w in reversed(pts) if w > 0]
        return Poly(tuple(g.hammer(u, n) for u, n in side + other), m)

    def ring(outer: list[tuple[float, float]], inner: list[tuple[float, float]], m: str) -> Poly:
        """The felt between two outlines of the head (each as (down from the crown, half-width), in
        order down from its top, both ending where the felt ends on the tail): it wraps the inner one
        without covering it."""
        out = [(D + w, B - a) for a, w in reversed(outer)] + [(D - w, B - a) for a, w in outer if w > 0]
        inn = [(D - w, B - a) for a, w in reversed(inner[:-1])] + [(D + w, B - a) for a, w in inner[1:-1]]
        return Poly(tuple(g.hammer(u, n) for u, n in out + inn), m)

    def teardrop(a: float, top: float, half: float, end_half: float) -> float:
        """A half-width that rounds out from top to half at WIDEST_AT (a quarter ellipse), then tapers
        smoothly in to end_half at FELT_END, and stays there."""
        if a <= top:
            return 0.0
        if a <= WIDEST_AT:
            k = (WIDEST_AT - a) / (WIDEST_AT - top)
            return half * math.sqrt(max(0.0, 1 - k * k))
        if a <= FELT_END:
            k = (a - WIDEST_AT) / (FELT_END - WIDEST_AT)
            return end_half + (half - end_half) * (1 + math.cos(math.pi * k)) / 2
        return end_half

    # The felt is most of the head: a teardrop round the molding's top. The molding is a smaller
    # wedge inside it, capped with the underfelt; its tail comes out of the felt, and the shank
    # goes through the tail.
    def wedge(a: float, top: float, half: float) -> float:
        """A half-width that comes to a point at top and widens to half at MOLDING_WIDEST_AT (a parabola,
        sharp at the point and smooth at its widest), then tapers smoothly to TAIL_HALF at FELT_END."""
        if a <= top:
            return 0.0
        if a <= MOLDING_WIDEST_AT:
            k = 1 - (a - top) / (MOLDING_WIDEST_AT - top)
            return half * (1 - k * k)
        if a <= FELT_END:
            k = (a - MOLDING_WIDEST_AT) / (FELT_END - MOLDING_WIDEST_AT)
            return TAIL_HALF + (half - TAIL_HALF) * (1 + math.cos(math.pi * k)) / 2
        return TAIL_HALF

    # The felt is most of the head: a teardrop round the molding's top. The molding is a narrower
    # wedge inside it, coming to a point under the crown, capped with the underfelt; its tail comes
    # out of the felt, and the shank goes through the tail. The felts are drawn as bands round what
    # they wrap, so they never hide the wood.
    under_top = hf - UNDERFELT

    def points(top: float, f: Callable[[float], float]) -> list[tuple[float, float]]:
        a_s = sorted({top + (FELT_END - top) * i / 60 for i in range(61)} | {WIDEST_AT, MOLDING_WIDEST_AT})
        return [(a, f(a)) for a in a_s if a >= top]

    felt_out = points(0.0, lambda a: teardrop(a, 0.0, HEAD_BREADTH / 2, TAIL_HALF))
    under_out = points(under_top, lambda a: wedge(a, under_top, MOLDING_HALF + UNDERFELT))
    wood_top = points(hf, lambda a: wedge(a, hf, MOLDING_HALF))
    top_felt = ring(felt_out, under_out, "felt")
    under = ring(under_out, wood_top, "felt_under")
    tail = HEAD_LENGTH - TAIL_HALF  # the tail's end is rounded off

    def molding_half(a: float) -> float:
        if a <= tail:
            return wedge(a, hf, MOLDING_HALF)
        return math.sqrt(max(0.0, TAIL_HALF**2 - (a - tail) ** 2))

    molding_a = sorted(
        {hf + (HEAD_LENGTH - hf) * i / 80 for i in range(81)} | {a for a, _ in wood_top} | {MOLDING_WIDEST_AT, tail}
    )
    molding = head([(a, molding_half(a)) for a in molding_a], "maple")
    shank_end = D + TAIL_HALF
    shank = Poly(
        tuple(g.hammer(u, n) for u, n in ((0.0, -SHANK / 2), (shank_end, -SHANK / 2), (shank_end, SHANK / 2),
                                          (0.0, SHANK / 2))),
        "birch",
    )  # fmt: skip
    kx, ky = g.hammer(KNUCKLE_AT, -KNUCKLE_DOWN)
    px, py = g.pivot

    return {
        "44": like(
            "44",
            (Rect(px - 20.0, py - 7.7, 28.5, 15.4, "maple", 1.8),),
            "estimate",
            "The prototype's flange, moved to the centre pin the hammer swings on.",
        ),
        "46": like(
            "46",
            (shank,),
            f"{PIO}, pp. 170-172 (Table 6)",
            "Its length follows the hammerDistance parameter; its thickness is an estimate. Drawn in birch's "
            "colour to set it apart from the molding (shanks are maple or hornbeam).",
        ),
        "47": like(
            "47",
            (Circle(kx, ky, KNUCKLE, "leather"),),
            f"{PIO}, pp. 170-172 (Table 6)",
            "16 mm out from the centre pin (Table 6); its size and drop below the shank are estimates.",
        ),
        "48": like(
            "48",
            (top_felt, under, molding),
            "design",
            "Drawn at rest, swung down from the strike, where its head stands square to the string. Its sizes are "
            "designs from Renner's catalogue and to-scale drawing (see the hammer parameters and the shopping "
            "list, item 13).",
        ),
        "73": like(
            "73",
            (plate_rear, plate_front),
            "estimate",
            "Ported from the prototype, except its top along the string: flat at the plate anchor in front, and "
            "under the hitch pin where the string path puts it. Drawn from sources in step 1.3.",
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
            f"{PIO}, p. 36 (width)",
            "Its height is a design (the bridgeHeight parameter); it stands on the soundboard as ported.",
        ),
        "77": like(
            "77",
            (Rect(xH - HITCH_PIN / 2, g.plate_hitch - 6.0, HITCH_PIN, 10.5, "steel"),),
            POSTER,
            f"Diameter measured on the poster; the string seats on the plate ({PIO}, p. 229).",
        ),
        "62": like(
            "62",
            (Line(((x_coil, yT), (xC, yC), g.A, g.F, g.R, g.H), v["wireDiameter"], "steel"),),
            f"{RT425} (length, wire); {PIO} (heights, downbearing)",
            "Its heights at the counter-bearing and the agraffe are designs; see the string path's parameters.",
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
        ),
        "63": like(
            "63",
            (
                Rect(xA - COLLAR / 2, PLATE_Y, COLLAR, yA - HOLE_UP - PLATE_Y, "brass"),
                Rect(xA - HEAD / 2, yA - HOLE_UP, HEAD, HEAD, "brass", 1.2),
            ),
            f"{PIO}, p. 439; Pianos Bolduc, Steinway agraffes, part 4053-S07 (measured photo)",
            "Seated on its collar (the owner's choice).",
        ),
        "64": like(
            "64", pins, f"{PIO}, pp. 421, 427, 452, 525", "The pins' stagger and how far they stand up are estimates."
        ),
        "79": like("79", bridge_pins, f"{PIO}, pp. 477, 525 (No. 8); {POSTER} (spacing)", ""),
        "60": like("60", (moved_head,), "estimate", "The prototype's head, moved onto the damper's felt."),
        "61": like(
            "61",
            (Rect(xd, yd, v["damperLength"], DAMPER_FELT_UP, "felt"),),
            "design",
            "Its place along the string is a design (the damperAt parameter); its height is an estimate.",
        ),
    }


def shift(token: str, dx: float, dy: float) -> str:
    """A path token, moved if it's a point."""
    if "," not in token:
        return token
    x, y = (float(t) for t in token.split(","))
    return f"{x + dx:.4f},{y + dy:.4f}"


def measured(v: dict[str, float]) -> list[list[object]]:
    """What the string path's parameters work out to, as [label, value, unit] rows."""
    g = geometry(v)

    def angle(a: Point, b: Point) -> float:
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

    return [
        ["Wire, coil up to the counter-bearing", angle(g.T, g.C), "°"],
        ["Wire, counter-bearing down to the agraffe", -angle(g.C, g.A), "°"],
        ["Speaking length's slope (up towards the tail)", angle(g.A, g.F), "°"],
        ["Rear segment's slope (up towards the tail)", angle(g.R, g.H), "°"],
        ["String above the soundboard at the bridge", g.F[1] - g.soundboard, "mm"],
        ["Plate at the hitch pin, below its front", PLATE_Y - g.plate_hitch, "mm"],
        ["String, tuning pin to hitch pin (along x)", g.H[0] - g.T[0], "mm"],
        ["Hammer's swing, from rest up to the string", g.swing, "°"],
        ["Hammer's centre pin, behind the key slip's face (x)", g.pivot[0], "mm"],
        ["Hammer's centre pin, below the plate's front top", PLATE_Y - g.pivot[1], "mm"],
    ]
