"""What the moving hammer's solids (cad/hammer.py) must measure, run by cad/check.py at the defaults and every
parameter's ends that change them. The solids are measured as they stand in the piano, at rest, against model/'s own
numbers put there by string_path.Geometry.hammer, not by the transform that placed them:

- exactly: every round's axis and radius (the fork's ends, the bushings and their holes on the centre pin; the
  knuckle's core and covering at the knuckle distance, the covering's round tangent to the shank's underside; the
  tenon, its bore, the head pin and its holes) and every flat's place;
- every face of the head and the felt on its segment of model/hammer_shape.py's outlines, and the sizes across them: the
  core's thicknesses and its length, the felt over its end, the felt's width and height, the whole hammer crown to tail;
- the crown's radius, off the felt's own surface; the crown the bore from the shank's axis, the blow distance under the
  middle string at rest and LET_OFF under it where the jack trips;
- the head and felt's mass: hammer_mass, the tenon and the pin's hole counted as head;
- the wood: MIN_SLOT_WOOD between the slot and the strip's groove, MIN_STRIP_WOOD over that groove, MIN_FORK_WOOD round
  the bushings' holes and MIN_HOLE_RIM of flat round their mouths; and each join's parts meeting without cutting into
  each other."""

import math
from collections import defaultdict
from collections.abc import Hashable
from dataclasses import dataclass

from build123d import Axis, Edge, Face, GeomType, Shape, Vector
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf

from cad import hammer, overlaps
from cad.hammer import BUSHING, CORE, COVERING, FELT, HEAD, NUMBERS, PIN, SHANK, STRIP
from cad.solids import Body, faces_of
from model import action, hammer_shape, placement, string_path

EXACT = 1e-6  # mm, or radians
MIN_FORK_WOOD = 1.0  # mm: round a bushing's hole, to the fork's end and its top and underside (design)
MIN_HOLE_RIM = 0.2  # mm: the flat round a bushing hole's mouth, to the yoke's rounded edges (design)
MIN_STRIP_WOOD = 2.0  # mm: over the strip's groove, to the shank's top (design)
MIN_SHANKS_APART = 1.0  # mm: this shank clear of the neighbouring notes' (design: ONE_NOTE's clearance)
BOX = 1e-5  # mm: a curved solid's bounding box
MASS = 1e-6  # the mass against its closed form, relatively
SEATED = 1e-6  # mm³: solids that share a face overlap no more than a boolean's rounding
# The hammer's own joins: each pair shares an exact surface.
SHARED = ((BUSHING, SHANK), (STRIP, SHANK), (STRIP, CORE), (STRIP, COVERING), (COVERING, CORE), (SHANK, HEAD),
          (PIN, HEAD), (PIN, SHANK), (FELT, HEAD))  # fmt: skip


@dataclass(frozen=True)
class Built:
    inputs: hammer.Inputs
    parts: dict[str, list[Body]]

    def solids(self) -> list[tuple[str, Body]]:
        return [(f"{n} [{k}]", b) for n, bs in self.parts.items() for k, b in enumerate(bs)]


def key(v: dict[str, float]) -> Hashable:
    """What changes the hammer's measures: its inputs, and the string it strikes."""
    g = string_path.geometry(v)
    return hammer.inputs(v), g.A, g.F, g.r


def build(v: dict[str, float]) -> Built:
    i = hammer.inputs(v)
    return Built(i, {n: hammer.bodies(n, i) for n in NUMBERS})


def crossing(a: float, b: float) -> float:
    """The volume two round bars of radii a and b (b the thinner) share where their axes cross square."""
    steps = 2000
    thetas = (math.pi * ((k + 0.5) / steps - 0.5) for k in range(steps))
    return sum(4 * math.sqrt(a**2 - (b * math.sin(t)) ** 2) * (b * math.cos(t)) ** 2 for t in thetas) * math.pi / steps


def bend(f: Face, at: Vector) -> float:
    """A face's tightest radius at a point on it, off its own surface; infinite where it's flat."""
    u, v = GeomAPI_ProjectPointOnSurf(at.to_pnt(), BRep_Tool.Surface_s(f.wrapped)).LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(f.wrapped), u, v, 2, 1e-9)
    if not props.IsCurvatureDefined():  # and works it out
        return math.inf
    most = max(abs(props.MaxCurvature()), abs(props.MinCurvature()))
    return 1 / most if most else math.inf


