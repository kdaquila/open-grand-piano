"""Every rigid body a press moves: the key's action (action.py), which turns; the damper (damper.py),
whose tray and underlever turn and whose damper rises straight up; and the sustain pedal's chain
(pedals.py), whose pedal and trapwork lever turn and whose rod and pitman dowel rise. Blender's pivots
and the check's rigid test both work from here."""

from model import action, damper, pedals
from model.action import Pose, Rig
from model.damper import Lift, LiftMoves
from model.shapes import Point, Shape

BODY: dict[str, str] = action.BODY | damper.BODY | pedals.BODY
BODY_PARENT: dict[str, str | None] = action.BODY_PARENT | damper.BODY_PARENT | pedals.BODY_PARENT
# The anchor each body's pin is drawn in (the rest are in the keyboard's frame).
BODY_ANCHOR: dict[str, str] = {b: "keyboard" for b in BODY_PARENT} | {"hammer": "plate"} | pedals.BODY_ANCHOR


def body_turns(rig: Rig, p: Pose) -> dict[str, tuple[Point, float]]:
    """Each body's pin and its turn (degrees, anticlockwise) from rest, relative to its parent."""
    return action.body_turns(rig, p) | damper.body_turns(rig, p, pedals.tray(rig, p)) | pedals.body_turns(rig, p)


def body_lifts(rig: Rig, p: Pose) -> dict[str, float]:
    """How far each body has risen straight up from rest (mm), after its turn."""
    return (
        dict.fromkeys(action.body_turns(rig, p), 0.0)
        | damper.body_lifts(rig, p, pedals.tray(rig, p))
        | pedals.body_lifts(rig, p)
    )


def body_moves(rig: Rig, p: Pose) -> dict[str, LiftMoves]:
    """Each body's moves from rest: its own, then its parent's."""
    return {**action.body_moves(rig, p), **damper.body_moves(rig, p, pedals.tray(rig, p)), **pedals.body_moves(rig, p)}


def moved_shape(shape: Shape, moves: LiftMoves) -> Shape:
    return damper.moved_part_shape(shape, moves)


__all__ = ["BODY", "BODY_ANCHOR", "BODY_PARENT", "Lift", "body_lifts", "body_moves", "body_turns", "moved_shape"]
