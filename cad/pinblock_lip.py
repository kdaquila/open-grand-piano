"""The plate's pinblock lip (#466): the rib under the web whose front face the pinblock's rear presses on. Built and
rounded by itself, on a sliver of the web, then joined to the finished casting (cad/plate.py), so its rounds don't
depend on the casting's own, nor they on it. Its numbers are model/plate.py's (block_lip)."""

from itertools import pairwise

from build123d import Edge, Face, Plane, Solid, Vector, Wire

from cad import rounds
from model import plate
from model.shapes import Point

SKIN = 3.0  # mm: how thick a piece of the web it's rounded on, inside the web's own iron
BESIDE = 0.5  # mm: how far that reaches past the root's round


def prism(section: list[Point], z0: float, z1: float) -> Solid:
    """A side view, extruded from one end to the other."""
    edges = [Edge.make_line((*a, z0), (*b, z0)) for a, b in pairwise([*section, section[0]])]
    return Solid.extrude(Face(Wire(edges)), Vector(0, 0, z1 - z0))


def solid(at: plate.FrameAt) -> Solid:
    """The lip with its rounds, and the skin of the web it stands on. Its ends slope in at 45 degrees to the tip."""
    section = list(plate.block_lip(at))
    (x, y), (_, tip), _, (x1, _) = section
    z0, z1 = plate.BLOCK_LIP_Z
    whole = prism([(x, y + 1), *section[1:3], (x1, y), (x1, y + 1)], z0, z1)
    deep = y - tip
    for end, way in ((z0, 1), (z1, -1)):  # what the ends' slope takes away, in the side view across the lip
        corner = [(end, y), (end + way * deep, tip), (end + way * deep, tip - 9), (end - way * 9, tip - 9),
                  (end - way * 9, y)]  # fmt: skip
        flat = Face(Wire([Edge.make_line((x - 9, b, a), (x - 9, d, c))
                          for (a, b), (c, d) in pairwise([*corner, corner[0]])]))  # fmt: skip
        whole = one(whole - Solid.extrude(flat, Vector(x1 - x + 18, 0, 0)), "its sloping ends")
    beside = plate.BLOCK_LIP_ROOT + BESIDE
    web = Solid.make_box(x1 - x + 2 * beside, SKIN, z1 - z0 + 2 * beside, Plane((x - beside, y, z0 - beside)))
    whole = one(whole + web, "the web over it")
    for root in (False, True):  # its own edges first, so the root's round runs round smooth corners
        chosen = [f.edge for f in rounds.folds(whole) if f.root == root and f.at[1] < y + 1e-6
                  and (root or f.at[1] < y - 1e-3)]  # fmt: skip
        whole = one(whole.fillet(plate.BLOCK_LIP_ROOT if root else plate.BLOCK_LIP_ROUND, chosen), "its rounds")
    return whole


def one(shape: object, what: str) -> Solid:
    solids = shape.solids()  # type: ignore[attr-defined]  # a Solid's or a ShapeList's, as build123d's booleans give
    if len(solids) != 1 or not solids[0].is_valid:
        raise ValueError(f"the pinblock lip: {len(solids)} solids after {what}, not one sound one")
    whole: Solid = solids[0]
    return whole
