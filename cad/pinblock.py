"""The pinblock (part 71) as one CAD solid: the outline and the heights model/ fits it to (string_path.frame_at,
plate.pinblock), across the whole plate, bored for middle C's three tuning pins and for the plate's front edge bolts
and web screws, its top rear edge planed off clear of the root of the lip it bears on (plate.BLOCK_RELIEF). Its seven
plies are data (string_path.PLIES), which its dressing draws, never faces. Each hole is
blind, its pin's or fastener's own diameter on its own axis, its flat floor where that ends (so the web screws' points
and the bolts' chamfers don't touch it). Every edge is sharp. Axes and units are the model's (mm, x towards the tail, y
up, z across towards the treble), in its place in the piano.

The other notes' pins come with the whole keyboard (#65)."""

from dataclasses import asdict, dataclass

from build123d import Face, GeomType, Plane, Solid, Vector, Wire

from cad.solids import Body, own
from cad.tuning_pin import PAST, cut
from model import frame, plate, string_path, wire_path

NUMBER, NAME = "71", "Pinblock"
CHORD = 0.05  # mm: the glTF's, for a part about 1.5 m long (.claude/rules/cad.md)


@dataclass(frozen=True)
class Hole:
    """A hole: its name, the middle of its floor, the unit vector up its axis, and its radius."""

    name: str
    floor: tuple[float, float, float]
    axis: tuple[float, float, float]
    r: float


@dataclass(frozen=True)
class Inputs:
    """What the block is built from (mm): its outline in plan (x, z), its underside and top, and its holes, the
    tuning pins' first, from the bass ("hole k"), then the plate's fasteners' (by their boss's
    name). Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    outline: tuple[tuple[float, float], ...]
    bottom: float
    top: float
    relief: float  # how much of its top rear edge is planed off, at 45 degrees
    holes: tuple[Hole, ...]

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def x(self) -> tuple[float, float]:
        """Its front and its rear face."""
        return min(x for x, _ in self.outline), max(x for x, _ in self.outline)

    @property
    def z(self) -> tuple[float, float]:
        """Its bass and its treble end."""
        return min(z for _, z in self.outline), max(z for _, z in self.outline)


def inputs(v: dict[str, float]) -> Inputs:
    """The block's inputs at the model's values v; refuses one that leaves a pin too little wood."""
    if wrong := wire_path.pinblock_problems(v):
        raise ValueError("; ".join(wrong))
    at = string_path.frame_at(v)
    _, bottom, top = at.pinblock
    pins = [Hole(f"hole {k}", p.end, p.axis, string_path.TUNING_PIN / 2)
            for k, p in enumerate(wire_path.tuning_pins(v))]  # fmt: skip
    others = [Hole(h.boss, (h.at[0], h.floor, h.at[1]), (0.0, 1.0, 0.0), h.r)
              for h in frame.wood_holes(at) if h.host == NUMBER]  # fmt: skip
    return Inputs(plate.pinblock(at), bottom, top, plate.BLOCK_RELIEF, (*pins, *others))


def solid(i: Inputs) -> Solid:
    face = Face(Wire.make_polygon([Vector(x, i.bottom, z) for x, z in i.outline], close=True))
    whole = Solid.extrude(face, Vector(0, i.top - i.bottom, 0))
    rear, (z0, z1) = i.x[1], i.z
    corner = [Vector(rear, i.top, z0 - PAST), Vector(rear - i.relief, i.top, z0 - PAST)]
    corner.append(Vector(rear, i.top - i.relief, z0 - PAST))
    planed = Solid.extrude(Face(Wire.make_polygon(corner, close=True)), Vector(0, 0, z1 - z0 + 2 * PAST))
    whole = cut(whole, planed, "the pinblock's rear bevel")
    for h in i.holes:
        deep = (i.top - h.floor[1] + PAST) / h.axis[1] + h.r
        tool = Solid.make_cylinder(h.r, deep, Plane(origin=h.floor, z_dir=h.axis))
        whole = cut(whole, tool, f"the pinblock's {h.name}")
    return whole


def feature(f: Face, i: Inputs) -> str:
    """A face's feature: "top", "underside", "front", "rear", "rear bevel" (its planed
    edge), "bass end" (two, as the plate's lip over it bends),
    "treble end", and for each hole "hole k bore" and "hole k floor" (tuning pin k's, 0 the bass string's), or "<boss
    name> bore" and "<boss name> floor" (a plate fastener's)."""
    p = f.center()
    if f.geom_type == GeomType.CYLINDER or (i.bottom + 1e-6 < p.Y < i.top - 1e-6 and abs(f.normal_at(p).Y) > 0.9):

        def off(h: Hole) -> float:
            """How far the face lies from the hole's axis."""
            d = p - Vector(*h.floor)
            return float((d - Vector(*h.axis) * d.dot(Vector(*h.axis))).length)

        return f"{min(i.holes, key=off).name} {'bore' if f.geom_type == GeomType.CYLINDER else 'floor'}"
    n = f.normal_at(p)
    if n.X > 0.5 and n.Y > 0.5:
        return "rear bevel"
    ends = {"top": n.Y, "underside": -n.Y, "front": -n.X, "rear": n.X, "bass end": -n.Z, "treble end": n.Z}
    return max(ends, key=lambda e: ends[e])


def build(v: dict[str, float]) -> list[Body]:
    i = inputs(v)
    return [own(solid(i), lambda f: feature(f, i))]
