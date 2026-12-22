"""The plate's bank in front of the agraffe as exact curves, shared by whatever must follow it exactly: the plate's
top (#323 casts it) and the understring felt lying over it (#410). In middle C's plane (z = 0), front to rear: the
raised flat under the pin field, the round of its top edge (the counter-bearing, a true circular arc), the bank's
face, the concave fillet at its foot (a true arc) and the low level towards the agraffe: one smooth S; or the same
curve d off it along its normal (the felt's top, d its thickness: the round's radius grows by d, the fillet's
shrinks by d). model/'s string_path.Bank gives the numbers; these are its edges."""

import math

from build123d import Edge, Vector

from model import string_path


def edges(b: string_path.Bank, x0: float, x1: float, d: float = 0.0) -> list[Edge]:
    """The plate's top (or the curve d above it, along its normal) from x0 (in front of the round's centre, under
    the pin field) to x1 (behind the bank's foot, on the low level): a line, an arc (the round), a line (the face),
    an arc (the fillet) and a line. d must be less than the fillet's radius."""
    if not d < b.fillet:
        raise ValueError("the bank's fillet is too tight to offset that far")
    c, r, f = b.slope, b.radius + d, b.fillet - d
    fx, fy = b.fillet_centre
    if not x0 < b.cx or not x1 > fx:
        raise ValueError("the bank's curve must start in front of its round and end behind its foot")
    s = Vector(b.cx, b.cy + r)
    face_top = Vector(b.cx + r * math.sin(c), b.cy + r * math.cos(c))
    face_end = Vector(fx - f * math.sin(c), fy - f * math.cos(c))
    foot = Vector(fx, b.low + d)
    return [
        Edge.make_line(Vector(x0, b.top + d), s),
        Edge.make_three_point_arc(s, Vector(b.cx + r * math.sin(c / 2), b.cy + r * math.cos(c / 2)), face_top),
        Edge.make_line(face_top, face_end),
        Edge.make_three_point_arc(face_end, Vector(fx - f * math.sin(c / 2), fy - f * math.cos(c / 2)), foot),
        Edge.make_line(foot, Vector(x1, b.low + d)),
    ]


def counter_bearing(b: string_path.Bank, d: float = 0.0) -> Edge:
    """The counter-bearing alone: the round of the bank's top edge, the arc the string bears on (through the felt),
    or the felt's top over it (d its thickness)."""
    return edges(b, b.cx - 1.0, b.foot + 1.0, d)[1]


def fillet(b: string_path.Bank, d: float = 0.0) -> Edge:
    """The concave fillet at the bank's foot, or the felt's top over it (d its thickness)."""
    return edges(b, b.cx - 1.0, b.foot + 1.0, d)[3]
