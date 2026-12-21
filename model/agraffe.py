"""The agraffe (part 63): a turned brass body, DIAMETER across, its head milled from it, its
collar the whole cylinder below the head, seated on the plate, and its threaded shank below that, screwed
into the plate (the owner's form, 2026-12-15, and the owner's target, 2026-12-16). The CAD pipeline's pilot
(.claude/rules/cad.md).

The head is the body with a notch milled out in front of it and behind it, leaving two flats square to the
string, THICKNESS apart; its sides are the cylinder's own surface, and its top arches over along the
string, its crown HEAD_HIGH above the notches' floors (the collar's top), which lie HOLE_UP below the
holes' centres. Each of its three holes runs on its own axis, sloped in the section and turned in plan as
its string's path sets it (string_path.Geometry.hole_slope, hole_in_plan),
countersunk at 90° on both flats; its bearing edges (where the bore meets each countersink) and its
countersinks' rims (where they meet the flats) are rounded, the edges the owner's target marks, as real
geometry. Every other edge is sharp, as the target's are.

Its solid is built in cad/agraffe.py from these dimensions and the string path's parameters (its holes'
places and axes, its rounds and arch: string_path's agraffe... parameters).
"""

import math
from dataclasses import dataclass

from model.shapes import Vec3

DIAMETER = 14.0  # mm: the turned body, head and collar (the owner's target, 2026-12-16)
THICKNESS = 2.74  # mm: the head's flats apart, along the string (the owner's target)
HEAD_HIGH = 8.0  # mm: the notches' floors to the top's crown (the owner's target)
HOLE_UP = 3.9  # mm: the holes' centres above the notches' floors (the owner's target)
SHANK = 6.35  # mm: the threaded shank, 1/4 in (agraffes are sold as 1/4-36; see string-path.md)
SHANK_DEPTH = 15.0  # mm: the shank's thread in the plate (the owner's target)
AGRAFFE_HOLE = 1.4  # the hole's diameter (design): wide enough for the 1.40 mm cord sold to clean agraffe holes
# (Steve's Piano Service, SH561), so it passes the thickest wire (1.3 mm); the target's 1.25 wouldn't
COUNTERSINK = 2.2  # the countersinks' diameter on both flats, before their rims are rounded, cut at 90° (design)


@dataclass(frozen=True)
class Form:
    """The agraffe's rounds and arch (mm), each a designed parameter (string_path's agraffe... parameters)."""

    bearing: float = 0.3  # each hole's bearing edge, where its bore meets its countersinks, rounded to this
    rim: float = 0.3  # each countersink's rim, where it meets its flat, rounded to this
    rise: float = 0.65  # the arched top's crown above where it meets the flats (the owner's target)


def axis_of(slope: float, plan: float) -> Vec3:
    """A hole's axis (unit, towards the tail): sloped by slope in the section and turned by plan in plan."""
    t = (1.0, math.tan(slope), math.tan(plan))
    n = math.sqrt(sum(c * c for c in t))
    return (t[0] / n, t[1] / n, t[2] / n)
