"""Which parts' solids overlap in 3D: `python -m model.overlaps [--list]` fails if any pair overlaps that
isn't a declared join (joins.py), or if a declared join no longer overlaps; `--list` names every
overlapping pair. Part of `uv run piano check`.

Two solids swept across the keyboard overlap where their bands overlap and their outlines in the
section do. A solid drawn in plan (the rim, the lid, the back bottom) and one swept across the
keyboard overlap where the first, cut down to the second's box in plan (its outline's x span by its
band), reaches the second's outline in the section between the first's heights: a little
conservative where the plan solid curves.

Outlines overlap where their common area is more than AREA_EPS: less is the drawing's rounding,
parts that touch.
"""

import itertools
import math
import sys
from itertools import pairwise

from model.joins import JOINS, joined
from model.section import ANCHORS, PARTS, anchor_offsets, part_solids
from model.section_types import Part
from model.shapes import Loop, Solid

EPS = 1e-6  # mm: bands closer than this touch
AREA_EPS = 0.01  # mm²: outlines sharing less than this (a 0.1 mm square) touch


def signed_area(loop: Loop) -> float:
    """The loop's area, positive when it runs anticlockwise (x right, y up)."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in pairwise([*loop, loop[0]])) / 2 if loop else 0.0


def anticlockwise(loop: Loop) -> Loop:
    return loop if signed_area(loop) >= 0 else loop[::-1]


def clip(subject: Loop, window: Loop) -> Loop:
    """The part of a loop inside a convex, anticlockwise window (Sutherland and Hodgman). The subject
    may be concave: the result's stray edges along the window's sides enclose no area."""

    def left(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

    out = subject
    for a, b in pairwise([*window, window[0]]):
        if not out:
            break
        pts, out = out, []
        for p, q in pairwise([*pts, pts[0]]):
            sp, sq = left(p, a, b), left(q, a, b)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def box(loop: Loop) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in loop], [p[1] for p in loop]
    return min(xs), min(ys), max(xs), max(ys)


def rect(x0: float, y0: float, x1: float, y1: float) -> Loop:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def common_area(a: Loop, b: Loop) -> float:
    """The area two outlines share. b is cut into a fan of triangles from its first point, each counted
    with its turn's sign, so concave outlines need no splitting into convex pieces."""
    ax0, ay0, ax1, ay1 = box(a)
    bx0, by0, bx1, by1 = box(b)
    if min(ax1, bx1) <= max(ax0, bx0) or min(ay1, by1) <= max(ay0, by0):
        return 0.0
    a, b = anticlockwise(a), anticlockwise(b)
    total = 0.0
    for p, q in pairwise(b[1:]):
        tri = [b[0], p, q]
        turn = signed_area(tri)
        if abs(turn) > 1e-12:
            total += math.copysign(1.0, turn) * signed_area(clip(a, tri if turn > 0 else tri[::-1]))
    return total


def spans_overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
    return min(a1, b1) - max(a0, b0) > EPS


def plan_and_section(plan: Solid, s: Solid) -> bool:
    """Whether a solid drawn in plan overlaps one swept across the keyboard."""
    x0, _, x1, _ = box(s.loop)
    inside = clip(anticlockwise(plan.loop), rect(x0, s.lo, x1, s.hi))
    if abs(signed_area(inside)) <= AREA_EPS:
        return False
    xa, _, xb, _ = box(inside)
    return common_area(s.loop, rect(xa, plan.lo, xb, plan.hi)) > AREA_EPS


def solids_overlap(a: Solid, b: Solid) -> bool:
    if a.plane == b.plane:
        return spans_overlap(a.lo, a.hi, b.lo, b.hi) and common_area(a.loop, b.loop) > AREA_EPS
    return plan_and_section(a, b) if a.plane == "xz" else plan_and_section(b, a)


def overlaps(parts: list[Part]) -> list[tuple[Part, Part]]:
    """Every pair of parts whose solids overlap."""
    moved = anchor_offsets({a.key: a.drawn for a in ANCHORS})  # as drawn: the parts where the section has them
    solids = {p.id: part_solids(p, moved[p.anchor]) for p in parts}
    return [
        (a, b)
        for a, b in itertools.combinations(parts, 2)
        if any(solids_overlap(x, y) for x in solids[a.id] for y in solids[b.id])
    ]


def problems(parts: list[Part]) -> list[str]:
    """Overlaps that aren't declared joins, and declared joins that don't overlap."""
    found = overlaps(parts)
    ids = {p.id for p in parts}
    out = [f"{a.id} {a.name} overlaps {b.id} {b.name}" for a, b in found if not joined(a.id, b.id)]
    pairs = {frozenset((a.id, b.id)) for a, b in found}
    for j in JOINS:
        if not {j.a, j.b} <= ids:
            out.append(f"join {j.a}-{j.b}: no such part")
        elif frozenset((j.a, j.b)) not in pairs:
            out.append(f"join {j.a}-{j.b} ({j.how}): they don't overlap, so it isn't needed")
    return out


def main() -> None:
    if "--list" in sys.argv[1:]:
        for a, b in overlaps(PARTS):
            how = next((j.how for j in JOINS if {j.a, j.b} == {a.id, b.id}), "NOT A JOIN")
            print(f"{a.id} {a.name}  overlaps  {b.id} {b.name}: {how}")
    found = problems(PARTS)
    for line in found:
        print(f"  {line}")
    print(f"Overlaps: {len(found)} problems; {len(JOINS)} joins declared")
    if found:
        sys.exit(1)


if __name__ == "__main__":
    main()
