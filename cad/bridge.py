"""The bridge (part 80), its cap (80A) and middle C's six bridge pins (79) as CAD solids, built as one fit from
model/string_path.py's numbers (.claude/rules/frame-soundboard.md): the bridge's and the cap's profiles swept
across the strings' slice, the cap notched where each string leaves it and bored for each pin at its lean, and
the pins seated in their holes. Axes and units are the model's (mm, x along the section towards the tail, y up,
z across towards the treble), each part in its place in the piano.

- The bridge: its profile (string_path.parts' "80", along middle C's middle string), from the soundboard's top up
  to the cap's underside, carried on along the strings and met with its outline in plan, a parallelogram whose
  front and rear edges run along the bridge's line, BRIDGE_ANGLE to the strings; every edge sharp.
- The cap: its block (the "80A" profile) the same way; then notched cell by cell, one cell per unison (middle C's
  and both neighbours' across the slice, the neighbours without pins or strings): each cell a band along its
  strings, its land between its pin rows left at full height, and at each end a facet and a gentle slope cut out
  to the bridge's edge (notch_tool), each notch a pocket as wide as the cell less a rib. Between neighbouring cells
  a rib of uncut wood (CAP_RIB wide) runs along the strings at the land's height, dropping at its ends near the
  bridge's edges in the same facet and slope (rib_tool), so the cells, stepping along the strings as the bridge
  runs, never open into each other. Then each pin's hole, the pin's diameter, bored on its axis to PIN_HOLE_PAST past
  its end, flat bottomed. The graphite on the lands is the dressing's, not a solid.
- The pins: one shape (a cylinder on the front pins' axis, its top and end square to it, every edge sharp, its
  side split where it enters the cap's top) placed six times as copies: the front pins moved, the rear ones
  turned half round about the upright first (their lean is the front's, turned).

Every face is named for its feature (the *_feature functions), so the dressing and the checks find them."""

import math
from dataclasses import asdict, dataclass
from functools import cache
from typing import Any, Literal, cast

from build123d import Edge, Face, GeomType, Keep, Location, Plane, Shape, ShapeList, Solid, Vector, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from cad.solids import Body, Placement, copies, own, transformed
from model import placement, string_path
from model.shapes import Poly
from model.string_path import BridgePin

BRIDGE, BRIDGE_NAME = "80", "Bridge"
CAP, CAP_NAME = "80A", "Bridge cap"
PINS, PINS_NAME = "79", "Bridge pin"
PIN_COUNT = 6
UP = Vector(0, 1, 0)
HIGH = 5.0  # mm: how far above the cap's top the cutters reach


@dataclass(frozen=True)
class Inputs:
    """Everything the three parts are built from (mm and radians): the profiles, the slice, the pins, the bridge's
    line and the cells' numbers. Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    bridge: tuple[tuple[float, float], ...]  # the bridge's profile along middle C's middle string (x, y)
    cap: tuple[tuple[float, float], ...]  # the cap's block there (x, y)
    slice: tuple[float, float]  # across the keyboard, z
    pins: tuple[BridgePin, ...]  # bass first, each string's front then its rear
    wire: float  # the wire's radius
    cell_treble: float  # middle C's cell's treble side, z (string_path.cell_across)
    angle: float = math.radians(string_path.BRIDGE_ANGLE)
    share: float = string_path.BRIDGE_SHARE
    pin: float = string_path.BRIDGE_PIN
    length: float = string_path.BRIDGE_PIN_LENGTH
    up: float = string_path.BRIDGE_PIN_UP
    past: float = string_path.PIN_HOLE_PAST
    depth: float = string_path.NOTCH_DEPTH
    facet: float = math.radians(string_path.NOTCH_FACET)
    slope: float = math.radians(string_path.NOTCH_SLOPE)
    round: float = string_path.NOTCH_ROUND
    rib: float = string_path.CAP_RIB
    rib_end: float = string_path.CAP_RIB_END

    def key(self) -> dict[str, object]:
        """The inputs as plain data, floats written exactly (repr), for hashing."""
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def top(self) -> float:
        """The cap's top."""
        return max(y for _, y in self.cap)

    @property
    def underside(self) -> float:
        return min(y for _, y in self.cap)

    @property
    def middle(self) -> float:
        """The bridge's middle along middle C's middle string, where its line crosses it (z = 0; string_path's
        bridge_ends)."""
        xs = [x for x, _ in self.cap]
        return (min(xs) + max(xs)) / 2

    @property
    def half(self) -> float:
        """Half the bridge's length along the strings."""
        xs = [x for x, _ in self.cap]
        return (max(xs) - min(xs)) / 2

    @property
    def run(self) -> float:
        """How far the bridge's line runs along the strings per mm across (towards the agraffe as z grows)."""
        return 1 / math.tan(self.angle)

    def edge(self, end: str, z: float) -> float:
        """The bridge's front or rear edge in plan, x at z."""
        return self.middle + (self.half if end == "rear" else -self.half) - z * self.run

    def land(self, end: str) -> float:
        """Middle C's land's front or rear edge: its row's line of pin centres on the cap's top (one x a row)."""
        (x,) = {round(p.cap[0], 9) for p in self.pins if p.end == end}
        return x


