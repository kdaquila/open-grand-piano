"""Which parts' solids overlap in 3D: `python -m model.overlaps [--list]` counts them, or lists them (part
of `uv run piano check`, which reports how many but doesn't yet fail on them: step 3.2 resolves them and
makes it fail).

Two solids swept across the keyboard overlap where their bands overlap and their outlines in the
section do. A solid drawn in plan (the rim, the lid) is compared with one swept across the keyboard
by the other's box in plan (its outline's x span by its band) and their heights: a little
conservative, enough for the case's placeholder. Solids that only touch don't overlap.
"""

import itertools
import sys
from itertools import pairwise

from model.section import ANCHORS, PARTS, anchor_offsets, part_solids
from model.section_types import Part
from model.shapes import Loop, Solid

EPS = 1e-6  # mm: closer than this is touching, not overlapping


def edges(loop: Loop) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return list(pairwise([*loop, loop[0]]))


def crosses(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    """Whether segments ab and cd cross properly (not only touching)."""

    def side(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(c, d, a) * side(c, d, b) < -EPS and side(a, b, c) * side(a, b, d) < -EPS


def inside(p: tuple[float, float], loop: Loop) -> bool:
    """Whether a point is inside a loop (even-odd)."""
    x, y = p
    found = False
    for (x0, y0), (x1, y1) in edges(loop):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            found = not found
    return found


def box(loop: Loop) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in loop], [p[1] for p in loop]
    return min(xs), min(ys), max(xs), max(ys)


def loops_overlap(a: Loop, b: Loop) -> bool:
    """Whether two outlines overlap (an edge of one crosses the other's, or one is inside the other)."""
    ax0, ay0, ax1, ay1 = box(a)
    bx0, by0, bx1, by1 = box(b)
    if ax1 <= bx0 + EPS or bx1 <= ax0 + EPS or ay1 <= by0 + EPS or by1 <= ay0 + EPS:
        return False
    if any(crosses(p, q, r, s) for p, q in edges(a) for r, s in edges(b)):
        return True
    return inside(centre(a), b) or inside(centre(b), a) or inside(a[0], b) or inside(b[0], a)


def centre(loop: Loop) -> tuple[float, float]:
    """The average of a loop's points."""
    return sum(x for x, _ in loop) / len(loop), sum(y for _, y in loop) / len(loop)


def spans_overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
    return min(a1, b1) - max(a0, b0) > EPS


def in_plan(s: Solid) -> tuple[Loop, float, float]:
    """A solid as an outline in plan, (x, z), with its heights."""
    if s.plane == "xz":
        return s.loop, s.lo, s.hi
    x0, y0, x1, y1 = box(s.loop)
    return [(x0, s.lo), (x1, s.lo), (x1, s.hi), (x0, s.hi)], y0, y1


def solids_overlap(a: Solid, b: Solid) -> bool:
    if a.plane == b.plane == "xy":
        return spans_overlap(a.lo, a.hi, b.lo, b.hi) and loops_overlap(a.loop, b.loop)
    (pa, a0, a1), (pb, b0, b1) = in_plan(a), in_plan(b)
    return spans_overlap(a0, a1, b0, b1) and loops_overlap(pa, pb)


def overlaps(parts: list[Part]) -> list[tuple[Part, Part]]:
    """Every pair of parts whose solids overlap."""
    moved = anchor_offsets({a.key: a.drawn for a in ANCHORS})  # as drawn: the parts where the section has them
    solids = {p.id: part_solids(p, moved[p.anchor]) for p in parts}
    return [
        (a, b)
        for a, b in itertools.combinations(parts, 2)
        if any(solids_overlap(x, y) for x in solids[a.id] for y in solids[b.id])
    ]


def main() -> None:
    found = overlaps(PARTS)
    if "--list" in sys.argv[1:]:
        for a, b in found:
            print(f"{a.id} {a.name}  overlaps  {b.id} {b.name}")
    print(f"Overlaps: {len(found)} pairs of parts (reported, not yet failing: step 3.2; --list names them)")


if __name__ == "__main__":
    main()
