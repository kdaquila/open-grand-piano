"""The counter-bearing (part 73B) as a CAD solid: a raised ridge of the plate's casting between the tuning pins and
the agraffe, which the string bears on through the understring felt. Its crest is the hump (cad/hump.py's spline
through model/'s cosine, shared with the felt's underside so the two touch exactly), RIDGE wide at the plate's
top; below the plate's top it has a root COUNTER_BEARING_ROOT deep, the hump's width, so its outline closes with
square corners instead of the hump's two knife edges. The outline, in middle C's plane, is extruded across the
slice (three notes). Every edge is sharp. Axes and units are the model's (mm, x towards the tail, y up, z across
towards the treble), in place in the piano."""

from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Edge, Face, GeomType, Location, Solid, Vector, Wire

from cad import hump
from model import string_path
from model.placement import SLICE

NUMBER, NAME = "73B", "Counter-bearing"


@dataclass(frozen=True)
class Inputs:
    """Everything the solid is built from (mm): the hump's place, width and height, the plate's top, the root's
    depth and the slice's band across. Its hash is the artifacts' staleness key (cad/artifacts.py)."""

    x: float  # the crest's place along the string
    width: float  # the hump's width at the plate's top
    height: float  # the crest above the plate's top
    plate_y: float
    root: float
    across: tuple[float, float]  # bass end, treble end (z)
    points: int = hump.POINTS

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}

    @property
    def hump(self) -> string_path.CounterBearing:
        return string_path.CounterBearing(self.x, self.width, self.height)

    @property
    def front(self) -> float:
        return self.x - self.width / 2

    @property
    def rear(self) -> float:
        return self.x + self.width / 2


def inputs(v: dict[str, float]) -> Inputs:
    """The counter-bearing's inputs at the string path's parameters v."""
    cb = string_path.counter_bearing(v)
    return Inputs(cb.x, cb.width, cb.height, string_path.PLATE_Y, string_path.COUNTER_BEARING_ROOT, SLICE)


def solid(i: Inputs) -> Solid:
    """The counter-bearing, one solid (see the module's docstring): the hump's spline, closed below by the root's
    three sides, extruded from the slice's bass end to its treble end."""
    if i.height <= 0:
        raise ValueError("the counter-bearing's crest must stand above the plate's top")
    z0, z1 = i.across
    crest = hump.spline(i.hump)  # in middle C's plane, z = 0, front to rear
    low = i.plate_y - i.root
    a, b = crest.start_point(), crest.end_point()  # the crest's ends, on the plate's top: the root's corners
    corners = [b, Vector(b.X, low), Vector(a.X, low), a]
    edges = [crest, *(Edge.make_line(p, q) for p, q in pairwise(corners))]
    profile = Face(Wire(edges)).moved(Location((0, 0, z0)))
    body = Solid.extrude(profile, Vector(0, 0, z1 - z0))
    if not body.is_valid:
        raise ValueError("the counter-bearing's solid isn't valid")
    return body


def feature(f: Face, i: Inputs) -> str:
    """A face's feature: "crest" (the hump), "root front|rear" (the root's sides, square to the string), "root
    bottom", "bass end" and "treble end" (the slice's ends)."""
    if f.geom_type != GeomType.PLANE:
        return "crest"
    p, n = f.center(), f.normal_at(f.center())
    if abs(n.Z) > 0.99:
        return "bass end" if sum(i.across) / 2 > p.Z else "treble end"
    if abs(n.Y) > 0.99:
        return "root bottom"
    return "root front" if i.x > p.X else "root rear"