def inputs(v: dict[str, float]) -> Inputs:
    """The three parts' inputs at the string path's parameters v."""
    ps = string_path.parts(v)
    g = string_path.geometry(v)

    def outline(number: str) -> tuple[tuple[float, float], ...]:
        (shape,) = ps[number].shapes
        assert isinstance(shape, Poly)
        return tuple(shape.pts)

    return Inputs(outline("80"), outline("80A"), placement.SLICE, tuple(string_path.bridge_pins(v)), g.r,
                  string_path.cell_across(v).treble)  # fmt: skip


def only(shape: Shape | ShapeList[Any], what: str) -> Solid:
    """A boolean's result, which must be one solid: never a piece of a body that split."""
    solids = shape.solids()
    if len(solids) != 1:
        raise ValueError(f"the bridge's parts: {len(solids)} solids after {what}, not 1")
    return solids[0]


def prism(points: tuple[tuple[float, float], ...], z0: float, z1: float) -> Solid:
    """A profile in the section (x, y) extruded across from z0 to z1."""
    face = Face(Wire.make_polygon([Vector(x, y, z0) for x, y in points], close=True))
    return Solid.extrude(face, Vector(0, 0, z1 - z0))


def reach(i: Inputs) -> tuple[float, float]:
    """Along the strings, from in front of the bridge's front edge to behind its rear edge, anywhere in the slice."""
    z0, z1 = i.slice
    return i.edge("front", z1) - 5.0, i.edge("rear", z0) + 5.0


def outline(i: Inputs, y0: float, y1: float) -> Solid:
    """The bridge's parallelogram in plan, from y0 up to y1: its front and rear edges along its line, its ends the
    slice's."""
    z0, z1 = i.slice
    pts = [Vector(i.edge("front", z0), y0, z0), Vector(i.edge("rear", z0), y0, z0),
           Vector(i.edge("rear", z1), y0, z1), Vector(i.edge("front", z1), y0, z1)]  # fmt: skip
    return Solid.extrude(Face(Wire.make_polygon(pts, close=True)), Vector(0, y1 - y0, 0))


def lengthened(profile: tuple[tuple[float, float], ...], x0: float, x1: float) -> tuple[tuple[float, float], ...]:
    """A four-cornered profile (front and rear at its base, then its top) carried on along x to x0 and x1, its base
    and its top on their own lines."""
    (fa, ya), (ra, yb), (rt, yc), (ft, yd) = profile

    def on(xa: float, y_a: float, xb: float, y_b: float, x: float) -> float:
        return y_a + (y_b - y_a) * (x - xa) / (xb - xa)

    return ((x0, on(fa, ya, ra, yb, x0)), (x1, on(fa, ya, ra, yb, x1)), (x1, on(ft, yd, rt, yc, x1)),
            (x0, on(ft, yd, rt, yc, x0)))  # fmt: skip


def bridge(i: Inputs) -> Solid:
    """The bridge's body: its profile, carried on along the strings, met with its parallelogram in plan."""
    x0, x1 = reach(i)
    ys = [y for _, y in i.bridge]
    body = prism(lengthened(i.bridge, x0, x1), *i.slice)
    return only(body.intersect(outline(i, min(ys) - 5.0, max(ys) + 5.0)), "the bridge's outline")


# The cells and the pins' holes.


def vec(p: tuple[float, float, float]) -> Vector:
    return Vector(*p)


ROWS: tuple[Literal["front", "rear"], ...] = ("front", "rear")
CELLS = {-1: "bass neighbour", 0: "middle C", 1: "treble neighbour"}  # by their place from middle C's, trebleward


def band(i: Inputs, n: int) -> tuple[float, float]:
    """Cell n's place across (z): middle C's (n = 0) from i.cell_treble - i.share to i.cell_treble."""
    return i.cell_treble + (n - 1) * i.share, i.cell_treble + n * i.share


def shift(i: Inputs, n: int) -> float:
    """How far cell n sits along the strings from middle C's: towards the agraffe as it goes towards the treble."""
    return -n * i.share * i.run


