"""The string's felts as CAD solids (#410): the understring felt (62A), lying on the plate and over the
counter-bearing in front of the agraffe, and the rear felt (62B), woven through the strings behind the bridge.
Both are red woven felt; the weave itself is left out, as the agraffe's thread is. Axes and units are the
model's (mm, x along the section towards the tail, y up, z across towards the treble), in place in the piano;
every number is model/string_path.py's.

- **Understring felt:** its profile, extruded across one note's share. Its underside is the plate's top over the
  bank (cad/bank.py's exact curves: the raised flat, the round of its top edge, the counter-bearing, the bank's
  face, its fillet and the low level), so the two touch exactly; its top is that curve FELT off it along its normal, as
  model/ draws it, so over the round it's a true arc the string wraps (string_path.bearing). Its ends square,
  every edge sharp.
- **Rear felt:** a block REAR_FELT long along the middle string's rear segment, square to it in the section,
  reaching REAR_FELT_PAD beyond the wire above and below it, across one note's share moved with the strings
  behind the bridge; a bore through it along each string's rear line, exactly the wire's diameter (a seat: the
  string's surface shared, nothing drawn crushed). The bores hold the strings where the weave does.

Every face is named for its feature (FACES_62A, FACES_62B), so Blender's script and the FEM study can find them."""

import math
from dataclasses import asdict, dataclass

from build123d import Edge, Face, GeomType, Location, Plane, Solid, Vector, Wire

from cad import bank
from model import string_path
from model.placement import ONE_NOTE
from model.shapes import Vec3

UNDER_NUMBER, UNDER_NAME = "62A", "Understring felt"
REAR_NUMBER, REAR_NAME = "62B", "Rear felt"
FACES_62A = ("top", "underside on the raised flat", "underside on the counter-bearing", "underside on the bank's face",
             "underside on the bank's fillet", "underside on the low level", "front", "rear", "bass side",
             "treble side")  # fmt: skip
FACES_62B = ("top", "underside", "front", "rear", "bass side", "treble side")  # and "bore k", k from 0, bass first
REACH = 1.0  # mm: how far the understring felt's profile runs past its ends before they're cut square


@dataclass(frozen=True)
class UnderInputs:
    """What the understring felt is built from (mm): its span along the string, the plate's bank it lies on, its
    thickness, its band across, and whether the string bears on it (where it wraps the counter-bearing)."""

    x0: float  # its front end, feltTo in front of the agraffe
    x1: float  # its rear end, feltFrom in front of the agraffe
    bank: string_path.Bank
    thickness: float
    z0: float
    z1: float
    on_felt: bool  # it covers the counter-bearing, so the string bears on it there

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def under_inputs(v: dict[str, float]) -> UnderInputs:
    xA = string_path.AGRAFFE_X
    on_felt = v["feltFrom"] <= v["counterBearingAt"] <= v["feltTo"]  # as string_path.bearing has it
    return UnderInputs(xA - v["feltTo"], xA - v["feltFrom"], string_path.bank(v), string_path.FELT, ONE_NOTE[0],
                       ONE_NOTE[1], on_felt)  # fmt: skip


def under_solid(i: UnderInputs) -> Solid:
    """The understring felt, one solid: its profile between the plate's top over the bank and the curve FELT off it,
    from REACH in front of whichever comes first, its front end or the round's centre, to REACH behind whichever
    comes last, its rear end or the felt's top's foot, extruded across its band and cut square at its ends."""
    b, t = i.bank, i.thickness
    lo, hi = min(i.x0, b.cx) - REACH, max(i.x1, b.foot) + REACH
    under, over = bank.edges(b, lo, hi), bank.edges(b, lo, hi, t)
    outline = Wire([*under, Edge.make_line((hi, b.low, 0), (hi, b.low + t, 0)), *reversed(over),
                    Edge.make_line((lo, b.top + t, 0), (lo, b.top, 0))])  # fmt: skip
    profile = Face(outline).moved(Location((0, 0, i.z0)))
    strip = Solid.extrude(profile, Vector(0, 0, i.z1 - i.z0))
    y0 = b.low - 50.0
    span = Solid.make_box(i.x1 - i.x0, b.top - y0 + t + 50.0, i.z1 - i.z0 + 2.0, Plane(origin=(i.x0, y0, i.z0 - 1.0)))
    return only(
        [s for piece in strip.intersect(span) for s in piece.solids()], "the understring felt", "its ends cut square"
    )


