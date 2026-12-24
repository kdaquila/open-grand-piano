"""The piano's parts, the systems they belong to and the anchors they hang from, in the section's
numbering and axes.

The axes are in millimetres: x from the front face of the key slip towards the tail, y up from the
floor, z across the keyboard from middle C's plane. Most parts (section_parts.py) are still the fixed
shapes ported from the first prototype; middle C's string path (string_path.py) and the systems made
parametric since are drawn from parameters. Every part hangs from one of the anchors below and moves
with it. Each part's shapes are its profiles (shapes.py), which the CAD parts (cad/) build their solids
from; a part built wholly in cad/ from its module's numbers has none (IN_CAD). Later steps replace the
ported parts, system by system, with shapes drawn from cited parameters.
"""

from dataclasses import dataclass, replace

from model import (
    action,
    case,
    damper,
    keys,
    lid,
    mechanism,
    pedals,
    placement,
    prop,
    shift,
    sostenuto,
    soundboard,
    string_path,
)
from model.section_parts import PARTS as PORTED
from model.section_types import Part
from model.shapes import Band, slid

__all__ = [
    "ANCHORS", "IN_CAD", "NOTE", "PARTS", "STRING_PLANE", "SYSTEMS", "Anchor", "Values", "anchor_offsets", "band_of",
    "board_offset", "counts", "defaults", "lifts", "parts", "posed_rig",
]  # fmt: skip

# The parts built wholly in cad/ from their modules' numbers (the agraffe: model/agraffe.py and the string
# path's parameters; the hitch pins: the string path's; the bridge pins: its bridge_pins; the
# tuning pins: wire_path.py's tuning_pins), so they have no
# profiles here.
IN_CAD = frozenset({"62", "63", "64", "77", "79"})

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
    (value - drawn), plus whatever its parent anchor moved. default: the slider's starting value, the
    model's own height (the drawn one unless a step has moved it).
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
    default: float | None = None

    @property
    def value(self) -> float:
        """The anchor's default height above its parent."""
        return self.drawn if self.default is None else self.default


# Step 1.5a: the strings 7 5/8 in above the key bed, measured to their underside at middle C's strike
# point (Steinway's figure for the C and D, at about note 62; PTG forum, "Action stack height", 2023).
# The plate anchor measures the plate's flat top, so its default is where that puts the string: the
# string stands 4.45 mm above the plate there at the string path's defaults (the report gives it).
STRING_PLANE = 7.625 * 25.4  # mm
STRING_PLANE_SRC = (
    "7 5/8 in, Steinway's figure for the C and D (at about note 62), quoted by technicians: PTG forum, "
    "Action stack height, 2023 (forum; read 2026-12-13); Ds measured about 197 mm midrange"
)


ANCHORS: list[Anchor] = [
    Anchor("keyBed", "Key bed", "floor", "the top of the key bed, above the floor", 651.6, 500, 800),
    Anchor(
        "keyboard",
        "White keys",
        "keyBed",
        "the top of a white key at its front, above the key bed",
        keys.KEY_TOP_HEIGHT,
        40,
        65,
        "design",
        "step 1.5b's design (model/keys.py): between the 60 mm the Model M section in Igrec's Pianos Inside Out "
        "(pp. 22-23) shows, read off the drawing, and the 'about 64 mm standard' a forum gives (an excerpt); the "
        "prototype's 80.8 put the key's top level with the wippen's centre pin. Its range's top, 65 mm, keeps the key "
        "clear of the wippen's rail and spoon at the bottom of its dip",
    ),
    Anchor(
        "plate",
        "Plate",
        "keyBed",
        "the plate's flat top along the string's front, above the key bed",
        211.5,
        184,
        215,
        "design",
        "drawn at the prototype's 211.5; its default puts the strings' underside at middle C's strike point "
        f"{STRING_PLANE:.1f} mm above the key bed ({STRING_PLANE_SRC}). Its range, from 150-300 mm, is now "
        "where the action fits under the strings (below 184 the key meets the wippen's heel, since step 1.5b "
        "lowered it to the magic line; 180 before) and the music desk clears the pinblock (above 215)",
        188.3,
    ),
]