def corner(i: Inputs, end: str, n: int) -> float:
    """Where cell n's land meets its facet at one end, x (the round's edge, were it sharp)."""
    return i.land(end) + shift(i, n)


def pocket(i: Inputs, n: int) -> tuple[float, float]:
    """Cell n's notches' place across (z): its band less half a rib at each side, a mm past the slice's ends where
    the band reaches them."""
    lo, hi = band(i, n)
    z0, z1 = i.slice
    lo, hi = lo + i.rib / 2, hi - i.rib / 2
    return (lo if lo > z0 else z0 - 1.0), (hi if hi < z1 else z1 + 1.0)


def ribs(i: Inputs) -> dict[str, float]:
    """The ribs inside the slice, by name: their middles across (z), on the lines where middle C's cell meets its
    neighbours'."""
    lo, hi = band(i, 0)
    return {"rib, bass": lo, "rib, treble": hi}


def rib_corner(i: Inputs, end: str, z: float) -> float:
    """Where a rib's land meets its facet at one end, x: i.rib_end in from the bridge's edge at the rib's middle."""
    return i.edge(end, z) + (i.rib_end if end == "front" else -i.rib_end)


def roof_tool(i: Inputs, end: str, x_c: float, lo: float, hi: float, rounded: bool) -> Solid:
    """The air out beyond a land's edge at x_c at one end, from lo to hi across: the facet down to i.depth at
    i.facet, then the slope at i.slope out past the bridge's edge. Its profile in the section (an arc for the round
    where it's rounded, so the round is exactly a cylinder), extruded across."""
    out = -1.0 if end == "front" else 1.0  # along x, out from the land
    top, rho, th = i.top, (i.round if rounded else 0.0), i.facet
    t = rho * math.tan(th / 2)
    far = (reach(i)[0] - 5.0) if end == "front" else (reach(i)[1] + 5.0)
    high = top + HIGH

    def at(x: float, y: float) -> Vector:
        return Vector(x, y, lo)

    u_bottom = i.depth / math.tan(th)  # the facet's run out, to its foot
    foot = (x_c + out * u_bottom, top - i.depth)
    far_y = foot[1] - abs(far - foot[0]) * math.tan(i.slope)
    if rounded:
        centre = (x_c - out * t, top - rho)
        nx, ny = out * math.sin(th), math.cos(th)  # the facet's normal, out of the wood
        k = math.hypot(nx, 1 + ny)
        mid = (centre[0] + rho * nx / k, centre[1] + rho * (1 + ny) / k)
        on_facet = (x_c + out * t * math.cos(th), top - t * math.sin(th))
        start = [Edge.make_line(at(centre[0], high), at(centre[0], top)),
                 Edge.make_three_point_arc(at(centre[0], top), at(*mid), at(*on_facet))]  # fmt: skip
        x_hi = centre[0]
    else:
        on_facet = (x_c, top)
        start = [Edge.make_line(at(x_c, high), at(x_c, top))]
        x_hi = x_c
    edges = [*start,
             Edge.make_line(at(*on_facet), at(*foot)),
             Edge.make_line(at(*foot), at(far, far_y)),
             Edge.make_line(at(far, far_y), at(far, high)),
             Edge.make_line(at(far, high), at(x_hi, high))]  # fmt: skip
    return Solid.extrude(Face(Wire(edges)), Vector(0, 0, hi - lo))


def notch_tool(i: Inputs, end: str, n: int) -> Solid:
    """The air above cell n's notch at one end: a pocket across its band less the ribs, from its land's rounded
    edge out past the bridge's edge."""
    return roof_tool(i, end, corner(i, end, n), *pocket(i, n), rounded=True)


def rib_tool(i: Inputs, end: str, z: float) -> Solid:
    """The air beyond a rib's end: the cells' facet and slope from its land's sharp edge, across the rib."""
    return roof_tool(i, end, rib_corner(i, end, z), z - i.rib / 2, z + i.rib / 2, rounded=False)


def hole_tool(i: Inputs, p: BridgePin) -> Solid:
    """Pin p's hole: its diameter, on its axis, from above the cap's top down to i.past beyond its end."""
    d = vec(p.axis)
    deep = i.length - i.up + i.past
    start = vec(p.cap) - d * deep
    return Solid.make_cylinder(i.pin / 2, deep + HIGH, plane_along(start, d))


def plane_along(origin: Vector, d: Vector) -> Plane:
    x = d.cross(Vector(0, 0, 1))
    if x.length < 1e-9:
        x = Vector(1, 0, 0)
    return Plane(origin=origin, x_dir=x.normalized(), z_dir=d)


