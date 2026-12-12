"""The shapes a part is drawn from, their outlines in the section, and their solids in 3D.

All in millimetres. The section's axes: x from the front face of the key slip towards the tail, y up
from the floor; and across the keyboard, z, from middle C's plane (the middle of its three strings)
towards the treble. Every shape names its material (see materials.py).

A shape drawn in the section is a prism in 3D: its outline swept across the keyboard over its band z,
(z0, z1); without one it takes its part's band (see section.py). A Plan shape is drawn in plan instead,
in x and z, and swept up between two heights: the case's rim and lid. Its outline in the section is
where middle C's plane cuts it.
"""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

Point = tuple[float, float]
Loop = list[Point]
Band = tuple[float, float]  # (z0, z1) across the keyboard, mm

ARC_STEPS = 6  # straight steps per quarter circle of a rounded corner
CIRCLE_STEPS = 32
CURVE_STEPS = 10  # straight steps per Bézier curve of a path


@dataclass(frozen=True)
class Rect:
    """A rectangle: (x, y) is its corner nearest the key slip and the floor; r rounds its corners."""

    x: float
    y: float
    w: float
    h: float
    m: str
    r: float = 0.0
    z: Band | None = None


@dataclass(frozen=True)
class Circle:
    cx: float
    cy: float
    r: float
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Poly:
    """A polygon through its corners, in order."""

    pts: tuple[Point, ...]
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Path:
    """An outline in SVG path syntax, limited to absolute M, L, Q, C and Z with "x,y" pairs."""

    d: str
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Line:
    """A wire, rod or string: a polyline drawn w wide."""

    pts: tuple[Point, ...]
    w: float
    m: str
    z: Band | None = None


@dataclass(frozen=True)
class Plan:
    """A shape drawn in plan: a polygon through (x, z) corners, swept up from y0 to y1."""

    pts: tuple[Point, ...]
    y0: float
    y1: float
    m: str


Shape = Rect | Circle | Poly | Path | Line | Plan


@dataclass(frozen=True)
class Solid:
    """A prism: an outline in one plane, swept between two levels along the third axis. plane "xy":
    an outline in the section, swept across the keyboard from lo to hi (z); "xz": an outline in plan,
    swept up from lo to hi (y)."""

    plane: str
    loop: Loop
    lo: float
    hi: float
    m: str


def solids(shape: Shape, band: Band) -> list[Solid]:
    """The shape's solids in 3D; band is its part's, for a section shape that has none of its own."""
    if isinstance(shape, Plan):
        return [Solid("xz", distinct(list(shape.pts)), shape.y0, shape.y1, shape.m)]
    z0, z1 = shape.z or band
    return [Solid("xy", loop, z0, z1, shape.m) for loop in outlines(shape)]


def across(shape: Shape, z0: float, z1: float) -> Shape:
    """The shape, given its own band across the keyboard."""
    if isinstance(shape, Plan):
        raise ValueError("a plan shape has no band: it's drawn across the keyboard already")
    return replace(shape, z=(z0, z1))


def translated(shape: Shape, dx: float, dy: float = 0.0) -> Shape:
    """The shape, moved in the section by (dx, dy)."""

    def moved(pts: tuple[Point, ...]) -> tuple[Point, ...]:
        return tuple((x + dx, y + dy) for x, y in pts)

    match shape:
        case Rect():
            return replace(shape, x=shape.x + dx, y=shape.y + dy)
        case Circle():
            return replace(shape, cx=shape.cx + dx, cy=shape.cy + dy)
        case Poly() | Line():
            return replace(shape, pts=moved(shape.pts))
        case Path(d):
            tokens = TOKEN.findall(d)
            out = []
            for t in tokens:
                if "," in t:
                    x, y = (float(v) for v in t.split(","))
                    out.append(f"{x + dx:.4f},{y + dy:.4f}")
                else:
                    out.append(t)
            return replace(shape, d=" ".join(out))
        case Plan():
            return replace(shape, pts=tuple((x + dx, z) for x, z in shape.pts), y0=shape.y0 + dy, y1=shape.y1 + dy)


def rotated(shape: Shape, centre: Point, angle: float) -> Shape:
    """The shape, turned in the section by angle (degrees, anticlockwise: x towards the tail, y up)
    about centre. A rectangle becomes the polygon of its corners (its rounding kept)."""
    if isinstance(shape, Plan):
        raise ValueError("a plan shape doesn't turn in the section")
    cx, cy = centre
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def turn(p: Point) -> Point:
        x, y = p[0] - cx, p[1] - cy
        return (cx + x * c - y * s, cy + x * s + y * c)

    match shape:
        case Rect():
            return Poly(tuple(turn(p) for p in rect_loop(shape)), shape.m, shape.z)
        case Circle():
            x, y = turn((shape.cx, shape.cy))
            return replace(shape, cx=x, cy=y)
        case Poly() | Line():
            return replace(shape, pts=tuple(turn(p) for p in shape.pts))
        case Path(d):
            out = []
            for t in TOKEN.findall(d):
                if "," in t:
                    x, y = turn(tuple(float(v) for v in t.split(",")))  # type: ignore[arg-type]
                    out.append(f"{x:.4f},{y:.4f}")
                else:
                    out.append(t)
            return replace(shape, d=" ".join(out))


