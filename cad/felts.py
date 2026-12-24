"""The string's felts as CAD solids (#410): the understring felt (62A), lying on the plate and over the
counter-bearing in front of the agraffe, and the rear felt (62B), a strip woven through the strings behind the
bridge. Both are red felt; the felt's own texture is left out, as the agraffe's thread is. Axes and units are the
model's (mm, x along the section towards the tail, y up, z across towards the treble), in place in the piano;
every number is model/string_path.py's.

- **Understring felt:** its profile, run across one note's share along the bank's slanting line. Its underside is the
  plate's top over the bank (cad/bank.py's exact curves: the raised flat, the round of its top edge, the
  counter-bearing, the bank's face, its fillet and the low level), so the two touch exactly; its top is that curve FELT
  off it along its normal, as model/ draws it, so over the round it's a true arc the string wraps
  (string_path.bearing). Its ends square, every edge sharp.
- **Rear felt:** a strip REAR_FELT wide along the middle string's rear segment and REAR_FELT_THICK thick, woven
  over and under the strings string by string (over middle C's outer two, under its middle one), across one
  note's share moved with the strings behind the bridge, its ends on its runs towards the neighbours' strings.
  Each wrap's inner face is the wire's own round (the string's surface shared, nothing drawn crushed), so the
  strip touches every string and cuts none.

Every face is named for its feature (FACES_62A, FACES_62B), so Blender's script and the FEM study can find them."""

import math
from dataclasses import asdict, dataclass

from build123d import Edge, Face, GeomType, Plane, Solid, Vector, Wire

from cad import bank
from model import plate, string_path
from model.placement import ONE_NOTE
from model.shapes import Vec3

UNDER_NUMBER, UNDER_NAME = "62A", "Understring felt"
REAR_NUMBER, REAR_NAME = "62B", "Rear felt"
FACES_62A = ("top", "underside on the raised flat", "underside on the counter-bearing", "underside on the bank's face",
             "underside on the bank's fillet", "underside on the low level", "front", "rear", "bass side",
             "treble side")  # fmt: skip
FACES_62B = (
    "front",
    "rear",
    "bass end",
    "treble end",
    *(f"{w} string {k}" for w in ("on", "round") for k in range(3)),
    *(f"{r} {s}" for r in ("bass run", "run 0-1", "run 1-2", "treble run") for s in ("top", "underside")),
)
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
    slant: float  # x for each mm of z: the bank's line across the plate, which it follows
    on_felt: bool  # it covers the counter-bearing, so the string bears on it there

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def under_inputs(v: dict[str, float]) -> UnderInputs:
    xA = string_path.AGRAFFE_X
    on_felt = v["feltFrom"] <= v["counterBearingAt"] <= v["feltTo"]  # as string_path.bearing has it
    return UnderInputs(xA - v["feltTo"], xA - v["feltFrom"], string_path.bank(v), string_path.FELT, ONE_NOTE[0],
                       ONE_NOTE[1], plate.WEB_SLANT, on_felt)  # fmt: skip


def under_solid(i: UnderInputs) -> Solid:
    """The understring felt, one solid: its profile between the plate's top over the bank and the curve FELT off it,
    from REACH in front of whichever comes first, its front end or the round's centre, to REACH behind whichever
    comes last, its rear end or the felt's top's foot, run across its band along the slanting bank, as the plate's web
    is (bank.across), and cut square at its ends and sides."""
    b, t = i.bank, i.thickness
    lo, hi = min(i.x0, b.cx) - REACH, max(i.x1, b.foot) + REACH
    under, over = bank.edges(b, lo, hi), bank.edges(b, lo, hi, t)
    outline = Wire([*under, Edge.make_line((hi, b.low, 0), (hi, b.low + t, 0)), *reversed(over),
                    Edge.make_line((lo, b.top + t, 0), (lo, b.top, 0))])  # fmt: skip
    strip = bank.across(Face(outline), b, i.slant, i.z0 - 2 * REACH, i.z1 + 2 * REACH)
    y0 = b.low - 50.0
    span = Solid.make_box(i.x1 - i.x0, b.top - y0 + t + 50.0, i.z1 - i.z0, Plane(origin=(i.x0, y0, i.z0)))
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
    """What the rear felt is built from (mm): the strings' rear lines it's woven through, bass first: middle C's
    neighbour's treble string, middle C's three (the middle one its axis) and the next note's bass string; its
    middle along the string, its width along it, the wire's radius, its thickness, its band across."""

    lines: tuple[tuple[Vec3, Vec3], ...]
    x: float
    width: float
    r: float
    thickness: float
    z0: float
    z1: float

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def axis(self) -> Vector:
        """Along the middle string's rear line, towards the tail (in the section: z is constant behind the bridge)."""
        p, q = self.lines[2]
        return (Vector(*q) - Vector(*p)).normalized()

    @property
    def up(self) -> Vector:
        """Square to the axis in the section, upwards."""
        return Vector(0, 0, 1).cross(self.axis)

    @property
    def centre(self) -> Vector:
        """Its middle: on the middle string's line, at x."""
        return on_line(self.lines[2], self.x)

    @property
    def strings(self) -> tuple[tuple[Vec3, Vec3], ...]:
        """Middle C's three strings' rear lines, bass first."""
        return self.lines[1:4]