# Where the string path's parts go in the drawing order (later parts are drawn over earlier
# ones): after these ported parts, as the prototype drew them.
AFTER: dict[str, tuple[str, ...]] = {
    "68": ("101",),
    "69B": ("85", "84"),
    "100A": action.BRACKET,
    "69A": (*action.DRAWN, "44", "44B", "44A", "46", "46A", "47A", "47B", "47C", "48", "48B", "48A"),
    "72": (
        "81", "82", "80", "73", "71", "75", "76", "74",
        "77", "62", "62A", "62B", "63", "64", "79", *damper.DRAWN, *sostenuto.DRAWN_ROD,
    ),
    "88": (*pedals.DRAWN, *sostenuto.DRAWN_TRAPWORK, *shift.DRAWN_TRAPWORK),
    "2": shift.DRAWN_FRAME,
    "12A": (
        "102", "102C", "102A", "102B", "102D", "102E", "108D", "103", "103A", "103B", "108", "108A", "108B", "108C",
    ),
}  # fmt: skip


Values = dict[str, float]  # the model's values, by key: the string path's parameters and the anchors' heights


def defaults() -> Values:
    """Every one of the model's values at its default: the string path's parameters and the anchors."""
    return string_path.defaults() | {a.key: float(a.value) for a in ANCHORS}


def parts(values: dict[str, float]) -> list[Part]:
    """Every part, in drawing order, with the string path drawn from the values (the model's
    parameters, by key; any missing take their defaults), the key pressed to the values' keyDepth (mm
    at its touch point; 0, at rest, if missing), the action following it, the sustain pedal pressed
    to their sustainDepth and the sostenuto pedal to their sostenutoDepth (mm at their fronts; 0 if
    missing), the dampers following them, held by the sostenuto if their sostenutoHeld is 1 (and its
    blade is out), and the soft pedal to their softDepth, which slides the key frame, the keys and the
    action across the keyboard."""
    v = string_path.defaults() | {k: x for k, x in values.items() if k in KEYS}
    rig, pose = posed_rig(values)
    moved = anchor_offsets({a.key: values.get(a.key, a.value) for a in ANCHORS})
    rim_top = RIM_TOP + board_offset(moved)
    tray, floor = pedals.tray(rig, pose), sostenuto.floor(rig, pose)
    lift = damper.pose(rig, pose, tray, floor).lift
    drawn = (
        string_path.parts(v, pose.swing)
        | action.parts(rig, pose)
        | damper.parts(rig, pose, tray, floor)
        | pedals.parts(rig, pose, moved)
        | sostenuto.parts(rig, pose, moved, lift, damper.body_moves(rig, pose, tray, floor)["damper"])
        | shift.parts(pose, moved)
        | soundboard.parts(string_path.bridge_x(v))
        | case.parts(board_offset(moved))
        | lid.parts()
        | prop.parts()
    )
    front = action.front_rail(rig)
    slides = {b: mechanism.slide_of(b, pose) for b in mechanism.BODY_PARENT}

    def placed(part: Part) -> Part:
        part = placement.place(part, rim_top)
        if part.id in shift.FRAME:
            part = shift.framed(part)
        dz = slides.get(mechanism.BODY.get(part.id, ""), 0.0)
        return slid_part(part, dz) if dz else part

    out: list[Part] = []
    for p in PORTED:
        out.append(placed(action.posed(p, rig, pose, front)))
        out.extend(placed(drawn[i]) for i in AFTER.get(p.id, ()))
    return out


def slid_part(part: Part, dz: float) -> Part:
    """A part moved across the keyboard by dz, its band and its shapes'."""
    z0, z1 = band_of(part)
    return replace(part, across=(z0 + dz, z1 + dz), shapes=tuple(slid(s, dz) for s in part.shapes))


