"""The names of the plate's faces (part 73, cad/plate.py), each found from where it lies: every hole's bore and seat,
what the strings and their fittings bear on, the flat levels, the bank's pieces, and for the rest which way the cast
surface looks. A blend between two faces is a "round"."""

import math
from collections.abc import Iterator

from build123d import Face, GeomType

from cad.plate import NEAR, S0, S1, Inputs
from model import plate, string_path
from model.shapes import Point

LEVEL = 0.999999  # the cosine a direction must reach to run straight along an axis
ROUND = "round"  # every blend between two faces, a founder's fillet


def holes(i: Inputs) -> Iterator[tuple[str, Point, float]]:
    """Every upright hole's wall: its name, its axis and its radius."""
    for b in plate.bosses(i.at):
        yield f"{b.name} bore", b.at, b.hole / 2
        if b.family == plate.ON_STRUTS:
            yield f"{b.name} spot face's side", b.at, plate.NOSE_SEAT / 2
    yield "agraffe hole", (string_path.AGRAFFE_X, 0.0), i.shank
    for k, p in enumerate(i.hitch_pins):
        yield f"hitch pin hole {k}", p, i.hitch_pin


def seats(i: Inputs) -> Iterator[tuple[str, Point, float, float]]:
    """Every flat seat and hole's floor, facing up: its name, its middle, its height and how far its own middle may be
    from that (a pad's seat runs into the iron beside it)."""
    for b in plate.bosses(i.at):
        if b.family != plate.ON_WEB:
            yield f"{b.name} seat", b.at, b.seat, b.pad / 2
    agraffe = (string_path.AGRAFFE_X, 0.0)
    yield "agraffe hole floor", agraffe, i.at.plate_y - i.at.agraffe_deep, NEAR
    yield "agraffe seat", agraffe, i.at.plate_y, NEAR
    for k, p in enumerate(i.hitch_pins):
        yield f"hitch pin hole {k} floor", p, i.at.hitch_top - i.hitch_deep, NEAR


def levels(i: Inputs) -> Iterator[tuple[str, float, float]]:
    """The flat faces that lie level: name, height, and which way they face (1 up, -1 down)."""
    at = i.at
    yield "raised flat", at.pin_plate, 1
    yield "low level", at.plate_y, 1
    yield "flange top", at.pin_plate + plate.FLANGE_UP, 1
    yield "flange underside", at.pinblock[2] - plate.FLANGE_DOWN, -1
    yield "pinblock seat", at.pinblock[2], -1
    yield "web underside", at.plate_y - plate.WEB, -1
    yield "ridge underside", at.plate_y - at.agraffe_deep - plate.RIDGE_UNDER, -1
    yield "bar top", plate.frame_top(at), 1
    yield "bar underside", at.string_y + plate.BAR_OVER, -1
    yield "hitch rail top", at.hitch_top, 1
    yield "hitch plate underside", at.hitch_top - plate.HITCH_THICK, -1
    yield "panel top", plate.panel_top(at), 1
    yield "panel underside", plate.panel_top(at) - plate.PANEL_THICK, -1


def on_lip(f: Face, i: Inputs) -> str | None:
    """Which flat of the pinblock lip a face is, if it's one: its "face" the wood presses on, "rear", "tip" or "end"."""
    n, c = f.normal_at(), f.center()
    (x0, y0), (_, tip), _, (x1, _) = plate.block_lip(i.at)
    z0, z1 = plate.BLOCK_LIP_Z
    if not (x0 - NEAR < c.X < x1 and tip - NEAR < c.Y < y0 - 1.0 and z0 < c.Z < z1):
        return None
    if abs(n.Z) > 0.5:
        return "pinblock lip end"  # sloping at 45 degrees
    return f"pinblock lip {'tip' if n.Y < -0.9 else 'rear' if n.X > 0 else 'face'}"


def flat(f: Face, i: Inputs) -> str:
    """A flat face's name."""
    n, c = f.normal_at(), f.center()
    if lip := on_lip(f, i):
        return lip
    if n.Y > LEVEL:
        for name, p, y, off in seats(i):
            if abs(c.Y - y) < NEAR and math.dist((c.X, c.Z), p) < off:
                return name
    if abs(n.Y) > LEVEL:
        return next((name for name, y, way in levels(i) if n.Y * way > 0 and abs(c.Y - y) < NEAR), "wall")
    if abs(n.Y) > 0.99:  # the rim flange, sloping with the rim
        return "rim flange top" if n.Y > 0 else "rim flange underside"
    if abs(n.Y) > NEAR:
        return "bank underside" if n.Y < -0.8 else "capo flank"
    sides = (("flange front", c.X, plate.FRONT, -n.X), ("flange back", c.X, plate.FRONT + plate.FLANGE, n.X),
             ("bass side", c.Z, S0, -n.Z), ("treble side", c.Z, S1, n.Z))  # fmt: skip
    return next((name for name, at, want, way in sides if way > LEVEL and abs(at - want) < NEAR), "wall")


def turned(f: Face, i: Inputs) -> str:
    """A cylinder's or a cone's name."""
    axis, r = f.axis_of_rotation, f.radius or 0.0
    if axis is None:
        return ROUND
    p, up = axis.position, abs(axis.direction.Y)
    if f.geom_type == GeomType.CONE:  # a countersink: the screw's head bears on it
        near = (b.name for b in plate.bosses(i.at) if math.dist((p.X, p.Z), b.at) < NEAR)
        return next((f"{name} seat" for name in near), ROUND)
    if up > LEVEL:
        found = (name for name, at, size in holes(i) if math.dist((p.X, p.Z), at) < NEAR and abs(r - size) < NEAR)
        return next(found, "wall")
    if up > 0.9 and abs(r - i.tuning_hole) < NEAR:
        d = axis.direction  # to where it passes the raised flat, as the pins are given: they may stand in one column
        run = (i.at.pin_plate - p.Y) / d.Y
        at = p.X + run * d.X, p.Z + run * d.Z
        return f"tuning pin hole {min(range(len(i.tuning_pins)), key=lambda k: math.dist(i.tuning_pins[k], at))}"
    capo = abs(r - plate.CAPO_EDGE) < NEAR and up < NEAR and abs(p.Y - r - i.at.string_y) < NEAR
    return "capo edge" if capo else ROUND


def bank_piece(f: Face, i: Inputs) -> str | None:
    """Which piece of the bank a face is, anywhere across the web: the section follows the web's rear edge."""
    p, b = f.position_at(0.5, 0.5), i.bank
    if not (S0 < p.Z < S1 and i.at.plate_y + NEAR < p.Y < b.top - NEAR and p.X < plate.WEB_REAR):
        return None
    x = p.X + plate.WEB_REAR - plate.along(tuple((z, x) for x, z in plate.WEB_EDGE), p.Z)
    if f.normal_at(p).Y < 0.5 or not b.cx < x < b.foot or abs(b.y(x) - p.Y) > 0.5:
        return None
    face_from, face_to = b.cx + b.radius * math.sin(b.slope), b.fillet_centre[0] - b.fillet * math.sin(b.slope)
    return "counter-bearing" if x < face_from else "bank face" if x < face_to else "bank fillet"


def feature(f: Face, i: Inputs) -> str:
    """A face's name."""
    if (piece := bank_piece(f, i)) is not None:
        return piece
    if f.geom_type == GeomType.PLANE:
        return flat(f, i)
    if f.geom_type == GeomType.EXTRUSION:
        up = f.normal_at().Y
        return "wall" if abs(up) < NEAR else "strut top" if up > 0 else "strut underside"
    return turned(f, i)
