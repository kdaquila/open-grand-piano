"""Every rigid body a press moves: the key's action (action.py), which turns; the damper (damper.py),
whose tray and underlever turn and whose damper rises straight up; the sustain pedal's chain
(pedals.py), whose pedal and trapwork lever turn and whose rod and pitman dowel rise; the sostenuto's
(sostenuto.py), whose pedal, rocker and rod turn, whose pedal rod and dowel rise, and whose tab folds on
the damper; and the soft pedal's (shift.py), whose pedal turns, whose rod rises, whose lever, crank and
return spring turn across the keyboard, and whose key frame slides across it, carrying the keys and the
action. And the lid's (lid.py, prop.py), which its pose parameter opens: the lid turns on the spine hinges,
the flap folds back on it, and the prop swivels and lifts; these turn in 3D (turns), and the model
draws them closed. Posing a part's solid by its body's transform and the rigid check (poses.py) both
work from here."""

from model import action, damper, lid, pedals, prop, shift, sostenuto
from model.action import Pose, Rig
from model.damper import Lift, LiftMoves
from model.shapes import Point, Shape

BODY: dict[str, str] = action.BODY | damper.BODY | pedals.BODY | sostenuto.BODY | shift.BODY | lid.BODY | prop.BODY
# The key and the hammer (and the wippen, which carries the jack and the repetition lever) ride on the
# key frame.
BODY_PARENT: dict[str, str | None] = (
    action.BODY_PARENT
    | {b: "keyFrame" for b, parent in action.BODY_PARENT.items() if parent is None}
    | damper.BODY_PARENT
    | pedals.BODY_PARENT
    | sostenuto.BODY_PARENT
    | shift.BODY_PARENT
    | lid.BODY_PARENT
    | prop.BODY_PARENT
)
# The anchor each body's pin is drawn in (the rest are in the keyboard's frame).
BODY_ANCHOR: dict[str, str] = (
    {b: "keyboard" for b in BODY_PARENT}
    | {"hammer": "plate"}
    | pedals.BODY_ANCHOR
    | sostenuto.BODY_ANCHOR
    | shift.BODY_ANCHOR
    | lid.BODY_ANCHOR
    | prop.BODY_ANCHOR
)


def held_up(rig: Rig, p: Pose) -> tuple[float, float, float]:
    """The tray's turn, the sostenuto's floor under the damper, and the damper's lift."""
    tray, floor = pedals.tray(rig, p), sostenuto.floor(rig, p)
    return tray, floor, damper.pose(rig, p, tray, floor).lift


def body_turns(rig: Rig, p: Pose) -> dict[str, tuple[Point, float]]:
    """Each body that turns in the section (or doesn't turn at all): its pin and its turn (degrees,
    anticlockwise) from rest, relative to its parent."""
    tray, floor, lift = held_up(rig, p)
    return (
        action.body_turns(rig, p)
        | damper.body_turns(rig, p, tray, floor)
        | pedals.body_turns(rig, p)
        | sostenuto.body_turns(rig, p, lift)
        | shift.body_turns(p)
    )


def side_turns(p: Pose) -> dict[str, tuple[Point, float]]:
    """Each body that turns across the keyboard: its pin (z, y) and its turn (degrees, anticlockwise
    seen from the front)."""
    return shift.side_turns(p)


def turns(p: Pose) -> dict[str, lid.Turn]:
    """Each body that turns in 3D (the lid's and the prop's): a point on its axis, the axis and its turn
    (degrees, anticlockwise looking down the axis), relative to its parent."""
    return lid.turns(p.lid) | prop.turns(p.lid)


def turned_point(body: str, p: Pose, pt: lid.Vec3, moved: dict[str, float]) -> lid.Vec3:
    """A point on a body that turns in 3D, carried by its turn and its parents', each
    pivot moved up with its anchor (moved: anchor_offsets)."""
    ts = {b: ((x, y + moved[BODY_ANCHOR[b]], z), k, a) for b, ((x, y, z), k, a) in turns(p).items()}
    return lid.carried(pt, body, ts, BODY_PARENT)


def body_lifts(rig: Rig, p: Pose) -> dict[str, float]:
    """How far each body has risen straight up from rest (mm), after its turn."""
    tray, floor, _ = held_up(rig, p)
    return (
        dict.fromkeys(action.body_turns(rig, p), 0.0)
        | damper.body_lifts(rig, p, tray, floor)
        | pedals.body_lifts(rig, p)
        | sostenuto.body_lifts(p)
        | shift.body_lifts(p)
    )


def slides(p: Pose) -> dict[str, float]:
    """How far each body slides across the keyboard from rest (mm), on its own (the key frame)."""
    return shift.slides(p)


def slide_of(body: str, p: Pose) -> float:
    """How far a body has slid across the keyboard, with what it rides on."""
    own = slides(p).get(body, 0.0)
    parent = BODY_PARENT.get(body)
    return own + (slide_of(parent, p) if parent else 0.0)


def body_moves(rig: Rig, p: Pose) -> dict[str, LiftMoves]:
    """Each body's moves from rest in the section (and, for the side-turning ones, across it): its own,
    then its parent's. A slide moves a part's band, not its outline (section.slid_part)."""
    tray, floor, lift = held_up(rig, p)
    dm = damper.body_moves(rig, p, tray, floor)
    return {
        **action.body_moves(rig, p), **dm, **pedals.body_moves(rig, p),
        **sostenuto.body_moves(rig, p, lift, dm["damper"]), **shift.body_moves(p),
    }  # fmt: skip


def moved_shape(shape: Shape, moves: LiftMoves) -> Shape:
    return damper.moved_part_shape(shape, moves)


__all__ = [
    "BODY", "BODY_ANCHOR", "BODY_PARENT", "Lift", "body_lifts", "body_moves", "body_turns", "moved_shape",
    "side_turns", "slide_of", "slides", "turned_point", "turns",
]  # fmt: skip
