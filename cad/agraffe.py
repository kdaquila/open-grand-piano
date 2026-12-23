"""The agraffe (part 63) as a CAD solid: the same turned brass body as model/agraffe.py's mesh, from the same
parameters, built exactly. A cylinder DIAMETER across stands on the plate, its 1/4 in shank SHANK_DEPTH into
it; two notches mill the head from it, leaving two flats THICKNESS apart, and the collar is the whole cylinder
below them. The head's top arches along the string. Each of its three holes runs on its own axis (sloped and
turned in plan as its string's path sets it), countersunk at 90° on both flats; its bearing edges and its
countersinks' rims are filleted, every other edge sharp. Axes and units are the model's (mm, x along the
section towards the tail, y up, z across towards the treble), in place in the piano.

Every face is named for its feature (FACES), so Blender's script can put seams and materials on features."""

import math
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Axis, Edge, Face, GeomType, Plane, Polyline, Shape, Solid, Vector, Wire

from model import agraffe, string_path
from model.agraffe import Form

NUMBER, NAME = "63", "Agraffe"


@dataclass(frozen=True)
class Inputs:
    """Everything the solid is built from (mm and radians): the string path's numbers at the agraffe and
    model/agraffe.py's dimensions. Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    x: float  # the body's axis along the section
    plate_y: float  # the plate's top, the collar's seat
    hole_y: float  # the holes' centres
    slope: float  # every hole's axis in the section, up towards the tail
    holes: tuple[tuple[float, float], ...]  # each hole's place across at x and its axis's angle in plan, bass first
    top: bool  # whether the wires bear on their holes' tops (else their bottoms)
    form: Form
    diameter: float = agraffe.DIAMETER
    thickness: float = agraffe.THICKNESS
    head_high: float = agraffe.HEAD_HIGH
    hole_up: float = agraffe.HOLE_UP
    shank: float = agraffe.SHANK
    shank_depth: float = agraffe.SHANK_DEPTH
    hole: float = agraffe.AGRAFFE_HOLE
    countersink: float = agraffe.COUNTERSINK

    def key(self) -> dict[str, object]:
        """The inputs as plain data, floats written exactly (repr), for hashing."""
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def bottom(self) -> float:
        """The notches' floors, the collar's top."""
        return self.hole_y - self.hole_up

    @property
    def crest(self) -> float:
        return self.bottom + self.head_high

    @property
    def arch(self) -> tuple[float, float]:
        """The arched top's radius and its axis's height: its crown form.rise above the flats' tops."""
        h, rise = self.thickness / 2, self.form.rise
        big = (h * h + rise * rise) / (2 * rise)
        return big, self.crest - big

    def axis(self, k: int) -> Vector:
        """Hole k's axis, a unit vector towards the tail (model/agraffe.py's axis_of)."""
        return Vector(*agraffe.axis_of(self.slope, self.holes[k][1]))

    def centre(self, k: int) -> Vector:
        return Vector(self.x, self.hole_y, self.holes[k][0])


def inputs(v: dict[str, float]) -> Inputs:
    """The agraffe's inputs at the string path's parameters v (its holes on the strings' paths, its rounds and arch)."""
    g, paths = string_path.geometry(v), string_path.strings_3d(v)
    holes = tuple(string_path.hole_in_plan(path) for path in paths)
    return Inputs(string_path.AGRAFFE_X, string_path.PLATE_Y, g.hole_y, g.hole_slope, holes, g.turn >= 0,
                  string_path.agraffe_form(v))  # fmt: skip


def wires(v: dict[str, float]) -> list[list[Vector]]:
    """Each string's centre line from the agraffe on (the path agraffe_measured gives its mesh)."""
    return [[Vector(*p) for p in path[1:]] for path in string_path.strings_3d(v)]


BIG = 50.0  # mm: the cutting tools' reach, well beyond the body