def cap(i: Inputs) -> Solid:
    """The cap: its block, carried on along the strings and met with the bridge's outline in plan; each cell
    notched at both ends, then bored for the pins."""
    x0, x1 = reach(i)
    body = only(prism(lengthened(i.cap, x0, x1), *i.slice).intersect(outline(i, i.underside - 5.0, i.top + 5.0)),
                "the cap's outline")  # fmt: skip
    for n, cell in CELLS.items():
        for end in ROWS:
            body = only(body.cut(notch_tool(i, end, n)), f"the {cell}'s {end} notch")
    for rib, z in ribs(i).items():
        for end in ROWS:
            body = only(body.cut(rib_tool(i, end, z)), f"the {rib}'s {end} end")
    for p in i.pins:
        body = only(body.cut(hole_tool(i, p)), f"pin hole {p.k} {p.end}")
    return body


def pin_shape(i: Inputs) -> Solid:
    """The pin, built on the front pins' axis through the origin (where it crosses the cap's top, y = 0): a
    cylinder from i.length - i.up below to i.up above, its ends square to it, its side split at y = 0."""
    p = next(q for q in i.pins if q.end == "front")
    d = vec(p.axis)
    whole = Solid.make_cylinder(i.pin / 2, i.length, plane_along(d * -(i.length - i.up), d))
    above, below = cast(tuple[Solid, Solid], whole.split(Plane.XZ, keep=Keep.BOTH))
    fused = BRepAlgoAPI_Fuse(above.wrapped, below.wrapped)
    fused.Build()
    return only(Shape.cast(fused.Shape()), "the pin's split side")


def pin_place(p: BridgePin) -> Placement:
    """Where pin p's copy sits: the front pins moved to their place on the cap's top, the rear ones turned half
    round about the upright first (a front pin's lean, turned, is a rear pin's)."""
    t = gp_Trsf()
    if p.end == "rear":
        t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0)), math.pi)
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*p.cap))
    return Placement(Location(move.Multiplied(t)))


def pin_order(i: Inputs) -> list[BridgePin]:
    """The pins as the part lists its solids: bass first, by their bounding boxes' middles across, then along
    (cad/check.py's rule). A leaning pin's middle stands well to one side of where it meets the cap, so the
    order interleaves the strings: at the defaults string 0's front, string 1's front, string 0's rear, ...."""
    i_pins = list(i.pins)
    shape = pin_shape(i)

    def middle(p: BridgePin) -> tuple[float, float]:
        c = transformed(shape, pin_place(p).trsf).bounding_box().center()
        return (round(c.Z, 6), round(c.X, 6))

    return sorted(i_pins, key=middle)


def pin_bodies(i: Inputs) -> list[Body]:
    return copies("bridge pin", pin_shape(i), pin_feature, [pin_place(p) for p in pin_order(i)])


# The faces' names.


def pin_feature(f: Face) -> str:
    """A pin's face, in its shape's frame (the cap's top at y = 0): its side above the top ("side, free"), below
    ("side, held"), its top and its end."""
    c = f.center()
    if f.geom_type == GeomType.CYLINDER:
        return "side, free" if c.Y > 0 else "side, held"
    return "top" if c.Y > 0 else "end"


def bridge_feature(i: Inputs, f: Face) -> str:
    """The bridge's faces: its top (the cap's seat), its base (on the soundboard), front, rear (along its line) and
    ends."""
    n = f.normal_at(f.center())
    if abs(n.Z) > 0.999:
        return "treble end" if n.Z > 0 else "bass end"
    if abs(n.Y) > 0.99:
        return "top" if n.Y > 0 else "base"
    return "rear" if n.X > 0 else "front"


@dataclass(frozen=True)
class Surface:
    """A feature's surface: a plane (through `at`, its normal `n`) or a cylinder (its axis through `at` along
    `n`, its radius `r`), and the point its feature is nearest (its pin's centre), to tell like surfaces apart."""

    name: str
    kind: GeomType
    at: Vector
    n: Vector
    r: float = 0.0
    near: Vector | None = None


def facet_normal(i: Inputs, end: str) -> Vector:
    out = -1.0 if end == "front" else 1.0
    return Vector(out * math.sin(i.facet), math.cos(i.facet), 0)


def slope_normal(i: Inputs, end: str) -> Vector:
    out = -1.0 if end == "front" else 1.0
    return Vector(out * math.sin(i.slope), math.cos(i.slope), 0)


def edge_normal(i: Inputs) -> Vector:
    """The bridge's front and rear faces' normal, along x's way: square, in plan, to its line."""
    return Vector(1.0, 0.0, i.run).normalized()


