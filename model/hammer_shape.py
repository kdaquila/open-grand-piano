"""The hammer's curved outlines as plain data: the wooden core's and the felt's seen from the side, the shank's seen
from above. Each is a list of named segments, end to end, that cad/hammer.py turns into exact edges, one face a
segment, and that model/ samples for a profile and takes an area from. The numbers are model/string_path.py's; nothing
here is a dimension of the piano's, but the felt's shape, which is the owner's own drawing.

The side's axes are the hammer's own: x along the shank from the head's axis, out towards the tail of the piano
("rear"), and y (n) up from the shank's axis towards the string. The shank's plan is x along it from its centre pin,
and y across, half its width."""

import math
from dataclasses import dataclass, replace

Point = tuple[float, float]


@dataclass(frozen=True)
class Line:
    name: str
    a: Point
    b: Point

    def at(self, t: float) -> Point:
        return self.a[0] + (self.b[0] - self.a[0]) * t, self.a[1] + (self.b[1] - self.a[1]) * t


@dataclass(frozen=True)
class Arc:
    """A circle's arc about c, from angle a0 to a1 (radians; a1 < a0 runs clockwise)."""

    name: str
    c: Point
    r: float
    a0: float
    a1: float

    def at(self, t: float) -> Point:
        a = self.a0 + (self.a1 - self.a0) * t
        return self.c[0] + self.r * math.cos(a), self.c[1] + self.r * math.sin(a)


@dataclass(frozen=True)
class Cubic:
    """A cubic Bézier curve through its first and last points, pulled by the other two."""

    name: str
    p: tuple[Point, Point, Point, Point]

    def at(self, t: float) -> Point:
        s = 1 - t
        w = (s**3, 3 * s * s * t, 3 * s * t * t, t**3)
        return sum(k * q[0] for k, q in zip(w, self.p, strict=True)), sum(
            k * q[1] for k, q in zip(w, self.p, strict=True)
        )


Segment = Line | Arc | Cubic
Outline = tuple[Segment, ...]


def reverse(s: Segment) -> Segment:
    match s:
        case Line():
            return replace(s, a=s.b, b=s.a)
        case Arc():
            return replace(s, a0=s.a1, a1=s.a0)
        case Cubic(name, (a, b, c, d)):
            return Cubic(name, (d, c, b, a))


def reversed_(outline: Outline) -> Outline:
    return tuple(reverse(s) for s in reversed(outline))


def swept(s: Segment) -> float:
    """The area between a segment and the origin (half the integral of x dy - y dx), exactly: a closed outline's sum is
    its area, positive anticlockwise."""

    def cross(a: Point, b: Point) -> float:
        return a[0] * b[1] - a[1] * b[0]

    match s:
        case Line():
            return cross(s.a, s.b) / 2
        case Arc():
            a, b = s.at(0), s.at(1)
            turn = s.a1 - s.a0
            return (s.c[0] * (b[1] - a[1]) - s.c[1] * (b[0] - a[0]) + s.r**2 * turn) / 2
        case Cubic(_, (a, b, c, d)):
            return (
                6 * cross(a, b) + 3 * cross(a, c) + cross(a, d) + 3 * cross(b, c) + 3 * cross(b, d) + 6 * cross(c, d)
            ) / 20


def area(outline: Outline) -> float:
    return abs(sum(swept(s) for s in outline))


def samples(outline: Outline, steps: int = 12) -> list[Point]:
    """Points along an outline, each segment's start and points between (a line's start alone), and the last's end."""
    out: list[Point] = []
    for s in outline:
        n = 1 if isinstance(s, Line) else steps
        out += [s.at(k / n) for k in range(n)]
    return [*out, outline[-1].at(1)]


def mirrored(outline: Outline, front: str, rear: str) -> Outline:
    """The outline's mirror image in x, run the other way, its names' `front` turned to `rear`."""

    def m(p: Point) -> Point:
        return -p[0], p[1]

    out: list[Segment] = []
    for s in reversed_(outline):
        name = s.name.replace(front, rear)
        match s:
            case Line():
                out.append(Line(name, m(s.a), m(s.b)))
            case Arc():
                out.append(Arc(name, m(s.c), s.r, math.pi - s.a0, math.pi - s.a1))
            case Cubic(_, (a, b, c, d)):
                out.append(Cubic(name, (m(a), m(b), m(c), m(d))))
    return tuple(out)


def ease(name: str, a: Point, b: Point) -> Outline:
    """From a to b, further along y than x (or the other way), leaving and arriving along that way: two equal arcs,
    tangent to each other and to both ends' lines."""
    along = 1 if abs(b[1] - a[1]) > abs(b[0] - a[0]) else 0
    length, step = b[along] - a[along], b[1 - along] - a[1 - along]
    if step == 0:
        return (Line(name, a, b),)
    r = (length**2 + step**2) / (4 * abs(step))
    side = math.copysign(r, step)

    def centre(p: Point, by: float) -> Point:
        return (p[0] + by, p[1]) if along else (p[0], p[1] + by)

    def arc(c: Point, p: Point, q: Point) -> Arc:
        a0, a1 = (math.atan2(k[1] - c[1], k[0] - c[0]) for k in (p, q))
        return Arc(name, c, r, a0, a0 + math.remainder(a1 - a0, 2 * math.pi))

    middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return arc(centre(a, side), a, middle), arc(centre(b, -side), middle, b)