def posed_rig(values: dict[str, float]) -> tuple[action.Rig, action.Pose]:
    """The action's rig for the values (the string path's and anchors' parameters; any missing take
    their defaults), and its pose at their keyDepth, sustainDepth, sostenutoDepth, sostenutoHeld and
    softDepth, the key frame as high above the key bed as the keyboard anchor sets it, and the lid at
    their lidPose."""
    v = string_path.defaults() | {k: x for k, x in values.items() if k in KEYS}
    moved = anchor_offsets({a.key: values.get(a.key, a.value) for a in ANCHORS})
    rig = action.rig_of(v, moved["plate"] - moved["keyboard"])
    return rig, replace(
        action.pose(rig, values.get(KEY_DEPTH, 0.0)),
        sustain=values.get(SUSTAIN_DEPTH, 0.0),
        sostenuto=values.get(SOSTENUTO_DEPTH, 0.0),
        held=values.get(SOSTENUTO_HELD, 0.0) >= 0.5,
        soft=values.get(SOFT_DEPTH, 0.0),
        frame_up=round(moved["keyboard"] - moved["keyBed"], 9),
        lid=values.get(LID_POSE, 0.0),
    )


def remember(before: dict[str, float] | None, now: dict[str, float]) -> dict[str, float]:
    """The pose's memory after the sliders move from before (with its memory; None if there was no
    before) to now: whether the sostenuto holds the damper (sostenuto.held_after)."""
    rig, p = posed_rig(now)
    was = posed_rig(before)[1] if before is not None else None
    held = sostenuto.held_after(rig, was, p, pedals.tray(rig, p))
    return {SOSTENUTO_HELD: 1.0 if held else 0.0}


RIM_TOP = soundboard.rim_top()  # the inner rim's top, under the soundboard's end, as drawn


def board_offset(moved: dict[str, float]) -> float:
    """How far the soundboard stands above its drawn height, over the key bed: it hangs from the plate
    anchor, and what carries it (the inner rim's top, the belly rail's, the beams') follows it, their feet
    staying on the case (step 1.5a)."""
    return moved["plate"] - moved["keyBed"]


KEYS = {p.key for p in string_path.PARAMS}
KEY_DEPTH = "keyDepth"  # the pose parameters (poses.POSE_PARAMS): how far middle C's key is pressed,
SUSTAIN_DEPTH = "sustainDepth"  # how far the sustain pedal is,
SOSTENUTO_DEPTH = "sostenutoDepth"  # the sostenuto pedal,
SOFT_DEPTH = "softDepth"  # the soft pedal,
LID_POSE = "lidPose"  # and the lid: 0 closed, 1 on the short stick, 2 on the long (lid.stick);
SOSTENUTO_HELD = "sostenutoHeld"  # and the pose's memory: 1 if the sostenuto holds the damper up (remember)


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


PARTS: list[Part] = parts({})  # at the defaults, the key at rest


def lifts(values: dict[str, float]) -> dict[str, float]:
    """How far each part stands above where it's drawn (mm), by its number, at the values (any anchor missing at its
    default): what its anchor has moved. The CAD solids are built where they're drawn, so whatever puts parts of
    different anchors together (the overlap check, the assembly's STEP, the scene, the drawings) raises each by this."""
    moved = anchor_offsets({a.key: values.get(a.key, a.value) for a in ANCHORS})
    return {p.id: moved[p.anchor] for p in PARTS}


def band_of(part: Part) -> Band:
    """A part's band across the keyboard, for its shapes that have none of their own."""
    return part.across or placement.system_band(part.system)


def counts(ps: list[Part] = PARTS) -> tuple[int, int, int]:
    """How many parts are cited, designed and estimated (src: a citation, "design" or "estimate")."""
    designed = sum(1 for p in ps if p.src == "design")
    estimated = sum(1 for p in ps if p.src == "estimate")
    return len(ps) - designed - estimated, designed, estimated
