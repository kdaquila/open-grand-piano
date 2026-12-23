"""The CAD parts' solids posed: each moved by its body's transform, or a spring rebuilt between its seats.

A pose (model/poses.py) presses the key and the pedals and opens the lid; each moving part rides rigidly on
one body (model/mechanism.py), so its solid is posed by moving it: its body's moves (turns about pins in the
section, lifts, turns across the keyboard), then its slide across the keyboard, or for the lid's bodies their
turns in 3D, as one `gp_Trsf` applied as a location (the solid's geometry is shared, never copied or
rebuilt). `python -m model.validate` checks that the model's own posed parts are their rest shapes moved
this way (poses.rigid_problems), and tests/test_overlaps.py that these transforms move them the same.

A spring that changes shape between poses (the repetition spring 37, the tray spring 50, the trapwork
spring 90A) is rebuilt instead: its part declares a `Spring`, its two seats (a point on a body, or on
nothing that moves) and how to build it between them, and in each pose it's built between its seats as
posed. The same per-pose solids can later give the baked animation (#310) its frames.

The model's parts are drawn in their anchor's frame (section.ANCHORS) and lifted by its offset into 3D, and
a body's moves are in that frame, so a part's transform is its body's moves between the anchor's lift and
its inverse (`anchored`).
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

from build123d import Solid
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from model import mechanism, section
from model.damper import Lift, LiftMoves, SideTurn

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Seat:
    """Where a spring sits: a point (mm, at rest, in its anchor's drawn frame, as the parts are built) on a body
    (mechanism's, or None for a part that doesn't move), with the anchor of the part the body carries there
    (section.ANCHORS's key)."""

    point: Vec3
    body: str | None = None
    anchor: str = "keyboard"


@dataclass(frozen=True)
class Spring:
    """A part posed by rebuild: built between its two seats as each pose places them."""

    seats: tuple[Seat, Seat]
    build: Callable[[Vec3, Vec3], Solid]


def turn(centre: Vec3, axis: Vec3, degrees: float) -> gp_Trsf:
    """A turn about an axis through centre, anticlockwise looking down the axis towards its tail."""
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(*centre), gp_Dir(*axis)), math.radians(degrees))
    return t


def shift(dx: float = 0.0, dy: float = 0.0, dz: float = 0.0) -> gp_Trsf:
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(dx, dy, dz))
    return t


def then(first: gp_Trsf, second: gp_Trsf) -> gp_Trsf:
    """first, then second."""
    return second.Multiplied(first)


def moves_trsf(moves: LiftMoves) -> gp_Trsf:
    """A body's moves in the section, in order (mechanism.body_moves; damper.moved_part_shape draws them):
    a turn about a pin (x, y) anticlockwise with x towards the tail and y up, a lift straight up, a turn
    across the keyboard about an axis along x through (z, y), anticlockwise seen from the front."""
    out = gp_Trsf()
    for m in moves:
        if isinstance(m, Lift):
            out = then(out, shift(dy=m.dy))
        elif isinstance(m, SideTurn):
            (z, y), a = m.centre, m.angle
            # Seen from the front, z runs right and y up, so anticlockwise is a negative turn about +x.
            out = then(out, turn((0.0, y, z), (1.0, 0.0, 0.0), -a))
        else:
            (x, y), a = m
            out = then(out, turn((x, y, 0.0), (0.0, 0.0, 1.0), a))
    return out


def anchored(t: gp_Trsf, lift: float) -> gp_Trsf:
    """A transform written in an anchor's drawn frame, applied in 3D where the anchor stands lift higher."""
    return then(then(shift(dy=-lift), t), shift(dy=lift))


class Frame:
    """One pose's transforms: each body's, and each part's (its body's, in its anchor's frame)."""

    def __init__(self, values: dict[str, float]):
        self.values = values
        self.rig, self.pose = section.posed_rig(values)
        self.moved = section.anchor_offsets({a.key: values.get(a.key, a.value) for a in section.ANCHORS})
        self.lifts = section.lifts(values)

    @cached_property
    def moves(self) -> dict[str, LiftMoves]:
        return mechanism.body_moves(self.rig, self.pose)

    @cached_property
    def turns(self) -> dict[str, tuple[Vec3, Vec3, float]]:
        return mechanism.turns(self.pose)

    def body(self, body: str | None, anchor: str) -> gp_Trsf:
        """A body's transform from rest, for a part drawn in anchor's frame (identity for None)."""
        if body is None:
            return gp_Trsf()
        if body in self.turns:
            # Turns in 3D (the lid's and the prop's): its own, then each parent's, its pivot lifted with its
            # body's anchor, as mechanism.turned_point carries a point.
            out = gp_Trsf()
            b: str | None = body
            while b is not None:
                (x, y, z), axis, a = self.turns[b]
                out = then(out, turn((x, y + self.moved[mechanism.BODY_ANCHOR[b]], z), axis, a))
                b = mechanism.BODY_PARENT[b]
            return out
        if body not in self.moves:
            raise ValueError(f"the body {body} has no moves in the mechanism")
        return then(
            anchored(moves_trsf(self.moves[body]), self.moved[anchor]),
            shift(dz=mechanism.slide_of(body, self.pose)),
        )

    def part(self, number: str) -> gp_Trsf:
        """A part's transform from rest, in 3D: its body's (mechanism.BODY), in its anchor's frame."""
        return self.body(mechanism.BODY.get(number), ANCHOR.get(number, "keyboard"))

    def stand(self, number: str) -> gp_Trsf:
        """A part's transform from where its solids are built, in its anchor's drawn frame, to where the pose
        stands them in 3D: lifted by its anchor, then moved."""
        return then(shift(dy=self.lifts.get(number, self.moved["keyboard"])), self.part(number))

    def seat(self, s: Seat) -> Vec3:
        """A seat's point in 3D, as the pose stands it."""
        p = gp_Pnt(*s.point).Transformed(then(shift(dy=self.moved[s.anchor]), self.body(s.body, s.anchor)))
        return (p.X(), p.Y(), p.Z())


ANCHOR: dict[str, str] = {p.id: p.anchor for p in section.PARTS}  # each part's anchor


def placed(solid: Solid, t: gp_Trsf) -> Solid:
    """The solid moved by t, as a location: its geometry shared, not copied."""
    return Solid(solid.wrapped.Moved(TopLoc_Location(t)))


def key(t: gp_Trsf, digits: int = 9) -> tuple[float, ...]:
    """A transform as numbers rounded to digits places (mm and the rotation's cosines), to compare poses."""
    return tuple(round(t.Value(r, c), digits) + 0.0 for r in range(1, 4) for c in range(1, 5))


def identity(t: gp_Trsf) -> bool:
    return key(t) == key(gp_Trsf())
