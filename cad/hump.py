"""The counter-bearing's hump as one exact curve, shared by the counter-bearing's crest (cad/counter_bearing.py,
#409) and the understring felt's underside (#410), so the two touch exactly: one B-spline through model/'s
`hump` (string_path.counter_bearing), in middle C's plane (z = 0), from the hump's front end to its rear, level at
both ends where it meets the plate's top. Its points are close enough that it stands within TOLERANCE of the
cosine everywhere (cad/check.py measures it)."""

from build123d import Edge, Vector, VectorLike

from model import string_path

POINTS = 49  # through the hump, evenly along x, both ends included: within 6e-6 mm of the cosine at its steepest
TOLERANCE = 1e-3  # mm: the most the spline may stand off the hump's cosine (#321's decision 13)


def points(cb: string_path.CounterBearing) -> list[Vector]:
    """The points the spline passes through, front to rear, in middle C's plane."""
    x0 = cb.x - cb.width / 2
    xs = [x0 + cb.width * i / (POINTS - 1) for i in range(POINTS)]
    return [Vector(x, cb.y(x), 0.0) for x in xs]


def spline(cb: string_path.CounterBearing) -> Edge:
    """A hump, one B-spline through its points, level at both ends (see the module's docstring). Its parameter is
    x itself, so it's a cubic in x between its points and its end tangents are exactly level: with build123d's
    defaults (chord-length parameters, tangents scaled) it stood 0.08 mm off the cosine at its steepest."""
    pts = points(cb)
    level = Vector(1, 0, 0)
    through: list[VectorLike] = list(pts)
    return Edge.make_spline(through, tangents=[level, level], parameters=[p.X for p in pts], scale=False)


def hump_spline(v: dict[str, float]) -> Edge:
    """The counter-bearing's hump at the string path's parameters v (string_path.counter_bearing)."""
    return spline(string_path.counter_bearing(v))
