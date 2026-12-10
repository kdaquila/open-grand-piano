"""The section: a slice through the grand piano along one string, drawn flat.

The axes are in millimetres: x from the front face of the key slip towards the tail, y up from the
floor. The parts (section_parts.py) are fixed shapes for now, ported from the first prototype;
each hangs from one of the anchors below and moves with it. Later steps replace parts, system by
system, with shapes drawn from cited parameters.
"""

from dataclasses import dataclass

from model.section_parts import PARTS
from model.section_types import Part
from model.shapes import Loop, outlines

__all__ = ["ANCHORS", "NOTE", "PARTS", "SYSTEMS", "Anchor", "anchor_offsets", "part_outlines", "sourced"]

NOTE = "C4"  # the string the section is cut along: middle C, note 40 of 88 (as the FEM studies)

# The systems, in the order the Outliner lists them: (key, label).
SYSTEMS: list[tuple[str, str]] = [
    ("case", "Case"),
    ("lid", "Lid and desk"),
    ("keys", "Keys"),
    ("action", "Action"),
    ("dampers", "Dampers"),
    ("strings", "Strings and soundboard"),
    ("pedals", "Pedals"),
    ("legs", "Legs"),
]


@dataclass(frozen=True)
class Anchor:
    """A height that a group of parts hangs from, measured from its parent anchor (or the floor).

    drawn: the height in the ported drawing, so a part hanging from this anchor moves by
    (value - drawn), plus whatever its parent anchor moved.
    """

    key: str
    label: str
    parent: str  # "floor", or another anchor's key
    point: str  # the point measured, so a source can be matched to it
    drawn: float  # mm
    lo: float  # the slider's range, mm
    hi: float
    src: str = "estimate"
    note: str = ""


ANCHORS: list[Anchor] = [
    Anchor("keyBed", "Key bed", "floor", "the top of the key bed, above the floor", 651.6, 500, 800),
    Anchor("keyboard", "White keys", "keyBed", "the top of a white key at its front, above the key bed", 80.8, 40, 120),
    Anchor(
        "strings", "Strings", "keyBed", "the string where it leaves the agraffe, above the key bed", 211.5, 150, 300
    ),
    Anchor("lid", "Lid", "keyBed", "the top of the closed lid, above the key bed", 348.7, 250, 450),
]


def anchor_offsets(values: dict[str, float]) -> dict[str, float]:
    """How far each anchor (and the floor, which never moves) has moved up from the drawing, in mm,
    given each anchor's height above its parent."""
    moved = {"floor": 0.0}
    by_key = {a.key: a for a in ANCHORS}

    def offset(key: str) -> float:
        if key not in moved:
            a = by_key[key]
            moved[key] = offset(a.parent) + values[key] - a.drawn
        return moved[key]

    for a in ANCHORS:
        offset(a.key)
    return moved


def part_outlines(part: Part, dy: float) -> list[tuple[str, Loop]]:
    """A part's outlines, each with its material, moved up by dy."""
    return [(s.m, [(x, y + dy) for x, y in loop]) for s in part.shapes for loop in outlines(s)]


def sourced(parts: list[Part] = PARTS) -> int:
    """How many parts have a cited source instead of an estimate."""
    return sum(1 for p in parts if p.src != "estimate")
