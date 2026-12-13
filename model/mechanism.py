"""Every rigid body a press moves: the key's action (action.py), which turns; the damper (damper.py),
whose tray and underlever turn and whose damper rises straight up; the sustain pedal's chain
(pedals.py), whose pedal and trapwork lever turn and whose rod and pitman dowel rise; and the
sostenuto's (sostenuto.py), whose pedal, rocker and rod turn, whose pedal rod and dowel rise, and whose
tab folds on the damper. Blender's pivots and the check's rigid test both work from here."""

from model import action, damper, pedals, sostenuto
from model.action import Pose, Rig
from model.damper import Lift, LiftMoves
from model.shapes import Point, Shape

BODY: dict[str, str] = action.BODY | damper.BODY | pedals.BODY | sostenuto.BODY
BODY_PARENT: dict[str, str | None] = (
    action.BODY_PARENT | damper.BODY_PARENT | pedals.BODY_PARENT | sostenuto.BODY_PARENT
)
# The anchor each body's pin is drawn in (the rest are in the keyboard's frame).
BODY_ANCHOR: dict[str, str] = (
    {b: "keyboard" for b in BODY_PARENT} | {"hammer": "plate"} | pedals.BODY_ANCHOR | sostenuto.BODY_ANCHOR
)


def held_up(rig: Rig, p: Pose) -> tuple[float, float, float]:
    """The tray's turn, the sostenuto's floor under the damper, and the damper's lift."""
    tray, floor = pedals.tray(rig, p), sostenuto.floor(rig, p)
    return tray, floor, damper.pose(rig, p, tray, floor).lift


def body_turns(rig: Rig, p: Pose) -> dict[str, tuple[Point, float]]:
    """Each body's pin and its turn (degrees, anticlockwise) from rest, relative to its parent."""
    tray, floor, lift = held_up(rig, p)
    return (
        action.body_turns(rig, p)
        | damper.body_turns(rig, p, tray, floor)
        | pedals.body_turns(rig, p)
        | sostenuto.body_turns(rig, p, lift)
    )


def body_lifts(rig: Rig, p: Pose) -> dict[str, float]:
    """How far each body has risen straight up from rest (mm), after its turn."""
    tray, floor, _ = held_up(rig, p)
    return (
        dict.fromkeys(action.body_turns(rig, p), 0.0)
        | damper.body_lifts(rig, p, tray, floor)
        | pedals.body_lifts(rig, p)
        | sostenuto.body_lifts(p)
    )


def body_moves(rig: Rig, p: Pose) -> dict[str, LiftMoves]:
    """Each body's moves from rest: its own, then its parent's."""
    tray, floor, lift = held_up(rig, p)
    dm = damper.body_moves(rig, p, tray, floor)
    return {
        **action.body_moves(rig, p), **dm, **pedals.body_moves(rig, p),
        **sostenuto.body_moves(rig, p, lift, dm["damper"]),
    }  # fmt: skip


def moved_shape(shape: Shape, moves: LiftMoves) -> Shape:
    return damper.moved_part_shape(shape, moves)


__all__ = ["BODY", "BODY_ANCHOR", "BODY_PARENT", "Lift", "body_lifts", "body_moves", "body_turns", "moved_shape"]