def solid(i: Inputs) -> Solid:
    """The agraffe, one solid (see the module's docstring)."""
    if i.form.rise <= 0:
        raise ValueError("the agraffe's top needs an arch: its rise must be over 0")
    up = Plane(origin=(i.x, i.plate_y, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    rc, h = i.diameter / 2, i.thickness / 2
    body = Solid.make_cylinder(rc, i.crest - i.plate_y, up)
    shank = Solid.make_cylinder(i.shank / 2, i.shank_depth, up.offset(-i.shank_depth))
    # The notches, in front of the head and behind it, down to the floors.
    tall = i.crest + 1 - i.bottom
    for x0 in (i.x - h - BIG, i.x + h):
        body = only(body.cut(Solid.make_box(BIG, tall, BIG, Plane(origin=(x0, i.bottom, -BIG / 2)))), "a notch")
    # The arched top: what stands above the arch's axis outside its cylinder goes.
    big, axis_y = i.arch
    cap = Solid.make_box(BIG, i.crest + 1 - axis_y, BIG, Plane(origin=(i.x - BIG / 2, axis_y, -BIG / 2)))
    arch = Solid.make_cylinder(big, BIG, Plane(origin=(i.x, axis_y, -BIG / 2), x_dir=(1, 0, 0), z_dir=(0, 0, 1)))
    body = only(body.cut(cap.cut(arch)), "the arched top")
    body = only(body.fuse(shank).clean(), "the shank")
    for k in range(len(i.holes)):
        body = only(body.cut(hole_tool(i, k)), f"hole {k}")
    # The countersinks' rims, where each cone meets its flat.
    rims = [e for f in body.faces() if f.geom_type == GeomType.CONE for e in f.edges()
            if e.geom_type != GeomType.LINE and on_flat(e, i)]  # fmt: skip
    if len(rims) != 2 * len(i.holes):
        raise ValueError(f"the agraffe's countersinks' rims: found {len(rims)}, not {2 * len(i.holes)}")
    return only(body.fillet(i.form.rim, rims), "the rims' rounds")


def only(shape: Shape, what: str) -> Solid:
    """A boolean's result, which must be one solid: never a piece of a body that split."""
    solids = shape.solids()
    if len(solids) != 1:
        raise ValueError(f"the agraffe's body is {len(solids)} solids after {what}, not 1")
    return solids[0]


def hole_tool(i: Inputs, k: int) -> Solid:
    """Hole k's cutter, turned about its axis: its bore, a 90° countersink out through each flat (COUNTERSINK
    across where the axis meets the flat, so as deep along the axis as it widens) and the bearing edges between
    them rounded to form.bearing, so each round is exactly a torus about the axis. Drawn in the plane through
    the axis, s along it from the hole's centre and r out from it, then turned."""
    t, c = i.axis(k), i.centre(k)
    side = t.cross(Vector(0, 1, 0)).normalized()
    plane = Plane(origin=c, x_dir=t, z_dir=side)
    h, rho, sink, q = i.thickness / 2, i.hole / 2, i.countersink / 2, i.form.bearing
    f_front, f_rear = -h / t.X, h / t.X  # along the axis from c to each flat
    depth = sink - rho
    e_front, e_rear = f_front + depth, f_rear - depth  # the bearing edges, before they're rounded
    tan8, root2 = math.tan(math.pi / 8), math.sqrt(2)
    reach = 1.0  # the cones run on this far beyond the flats

    def arc(edge: float, sign: float) -> tuple[Vector, Vector, Vector]:
        """The round at the bearing edge at s = edge (sign -1 the front's): from the cone to the bore."""
        on_cone = (edge + sign * q * tan8 / root2, rho + q * tan8 / root2)
        on_bore = (edge - sign * q * tan8, rho)
        cs, cr = on_bore[0], rho + q
        v = (edge - cs, rho - cr)
        n = math.hypot(*v)
        mid = (cs + q * v[0] / n, cr + q * v[1] / n)
        a, b, c = (plane.from_local_coords(pt) for pt in (on_cone, mid, on_bore))
        return a, b, c

    p = [plane.from_local_coords(pt) for pt in ((f_front - reach, 0.0), (f_front - reach, sink + reach))]
    fa, ra = arc(e_front, -1.0), arc(e_rear, 1.0)
    q_end = [plane.from_local_coords(pt) for pt in ((f_rear + reach, sink + reach), (f_rear + reach, 0.0))]
    edges = [
        Edge.make_line(p[0], p[1]),
        Edge.make_line(p[1], fa[0]),
        Edge.make_three_point_arc(*fa),
        Edge.make_line(fa[2], ra[2]),
        Edge.make_three_point_arc(ra[2], ra[1], ra[0]),
        Edge.make_line(ra[0], q_end[0]),
        Edge.make_line(q_end[0], q_end[1]),
        Edge.make_line(q_end[1], p[0]),
    ]
    profile = Face(Wire(edges))
    return Solid.revolve(profile, 360, Axis(c, t))


def on_flat(e: Edge, i: Inputs) -> bool:
    """Whether an edge lies on one of the head's flats."""
    xs = [e.position_at(u).X for u in (0.0, 0.25, 0.5, 0.75)]
    return any(all(abs(x - (i.x + s * i.thickness / 2)) < 1e-6 for x in xs) for s in (-1.0, 1.0))


def face_names(body: Solid, i: Inputs) -> list[str]:
    """Each of the solid's faces' feature, in the order body.faces() gives them."""
    return [feature(f, i) for f in body.faces()]


def feature(f: Face, i: Inputs) -> str:
    """A face's feature, from its kind of surface and where it lies: for hole k (0 the bass string's), its
    "bore", "countersink front", "bearing round rear" and the like; the head's flats and floors front and rear,
    its sides, its arched top; the collar's side and seat, the shank's side and end."""
    p = f.center()
    dx = p.X - i.x
    end = "front" if dx < 0 else "rear"
    kind = f.geom_type
    named: str | None = None
    if kind == GeomType.PLANE:
        n = f.normal_at(p)
        below = "shank end" if i.plate_y - 1e-6 > p.Y else "seat"
        named = f"flat {end}" if abs(n.X) > 0.99 else f"floor {end}" if n.Y > 0.99 else below
    elif kind == GeomType.CYLINDER:
        # By radius and axis: upright (the body's side, the shank) or across the keyboard (the arched top).
        d = turned_axis(f).direction
        upright, across = abs(d.Y) > 1 - 1e-9, abs(d.Z) > 1 - 1e-9
        turned = [(i.diameter / 2, upright, "side"), (i.shank / 2, upright, "shank"), (i.arch[0], across, "top")]
        named = next((nm for r, ok, nm in turned if ok and abs(radius(f) - r) < 1e-6), None)
    if named is not None:
        return named
    k = min(range(len(i.holes)), key=lambda k: dist_to_axis(p, i, k))
    if kind == GeomType.CYLINDER:
        return f"hole {k} bore"
    if kind == GeomType.CONE:
        return f"hole {k} countersink {end}"
    h, depth = i.thickness / 2, (i.countersink - i.hole) / 2
    near_flat = abs(abs(dx) - h) < abs(abs(dx) - (h - depth))
    return f"hole {k} {'rim' if near_flat else 'bearing'} round {end}"


def dist_to_axis(p: Vector, i: Inputs, k: int) -> float:
    t, c = i.axis(k), i.centre(k)
    d = p - c
    return (d - t * d.dot(t)).length


@dataclass(frozen=True)
class Measured:
    """What the solid measures, from its own faces (mm and radians), hole by hole from the bass string's."""

    spacing: tuple[float, ...]  # between neighbouring holes' axes, across, where they cross x
    slope: tuple[float, ...]  # each bore's axis in the section, up towards the tail
    plan: tuple[float, ...]  # each bore's axis in plan, towards the treble
    bore: tuple[float, ...]  # each bore's diameter
    bearing: tuple[float, ...]  # each wire's gap to its bore (negative: they overlap)
    edges: tuple[float, ...]  # each bearing round's radius, front then rear, hole by hole
    rims: tuple[float, ...]  # each rim round's smallest radius of curvature, front then rear, hole by hole
    slants: tuple[float, ...]  # each countersink's slant left between its two rounds, front then rear, hole by hole
    walls: tuple[float, float]  # the outer holes to the body's side, bass and treble
    diameter: float  # the body's side
    thickness: float  # the flats apart
    crest: float  # the top's highest point above the floors
    volume: float  # mm³


def measure(body: Solid, i: Inputs, paths: list[list[Vector]], r: float) -> Measured:
    """Measures the solid's features by build123d's (OpenCascade's) own queries: each bore's axis and radius
    from its cylinder, the wires' gaps and the walls by exact distances between shapes, the rounds' radii
    from their surfaces."""
    named = list(zip(face_names(body, i), body.faces(), strict=True))

    def faces(name: str) -> list[Face]:
        return [f for n, f in named if n == name]

    n = len(i.holes)
    bores = [one(faces(f"hole {k} bore"), f"hole {k}'s bore") for k in range(n)]
    axes = [bore_axis(b) for b in bores]
    crossing = [a.position + a.direction * ((i.x - a.position.X) / a.direction.X) for a in axes]
    side = one(faces("side"), "the side")
    flats = [one(faces(f"flat {e}"), f"the {e} flat") for e in ("front", "rear")]
    top = one(faces("top"), "the top")

    def hole(k: int) -> list[Face]:
        return [f for nm, f in named if nm.startswith(f"hole {k} ")]

    def walls(k: int) -> float:
        return min(f.distance_to(side) for f in hole(k))

    def rounds(kind: str) -> list[float]:
        """Each hole's rounds of a kind, front then rear: their smallest radius (a round may be in two faces)."""
        out = []
        for k in range(n):
            for end in ("front", "rear"):
                fs = faces(f"hole {k} {kind} round {end}")
                if not fs:
                    raise ValueError(f"the agraffe's solid has no {kind} round {end} on hole {k}")
                out.append(min(min_radius(f) for f in fs))
        return out

    def slant(k: int, end: str) -> float:
        """The least of a countersink's slant left between its bearing round and its rim round: 0 where they meet,
        or where no slant is left at all."""
        if not faces(f"hole {k} countersink {end}"):
            return 0.0
        rims = faces(f"hole {k} rim round {end}")
        return min(b.distance_to(r) for b in faces(f"hole {k} bearing round {end}") for r in rims)

    lo = i.bottom
    return Measured(
        tuple(b.Z - a.Z for a, b in pairwise(crossing)),
        tuple(math.atan2(a.direction.Y, a.direction.X) for a in axes),
        tuple(math.atan2(a.direction.Z, a.direction.X) for a in axes),
        tuple(2 * radius(b) for b in bores),
        tuple(b.distance_to(Polyline(*w)) - r for b, w in zip(bores, paths, strict=True)),
        tuple(rounds("bearing")),
        tuple(rounds("rim")),
        tuple(slant(k, end) for k in range(n) for end in ("front", "rear")),
        (walls(0), walls(n - 1)),
        2 * radius(side),
        abs(flats[1].center().X - flats[0].center().X),
        turned_axis(top).position.Y + radius(top) - lo,
        body.volume,
    )


def one(faces: list[Face], what: str) -> Face:
    if len(faces) != 1:
        raise ValueError(f"the agraffe's solid has {len(faces)} faces for {what}, not 1")
    return faces[0]


def radius(f: Face) -> float:
    """A cylinder's radius."""
    if f.radius is None:
        raise ValueError(f"a {f.geom_type} face has no radius")
    return f.radius


def turned_axis(f: Face) -> Axis:
    """The axis a cylinder turns about."""
    if f.axis_of_rotation is None:
        raise ValueError(f"a {f.geom_type} face has no axis")
    return f.axis_of_rotation


def bore_axis(f: Face) -> Axis:
    """A bore's axis, pointing towards the tail."""
    a = turned_axis(f)
    return a if a.direction.X > 0 else a.reverse()


def min_radius(f: Face) -> float:
    """A round's radius: a torus's minor radius, exactly; for a fillet's surface (OpenCascade's rolling ball, a
    rational B-spline whose sections across the round are exact circles' arcs), the radius of the circle
    through three points of its section across, at a few places along it, the smallest."""
    if f.geom_type == GeomType.TORUS:
        return float(f.geom_adaptor().Torus().MinorRadius())
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    s = BRepAdaptor_Surface(f.wrapped)
    u0, u1, v0, v1 = s.FirstUParameter(), s.LastUParameter(), s.FirstVParameter(), s.LastVParameter()
    radii = []
    for fv in (0.1, 0.3, 0.5, 0.7, 0.9):
        v = v0 + fv * (v1 - v0)
        a, b, c = (Vector(s.Value(u0 + fu * (u1 - u0), v)) for fu in (0.0, 0.5, 1.0))
        radii.append((b - a).length * (c - b).length * (a - c).length / (2 * (b - a).cross(c - a).length))
    return min(radii)
