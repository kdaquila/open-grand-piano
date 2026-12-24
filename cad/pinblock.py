"""The pinblock (part 71) as one CAD solid: the outline and the heights model/ fits it to (string_path.frame_at,
plate.pinblock), across the whole plate, bored for middle C's three tuning pins. Its seven plies are data
(string_path.PLIES), which its dressing draws, never faces. Each hole is blind, the pin's own diameter on the pin's
own axis, its flat floor where the pin ends. Every edge is sharp. Axes and units are the model's (mm, x towards the
tail, y up, z across towards the treble), in its place in the piano.

The other notes' pins come with the whole keyboard (#65), and the plate's screws' holes with its bolts (#449)."""

from dataclasses import asdict, dataclass

from build123d import Face, GeomType, Plane, Solid, Vector, Wire

from cad.solids import Body, own
from cad.tuning_pin import PAST, cut
from model import plate, string_path, wire_path

NUMBER, NAME = "71", "Pinblock"
CHORD = 0.05  # mm: the glTF's, for a part about 1.5 m long (.claude/rules/cad.md)


@dataclass(frozen=True)
class Hole:
    """A tuning pin's hole: the middle of its floor, and the unit vector up its axis."""

    floor: tuple[float, float, float]
    axis: tuple[float, float, float]


@dataclass(frozen=True)
class Inputs:
    """What the block is built from (mm): its outline in plan (x, z), its underside and top, its holes, bass first, and
    their radius. Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    outline: tuple[tuple[float, float], ...]
    bottom: float
    top: float
    holes: tuple[Hole, ...]
    r: float = string_path.TUNING_PIN / 2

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
    return Inputs(plate.pinblock(at), bottom, top, tuple(Hole(p.end, p.axis) for p in wire_path.tuning_pins(v)))


def solid(i: Inputs) -> Solid:
    face = Face(Wire.make_polygon([Vector(x, i.bottom, z) for x, z in i.outline], close=True))
    whole = Solid.extrude(face, Vector(0, i.top - i.bottom, 0))
    for k, h in enumerate(i.holes):
        deep = (i.top - h.floor[1] + PAST) / h.axis[1] + i.r
        tool = Solid.make_cylinder(i.r, deep, Plane(origin=h.floor, z_dir=h.axis))
        whole = cut(whole, tool, f"the pinblock's hole {k}")
    return whole


def feature(f: Face, i: Inputs) -> str:
    """A face's feature: "top", "underside", "front", "rear", "bass end" (two, as the plate's lip over it bends),
    "treble end", and for hole k (0 the bass
    string's) "hole k bore" and "hole k floor"."""
    p = f.center()
    if f.geom_type == GeomType.CYLINDER or (i.bottom + 1e-6 < p.Y < i.top - 1e-6 and abs(f.normal_at(p).Y) > 0.9):

        def off(k: int) -> float:
            """How far the face lies from hole k's axis."""
            h = i.holes[k]
            d = p - Vector(*h.floor)
            return float((d - Vector(*h.axis) * d.dot(Vector(*h.axis))).length)

        k = min(range(len(i.holes)), key=off)
        return f"hole {k} {'bore' if f.geom_type == GeomType.CYLINDER else 'floor'}"
    n = f.normal_at(p)
    ends = {"top": n.Y, "underside": -n.Y, "front": -n.X, "rear": n.X, "bass end": -n.Z, "treble end": n.Z}
    return max(ends, key=lambda e: ends[e])


def build(v: dict[str, float]) -> list[Body]:
    i = inputs(v)
    return [own(solid(i), lambda f: feature(f, i))]
