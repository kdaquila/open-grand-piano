"""What the moving hammer's solids (cad/hammer.py) must measure, run by cad/check.py at the defaults and every
parameter's ends that change them. The solids are measured as they stand in the piano, at rest, against model/'s own
numbers put there by string_path.Geometry.hammer, not by the transform that placed them:

- exactly: every round's axis and radius (the fork's ends, the bushings and their holes on the centre pin; the knuckle
  and its groove at the knuckle distance; the head's end, the felt's inside and its crown; the head pin and its holes)
  and every flat's place;
- the crown the bore from the shank's axis, the blow distance under the middle string at rest and LET_OFF under it
  where the jack trips;
- the head and felt's mass: hammer_mass, less the wood the head's edge rounds take off, the tenon counted as head;
- the wood: MIN_SLOT_WOOD between the slot and the knuckle's groove, an edge round's under the mortise, MIN_FORK_WOOD
  round the bushings' holes; and each join's parts meeting without cutting into each other."""

import math
from collections import defaultdict
from collections.abc import Hashable
from dataclasses import dataclass

from build123d import Edge, Face, GeomType, Vector
from OCP.BRepAdaptor import BRepAdaptor_Surface

from cad import hammer, overlaps
from cad.hammer import BUSHING, FELT, HEAD, KNUCKLE, NUMBERS, PIN, SHANK
from cad.solids import Body, faces_of
from model import action, placement, string_path

EXACT = 1e-6  # mm, or radians
MIN_FORK_WOOD = 1.0  # mm: round a bushing's hole, to the fork's end and its top and underside (design)
MIN_SHANKS_APART = 1.0  # mm: this shank clear of the neighbouring notes' (design: ONE_NOTE's clearance)
MASS = 1e-6  # the mass against its closed form, relatively
SEATED = 1e-6  # mm³: solids that share a face overlap no more than a boolean's rounding
# The hammer's own joins: each pair shares an exact surface.
SHARED = ((BUSHING, SHANK), (KNUCKLE, SHANK), (SHANK, HEAD), (PIN, HEAD), (PIN, SHANK), (FELT, HEAD))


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


def rounds_off(v: dict[str, float]) -> float:
    """The wood (mm³) the rounds take off the head's block, below the felt: its four long edges, its tail's four edges
    and their corners, each an eighth of a ball."""
    hp, e = string_path.hammer_profile(v), string_path.EDGE_ROUND
    w, t, high = string_path.HEAD_WIDTH, 2 * hp.radius, hp.centre - hp.leg - hp.rear
    a, b = w - 2 * e, t - 2 * e  # the tail's flat
    foot = a * b * e + (a + b) * math.pi * e**2 / 2 + 2 * math.pi * e**3 / 3  # the lowest EDGE_ROUND
    shaft = (w * t - (4 - math.pi) * e**2) * (high - e)
    return w * t * high - foot - shaft


