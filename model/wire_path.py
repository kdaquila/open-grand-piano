"""Middle C's three strings' wire paths (part 62): each one's centre line from its end in its tuning pin's eye, round
the pin, over the counter-bearing, through its agraffe hole, round its bridge pins, and round its hitch pin in an eye
to the end of its twist, as plain data any program can read: straight runs, circular arcs and windings on a cylinder,
each starting where the last ended and running the same way there (tangent-continuous). cad/string.py sweeps the wire
along it; nothing here needs a CAD library.

Every support and place is string_path.py's. What's settled here is how the wire bends between them:

- **Elastic bends** (over the counter-bearing's felt, at the agraffe hole's top): an arc as long as the wire's natural
  bend under its tension (natural_bend), in the plane of the turn, its middle on the support.
- **Set bends** at the bridge pins: an arc PIN_BEND long, its middle on the leaning pin's side. At a natural bend's
  length the wire would be bent past what it can take without yielding, so it takes a tighter, permanent bend.
- **Formed wraps** (the coil, the eye, the twist): the wire's centre line on a cylinder round what it wraps.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from itertools import pairwise

from model import string_path as sp
from model.shapes import Vec3

YOUNG = 202_000.0  # N/mm²: the wire's Young's modulus (RT-425, app. A: 2.02e11 Pa)
# The bend at each bridge pin, along the wire. A natural bend there (7.4 mm for 13°, a 33 mm radius) would strain the
# wire's outside by 1.5% on top of the tension's 0.46%, about 4 GPa if it stayed elastic, well past any music wire's
# strength, so the wire yields and the bend tightens. How far isn't measured: a design, a 6.6 mm radius at the
# defaults, which keeps the strings clear of the bridge's ribs at every parameter's ends.
PIN_BEND = 1.5  # mm
COIL_GAP = 0.05  # mm between the coil's turns (design: touching turns would make a solid that touches itself)
# The coil and the eye stand this far off their pins, a tenth of what counts as touching (joins.TOUCH): surfaces shared
# along a whole wrap leave OpenCascade's booleans a sliver of rounding to call an overlap.
WRAP_GAP = 0.001  # mm
BECKET_EASE = 0.97  # the bend into the eye, of the widest that clears the eye's edge (becket_bend; design)
BECKET_SHORT = 0.5  # mm: the wire's end stops this far inside the pin's far side (design: it goes through the pin and
# doesn't stand out of it, Piano Tuning Matters, a technician's blog, October 2015,
# https://pianotuningmatters.blogspot.com/2015/10/, read 2026-12-23)
COIL_LEAD = math.pi / 2  # the coil's last quarter turn, where its pitch eases into the run's slope (design)
INTO_EYE = 4.0  # mm: the bend's radius where the standing wire leaves the twist for the eye (design)
EYE_LEAD = math.radians(60.0)  # round the hitch pin, how far each of the eye's sides takes to come level (design)
TWIST_LEAD = math.radians(110.0)  # round the standing wire, how far the tail takes to reach the twist's pitch (design)


def add(a: Vec3, b: Vec3, k: float = 1.0) -> Vec3:
    """a + k·b."""
    return a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2]


def sub(a: Vec3, b: Vec3) -> Vec3:
    return add(a, b, -1.0)


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def unit(a: Vec3) -> Vec3:
    n = math.hypot(*a)
    return a[0] / n, a[1] / n, a[2] / n


@dataclass(frozen=True)
class Run:
    """A straight run from a to b."""

    name: str
    a: Vec3
    b: Vec3

    @property
    def length(self) -> float:
        return math.dist(self.a, self.b)

    def at(self, t: float) -> Vec3:
        return add(self.a, sub(self.b, self.a), t)

    def along(self, t: float) -> Vec3:
        return unit(sub(self.b, self.a))


@dataclass(frozen=True)
class Bend:
    """A circular arc about `centre`, starting `radius` from it along the unit vector `out` and turning towards the
    unit vector `on` (the wire's direction there) by `angle` radians."""

    name: str
    centre: Vec3
    out: Vec3
    on: Vec3
    radius: float
    angle: float

    @property
    def length(self) -> float:
        return self.radius * self.angle

    def at(self, t: float) -> Vec3:
        a = t * self.angle
        return add(add(self.centre, self.out, self.radius * math.cos(a)), self.on, self.radius * math.sin(a))

    def along(self, t: float) -> Vec3:
        a = t * self.angle
        return add(add((0.0, 0.0, 0.0), self.out, -math.sin(a)), self.on, math.cos(a))


@dataclass(frozen=True)
class Wind:
    """A winding on a cylinder of `radius` about the line through `origin` along the unit vector `axis`: it starts at
    `out` (a unit vector square to the axis), turns towards `on` (square to both) by `angle` radians, and moves along
    the axis from `h` at a rate (mm per radian) that changes evenly from `rate0` to `rate1`. Even rates make a helix,
    zero ones a circle."""

    name: str
    origin: Vec3
    axis: Vec3
    out: Vec3
    on: Vec3
    radius: float
    angle: float
    h: float
    rate0: float
    rate1: float

    def height(self, t: float) -> float:
        return self.h + self.angle * (self.rate0 * t + (self.rate1 - self.rate0) * t * t / 2)

    def at(self, t: float) -> Vec3:
        a = t * self.angle
        p = add(self.origin, self.axis, self.height(t))
        return add(add(p, self.out, self.radius * math.cos(a)), self.on, self.radius * math.sin(a))

    def along(self, t: float) -> Vec3:
        a, rate = t * self.angle, self.rate0 + t * (self.rate1 - self.rate0)
        d = add((0.0, 0.0, 0.0), self.out, -self.radius * math.sin(a))
        return unit(add(add(d, self.on, self.radius * math.cos(a)), self.axis, rate))

    @cached_property
    def length(self) -> float:
        """By Simpson's rule on its speed, which is smooth (exact for a helix)."""
        n = 64

        def speed(t: float) -> float:
            return self.angle * math.hypot(self.radius, self.rate0 + t * (self.rate1 - self.rate0))

        return sum((1 if j in (0, n) else 4 if j % 2 else 2) * speed(j / n) for j in range(n + 1)) / (3 * n)


Segment = Run | Bend | Wind


@dataclass(frozen=True)
class WirePath:
    """One string's centre line, from its end in its tuning pin's eye (the becket) to its twist's end. `corners` are
    where its straight runs would meet at the counter-bearing, the agraffe, the front and the rear bridge pin;
    `touches` the middles of the bends there."""

    segments: tuple[Segment, ...]
    corners: tuple[Vec3, Vec3, Vec3, Vec3]
    touches: tuple[Vec3, Vec3, Vec3, Vec3]

    @property
    def length(self) -> float:
        return sum(s.length for s in self.segments)

    def named(self, name: str) -> list[Segment]:
        return [s for s in self.segments if s.name == name]


def natural_bend(wire: float) -> float:
    """How long the wire's bend round a small support is under its tension: 2·sqrt(EI/T) (mm), as the FEM study's
    stringing rounds its bends (fem-supports.md)."""
    return 2 * math.sqrt(YOUNG * math.pi * wire**4 / 64 / sp.TENSION)


@dataclass(frozen=True)
class Corner:
    """The arc that rounds a corner p between two directions: its radius from its length, and its middle."""

    p: Vec3
    before: Vec3
    after: Vec3
    radius: float
    turn: float

    @property
    def inward(self) -> Vec3:
        return unit(sub(self.after, self.before))

    @property
    def tangent(self) -> Vec3:
        """The wire's direction at the arc's middle."""
        return unit(add(self.before, self.after))

    @property
    def rise(self) -> float:
        """From the corner in to the arc's middle."""
        return self.radius * (1 / math.cos(self.turn / 2) - 1)

    @property
    def back(self) -> float:
        """From the corner back to where the arc starts."""
        return self.radius * math.tan(self.turn / 2)

    def bend(self, name: str) -> Bend:
        start = add(self.p, self.before, -self.back)
        out = unit(cross(cross(self.before, self.after), self.before))  # towards the centre
        centre = add(start, out, self.radius)
        return Bend(name, centre, (-out[0], -out[1], -out[2]), self.before, self.radius, self.turn)


def corner(q: Vec3, p: Vec3, s: Vec3, length: float) -> Corner:
    """The corner at p on the way from q to s, rounded by an arc `length` long."""
    before, after = unit(sub(p, q)), unit(sub(s, p))
    turn = math.atan2(math.hypot(*cross(before, after)), dot(before, after))
    return Corner(p, before, after, length / turn, turn)


def tangent_in_plan(p: Vec3, centre: Vec3, radius: float, side: float) -> float:
    """Where a line from p touches an upright cylinder on its +z (side 1) or -z (side -1) side, seen in plan: the
    angle about its axis, from +x towards +z."""
    dx, dz = p[0] - centre[0], p[2] - centre[2]
    return math.atan2(dz, dx) - side * math.acos(radius / math.hypot(dx, dz))


def round_pin(angle: float) -> tuple[Vec3, Vec3]:
    """The unit vectors out and on (as the angle grows, from +x towards +z) at an angle about an upright axis."""
    return (math.cos(angle), 0.0, math.sin(angle)), (-math.sin(angle), 0.0, math.cos(angle))


def coil_radius(v: dict[str, float]) -> float:
    """The coil's centre line's radius round its tuning pin's axis."""
    return (sp.TUNING_PIN + v["wireDiameter"]) / 2 + WRAP_GAP


def leave_coil(v: dict[str, float], k: int, to: Vec3) -> tuple[Vec3, Vec3, Vec3, Vec3, float]:
    """Where string k leaves its coil for `to`: on the cylinder the wire's centre line winds on, at the height
    strings_3d gives, where the run is tangent to it. Returns the axis's point at that height, the axis (up), the
    unit vector out to the wire there, the leaving point, and how fast the run falls along the axis (mm per radian)."""
    x, y, z = sp.strings_3d(v)[k][0]
    tilt = math.radians(sp.TUNING_PIN_TILT)
    axis = (-math.sin(tilt), math.cos(tilt), 0.0)
    radius = coil_radius(v)
    origin = (x, y, z - (sp.TUNING_PIN + v["wireDiameter"]) / 2)
    away, across = (math.cos(tilt), math.sin(tilt), 0.0), (0.0, 0.0, 1.0)  # square to the axis
    d = sub(to, origin)
    a, b = dot(d, away), dot(d, across)
    angle = math.atan2(b, a) + math.acos(radius / math.hypot(a, b))  # from `away` towards the treble
    out = add(add((0.0, 0.0, 0.0), away, math.cos(angle)), across, math.sin(angle))
    p = add(origin, out, radius)
    d = sub(to, p)
    down = dot(d, axis)
    return origin, axis, out, p, -down / math.hypot(*add(d, axis, -down)) * radius


def becket_bend(v: dict[str, float]) -> float:
    """The radius of the wire's bend off its coil into the pin's eye: a little under the widest that lets it leave the
    pin's side only once it's over the eye, whose edge would cut into it otherwise."""
    eye, coil = sp.TUNING_PIN_EYE / 2, coil_radius(v)
    return BECKET_EASE * eye * coil / (sp.TUNING_PIN / 2 + eye)


@dataclass(frozen=True)
class TuningPin:
    """String k's tuning pin: `eye` its eye's middle, on its axis; `axis` the unit vector up it; `mouth` the unit vector
    square to it, out along the eye to where the wire goes in; `up` how far its top stands above the plate's raised
    flat, along the axis."""

    k: int
    eye: Vec3
    axis: Vec3
    mouth: Vec3
    up: float

    def on(self, above: float) -> Vec3:
        """The point on its axis `above` its eye."""
        return add(self.eye, self.axis, above)

    @property
    def end(self) -> Vec3:
        return self.on(sp.TUNING_PIN_FLATS - sp.TUNING_PIN_LENGTH)

    @property
    def lowest(self) -> float:
        """How high its hole's lowest corner is: the hole as long and as wide as the pin, its floor square to it."""
        return self.end[1] - sp.TUNING_PIN / 2 * math.sqrt(1 - self.axis[1] ** 2)


def tuning_pins(v: dict[str, float]) -> tuple[TuningPin, ...]:
    """Middle C's three tuning pins, bass first: each on its string's coil's axis, its eye where the wire's end goes."""
    out = []
    for k, path in enumerate(wire_paths(v)):
        (run,), coil = path.named("becket"), path.named("coil")[0]
        assert isinstance(run, Run) and isinstance(coil, Wind)
        mouth = run.along(0)
        eye = add(run.b, mouth, -dot(sub(run.b, coil.origin), mouth))
        out.append(TuningPin(k, eye, coil.axis, mouth, (eye[1] - sp.PIN_PLATE) / coil.axis[1] + sp.TUNING_PIN_FLATS))
    return tuple(out)


def wood_round_pins(v: dict[str, float]) -> tuple[float, float, float]:
    """The least wood the pinblock keeps round the tuning pins' holes (mm): under them, in front and behind.

    In front and behind it's to the whole field's rows, as every note's pins will be bored: middle C's column is one of
    the nearer ones, and its neighbours' stand half a pitch farther out."""
    pins, half = tuning_pins(v), sp.TUNING_PIN / 2
    square = half * pins[0].axis[1]  # half a hole's width along the string, at the ends of its walls
    top = [
        p.eye[0] + (sp.PINBLOCK_TOP - p.eye[1]) * p.axis[0] / p.axis[1] - half / p.axis[1] - sp.PIN_PITCH / 2
        for p in pins
    ]
    return (min(p.lowest for p in pins) - sp.pinblock_bottom(v), min(top) - sp.PINBLOCK_FRONT,
            sp.pinblock_rear(v) - max(p.end[0] for p in pins) - square)  # fmt: skip


def pinblock_problems(v: dict[str, float]) -> list[str]:
    """Where the pinblock, planed or cut back for the hammer's flange, leaves a tuning pin too little wood."""
    least = (sp.MIN_UNDER_PIN, sp.MIN_BY_PIN, sp.MIN_BY_PIN)
    return [f"the pinblock keeps {wood:.2f} mm of wood {where} the tuning pins, under {want:g}"
            for wood, want, where in zip(wood_round_pins(v), least, ("under", "in front of", "behind"), strict=True)
            if wood < want]  # fmt: skip


def tuning_pin_rows(v: dict[str, float]) -> list[list[object]]:
    """The tuning pins' figures, as [label, value, unit] rows."""
    pins, (under, front, behind) = tuning_pins(v), wood_round_pins(v)
    into = [sp.TUNING_PIN_LENGTH - p.up - (sp.PIN_PLATE - sp.PINBLOCK_TOP) / p.axis[1] for p in pins]
    names = ("bass", "middle", "treble")
    return [
        *([f"Tuning pin, {n} string's: its top above the plate, along it", p.up, "mm"]
          for n, p in zip(names, pins, strict=True)),
        ["Tuning pins, in the pinblock, at the least", min(into), "mm"],
        ["Tuning pin's end, above the pinblock's bottom", under, "mm"],
        ["Pinblock's wood in front of the pin field's farthest row", front, "mm"],
        ["Pinblock's wood behind the pin field's nearest row", behind, "mm"],
    ]  # fmt: skip


def becket(v: dict[str, float], coil: Wind) -> list[Segment]:
    """The wire's end, in the pin's eye and out of it onto the coil's start: straight out along the eye, square to the
    pin's axis through it, then a bend (becket_bend) onto the coil, tangent to both."""
    p, t, rho = coil.at(0), coil.along(0), becket_bend(v)

    def mouth(back: float) -> Vec3:
        return add(add((0.0, 0.0, 0.0), coil.out, math.cos(back)), coil.on, -math.sin(back))

    def bend(back: float) -> Corner:
        u = mouth(back)
        turn = math.acos(dot(u, t))
        return Corner(add(p, t, -rho * math.tan(turn / 2)), u, t, rho, turn)

    def aside(back: float) -> float:
        """How far the bend starts to one side of the pin's axis, looking along the eye."""
        start = sub(bend(back).bend("").at(0), coil.origin)
        return dot(start, cross(coil.axis, mouth(back)))

    lo, hi = 0.0, math.pi / 3
    if aside(lo) * aside(hi) >= 0:
        raise ValueError("the wire's end finds no way into its tuning pin's eye")
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if aside(lo) * aside(mid) > 0 else (lo, mid)
    u, arc = mouth(lo), bend(lo).bend("becket bend")
    out = dot(sub(arc.at(0), coil.origin), u)
    return [Run("becket", add(arc.at(0), u, BECKET_SHORT - sp.TUNING_PIN / 2 - out), arc.at(0)), arc]


def land_gap(v: dict[str, float], c: Corner, end: str) -> float:
    """How far a bridge pin's bend stands above resting on the land (negative: cut into it): over the land's flat,
    and round its rounded edge beside the pin."""
    g, r = sp.geometry(v), v["wireDiameter"] / 2
    sign = 1.0 if end == "rear" else -1.0
    edge = next(p.cap[0] for p in sp.bridge_pins(v) if p.end == end)
    flat = edge - sign * sp.NOTCH_ROUND * math.tan(math.radians(sp.NOTCH_FACET) / 2)  # where the round begins
    arc = c.bend("")

    def over(t: float) -> float:
        x, y, _ = arc.at(t)
        if sign * (x - flat) <= 0:
            return y - r - g.cap
        return math.hypot(x - flat, y - g.cap + sp.NOTCH_ROUND) - sp.NOTCH_ROUND - r

    return sp.golden(over)


def pin_bend(v: dict[str, float], p: sp.BridgePin, q: Vec3, at: Vec3, s: Vec3) -> Corner:
    """The bend round a bridge pin on the way from q to s, starting from a guess of its corner: its middle touches
    the leaning pin's side, square to the wire there, and the wire rests on the land."""
    big = (v["wireDiameter"] + sp.BRIDGE_PIN) / 2
    for _ in range(40):
        c = corner(q, at, s, PIN_BEND)
        n = unit(cross(p.axis, c.tangent))  # from the pin's axis to the wire
        if dot(n, c.inward) > 0:
            n = (-n[0], -n[1], -n[2])
        y = at[1] + c.inward[1] * c.rise - land_gap(v, c, p.end)
        foot = p.on((y - big * n[1] - p.cap[1]) / p.axis[1])
        new = add(add(foot, n, big), c.inward, -c.rise)
        done = math.dist(new, at) < 1e-12
        at = new
        if done:
            break
    return corner(q, at, s, PIN_BEND)


def wire_path(v: dict[str, float], k: int) -> WirePath:
    """String k's path (0 the bass), at the string path's parameters v."""
    g, wire = sp.geometry(v), v["wireDiameter"]
    _, C, A, F = sp.strings_3d(v)[k]
    R = sp.strings_behind(v)[k][2]
    pin = sp.hitch_pin(v, k)
    tip = sp.twist_tip(v, k)
    front, rear = (next(p for p in sp.bridge_pins(v) if (p.k, p.end) == (k, e)) for e in ("front", "rear"))
    natural = natural_bend(wire)
    bearing = sp.bearing(v, g.T, g.A)

    # Each corner stands where its arc's middle meets its support, which depends on its neighbours: a few rounds
    # settle them all.
    for _ in range(60):
        old = (C, A, F, R)
        L = leave_coil(v, k, C)[3]
        c = corner(L, C, A, natural)
        tx, ty, _ = c.tangent
        n = unit((-ty, tx, 0.0))
        m = (bearing.centre[0] + bearing.rho * n[0], bearing.centre[1] + bearing.rho * n[1], 0.0)
        p = add(m, c.inward, -c.rise)
        C = (p[0], p[1], L[2] + (A[2] - L[2]) * (p[0] - L[0]) / (A[0] - L[0]))
        a = corner(C, A, F, natural)
        A = add((*g.A, sp.HOLES[k]), a.inward, -a.rise)
        F = pin_bend(v, front, A, F, R).p
        R = pin_bend(v, rear, F, R, tip).p
        if max(math.dist(p, q) for p, q in zip(old, (C, A, F, R), strict=True)) < 1e-11:
            break
    else:
        raise ValueError(f"string {k}'s bends don't settle on their supports")

    origin, axis, out, L, fall = leave_coil(v, k, C)
    at_c, at_a = corner(L, C, A, natural), corner(C, A, F, natural)
    at_f, at_r = corner(A, F, R, PIN_BEND), corner(F, R, tip, PIN_BEND)
    bends = [at_c.bend("counter-bearing bend"), at_a.bend("agraffe bend"), at_f.bend("front pin bend"),
             at_r.bend("rear pin bend")]  # fmt: skip

    # The coil, from its end at the top down to where the string leaves it, turning towards the string there.
    radius = coil_radius(v)
    helix = 2 * math.pi * sp.COIL_TURNS - COIL_LEAD
    pitch = (wire + COIL_GAP) / (2 * math.pi)
    side = cross(axis, out)  # square to out, round the pin
    on = side if dot(side, sub(C, L)) > 0 else (-side[0], -side[1], -side[2])

    def round_coil(back: float) -> tuple[Vec3, Vec3]:
        """out and on, `back` radians up the coil from where the string leaves it."""
        co, si = math.cos(back), math.sin(back)
        return add(add((0.0, 0.0, 0.0), out, co), on, -si), add(add((0.0, 0.0, 0.0), on, co), out, si)

    lead_top = COIL_LEAD * (pitch + fall) / 2
    coil = [  # from its end at the top
        Wind("coil", origin, axis, *round_coil(COIL_LEAD + helix), radius, helix, lead_top + helix * pitch, -pitch,
             -pitch),
        Wind("coil", origin, axis, *round_coil(COIL_LEAD), radius, COIL_LEAD, lead_top, -pitch, -fall),
    ]  # fmt: skip

    twist_from = add(tip, unit(sub(tip, R)), -sp.twist_length(v))
    tie = eye_and_twist(v, pin, tip, unit(sub(tip, R)))
    segments: list[Segment] = [
        *becket(v, coil[0]),
        *coil,
        Run("to the counter-bearing", L, bends[0].at(0)), bends[0],
        Run("to the agraffe", bends[0].at(1), bends[1].at(0)), bends[1],
        Run("speaking length", bends[1].at(1), bends[2].at(0)), bends[2],
        Run("between the pins", bends[2].at(1), bends[3].at(0)), bends[3],
        Run("rear segment", bends[3].at(1), twist_from),
        Run("inside the twist", twist_from, tip),
        *tie,
    ]  # fmt: skip
    touches = (bends[0].at(0.5), bends[1].at(0.5), bends[2].at(0.5), bends[3].at(0.5))
    return WirePath(tuple(segments), (C, A, F, R), touches)


def eye_and_twist(v: dict[str, float], pin: sp.HitchPin, tip: Vec3, d: Vec3) -> list[Segment]:
    """From where the standing wire (running along d) leaves its twist at `tip`: down onto the plate, round the hitch
    pin's far side from its bass side to its treble side, and back up over the standing wire, wound forward round it."""
    wire = v["wireDiameter"]
    radius = (sp.HITCH_PIN + wire) / 2 + WRAP_GAP
    axis = (pin.x, pin.plate, pin.z)
    up = (0.0, 1.0, 0.0)
    level = wire / 2  # the loop's centre line, lying on the plate

    def comes_level(slope: float) -> float:
        """How high above the level loop a side touches the pin, sloping by `slope` there."""
        return radius * slope * EYE_LEAD / 2

    # The standing side: a bend at the twist's end, then straight to the pin's bass side.
    h_a, back = level, 0.0
    for _ in range(100):
        p = add(tip, d, back)
        th_a = tangent_in_plan(p, axis, radius, -1.0)
        to = add(add(axis, up, h_a), round_pin(th_a)[0], radius)
        c = corner(tip if back else add(p, d, -1.0), p, to, 1.0)
        slope_a = (p[1] - to[1]) / math.hypot(to[0] - p[0], to[2] - p[2])
        new = level + comes_level(slope_a), INTO_EYE * math.tan(c.turn / 2)
        done = max(abs(new[0] - h_a), abs(new[1] - back)) < 1e-13
        h_a, back = new
        if done:
            break
    into = Corner(p, d, c.after, INTO_EYE, c.turn).bend("onto the plate")

    # The tail: from the pin's treble side straight up to the cylinder it winds on round the standing wire.
    ahead = (-d[0], -d[1], -d[2])  # the twist's axis, forward from the tip
    z = (0.0, 0.0, 1.0)
    treble = unit(add(z, ahead, -dot(z, ahead)))
    over = cross(treble, ahead)
    over = over if over[1] > 0 else (-over[0], -over[1], -over[2])
    r_t = (sp.TWIST_ACROSS - 1) * wire / 2
    rate = sp.TWIST_PITCH * wire / (2 * math.pi)
    rest = 2 * math.pi * sp.TWIST_TURNS - TWIST_LEAD
    h_b, phi, start = level, math.radians(45.0), -2.0
    for _ in range(300):
        out = add(add((0.0, 0.0, 0.0), treble, math.cos(phi)), over, math.sin(phi))
        on = add(add((0.0, 0.0, 0.0), treble, -math.sin(phi)), over, math.cos(phi))
        q = add(add(tip, ahead, start), out, r_t)
        th_b = tangent_in_plan(q, axis, radius, 1.0)
        leave = add(add(axis, up, h_b), round_pin(th_b)[0], radius)
        t = sub(q, leave)
        slope_b = t[1] / math.hypot(t[0], t[2])
        rate0 = r_t * dot(t, ahead) / math.hypot(dot(t, treble), dot(t, over))
        new3 = (level + comes_level(slope_b), math.atan2(-dot(t, treble), dot(t, over)),
                sp.twist_length(v) - rest * rate - TWIST_LEAD * (rate0 + rate) / 2)  # fmt: skip
        done = max(abs(n - o) for n, o in zip(new3, (h_b, phi, start), strict=True)) < 1e-12
        h_b, phi, start = (o + 0.6 * (n - o) for n, o in zip(new3, (h_b, phi, start), strict=True))
        if done:
            break
    else:
        raise ValueError("the eye's tail doesn't settle on its twist")

    sweep = (th_b - th_a) % (2 * math.pi)
    end_a, end_b = th_a + EYE_LEAD, th_a + sweep - EYE_LEAD
    lead_h = start + TWIST_LEAD * (rate0 + rate) / 2
    co, si = math.cos(TWIST_LEAD), math.sin(TWIST_LEAD)
    out2 = add(add((0.0, 0.0, 0.0), out, co), on, si)
    on2 = add(add((0.0, 0.0, 0.0), on, co), out, -si)
    return [
        into,
        Run("eye", into.at(1), to),
        Wind("eye", axis, up, *round_pin(th_a), radius, EYE_LEAD, h_a, -radius * slope_a, 0.0),
        Wind("eye", axis, up, *round_pin(end_a), radius, end_b - end_a, level, 0.0, 0.0),
        Wind("eye", axis, up, *round_pin(end_b), radius, EYE_LEAD, level, 0.0, radius * slope_b),
        Run("eye", leave, q),
        Wind("twist", tip, ahead, out, on, r_t, TWIST_LEAD, start, rate0, rate),
        Wind("twist", tip, ahead, out2, on2, r_t, rest, lead_h, rate, rate),
    ]


def wire_paths(v: dict[str, float]) -> tuple[WirePath, ...]:
    """Middle C's three strings' paths, bass first."""
    return tuple(wire_path(v, k) for k in range(3))


def joints(segments: Sequence[Segment]) -> tuple[float, float]:
    """A path's worst step (mm) and kink (radians) where one segment meets the next: both 0 but for rounding."""
    step = kink = 0.0
    for a, b in pairwise(segments):
        step = max(step, math.dist(a.at(1), b.at(0)))
        kink = max(kink, math.hypot(*cross(a.along(1), b.along(0))) + (dot(a.along(1), b.along(0)) < 0))
    return step, kink
