"""The flat shapes a part of the section is drawn from, and their outlines.

All in millimetres, in the section's axes: x from the front face of the key slip towards the tail,
y up from the floor. Every shape names its material (see materials.py).
"""

import math
import re
from dataclasses import dataclass
from itertools import pairwise

Point = tuple[float, float]
Loop = list[Point]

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


@dataclass(frozen=True)
class Circle:
    cx: float
    cy: float
    r: float
    m: str


@dataclass(frozen=True)
class Poly:
    """A polygon through its corners, in order."""

    pts: tuple[Point, ...]
    m: str


@dataclass(frozen=True)
class Path:
    """An outline in SVG path syntax, limited to absolute M, L, Q, C and Z with "x,y" pairs."""

    d: str
    m: str


@dataclass(frozen=True)
class Line:
    """A wire, rod or string: a polyline drawn w wide."""

    pts: tuple[Point, ...]
    w: float
    m: str


Shape = Rect | Circle | Poly | Path | Line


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