def problems(v: dict[str, float], built: Built) -> list[str]:
    found: list[str] = []
    g, hp, s = string_path.geometry(v), string_path.hammer_profile(v), v["shankThickness"]
    d, r = v["hammerDistance"], hp.radius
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
        """A cylinder across the hammer, its axis through (u, h)."""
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

    z = Vector(0, 0, 1)
    w, slot, head_w = string_path.SHANK_WIDTH / 2, string_path.FORK_SLOT / 2, string_path.HEAD_WIDTH / 2
    tenon, bushing, pin = string_path.MORTISE_WIDTH / 2, string_path.BUSHING / 2, string_path.CROSS_PIN / 2
    at_knuckle = string_path.knuckle_at(s)
    for m, (side, way) in enumerate((("bass", -1.0), ("treble", 1.0))):
        round_(SHANK, 0, f"fork end {side}", 0, 0, s / 2)
        round_(SHANK, 0, f"bushing hole {side}", 0, 0, bushing)
        flat(SHANK, 0, f"slot {side}", z, way * slot)
        flat(SHANK, 0, f"{side} side", z, way * w)
        flat(SHANK, 0, f"shoulder {side}", along, d - r)
        flat(SHANK, 0, f"tenon {side} side", z, way * tenon)
        round_(BUSHING, m, "bore", 0, 0, string_path.CENTRE_PIN / 2)
        round_(BUSHING, m, "outside", 0, 0, bushing)
        flat(BUSHING, m, "inner end", z, way * slot)
        flat(BUSHING, m, "outer end", z, way * w)
        flat(KNUCKLE, 0, f"{side} end", z, way * head_w)
        flat(HEAD, 0, f"{side} side", z, way * head_w)
        flat(HEAD, 0, f"mortise {side} side", z, way * tenon)
        round_(HEAD, 0, f"pin hole {side}", d, 0, pin)
        flat(FELT, 0, f"{side} side", z, way * head_w)
        flat(PIN, 0, f"{side} end", z, way * head_w)
    flat(SHANK, 0, "slot floor", along, string_path.FLANGE_HALF + string_path.SLOT_CLEAR)
    flat(SHANK, 0, "tenon end", along, d + r)
    for name, h in (("top", s / 2), ("underside", -s / 2)):
        flat(SHANK, 0, name, up, h)
        flat(SHANK, 0, f"tenon {name}", up, h)
    flat(HEAD, 0, "mortise top", up, s / 2)
    flat(HEAD, 0, "mortise bottom", up, -s / 2)
    flat(HEAD, 0, "tail", up, hp.rear)
    round_(SHANK, 0, "knuckle groove", *at_knuckle, string_path.KNUCKLE)
    round_(SHANK, 0, "tenon pin hole", d, 0, pin)
    round_(KNUCKLE, 0, "side, seated", *at_knuckle, string_path.KNUCKLE)
    round_(KNUCKLE, 0, "side, free", *at_knuckle, string_path.KNUCKLE)
    round_(PIN, 0, "side", d, 0, pin)
    round_(HEAD, 0, "end round", d, hp.centre, r)
    round_(FELT, 0, "inside round", d, hp.centre, r)
    round_(FELT, 0, "crown", d, hp.centre, r + hp.felt)
    for end, way in (("front", -1.0), ("rear", 1.0)):
        flat(HEAD, 0, end, along, d + way * r)
        flat(HEAD, 0, f"felt seat {end}", along, d + way * r)
        flat(FELT, 0, f"inside {end}", along, d + way * r)
        flat(FELT, 0, f"outside {end}", along, d + way * (r + hp.felt))
        flat(FELT, 0, f"leg end {end}", up, hp.centre - hp.leg)
    for n in (SHANK, HEAD):
        for f in named(n, 0, "edge round"):
            a = BRepAdaptor_Surface(f.wrapped)
            got = {GeomType.CYLINDER: lambda a=a: a.Cylinder().Radius(),
                   GeomType.TORUS: lambda a=a: a.Torus().MinorRadius(),
                   GeomType.SPHERE: lambda a=a: a.Sphere().Radius()}.get(f.geom_type)  # fmt: skip
            if got is None:
                found.append(f"part {n}'s edge round is no exact round, but a {f.geom_type}")
            else:
                exact(f"part {n}'s edge round's radius", got(), string_path.EDGE_ROUND)

    # The knuckle distance and the bore, between the solids' own axes.
    def axis(n: str, name: str) -> Vector:
        p = BRepAdaptor_Surface(named(n, 0, name)[0].wrapped).Cylinder().Location()
        return Vector(p.X(), p.Y(), 0)

    if found:
        return found
    pivot = axis(BUSHING, "bore")
    exact("the knuckle distance", (axis(KNUCKLE, "side, free") - pivot).length, string_path.KNUCKLE_DISTANCE)
    crown = axis(FELT, "crown") + up * BRepAdaptor_Surface(faces[FELT, 0, "crown"][0].wrapped).Cylinder().Radius()
    exact("the bore, crown to the shank's axis", (crown - pivot).dot(up), v["bore"])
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

    # The mass, in grams: the head with the tenon in it, and the felt.
    wood = built.parts[HEAD][0].solid.volume + 2 * r * s * 2 * tenon  # the tenon's block
    wood += math.pi * pin**2 * 2 * (head_w - tenon)  # and the pin's hole through the head: hammer_mass has no pin
    mass = (wood * string_path.MAPLE_DENSITY + built.parts[FELT][0].solid.volume * string_path.FELT_DENSITY) / 1000
    want = string_path.hammer_mass(v) - rounds_off(v) * string_path.MAPLE_DENSITY / 1000
    exact("the head and felt's mass (g)", mass, want, MASS * want)

    # The wood left, and the fits.
    floor, groove = faces[SHANK, 0, "slot floor"][0], faces[SHANK, 0, "knuckle groove"][0]
    least("the wood between the slot and the knuckle's groove", floor.distance_to(groove), string_path.MIN_SLOT_WOOD)
    least("the wood under the mortise", faces[HEAD, 0, "mortise bottom"][0].distance_to(faces[HEAD, 0, "tail"][0]),
          string_path.EDGE_ROUND)  # fmt: skip
    for side in ("bass", "treble"):
        hole = faces[SHANK, 0, f"bushing hole {side}"][0]
        ends = [f for n in (f"fork end {side}", "top", "underside", "knuckle groove") for f in faces[SHANK, 0, n]]
        least(f"the wood round the {side} bushing", min(hole.distance_to(f) for f in ends), MIN_FORK_WOOD)
    bb = built.parts[SHANK][0].solid.bounding_box()
    least("the shank's gap to the next note's", placement.NOTE_SHARE - (bb.max.Z - bb.min.Z), MIN_SHANKS_APART)
    for a_, b_ in SHARED:
        for x in built.parts[a_]:
            m_ = overlaps.measure(x.solid, built.parts[b_][0].solid)
            if m_.distance > EXACT or m_.volume > SEATED:
                found.append(f"parts {a_} and {b_} don't share a face: {m_.distance:.4g} mm apart, overlapping by "
                             f"{m_.volume:.4g} mm³")  # fmt: skip
    return found