def plan_cut(pts: Sequence[Point], z: float = 0.0) -> list[tuple[float, float]]:
    """Where the plane at z (middle C's, z = 0, if not given) runs inside a plan polygon: (x0, x1) spans,
    front to back."""
    xs: list[float] = []
    for (x0, z0), (x1, z1) in zip(pts, [*pts[1:], *pts[:1]], strict=True):
        if (z0 > z) != (z1 > z):
            xs.append(x0 + (x1 - x0) * (z - z0) / (z1 - z0))
    xs.sort()
    return list(pairwise(xs))[::2]


def outlines(shape: Shape) -> list[Loop]:
    """The shape as closed outlines (a line gives one per segment), with no repeated points."""
    match shape:
        case Rect():
            return [distinct(rect_loop(shape))]
        case Circle(cx, cy, r):
            steps = range(CIRCLE_STEPS)
            return [
                [
                    (
                        cx + r * math.cos(2 * math.pi * i / CIRCLE_STEPS),
                        cy + r * math.sin(2 * math.pi * i / CIRCLE_STEPS),
                    )
                    for i in steps
                ]
            ]
        case Poly(pts):
            return [distinct(list(pts))]
        case Path(d):
            return [distinct(loop) for loop in path_loops(d)]
        case Line(pts, w):
            return [segment_loop(a, b, w) for a, b in pairwise(pts) if a != b]
        case Plan(pts, y0, y1):
            return [[(a, y0), (b, y0), (b, y1), (a, y1)] for a, b in plan_cut(pts)]


def rect_loop(s: Rect) -> Loop:
    """A rectangle's corners, anticlockwise from the bottom left, each rounded by r if it's given."""
    r = min(s.r, s.w / 2, s.h / 2)
    corners = [(s.x, s.y), (s.x + s.w, s.y), (s.x + s.w, s.y + s.h), (s.x, s.y + s.h)]
    if r <= 0:
        return corners
    # Each corner's arc, about a centre r in from both sides; the angles turn anticlockwise.
    centres = [(s.x + r, s.y + r), (s.x + s.w - r, s.y + r), (s.x + s.w - r, s.y + s.h - r), (s.x + r, s.y + s.h - r)]
    loop: Loop = []
    for i, (cx, cy) in enumerate(centres):
        start = math.pi + i * math.pi / 2
        for k in range(ARC_STEPS + 1):
            a = start + k * (math.pi / 2) / ARC_STEPS
            loop.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return loop


def segment_loop(a: Point, b: Point, w: float) -> Loop:
    """A straight piece of a line, w wide, as a rectangle round it."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * w / 2, dx / length * w / 2
    return [(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)]


TOKEN = re.compile(r"[MLQCZ]|-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?")


def path_loops(d: str) -> list[Loop]:
    """A path's subpaths as point lists, its curves cut into straight steps."""
    if re.search(r"[^MLQCZ\d\s,.\-]", d) or not d.lstrip().startswith("M"):
        raise ValueError(f"a path must start with M and use only M, L, Q, C and Z with x,y pairs: {d}")
    loops: list[Loop] = []
    command = ""
    points: list[Point] = []
    for token in TOKEN.findall(d):
        if token in "MLQCZ":
            command = token
            if command == "M":
                loops.append([])
            elif command == "Z" and loops and loops[-1]:
                # After Z, drawing goes on from the subpath's start, as a new subpath.
                loops.append([loops[-1][0]])
            continue
        x, y = (float(v) for v in token.split(","))
        points.append((x, y))
        need = {"M": 1, "L": 1, "Q": 2, "C": 3}[command]
        if len(points) < need:
            continue
        loop = loops[-1]
        if command in ("M", "L"):
            loop.append(points[0])
        else:
            start = loop[-1]
            loop.extend(bezier([start, *points], CURVE_STEPS)[1:])
        points = []
    # (A Z at the very end leaves a subpath holding only its start point: not a loop.)
    return [loop for loop in loops if len(loop) > 1]


def bezier(control: list[Point], steps: int) -> list[Point]:
    """Points along a Bézier curve (quadratic or cubic), from its start to its end."""
    n = len(control) - 1
    out: list[Point] = []
    for k in range(steps + 1):
        t = k / steps
        x = y = 0.0
        for i, (px, py) in enumerate(control):
            weight = math.comb(n, i) * (1 - t) ** (n - i) * t**i
            x += weight * px
            y += weight * py
        out.append((x, y))
    return out


def distinct(loop: Loop) -> Loop:
    """A loop without points repeating their neighbour (nor the last repeating the first)."""
    out: Loop = []
    for p in loop:
        if not out or math.dist(p, out[-1]) > 1e-6:
            out.append(p)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-6:
        out.pop()
    return out


def loop_area(loop: Loop) -> float:
    """A loop's signed area (positive when it runs anticlockwise), by the shoelace formula."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1], strict=True)) / 2
