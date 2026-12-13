"""Which parts' solids overlap in 3D: `python -m model.overlaps [--list]` fails if any pair overlaps that
isn't a declared join (joins.py), or if a declared join no longer overlaps; `--list` names every
overlapping pair. Part of `uv run piano check`.

The key is pressed too, through its stroke (STROKE, and either side of where the jack trips), and the
sustain pedal through its own (PEDAL_STROKE, of its travel), alone and with the key held down; and the
sostenuto pedal is played through the orders that matter (SEQUENCES), the pose's memory (whether it
holds the damper) following as Blender's does (section.remember): at each pose the parts that have
moved must still overlap nothing but their joins.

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

from shapely import make_valid
from shapely.geometry import Polygon, box
from shapely.geometry.base import BaseGeometry

from model import action, mechanism, pedals, section, sostenuto
from model.joins import JOINS, joined
from model.section import ANCHORS, PARTS, anchor_offsets, part_solids
from model.section_types import Part
from model.shapes import Loop, Solid, outlines

EPS = 1e-6  # mm: bands closer than this touch
STROKE = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 7.5, 8.0, 8.5, 9.5, action.DIP)  # mm: key depths the check presses to
PEDAL_STROKE = (0.2, 0.4, 0.6, 0.8, 1.0)  # of the sustain pedal's travel
AREA_EPS = 0.01  # mm²: outlines sharing less than this (a 0.1 mm square) touch


def polygon(loop: Loop) -> BaseGeometry:
    """An outline as a shapely polygon, repaired if it crosses itself."""
    return make_valid(Polygon(loop))


def common_area(a: Loop, b: Loop) -> float:
    """The area two outlines share (none, quickly, if their boxes don't meet)."""
    if min(x for x, _ in a) >= max(x for x, _ in b) or min(x for x, _ in b) >= max(x for x, _ in a):
        return 0.0
    if min(y for _, y in a) >= max(y for _, y in b) or min(y for _, y in b) >= max(y for _, y in a):
        return 0.0
    return float(polygon(a).intersection(polygon(b)).area)


def spans_overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
    return min(a1, b1) - max(a0, b0) > EPS


def plan_and_section(plan: Solid, s: Solid) -> bool:
    """Whether a solid drawn in plan overlaps one swept across the keyboard."""
    section = polygon(s.loop)
    x0, _, x1, _ = section.bounds
    inside = polygon(plan.loop).intersection(box(x0, s.lo, x1, s.hi))
    if inside.area <= AREA_EPS:
        return False
    xa, _, xb, _ = inside.bounds
    return float(section.intersection(box(xa, plan.lo, xb, plan.hi)).area) > AREA_EPS


def solids_overlap(a: Solid, b: Solid) -> bool:
    if a.plane == b.plane:
        return spans_overlap(a.lo, a.hi, b.lo, b.hi) and common_area(a.loop, b.loop) > AREA_EPS
    return plan_and_section(a, b) if a.plane == "xz" else plan_and_section(b, a)


def overlaps(parts: list[Part], involving: set[str] | None = None) -> list[tuple[Part, Part]]:
    """Every pair of parts whose solids overlap (only pairs with a part in involving, if it's given)."""
    moved = anchor_offsets({a.key: a.drawn for a in ANCHORS})  # as drawn: the parts where the section has them
    solids = {p.id: part_solids(p, moved[p.anchor]) for p in parts}
    return [
        (a, b)
        for a, b in itertools.combinations(parts, 2)
        if involving is None or a.id in involving or b.id in involving
        if any(solids_overlap(x, y) for x in solids[a.id] for y in solids[b.id])
    ]


def stroke_depths() -> list[float]:
    """The depths the check presses the key to: STROKE, and just either side of the jack tripping."""
    trip = action.rig_of({}, 0.0).escape
    return sorted({*STROKE, trip - 0.01, trip + 0.01})


def played(steps: list[dict[str, float]]) -> list[dict[str, float]]:
    """Each step's sliders (each step changing some from the one before), with the pose's memory as
    the sliders moving in that order leave it."""
    out: list[dict[str, float]] = []
    before: dict[str, float] | None = None
    now: dict[str, float] = {}
    for step in steps:
        now = now | step
        before = now | section.remember(before, now)
        out.append(before)
    return out


def sequences() -> list[list[dict[str, float]]]:
    """The sostenuto played in the orders that matter: the key held down, then the sostenuto pedal (it
    catches the damper), then the key let up (the damper stays up), then the pedal (it drops); the
    pedal down first, then the key pressed (its tab folds under the blade) and let up; and the sustain
    pedal down, then the sostenuto pedal, then the sustain pedal let up."""
    travel, sustain = sostenuto.travel(), pedals.travel()
    pedal = [{section.SOSTENUTO_DEPTH: f * travel} for f in PEDAL_STROKE]
    up = [*pedal[::-1][1:], {section.SOSTENUTO_DEPTH: 0.0}]
    keys = [{section.KEY_DEPTH: d} for d in stroke_depths()]
    key_up = [*keys[::-1][1:], {section.KEY_DEPTH: 0.0}]
    return [
        [{section.KEY_DEPTH: action.DIP}, *pedal, *key_up, *up],
        [*pedal, *keys, *key_up],
        [{section.SUSTAIN_DEPTH: sustain}, *pedal, {section.SUSTAIN_DEPTH: sustain / 2}, {section.SUSTAIN_DEPTH: 0.0}],
    ]


def poses() -> list[dict[str, float]]:
    """The poses the check presses to: the key through its stroke, the sustain pedal through its own,
    and the pedal again with the key held down; and the sostenuto's sequences."""
    key = [{section.KEY_DEPTH: d} for d in stroke_depths()]
    travel = pedals.travel()
    pedal = [{section.SUSTAIN_DEPTH: f * travel} for f in PEDAL_STROKE]
    return (
        key
        + pedal
        + [{section.KEY_DEPTH: action.DIP} | p for p in pedal]
        + [v for seq in sequences() for v in played(seq)]
    )


def label(values: dict[str, float]) -> str:
    key, pedal = values.get(section.KEY_DEPTH, 0.0), values.get(section.SUSTAIN_DEPTH, 0.0)
    sost, held = values.get(section.SOSTENUTO_DEPTH, 0.0), values.get(section.SOSTENUTO_HELD, 0.0)
    return (
        " and ".join(
            [f"the key at {key:.2f} mm"] * bool(key)
            + [f"the sustain pedal at {pedal:.2f} mm"] * bool(pedal)
            + [f"the sostenuto pedal at {sost:.2f} mm"] * bool(sost)
            + ["the damper held"] * bool(held)
        )
        or "at rest"
    )


def rigid_problems(rest: dict[str, Part], parts: list[Part], values: dict[str, float]) -> list[str]:
    """Moving parts that aren't their rest shapes moved by their body's moves (mechanism.BODY): what
    Blender's pivots do, so the drawing posed there is the model's pose."""
    rig, pose = section.posed_rig(values)
    moves = mechanism.body_moves(rig, pose)
    at = label(values)
    out: list[str] = []
    for p in parts:
        if p == rest[p.id]:
            continue
        body = mechanism.BODY.get(p.id)
        if body is None:
            out.append(f"{at}: {p.id} {p.name} moves but rides on no body")
            continue
        want = [
            pt for s in rest[p.id].shapes for loop in outlines(mechanism.moved_shape(s, moves[body])) for pt in loop
        ]
        got = [pt for s in p.shapes for loop in outlines(s) for pt in loop]
        if len(want) != len(got) or any(math.dist(a, b) > 1e-6 for a, b in zip(want, got, strict=True)):
            out.append(f"{at}: {p.id} {p.name} isn't its rest shape moved with the {body}")
    return out


def stroke_problems() -> list[str]:
    """Overlaps that aren't declared joins, between a part that moves and any other, through the
    strokes; and moving parts that don't move rigidly with their body."""
    rest = {p.id: p for p in PARTS}
    out: list[str] = []
    for values in poses():
        parts = section.parts(values)
        out += rigid_problems(rest, parts, values)
        moving = {p.id for p in parts if p != rest[p.id]}
        out += [
            f"{label(values)}: {a.id} {a.name} overlaps {b.id} {b.name}"
            for a, b in overlaps(parts, moving)
            if not joined(a.id, b.id)
        ]
    return out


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
    found = problems(PARTS) + stroke_problems()
    for line in found:
        print(f"  {line}")
    print(
        f"Overlaps: {len(found)} problems; {len(JOINS)} joins declared; pressed to {len(poses())} poses (the key, "
        "the sustain pedal, both, and the sostenuto's sequences)"
    )
    if found:
        sys.exit(1)


if __name__ == "__main__":
    main()