def over(s: int) -> bool:
    """Whether the strip runs over string s (s as lines' index less 1: 0, 1 and 2 middle C's): it alternates
    string by string, over middle C's outer strings, under its middle one and its neighbours'."""
    return s % 2 == 0


def on_line(line: tuple[Vec3, Vec3], x: float) -> Vector:
    """The point of a line at x."""
    p, q = Vector(*line[0]), Vector(*line[1])
    return p + (q - p) * ((x - p.X) / (q.X - p.X))


def rear_inputs(v: dict[str, float]) -> RearInputs:
    sb = string_path.side_bearing(v)
    return RearInputs(tuple(string_path.rear_line(v, s) for s in range(-1, 4)), string_path.rear_felt_at(v),
                      string_path.REAR_FELT, v["wireDiameter"] / 2, string_path.REAR_FELT_THICK,
                      ONE_NOTE[0] + sb.after, ONE_NOTE[1] + sb.after)  # fmt: skip


Point2 = tuple[float, float]


def weave(i: RearInputs, along: float) -> Wire:
    """The strip's outline in the plane square to the middle string `along` from its middle (towards the tail):
    its centre line wraps each string's crossing on a circle the wire's radius and half its thickness round, over
    one string and under the next, and runs straight between them on the lines tangent to both; its faces are that
    line half its thickness either side, so each wrap's inner arc is the wire's own round. It ends square across at
    its band's edges, on its runs to the neighbours' strings.

    The outer strings slant to the middle one in the section (their pins nearer the bridge: 0.36° at the defaults),
    so the plane cuts their wire in an ellipse, longer up and down by 1/cos of the slant: their wrap's circle is that
    long, so the strip touches them at the wrap's crown, where it presses, and stands at most r(1/cos - 1) off their
    sides (1e-5 mm at the defaults): touching, never cutting in."""
    o, t, up, z = i.centre + i.axis * along, i.axis, i.up, Vector(0, 0, 1)
    h = i.thickness / 2
    rhos = [i.r / abs((Vector(*q) - Vector(*p)).normalized().dot(t)) + h for p, q in i.lines]

    def crossing(line: tuple[Vec3, Vec3]) -> Point2:
        p, q = Vector(*line[0]), Vector(*line[1])
        c = p + (q - p) * ((o - p).dot(t) / (q - p).dot(t))
        return (c - o).dot(z), (c - o).dot(up)

    centres = [crossing(line) for line in i.lines]
    sides = [1.0 if over(s) else -1.0 for s in range(-1, 4)]  # +1: the string on the run's right, below it
    normals = []  # each run's left normal (upwards when it runs towards the treble)
    for k in range(len(centres) - 1):
        (a, b), (sa, sb), (ra, rb) = centres[k : k + 2], sides[k : k + 2], rhos[k : k + 2]
        dz, dh = b[0] - a[0], b[1] - a[1]
        d = math.hypot(dz, dh)
        # The run's left normal n: the centres sit at sa·ra and sb·rb along -n from its tangent points.
        if abs(sb * rb - sa * ra) >= d:
            raise ValueError("the strings stand too close for the strip to pass between them")
        theta = math.atan2(dh, dz) + math.asin((sb * rb - sa * ra) / d)
        normals.append((-math.sin(theta), math.cos(theta)))

    def at(c: Point2, n: Point2, k: float) -> Point2:
        return c[0] + k * n[0], c[1] + k * n[1]

    def to3(p: Point2) -> Vector:
        return o + z * p[0] + up * p[1]

    def end(k: int, off: float, zl: float) -> Point2:
        """Where run k's face `off` from its centre line meets z = zl (local), between its tangent points."""
        a = at(centres[k], normals[k], sides[k] * rhos[k] + off)
        b = at(centres[k + 1], normals[k], sides[k + 1] * rhos[k + 1] + off)
        u = (zl - a[0]) / (b[0] - a[0])
        if not 0 < u < 1:
            raise ValueError("the strip's band ends off its runs to the neighbours' strings")
        return a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1])

    z0, z1 = i.z0 - o.Z, i.z1 - o.Z

    def face(off: float) -> list[Edge]:
        """One face of the strip, from the bass end to the treble: runs and wraps."""
        edges = []
        start = end(0, off, z0)
        for k in range(1, 4):
            c, s, nin, nout = centres[k], sides[k], normals[k - 1], normals[k]
            rho = rhos[k]
            p, q = at(c, nin, s * rho + off), at(c, nout, s * rho + off)
            m = (nin[0] + nout[0], nin[1] + nout[1])
            m = (m[0] / math.hypot(*m), m[1] / math.hypot(*m))
            edges.append(Edge.make_line(to3(start), to3(p)))
            edges.append(Edge.make_three_point_arc(to3(p), to3(at(c, m, s * rho + off)), to3(q)))
            start = q
        edges.append(Edge.make_line(to3(start), to3(end(3, off, z1))))
        return edges

    top, under = face(h), face(-h)
    ends = [Edge.make_line(to3(end(3, h, z1)), to3(end(3, -h, z1))),
            Edge.make_line(to3(end(0, -h, z0)), to3(end(0, h, z0)))]  # fmt: skip
    return Wire([*top, ends[0], *reversed(under), ends[1]])


