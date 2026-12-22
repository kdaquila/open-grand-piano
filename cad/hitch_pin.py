"""The hitch pins (part 77) as CAD solids: one plain upright steel pin per string of middle C, bass first, each
standing on its string's line behind the bridge, the outer two HITCH_STAGGER nearer the bridge than the middle
one (model/string_path.py's hitch_pins). Each is a cylinder HITCH_PIN across, HITCH_PIN_UP above the plate's top
and HITCH_PIN_DEPTH into it; its end flat and sharp, its top a flat striking face with its edge rounded
HITCH_PIN_ROUND (a conventional hitch pin leans back, but no source gives the angle). Its side is two faces, split
where it leaves the plate, so the FEM study tells the free length the eye wraps from the held length the plate
grips. Axes and units are the model's (mm, x towards the tail, y up, z across towards the treble), in place in the
piano.

Each pin is its own solid, built from its own numbers (cad/solids.py's own): its place differs from the others'."""

from dataclasses import asdict, dataclass

from build123d import Face, GeomType, Plane, Shape, Solid
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse

from model import string_path

NUMBER, NAME = "77", "Hitch pin"


@dataclass(frozen=True)
class Inputs:
    """Everything the pins are built from (mm): each pin's axis in plan (x, z), bass first, the plate's top under
    them, and their size. Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    axes: tuple[tuple[float, float], ...]
    plate_y: float
    diameter: float = string_path.HITCH_PIN
    up: float = string_path.HITCH_PIN_UP
    depth: float = string_path.HITCH_PIN_DEPTH
    round: float = string_path.HITCH_PIN_ROUND

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    """The hitch pins' inputs at the string path's parameters v."""
    pins = string_path.hitch_pins(v)
    if len({p.plate for p in pins}) != 1:
        raise ValueError("the hitch pins don't stand on one level plate")
    return Inputs(tuple((p.x, p.z) for p in pins), pins[0].plate)


def solid(i: Inputs, k: int) -> Solid:
    """Pin k (0 the bass string's): its held length and its free length, fused so the side keeps its split at
    the plate's top."""
    x, z = i.axes[k]
    up = Plane(origin=(x, i.plate_y, z), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    held = Solid.make_cylinder(i.diameter / 2, i.depth, up.offset(-i.depth))
    free = Solid.make_cylinder(i.diameter / 2, i.up, up)
    rim = [e for e in free.edges() if i.plate_y + i.up / 2 < e.center().Y]
    free = free.fillet(i.round, rim)
    # OpenCascade's own fuse, without build123d's clean (ShapeUpgrade_UnifySameDomain), which would merge the two
    # sides into one face.
    fused = BRepAlgoAPI_Fuse(held.wrapped, free.wrapped)
    fused.Build()
    if not fused.IsDone():
        raise ValueError(f"hitch pin {k}: its fuse failed")
    solids = Shape.cast(fused.Shape()).solids()
    if len(solids) != 1:
        raise ValueError(f"hitch pin {k} is {len(solids)} solids, not 1")
    return solids[0]


def solids(i: Inputs) -> list[Solid]:
    return [solid(i, k) for k in range(len(i.axes))]


def feature(f: Face, i: Inputs) -> str:
    """A face's feature: "side, free" (above the plate's top, where the eye wraps it), "side, held" (in the
    plate), "top" (the flat striking face), "top round" (its edge's round) and "end"."""
    p = f.center()
    if f.geom_type == GeomType.TORUS:
        return "top round"
    if f.geom_type == GeomType.CYLINDER:
        return "side, free" if i.plate_y < p.Y else "side, held"
    return "top" if i.plate_y < p.Y else "end"
