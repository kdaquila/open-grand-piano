"""Which parts' solids overlap in 3D: `python -m model.overlaps [--list] [--notched]` fails if any pair
overlaps that isn't a declared join (joins.py), if a declared join no longer overlaps, or if a join's parts
overlap more than its kind allows (step 4.1a: a contact more than CONTACT_DEPTH deep, an inserted or inlaid
part swallowing its host); `--list` names every overlapping pair, `--notched` the joins in notches not yet
cut. Part of `uv run piano check`.

The key is pressed too, through its stroke (STROKE, and either side of where the jack trips), and the
sustain pedal through its own (PEDAL_STROKE, of its travel), alone and with the key held down; and the
sostenuto pedal is played through the orders that matter (SEQUENCES), the pose's memory (whether it
holds the damper) following as Blender's does (section.remember); and the soft pedal through its
travel, alone, with the key held down and with the sustain pedal, and the key through its stroke with
the soft pedal held down; and the soft pedal again with the keyboard anchor at its lowest and highest
(against its rest there): at each pose the parts that have moved must still overlap nothing but their
joins, and be their rest shapes moved rigidly with their bodies, in 3D.

Every solid is a closed triangle mesh at its pose (overlap_mesh.py): a solid drawn in the section,
in plan or from the side is its outline extruded along its sweep, a rod its 8-sided tube, a mesh itself. Two solids
overlap where their meshes share more than VOLUME_EPS: less is rounding, parts that touch. A join's
depth is the thinnest side of the smallest box round what its parts share, whatever planes they're
drawn in.
"""

import itertools
import math
import sys
from dataclasses import replace

from model import action, bake, mechanism, pedals, section, shift, sostenuto, string_path
from model.joins import CONTACT_DEPTH, JOINS, Join, joined
from model.overlap_mesh import SKIPPED, MeshError, checked, depth, overlap, swallows
from model.section import ANCHORS, PARTS, anchor_offsets, part_solids
from model.section_types import Part
from model.shapes import Solid

STROKE = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 7.5, 8.0, 8.5, 9.5, action.DIP)  # mm: key depths the check presses to
PEDAL_STROKE = (0.2, 0.4, 0.6, 0.8, 1.0)  # of the sustain pedal's travel


def solids_of(part: Part, dy: float) -> list[Solid]:
    """A part's solids in 3D, moved up by dy, that the check can mesh (not a mesh whose bake was skipped)."""
    return [s for s in part_solids(part, dy) if checked(s)]


def part_depth(a: list[Solid], b: list[Solid]) -> float:
    """How deep two parts (their solids) overlap: the deepest of their solids' overlaps."""
    return max((depth(x, y) for x in a for y in b), default=0.0)


def join_problems(join: Join, a: list[Solid], b: list[Solid], at: str) -> list[str]:
    """How a join's two parts (their solids, a's first) overlap more than its kind allows (joins.py)."""
    where = f"{at}: join {join.a}-{join.b} ({join.kind}, {join.how})"
    if join.kind == "contact":
        deepest = part_depth(a, b)
        if deepest > CONTACT_DEPTH:
            return [f"{where}: they overlap {deepest:.2f} mm deep, more than a contact's {CONTACT_DEPTH} mm"]
    if join.kind in ("inserted", "inlaid") and swallows(a, b):
        return [f"{where}: the host {join.b} lies wholly inside {join.a}"]
    return []


def kind_problems(
    parts: list[Part], values: dict[str, float] | None = None, moving: set[str] | None = None
) -> list[str]:
    """Joins whose parts overlap more than their kind allows, with the anchors where values put them (only
    joins with a part in moving, if it's given)."""
    moved = anchor_offsets({a.key: (values or {}).get(a.key, a.value) for a in ANCHORS})
    by_id = {p.id: p for p in parts}
    at = label(values or {})
    out: list[str] = []
    for j in JOINS:
        if j.a not in by_id or j.b not in by_id or (moving is not None and not {j.a, j.b} & moving):
            continue
        pa, pb = by_id[j.a], by_id[j.b]
        out += join_problems(j, solids_of(pa, moved[pa.anchor]), solids_of(pb, moved[pb.anchor]), at)
    return out