def rear_solid(i: RearInputs) -> Solid:
    """The rear felt, one solid: lofted through the strip's outline at its front edge, its middle and its rear,
    each square to the middle string. Each wrap's inner face passes through the wire's round in all three, so it
    lies on the wire: a ruled loft through the two edges alone sagged 3e-5 mm into the wires, as each wrap's ends
    shift round its string between them; the middle section holds it to 1e-7 mm."""
    return Solid.loft([weave(i, a * i.width / 2) for a in (-1.0, 0.0, 1.0)])


def rear_feature(f: Face, i: RearInputs) -> str:
    """A face of the rear felt: its edges front and rear (square to the strings), its ends at the bass and treble
    edges of its band, "on string k" (the wrap's inner face, on the wire) and "round string k" (its outer face, the
    thickness off it), and its runs between the wraps, each a top and an underside: "bass run" (towards the bass
    neighbour's string), "run 0-1", "run 1-2" and "treble run"."""
    p = f.position_at(0.5, 0.5)
    n = f.normal_at(p)
    if abs(n.dot(i.axis)) > 0.99:
        return "front" if n.dot(i.axis) < 0 else "rear"
    if abs(n.Z) > 0.99:
        return "bass end" if n.Z < 0 else "treble end"
    for k, line in enumerate(i.strings):
        a, d = Vector(*line[0]), (Vector(*line[1]) - Vector(*line[0])).normalized()
        off = p - a
        radial = off - d * off.dot(d)
        if abs(radial.length - i.r) < WRAP:
            return f"on string {k}"
        if abs(radial.length - i.r - i.thickness) < WRAP and abs(n.dot(radial.normalized())) > 0.999:
            return f"round string {k}"
    between = sum(1 for line in i.lines if line[0][2] < p.Z)  # strings to its bass
    run = {1: "bass run", 2: "run 0-1", 3: "run 1-2", 4: "treble run"}[between]
    return f"{run} {'top' if n.dot(i.up) > 0 else 'underside'}"


WRAP = 1e-3  # mm: how near a wrap's face lies to its circle round the string, to be named for it


def only(solids: list[Solid], part: str, what: str) -> Solid:
    """A boolean's result, which must be one solid: never a piece of a body that split."""
    if len(solids) != 1:
        raise ValueError(f"{part} is {len(solids)} solids after {what}, not 1")
    return solids[0]


def angle(a: Vector, b: Vector) -> float:
    """The angle between two directions, either way along them (radians)."""
    return math.acos(min(1.0, abs(a.normalized().dot(b.normalized()))))
