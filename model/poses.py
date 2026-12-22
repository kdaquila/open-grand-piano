"""The poses the mechanisms press to, and the check that every posed part rides rigidly on its body.

The pose parameters (POSE_PARAMS) say how far middle C's key and each pedal are pressed and where the lid
stands. The key is pressed through its stroke (STROKE, and either side of where the jack trips), and the
sustain pedal through its own (PEDAL_STROKE, of its travel), alone and with the key held down; the
sostenuto pedal is played through the orders that matter (sequences), the pose's memory (whether it
holds the damper) following the order (section.remember); and the soft pedal through its travel, alone,
with the key held down and with the sustain pedal, and the key through its stroke with the soft pedal
held down; and the soft pedal again with the keyboard anchor at its lowest and highest (anchored_poses).
The strings move with the side bearing and the bridge pins' spacing at their ends (STRING_ENDS).

The exact overlap and join check on the CAD solids (cad/overlaps.py) presses to these, moving each part
by its body's moves (mechanism.py, cad/posing.py), and builds the parts at the strings' and the anchor's
ends. `python -m model.validate` checks here that each posed part is its rest shapes moved rigidly with its
body and slid with it across the keyboard (rigid_problems), so a solid posed by its body's transform is the
model's pose.
"""

import math
import re
from dataclasses import dataclass, fields, is_dataclass, replace

from model import action, lid, mechanism, pedals, section, shift, sostenuto, string_path
from model.section_types import Part
from model.shapes import Shape


@dataclass(frozen=True)
class PoseParam:
    """A pose parameter: how far a key or pedal is pressed (mm at its touch point or front), or the lid's
    stand, from lo to hi in steps of step."""

    key: str
    label: str
    lo: float
    hi: float
    step: float
    unit: str


POSE_PARAMS: list[PoseParam] = [
    PoseParam(section.KEY_DEPTH, "Key depth, at its touch point", 0.0, action.DIP, 0.1, "mm"),
    PoseParam(section.SUSTAIN_DEPTH, "Sustain pedal depth, at its front", 0.0, pedals.DEPTH_MAX, 0.1, "mm"),
    PoseParam(section.SOSTENUTO_DEPTH, "Sostenuto pedal depth, at its front", 0.0, sostenuto.DEPTH_MAX, 0.1, "mm"),
    PoseParam(section.SOFT_DEPTH, "Soft pedal depth, at its front", 0.0, shift.DEPTH_MAX, 0.1, "mm"),
    PoseParam(section.LID_POSE, "Lid: 0 closed, 1 short stick, 2 long stick", 0.0, float(lid.LONG), 1.0, "pose"),
]

STROKE = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 7.5, 8.0, 8.5, 9.5, action.DIP)  # mm: key depths pressed to
PEDAL_STROKE = (0.2, 0.4, 0.6, 0.8, 1.0)  # of the sustain pedal's travel
STRUNG = {"62", "77", "79", "62B"}  # the strings and what the side bearing moves
STRING_KEYS = ("sideBearing", "bridgePinSpacing")  # the string path's parameters STRING_ENDS takes to their ends
TOLERANCE = 1e-6  # mm: a posed part's coordinates against its rest shapes moved, the solver's rounding


def stroke_depths() -> list[float]:
    """The depths the key is pressed to: STROKE, and just either side of the jack tripping."""
    trip = action.rig_of({}, 0.0).escape
    return sorted({*STROKE, trip - 0.01, trip + 0.01})


def played(steps: list[dict[str, float]]) -> list[dict[str, float]]:
    """Each step's parameters (each step changing some from the one before), with the pose's memory as
    the parameters moving in that order leave it."""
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
    """The poses the mechanisms press to: the key through its stroke, the sustain pedal through its own,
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


def anchored_poses() -> list[tuple[dict[str, float], list[dict[str, float]]]]:
    """The soft pedal through its travel with the keyboard anchor at its lowest and highest, which sets
    how far its chain reaches up to the key frame (and its travel): each anchor's rest, and its poses.
    (The keyboard anchor's ends leave parts overlapping at rest already: at its lowest the key frame
    sinks into the key bed, at its highest the dampers reach the belly rail. Those are the anchor's to
    fix, not the pedal's, so an overlap check counts only the overlaps the pedal makes.)"""
    out = []
    for a in section.ANCHORS:
        if a.key == "keyboard":
            for v in (a.lo, a.hi):
                at = {a.key: v}
                travel = shift.rig(section.posed_rig(at)[1].frame_up).travel
                out.append((at, [at | {section.SOFT_DEPTH: f * travel} for f in PEDAL_STROKE]))
    return out


def lid_poses() -> list[dict[str, float]]:
    """The lid on its short stick and its long one: it turns in 3D (mechanism.turns), and the parts are
    drawn closed."""
    return [{section.LID_POSE: float(k)} for k in range(1, int(lid.LONG) + 1)]


def string_ends() -> list[dict[str, float]]:
    """The side bearing and the bridge pins' spacing at their ends, together: where the strings (STRUNG)
    move most."""
    ends = {p.key: (p.lo, p.hi) for p in string_path.PARAMS if p.key in STRING_KEYS}
    return [{STRING_KEYS[0]: a, STRING_KEYS[1]: b} for a in ends[STRING_KEYS[0]] for b in ends[STRING_KEYS[1]]]


def label(values: dict[str, float]) -> str:
    """A pose, in words."""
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


NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def same(a: object, b: object) -> bool:
    """Whether two shapes (or their fields) are the same, to TOLERANCE: a path's numbers compared as numbers."""
    if is_dataclass(a) and is_dataclass(b):
        return type(a) is type(b) and all(same(getattr(a, f.name), getattr(b, f.name)) for f in fields(a))
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, float | int) and isinstance(b, float | int):
        return math.isclose(a, b, rel_tol=0.0, abs_tol=TOLERANCE)
    if isinstance(a, str) and isinstance(b, str) and a != b:
        na, nb = NUMBER.findall(a), NUMBER.findall(b)
        return (
            NUMBER.sub("#", a).split() == NUMBER.sub("#", b).split()
            and len(na) == len(nb)
            and all(math.isclose(float(x), float(y), abs_tol=TOLERANCE) for x, y in zip(na, nb, strict=True))
        )
    return a == b


def same_shapes(a: tuple[Shape, ...], b: tuple[Shape, ...]) -> bool:
    return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))


def rigid_problems(rest: dict[str, Part], parts: list[Part], values: dict[str, float]) -> list[str]:
    """Moving parts that aren't their rest shapes moved by their body's moves (mechanism.BODY) and slid
    with it across the keyboard: posing a part is moving it, never rebuilding it."""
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
        want = replace(r, shapes=tuple(mechanism.moved_shape(s, moves[body]) for s in r.shapes))
        dz = mechanism.slide_of(body, pose)
        if dz:
            want = section.slid_part(want, dz)
        if not same_shapes(want.shapes, p.shapes) or not same(want.across, p.across):
            out.append(f"{at}: {p.id} {p.name} isn't its rest shape moved with the {body}")
    return out


def problems() -> list[str]:
    """Posed parts that don't ride rigidly on their bodies, through every pose."""
    out = posed_problems({p.id: p for p in section.PARTS}, poses())
    for at, posed in anchored_poses():
        out += posed_problems({p.id: p for p in section.parts(at)}, posed)
    return out


def posed_problems(rest: dict[str, Part], posed: list[dict[str, float]]) -> list[str]:
    return [line for values in posed for line in rigid_problems(rest, section.parts(values), values)]