def under_feature(f: Face, i: UnderInputs) -> str:
    """A face of the understring felt: its top, its underside on the bank's raised flat, on the counter-bearing (the
    round of the bank's top edge), on the bank's face, on its fillet or on the low level, its ends front and rear
    and its bass and treble sides."""
    p = f.center()
    n = f.normal_at(p)
    if abs(n.Z) > 0.99:
        return "bass side" if n.Z < 0 else "treble side"
    if abs(n.X) > 0.99:
        return "front" if n.X < 0 else "rear"
    if n.Y > 0:
        return "top"
    if f.geom_type != GeomType.PLANE:  # a round: the counter-bearing in front of the face, the fillet behind it
        return "underside on the counter-bearing" if i.bank.breaks()[1] > p.X else "underside on the bank's fillet"
    if abs(n.Y) < 0.99:
        return "underside on the bank's face"
    return "underside on the raised flat" if (i.bank.low + i.bank.top) / 2 < p.Y else "underside on the low level"


@dataclass(frozen=True)
class RearInputs:
    """What the rear felt is built from (mm): each string's rear line (bass first; the middle one its axis), its
    middle along the string, its length, the wire's radius, how far it reaches beyond the wire, its band across."""

    lines: tuple[tuple[Vec3, Vec3], ...]
    x: float
    length: float
    r: float
    pad: float
    z0: float
    z1: float

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def axis(self) -> Vector:
        """Along the middle string's rear line, towards the tail (in the section: z is constant behind the bridge)."""
        p, q = self.lines[1]
        return (Vector(*q) - Vector(*p)).normalized()

    @property
    def up(self) -> Vector:
        """Square to the axis in the section, upwards."""
        return Vector(0, 0, 1).cross(self.axis)

    @property
    def centre(self) -> Vector:
        """Its middle: on the middle string's line, at x."""
        return on_line(self.lines[1], self.x)

    @property
    def high(self) -> float:
        """Its height, square to the axis: the wire and the pad above and below it."""
        return 2 * (self.r + self.pad)


def on_line(line: tuple[Vec3, Vec3], x: float) -> Vector:
    """The point of a line at x."""
    p, q = Vector(*line[0]), Vector(*line[1])
    return p + (q - p) * ((x - p.X) / (q.X - p.X))


def rear_inputs(v: dict[str, float]) -> RearInputs:
    sb = string_path.side_bearing(v)
    return RearInputs(string_path.rear_3d(v), string_path.rear_felt_at(v), string_path.REAR_FELT,
                      v["wireDiameter"] / 2, string_path.REAR_FELT_PAD, ONE_NOTE[0] + sb.after,
                      ONE_NOTE[1] + sb.after)  # fmt: skip


def rear_solid(i: RearInputs) -> Solid:
    """The rear felt, one solid: the block along the middle string's rear line, a bore cut along each string's."""
    t, n, c = i.axis, i.up, i.centre
    corner = c - t * (i.length / 2) - n * (i.high / 2)
    frame = Plane(origin=(corner.X, corner.Y, i.z0), x_dir=t, z_dir=(0, 0, 1))
    block = Solid.make_box(i.length, i.high, i.z1 - i.z0, frame)
    for k, line in enumerate(i.lines):
        d = (Vector(*line[1]) - Vector(*line[0])).normalized()
        start = on_line(line, i.x - i.length)
        bore = Solid.make_cylinder(i.r, 2 * i.length / d.X, Plane(origin=start, z_dir=d))
        block = only(block.cut(bore).solids(), "the rear felt", f"bore {k}")
    return block


def rear_feature(f: Face, i: RearInputs) -> str:
    """A face of the rear felt: its top and underside, its ends front and rear, its bass and treble sides, and
    bore k round string k (0 the bass string's)."""
    p = f.center()
    if f.geom_type == GeomType.CYLINDER:
        return f"bore {min(range(len(i.lines)), key=lambda k: abs(i.lines[k][0][2] - p.Z))}"
    n = f.normal_at(p)
    if abs(n.Z) > 0.99:
        return "bass side" if n.Z < 0 else "treble side"
    along = n.dot(i.axis)
    if abs(along) > 0.99:
        return "front" if along < 0 else "rear"
    return "top" if n.dot(i.up) > 0 else "underside"


def only(solids: list[Solid], part: str, what: str) -> Solid:
    """A boolean's result, which must be one solid: never a piece of a body that split."""
    if len(solids) != 1:
        raise ValueError(f"{part} is {len(solids)} solids after {what}, not 1")
    return solids[0]


def angle(a: Vector, b: Vector) -> float:
    """The angle between two directions, either way along them (radians)."""
    return math.acos(min(1.0, abs(a.normalized().dot(b.normalized()))))