# The felt, the owner's own drawing (2026-12-22): its half width and heights in the drawing's units, down from the
# crown, scaled apart across and down to the felt's width and height. The drawing's two sides differ by half a unit in
# 57.5 (0.24 mm on 28); drawn here as mirror images about the crown.
FELT_HALF, FELT_TALL = 28.75, 107.75
FELT_WIDEST = 35.5  # how far down it's widest
FELT_CROWN_PULL, FELT_UPPER_PULL, FELT_LOWER_PULL = 24.0, 23.0, 48.0  # its curves' control points: out, down and down
FELT_FOOT = 12.5  # half its width at its lower end


def felt_outside(bore: float, width: float, height: float) -> Outline:
    """The felt's outside, from its rear leg's end over the crown to its front leg's."""
    kx, ky = width / 2 / FELT_HALF, height / FELT_TALL

    def p(x: float, down: float) -> Point:
        return x * kx, bore - down * ky

    widest, foot = p(FELT_HALF, FELT_WIDEST), p(FELT_FOOT, FELT_TALL)
    rear = (
        Cubic("flank rear", (foot, foot, p(FELT_HALF, FELT_LOWER_PULL), widest)),
        Cubic("crown rear", (widest, p(FELT_HALF, FELT_UPPER_PULL), p(FELT_CROWN_PULL, 0), p(0, 0))),
    )
    return *rear, *mirrored(rear, "rear", "front")


@dataclass(frozen=True)
class Core:
    """The wooden core's outline: heights (y) above the shank's axis, and half thicknesses."""

    tip: float  # its pointed end's top
    felt_end: float  # where the felt's legs end
    tail: float
    half: float  # under the felt
    tail_half: float  # where the shank goes through, and to the tail
    shoulder: tuple[float, float]  # the ease from one to the other: its start and end
    cove: tuple[float, float]  # the hollow in its front: its start and end
    cove_deep: float
    cove_lip: float  # the round at each end of it
    tip_long: float
    tip_round: float
    chamfer: float  # at the tail's front and rear corners

    def under_felt(self) -> Outline:
        """From the felt's end up the rear, over the tip and down the front."""
        base, c = (self.half, self.tip - self.tip_long), (0.0, self.tip - self.tip_round)
        d = math.dist(base, c)
        # The facet runs from its base tangent to the tip's round.
        a = math.atan2(base[1] - c[1], base[0] - c[0]) + math.acos(self.tip_round / d)
        touch = c[0] + self.tip_round * math.cos(a), c[1] + self.tip_round * math.sin(a)
        rear = (Line("felt seat rear", (self.half, self.felt_end), base), Line("tip rear", base, touch))
        return *rear, Arc("tip round", c, self.tip_round, a, math.pi - a), *mirrored(rear, "rear", "front")

    def below(self) -> Outline:
        """From the felt's end down the front, round the tail and up the rear."""
        t, w, (s0, s1), (c0, c1), k = self.half, self.tail_half, self.shoulder, self.cove, self.chamfer
        reach = (c0 - c1) / 2
        big = (reach**2 + self.cove_deep**2) / (2 * self.cove_deep) - self.cove_lip  # the hollow's radius
        mid = (c0 + c1) / 2
        centre = (-w + self.cove_deep - big, mid)
        a = math.atan2(reach, big + self.cove_lip - self.cove_deep)
        lips = (-w + self.cove_lip, c0), (-w + self.cove_lip, c1)
        return (
            Line("neck front", (-t, self.felt_end), (-t, s0)),
            *ease("shoulder front", (-t, s0), (-w, s1)),
            Line("front", (-w, s1), (-w, c0)),
            Arc("cove", lips[0], self.cove_lip, math.pi, math.pi + a),
            Arc("cove", centre, big, a, -a),
            Arc("cove", lips[1], self.cove_lip, math.pi - a, math.pi),
            Line("foot", (-w, c1), (-w, self.tail + k)),
            Line("chamfer front", (-w, self.tail + k), (-w + k, self.tail)),
            Line("tail", (-w + k, self.tail), (w - k, self.tail)),
            Line("chamfer rear", (w - k, self.tail), (w, self.tail + k)),
            Line("rear", (w, self.tail + k), (w, s1)),
            *ease("shoulder rear", (w, s1), (t, s0)),
            Line("neck rear", (t, s0), (t, self.felt_end)),
        )

    def outline(self) -> Outline:
        return *self.under_felt(), *self.below()


def felt(core: Core, bore: float, width: float, height: float) -> Outline:
    """The felt's closed outline: its outside, its front leg's end, the core's upper part and its rear leg's end."""
    outside, inside = felt_outside(bore, width, height), reversed_(core.under_felt())
    inside = tuple(replace(s, name=f"on {s.name}") for s in inside)
    return (
        *outside,
        Line("leg end front", outside[-1].at(1), inside[0].at(0)),
        *inside,
        Line("leg end rear", inside[-1].at(1), outside[0].at(0)),
    )


def crown_radius(width: float, height: float) -> float:
    """The felt's radius at the very crown: a cubic's at its end."""
    out, down = FELT_CROWN_PULL * width / 2 / FELT_HALF, FELT_UPPER_PULL * height / FELT_TALL
    return 3 * out**2 / (2 * down)


def shank_side(front: float, neck: tuple[float, float], end: float, yoke: float, shank: float) -> Outline:
    """The shank's treble side from above, from its fork's end to the head's rear face: half widths across, the
    yoke's eased to the shank's between neck's two places."""
    return (
        Line("yoke", (front, yoke), (neck[0], yoke)),
        *ease("neck", (neck[0], yoke), (neck[1], shank)),
        Line("shank", (neck[1], shank), (end, shank)),
    )