def own_axes(solid: Shape, g: string_path.Geometry) -> Shape:
    """A solid turned from its place in the piano back to the hammer's axes, by the shank's direction there."""
    u = Vector(*g.hammer(1.0, 0.0), 0) - Vector(*g.pivot, 0)
    return solid.rotate(Axis((0, 0, 0), (0, 0, 1)), -math.degrees(math.atan2(u.Y, u.X)))


def problems(v: dict[str, float], built: Built) -> list[str]:
    found: list[str] = []
    g, core, s = string_path.geometry(v), string_path.hammer_core(v), v["shankThickness"]
    d, r = v["hammerDistance"], string_path.HEAD_THICK / 2
    o, along = Vector(*g.pivot, 0), Vector(*g.hammer(1.0, 0.0), 0) - Vector(*g.pivot, 0)
    up = Vector(0, 0, 1).cross(along)
    faces: dict[tuple[str, int, str], list[Face]] = defaultdict(list)
    for n, bodies in built.parts.items():
        for k, body in enumerate(bodies):
            for name, f in zip(body.faces, faces_of(body.solid), strict=True):
                faces[n, k, name].append(f)

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{what} measures {got:.9g}, not {want:.9g}")

    def least(what: str, got: float, want: float) -> None:
        if got < want - EXACT:
            found.append(f"{what} is {got:.4f} mm, under {want:g}")

    def named(n: str, k: int, name: str) -> list[Face]:
        out = faces[n, k, name]
        if not out:
            found.append(f"part {n} [{k}] has no face {name!r}")
        return out

    def round_(n: str, k: int, name: str, u: float, h: float, radius: float) -> None:
        """Cylinders across the hammer, their axis through (u, h)."""
        for f in named(n, k, name):
            if f.geom_type != GeomType.CYLINDER:
                found.append(f"part {n} [{k}]'s {name} isn't a cylinder")
                continue
            c = BRepAdaptor_Surface(f.wrapped).Cylinder()
            at, axis = Vector(c.Location()), Vector(c.Axis().Direction())
            exact(f"part {n} [{k}]'s {name}'s radius", c.Radius(), radius)
            exact(f"part {n} [{k}]'s {name}'s axis, square to the section", abs(axis.Z), 1.0)
            exact(f"part {n} [{k}]'s {name}'s axis, from its place", math.dist((at.X, at.Y), g.hammer(u, h)), 0.0)

    def flat(n: str, k: int, name: str, way: Vector, want: float) -> None:
        """A plane square to `way`, `want` along it from the centre pin."""
        for f in named(n, k, name):
            p = f.center()
            exact(f"part {n} [{k}]'s {name}, square", abs(f.normal_at(p).dot(way)), 1.0)
            exact(f"part {n} [{k}]'s {name}'s place", (p - o).dot(way), want)

    def on_outline(n: str, segment: hammer_shape.Segment) -> None:
        """A face of a head's or felt's outline: its segment's points on it."""
        fs = named(n, 0, segment.name)
        for t in (0.0, 0.2, 0.5, 0.8, 1.0):
            x, h = segment.at(t)
            p = Vector(*g.hammer(d + x, h), 0)
            if fs and not (n == HEAD and abs(h) < tenon):  # but where the tenon's bore opens
                exact(f"part {n}'s {segment.name}, from its outline", min(f.distance_to(p) for f in fs), 0.0)

    z = Vector(0, 0, 1)
    w, slot, head_w = string_path.YOKE_WIDTH / 2, string_path.FORK_SLOT / 2, string_path.HEAD_WIDTH / 2
    tenon, bushing, pin = s / 2 - string_path.TENON_STEP, string_path.BUSHING / 2, string_path.CROSS_PIN / 2
    ku, kn = string_path.knuckle_at(s)
    strip, deep = string_path.STRIP_THICK / 2, string_path.STRIP_DEEP - s / 2
    for m, (side, way) in enumerate((("bass", -1.0), ("treble", 1.0))):
        round_(SHANK, 0, f"fork end {side}", 0, 0, s / 2)
        round_(SHANK, 0, f"bushing hole {side}", 0, 0, bushing)
        flat(SHANK, 0, f"slot {side}", z, way * slot)
        flat(SHANK, 0, f"yoke {side} side", z, way * w)
        flat(SHANK, 0, f"shank {side} side", z, way * s / 2)
        round_(BUSHING, m, "bore", 0, 0, string_path.CENTRE_PIN / 2)
        round_(BUSHING, m, "outside", 0, 0, bushing)
        flat(BUSHING, m, "inner end", z, way * slot)
        flat(BUSHING, m, "outer end", z, way * w)
        for n in (CORE, COVERING, STRIP):
            flat(n, 0, f"{side} end", z, way * w)
        flat(HEAD, 0, f"{side} side", z, way * head_w)
        round_(HEAD, 0, f"pin hole {side}", d, 0, pin)
        flat(FELT, 0, f"{side} side", z, way * head_w)
        flat(PIN, 0, f"{side} end", z, way * head_w)
        side_z = Vector(0, 0, way)
        for segment in hammer_shape.shank_side(0, string_path.neck(s), d - r, w, s / 2):
            if segment.name == "neck":
                for t in (0.0, 0.5, 1.0):
                    x, half = segment.at(t)
                    p = Vector(*g.hammer(x, 0), 0) + side_z * half
                    fs = named(SHANK, 0, f"neck {side}")
                    if fs:
                        exact(f"the shank's {side} neck, from its plan", min(f.distance_to(p) for f in fs), 0.0)
    flat(SHANK, 0, "slot floor", along, string_path.FLANGE_HALF + string_path.SLOT_CLEAR)
    flat(SHANK, 0, "shoulder", along, d - r)
    flat(SHANK, 0, "tenon end", along, d + r)
    flat(SHANK, 0, "top", up, s / 2)
    flat(SHANK, 0, "underside", up, -s / 2)
    round_(SHANK, 0, "tenon pin hole", d, 0, pin)
    round_(PIN, 0, "side", d, 0, pin)
    round_(CORE, 0, "side", ku, kn, string_path.KNUCKLE_CORE)
    round_(COVERING, 0, "inside", ku, kn, string_path.KNUCKLE_CORE)
    round_(COVERING, 0, "side", ku, kn, string_path.KNUCKLE)
    for end, way in (("front", -1.0), ("rear", 1.0)):
        flat(SHANK, 0, f"strip groove {end}", along, ku + way * strip)
        flat(STRIP, 0, end, along, ku + way * strip)
        for n in (CORE, COVERING):
            flat(n, 0, f"slot {end}", along, ku + way * strip)
    flat(SHANK, 0, "strip groove top", up, deep)
    flat(STRIP, 0, "top", up, deep)
    flat(STRIP, 0, "foot", up, kn)
    flat(CORE, 0, "slot floor", up, kn)
    for segment in core.outline():
        on_outline(HEAD, segment)
    for segment in string_path.hammer_felt(v):
        on_outline(FELT, segment)
    for n, name in ((SHANK, "tenon"), (HEAD, "bore")):
        for f in named(n, 0, name):
            c = BRepAdaptor_Surface(f.wrapped).Cylinder()
            exact(f"part {n}'s {name}'s radius", c.Radius(), tenon)
            exact(f"part {n}'s {name}, along the shank", abs(Vector(c.Axis().Direction()).dot(along)), 1.0)
            exact(f"part {n}'s {name}'s axis, on the shank's", (Vector(c.Location()) - o).cross(along).length, 0.0)
    for f in named(SHANK, 0, "edge round"):
        a = BRepAdaptor_Surface(f.wrapped)
        got = {GeomType.CYLINDER: lambda a=a: a.Cylinder().Radius(),
               GeomType.TORUS: lambda a=a: a.Torus().MinorRadius()}.get(f.geom_type)  # fmt: skip
        if got is None:
            found.append(f"part {SHANK}'s edge round is no exact round, but a {f.geom_type}")
        else:
            exact(f"part {SHANK}'s edge round's radius", got(), string_path.SHANK_ROUND)

    # The sizes across them, between the solids' own faces and in the hammer's own axes.
    if found:
        return found

    def between(n: str, a: str, b: str) -> float:
        return float(min(x.distance_to(y) for x in faces[n, 0, a] for y in faces[n, 0, b]))

    def spans(*numbers: str) -> tuple[float, float]:
        """Solids' extents along the shank and along the head."""
        boxes = [own_axes(built.parts[n][0].solid, g).bounding_box() for n in numbers]
        return (max(b.max.X for b in boxes) - min(b.min.X for b in boxes),
                max(b.max.Y for b in boxes) - min(b.min.Y for b in boxes))  # fmt: skip

    exact("the shank's thickness", between(SHANK, "top", "underside"), s)
    exact("the head's core in the felt", between(HEAD, "felt seat front", "felt seat rear"), v["coreThickness"])
    exact("the head at the shank", between(HEAD, "front", "rear"), string_path.HEAD_THICK)
    exact("the felt over the core's end", spans(FELT, HEAD)[1] - spans(HEAD)[1], string_path.CORE_TIP_DOWN, BOX)
    exact("the core's length", spans(HEAD)[1], v["headLength"] - string_path.CORE_TIP_DOWN, BOX)
    exact("the felt's width", spans(FELT)[0], v["feltWidth"], BOX)
    exact("the felt's height", spans(FELT)[1], v["feltHeight"], BOX)
    exact("the hammer, crown to tail", spans(FELT, HEAD)[1], v["headLength"], BOX)

    # The knuckle distance and the bore, between the solids' own axes.
    def axis(n: str, name: str) -> Vector:
        p = BRepAdaptor_Surface(named(n, 0, name)[0].wrapped).Cylinder().Location()
        return Vector(p.X(), p.Y(), 0)

    pivot = axis(BUSHING, "bore")
    exact("the knuckle distance", (axis(CORE, "side") - pivot).length, string_path.KNUCKLE_DISTANCE)
    exact(
        "the covering's round, touching the shank's underside",
        (axis(COVERING, "side") - faces[SHANK, 0, "underside"][0].center()).dot(up),
        -string_path.KNUCKLE,
    )
    # The crown, where the felt's two upper curves meet: their shared edge's middle, the felt's highest point.
    top = max((e.center() for f in faces[FELT, 0, "crown front"] for e in f.edges()), key=lambda p: (p - pivot).dot(up))
    crown = Vector(top.X, top.Y, 0)
    exact("the bore, crown to the shank's axis", (crown - pivot).dot(up), v["bore"])
    for name in ("crown front", "crown rear"):
        exact(f"the felt's {name}'s radius at the top", bend(faces[FELT, 0, name][0], top), hammer_shape.FELT_CROWN)
    exact("the crown, on the head's axis", (crown - pivot).dot(along), d)
    exact("the crown's middle, on the felt", built.parts[FELT][0].solid.distance_to(crown), 0.0)

    # Under the middle string: at rest square to it, and where the jack trips straight up, as the regulation has it.
    (_, _, start, end_at) = string_path.strings_3d(v)[1]
    line = Edge.make_line(start, end_at)
    exact("the blow distance, the crown under the middle string at rest", line.distance_to(crown) - g.r,
          v["blowDistance"])  # fmt: skip
    rig = action.rig_of(v, 0.0)
    trip = action.swing_at_gap(rig, action.LET_OFF)
    c = crown - pivot
    turn = math.radians(g.swing - trip)
    at = pivot + Vector(c.X * math.cos(turn) - c.Y * math.sin(turn), c.X * math.sin(turn) + c.Y * math.cos(turn), 0)
    gap = g.speaking_y(at.X) - g.r - at.Y
    exact("the let-off, the crown under the middle string as the jack trips", gap, action.LET_OFF, 1e-5)

    # The mass, in grams: the head with the tenon in it and its pin's hole filled, and the felt.
    wood = built.parts[HEAD][0].solid.volume + math.pi * tenon**2 * 2 * r
    wood += math.pi * pin**2 * 2 * head_w - crossing(tenon, pin)
    mass = (wood * string_path.MAPLE_DENSITY + built.parts[FELT][0].solid.volume * string_path.FELT_DENSITY) / 1000
    exact("the head and felt's mass (g)", mass, string_path.hammer_mass(v), MASS * mass)

    # The wood left, and the fits.
    least("the wood between the slot and the strip's groove", between(SHANK, "slot floor", "strip groove front"),
          string_path.MIN_SLOT_WOOD)  # fmt: skip
    least("the wood over the strip's groove", between(SHANK, "strip groove top", "top"), MIN_STRIP_WOOD)
    for side in ("bass", "treble"):
        hole = f"bushing hole {side}"
        least(f"the wood round the {side} bushing",
              min(between(SHANK, hole, n) for n in (f"fork end {side}", "top", "underside")),
              MIN_FORK_WOOD)  # fmt: skip
        least(f"the flat round the {side} bushing's hole", between(SHANK, hole, "edge round"), MIN_HOLE_RIM)
    bb = built.parts[SHANK][0].solid.bounding_box()
    least("the shank's gap to the next note's", placement.NOTE_SHARE - (bb.max.Z - bb.min.Z), MIN_SHANKS_APART)
    for a_, b_ in SHARED:
        for one in built.parts[a_]:
            m_ = overlaps.measure(one.solid, built.parts[b_][0].solid)
            if m_.distance > EXACT or m_.volume > SEATED:
                found.append(f"parts {a_} and {b_} don't share a face: {m_.distance:.4g} mm apart, overlapping by "
                             f"{m_.volume:.4g} mm³")  # fmt: skip
    return found