def overlaps(
    parts: list[Part], involving: set[str] | None = None, values: dict[str, float] | None = None
) -> list[tuple[Part, Part]]:
    """Every pair of parts whose solids overlap (only pairs with a part in involving, if it's given),
    with the anchors where values put them (as drawn, if they don't)."""
    moved = anchor_offsets({a.key: (values or {}).get(a.key, a.value) for a in ANCHORS})
    solids = {p.id: solids_of(p, moved[p.anchor]) for p in parts}
    return [
        (a, b)
        for a, b in itertools.combinations(parts, 2)
        if involving is None or a.id in involving or b.id in involving
        if any(overlap(x, y) for x in solids[a.id] for y in solids[b.id])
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
    and the pedal again with the key held down; the sostenuto's sequences; and the soft pedal through
    its travel, alone, with the key held down and with the sustain pedal, and the key through its
    stroke with the soft pedal held down."""
    key = [{section.KEY_DEPTH: d} for d in stroke_depths()]
    travel = pedals.travel()
    pedal = [{section.SUSTAIN_DEPTH: f * travel} for f in PEDAL_STROKE]
    soft = [{section.SOFT_DEPTH: f * shift.travel()} for f in PEDAL_STROKE]
    down = soft[-1]
    return (
        key
        + pedal
        + [{section.KEY_DEPTH: action.DIP} | p for p in pedal]
        + [v for seq in sequences() for v in played(seq)]
        + soft
        + [{section.KEY_DEPTH: action.DIP} | s for s in soft]
        + [{section.SUSTAIN_DEPTH: travel} | s for s in soft]
        + [down | k for k in key]
    )


def label(values: dict[str, float]) -> str:
    key, pedal = values.get(section.KEY_DEPTH, 0.0), values.get(section.SUSTAIN_DEPTH, 0.0)
    sost, held = values.get(section.SOSTENUTO_DEPTH, 0.0), values.get(section.SOSTENUTO_HELD, 0.0)
    soft = values.get(section.SOFT_DEPTH, 0.0)
    return (
        " and ".join(
            [f"the key at {key:.2f} mm"] * bool(key)
            + [f"the sustain pedal at {pedal:.2f} mm"] * bool(pedal)
            + [f"the sostenuto pedal at {sost:.2f} mm"] * bool(sost)
            + ["the damper held"] * bool(held)
            + [f"the soft pedal at {soft:.2f} mm"] * bool(soft)
        )
        or "at rest"
    )


def rigid_problems(rest: dict[str, Part], parts: list[Part], values: dict[str, float]) -> list[str]:
    """Moving parts that aren't their rest shapes moved by their body's moves (mechanism.BODY), slid
    with it across the keyboard, in 3D: what Blender's pivots do, so the drawing posed there is the
    model's pose."""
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
        r = rest[p.id]
        want_part = replace(r, shapes=tuple(mechanism.moved_shape(s, moves[body]) for s in r.shapes))
        dz = mechanism.slide_of(body, pose)
        if dz:
            want_part = section.slid_part(want_part, dz)
        want, got = part_solids(want_part, 0.0), part_solids(p, 0.0)
        if len(want) != len(got) or any(not same(a, b) for a, b in zip(want, got, strict=True)):
            out.append(f"{at}: {p.id} {p.name} isn't its rest shape moved with the {body}")
    return out


def same(a: Solid, b: Solid) -> bool:
    """Whether two solids are the same, to the solver's rounding."""
    return (
        a.plane == b.plane
        and len(a.loop) == len(b.loop)
        and abs(a.lo - b.lo) <= 1e-6
        and abs(a.hi - b.hi) <= 1e-6
        and all(math.dist(p, q) <= 1e-6 for p, q in zip(a.loop, b.loop, strict=True))
        and same_ends(a, b)
        and same_mesh(a, b)
    )


def same_mesh(a: Solid, b: Solid) -> bool:
    """Whether two solids' meshes are the same (both none, for prisms and rods), to the solver's rounding."""
    if a.mesh is None or b.mesh is None:
        return a.mesh is b.mesh
    return a.mesh.faces == b.mesh.faces and all(
        math.dist(p, q) <= 1e-6 for p, q in zip(a.mesh.verts, b.mesh.verts, strict=True)
    )


def same_ends(a: Solid, b: Solid) -> bool:
    """Whether two solids' rod ends are the same (both none, for prisms), to the solver's rounding."""
    if a.ends is None or b.ends is None:
        return a.ends is b.ends
    return all(math.dist(p, q) <= 1e-6 for p, q in zip(a.ends, b.ends, strict=True))


def anchored_poses() -> list[tuple[dict[str, float], list[dict[str, float]]]]:
    """The soft pedal through its travel with the keyboard anchor at its lowest and highest, which sets
    how far its chain reaches up to the key frame (and its travel): each anchor's rest, and its poses."""
    out = []
    for a in section.ANCHORS:
        if a.key == "keyboard":
            for v in (a.lo, a.hi):
                at = {a.key: v}
                travel = shift.rig(section.posed_rig(at)[1].frame_up).travel
                out.append((at, [at | {section.SOFT_DEPTH: f * travel} for f in PEDAL_STROKE]))
    return out


def stroke_problems() -> list[str]:
    """Overlaps that aren't declared joins, between a part that moves and any other, through the
    strokes; and moving parts that don't move rigidly with their body."""
    out = posed_problems({p.id: p for p in PARTS}, poses(), set())
    for at, posed in anchored_poses():
        rest = section.parts(at)
        # The keyboard anchor's ends leave parts overlapping at rest already (at its lowest the key
        # frame sinks into the key bed; at its highest the dampers reach the belly rail): the anchor's
        # to fix, not the pedal's, so only overlaps the pedal makes count.
        already = {frozenset((a.id, b.id)) for a, b in overlaps(rest, None, at)}
        out += posed_problems({p.id: p for p in rest}, posed, already)
    return out


def posed_problems(rest: dict[str, Part], posed: list[dict[str, float]], already: set[frozenset[str]]) -> list[str]:
    """Overlaps that aren't declared joins (or there at rest already), between a part that has moved
    from rest and any other, at each pose; and moving parts that don't move rigidly with their body."""
    out: list[str] = []
    for values in posed:
        parts = section.parts(values)
        out += rigid_problems(rest, parts, values)
        moving = {p.id for p in parts if p != rest[p.id]}
        out += kind_problems(parts, values, moving)
        out += [
            f"{label(values)}: {a.id} {a.name} overlaps {b.id} {b.name}"
            for a, b in overlaps(parts, moving, values)
            if not joined(a.id, b.id) and frozenset((a.id, b.id)) not in already
        ]
    return out


STRUNG = {"62", "77", "79", "62B"}  # the strings and what the side bearing moves


def side_bearing_problems() -> list[str]:
    """Overlaps that aren't declared joins, involving the strings and their bridge pins, hitch pins and rear
    felt, with the side bearing and the bridge pins' spacing at their sliders' ends."""
    ends = {p.key: (p.lo, p.hi) for p in string_path.PARAMS if p.key in ("sideBearing", "bridgePinSpacing")}
    out: list[str] = []
    for bearing in ends["sideBearing"]:
        for spacing in ends["bridgePinSpacing"]:
            values = {"sideBearing": bearing, "bridgePinSpacing": spacing}
            parts = section.parts(values)
            out += kind_problems(parts, values, STRUNG)
            out += [
                f"side bearing {bearing:g}°, pins {spacing:g} mm apart: {a.id} {a.name} overlaps {b.id} {b.name}"
                for a, b in overlaps(parts, STRUNG, values)
                if not joined(a.id, b.id)
            ]
    return out


def problems(parts: list[Part]) -> list[str]:
    """Overlaps that aren't declared joins, and declared joins that don't overlap."""
    found = overlaps(parts)
    ids = {p.id for p in parts}
    out = [f"{a.id} {a.name} overlaps {b.id} {b.name}" for a, b in found if not joined(a.id, b.id)]
    out += kind_problems(parts)
    pairs = {frozenset((a.id, b.id)) for a, b in found}
    for j in JOINS:
        if not {j.a, j.b} <= ids:
            out.append(f"join {j.a}-{j.b}: no such part")
        elif frozenset((j.a, j.b)) not in pairs:
            out.append(f"join {j.a}-{j.b} ({j.how}): they don't overlap, so it isn't needed")
    return out


def main() -> None:
    if "--list" in sys.argv[1:]:
        moved = anchor_offsets({a.key: a.value for a in ANCHORS})
        for a, b in overlaps(PARTS):
            join = next((j for j in JOINS if {j.a, j.b} == {a.id, b.id}), None)
            how = f"{join.kind}, {join.how}" if join else "NOT A JOIN"
            deep = part_depth(solids_of(a, moved[a.anchor]), solids_of(b, moved[b.anchor]))
            print(f"{a.id} {a.name}  overlaps  {b.id} {b.name}, {deep:.2f} mm deep: {how}")
    if "--notched" in sys.argv[1:]:
        for j in JOINS:
            if j.kind == "notched":
                print(f"{j.a}-{j.b}: {j.how}")
    try:
        found = problems(PARTS) + stroke_problems() + side_bearing_problems()
    except MeshError as e:  # a solid that can't be meshed stops the check: say which
        found = [str(e)]
    for line in found:
        print(f"  {line}")
    notched = sum(j.kind == "notched" for j in JOINS)
    pressed = len(poses()) + sum(len(posed) for _, posed in anchored_poses())
    print(
        f"Overlaps: {len(found)} problems; {len(JOINS)} joins declared, {notched} of them in notches not yet "
        f"cut (--notched lists them); pressed to {pressed} poses (the key, "
        "the sustain pedal, both, the sostenuto's sequences and the soft pedal, at the keyboard's ends too); the "
        "strings at the side bearing's ends"
    )
    if bake.skipped():
        print(f"WARNING: baked checks SKIPPED ({bake.state()['why']}): {len(SKIPPED)} meshes with modifiers left out; "
              "meshes with none checked on their cages")  # fmt: skip
    if found:
        sys.exit(1)


if __name__ == "__main__":
    main()