def cap_surfaces(i: Inputs) -> list[Surface]:
    """Every feature's surface on the cap."""
    z0, z1 = i.slice
    out = [
        Surface("top", GeomType.PLANE, Vector(0, i.top, 0), UP),
        Surface("underside", GeomType.PLANE, Vector(0, i.underside, 0), UP),
        Surface("front", GeomType.PLANE, Vector(i.edge("front", 0.0), 0, 0), edge_normal(i)),
        Surface("rear", GeomType.PLANE, Vector(i.edge("rear", 0.0), 0, 0), edge_normal(i)),
        Surface("bass end", GeomType.PLANE, Vector(0, 0, z0), Vector(0, 0, 1)),
        Surface("treble end", GeomType.PLANE, Vector(0, 0, z1), Vector(0, 0, 1)),
    ]
    for rib, z in ribs(i).items():
        out += [
            Surface(f"{rib}, bass side", GeomType.PLANE, Vector(0, 0, z - i.rib / 2), Vector(0, 0, 1)),
            Surface(f"{rib}, treble side", GeomType.PLANE, Vector(0, 0, z + i.rib / 2), Vector(0, 0, 1)),
        ]
        for end in ROWS:
            c = Vector(rib_corner(i, end, z), i.top, 0)
            foot = c + Vector((-1.0 if end == "front" else 1.0) * i.depth / math.tan(i.facet), -i.depth, 0)
            out += [
                Surface(f"{rib}, {end} facet", GeomType.PLANE, c, facet_normal(i, end)),
                Surface(f"{rib}, {end} slope", GeomType.PLANE, foot, slope_normal(i, end)),
            ]
    t = i.round * math.tan(i.facet / 2)
    for n, cell in CELLS.items():
        for end in ROWS:
            o = -1.0 if end == "front" else 1.0
            c = Vector(corner(i, end, n), i.top, 0)
            foot = c + Vector(o * i.depth / math.tan(i.facet), -i.depth, 0)
            out += [
                Surface(f"{cell} {end} facet", GeomType.PLANE, c, facet_normal(i, end)),
                Surface(f"{cell} {end} slope", GeomType.PLANE, foot, slope_normal(i, end)),
                Surface(
                    f"{cell} {end} edge round",
                    GeomType.CYLINDER,
                    c + Vector(-o * t, -i.round, 0),
                    Vector(0, 0, 1),
                    i.round,
                ),
            ]
    for p in i.pins:
        out += [
            Surface(f"pin hole {p.k} {p.end} bore", GeomType.CYLINDER, vec(p.cap), vec(p.axis), i.pin / 2, vec(p.cap)),
            Surface(
                f"pin hole {p.k} {p.end} bottom",
                GeomType.PLANE,
                vec(p.cap) - vec(p.axis) * (i.length - i.up + i.past),
                vec(p.axis),
                near=vec(p.cap),
            ),
        ]
    return out


def on_surface(f: Face, s: Surface) -> bool:
    """Whether a face lies on a feature's surface (its centre and normal, or its axis and radius)."""
    if f.geom_type != s.kind:
        return False
    if s.kind == GeomType.PLANE:
        n = f.normal_at(f.center())
        return abs(abs(n.dot(s.n)) - 1) < 1e-9 and abs((f.center() - s.at).dot(s.n)) < 1e-6
    a = f.axis_of_rotation
    if a is None or f.radius is None or abs(f.radius - s.r) > 1e-6:
        return False
    d = Vector(a.direction)
    off = Vector(a.position) - s.at
    return abs(abs(d.dot(s.n)) - 1) < 1e-9 and (off - s.n * off.dot(s.n)).length < 1e-6


@cache
def _surfaces(i: Inputs) -> tuple[Surface, ...]:
    return tuple(cap_surfaces(i))


def cap_feature(i: Inputs, f: Face) -> str:
    """A cap's face: the surface it lies on, the nearest pin's where several features share one (the front
    notches' floors lie in one plane)."""
    hits = [s for s in _surfaces(i) if on_surface(f, s)]
    if not hits:
        return ""
    c = f.center()
    return min(hits, key=lambda s: 0.0 if s.near is None else (c - s.near).length).name


def build_bridge(v: dict[str, float]) -> list[Body]:
    i = inputs(v)
    return [own(bridge(i), lambda f: bridge_feature(i, f))]


def build_cap(v: dict[str, float]) -> list[Body]:
    i = inputs(v)
    return [own(cap(i), lambda f: cap_feature(i, f))]


def build_pins(v: dict[str, float]) -> list[Body]:
    return pin_bodies(inputs(v))
