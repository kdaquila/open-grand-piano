"""The section: a slice through the grand piano along one string, drawn flat.

The axes are in millimetres: x from the front face of the key slip towards the tail, y up from the
floor. Most parts (section_parts.py) are still the fixed shapes ported from the first prototype;
middle C's string path (string_path.py) is drawn from parameters. Every part hangs from one of the
anchors below and moves with it. Later steps replace the ported parts, system by system, with
shapes drawn from cited parameters.
"""

from dataclasses import dataclass

from model import string_path
from model.section_parts import PARTS as PORTED
from model.section_types import Part
from model.shapes import Loop, outlines

__all__ = [
    "ANCHORS", "NOTE", "PARTS", "SYSTEMS", "Anchor", "anchor_offsets", "counts", "part_outlines", "parts",
]  # fmt: skip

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
        "plate", "Plate", "keyBed", "the plate's flat top along the string's front, above the key bed", 211.5, 150, 300
    ),
    Anchor("lid", "Lid", "keyBed", "the top of the closed lid, above the key bed", 348.7, 250, 450),
]


# Where the string path's parts go in the drawing order (later parts are drawn over earlier
# ones): after these ported parts, as the prototype drew them.
AFTER: dict[str, tuple[str, ...]] = {
    "42A": ("44",),
    "45": ("46", "47", "48", "48A"),
    "82": ("80", "73", "73B"),
    "74": ("77", "62", "62A", "62B", "63", "64", "79", "60", "61"),
}


def parts(values: dict[str, float]) -> list[Part]:
    """Every part, in drawing order, with the string path drawn from the values (the Piano tab's
    parameters, by key; any missing take their defaults)."""
    drawn = string_path.parts(string_path.defaults() | {k: v for k, v in values.items() if k in KEYS})
    out: list[Part] = []
    for p in PORTED:
        out.append(p)
        out.extend(drawn[i] for i in AFTER.get(p.id, ()))
    return out


KEYS = {p.key for p in string_path.PARAMS}
PARTS: list[Part] = parts({})  # at the defaults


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


def counts(ps: list[Part] = PARTS) -> tuple[int, int, int]:
    """How many parts are cited, designed and estimated (src: a citation, "design" or "estimate")."""
    designed = sum(1 for p in ps if p.src == "design")
    estimated = sum(1 for p in ps if p.src == "estimate")
    return len(ps) - designed - estimated, designed, estimated
