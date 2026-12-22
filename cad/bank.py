"""The plate's bank in front of the agraffe as exact curves, shared by whatever must follow it exactly: the plate's
top (#323 casts it) and the understring felt lying over it (#410). In middle C's plane (z = 0), front to rear: the
raised flat under the pin field, the round of its top edge (the counter-bearing, a true circular arc), the bank's
face down to the low level, and the low level towards the agraffe; or the same curve d off it along its normal (the
felt's top, d its thickness). model/'s string_path.Bank gives the numbers; these are its edges."""

import math

from build123d import Edge, Vector

from model import string_path


def edges(b: string_path.Bank, x0: float, x1: float, d: float = 0.0) -> list[Edge]:
    """The plate's top (or the curve d above it, along its normal) from x0 (in front of the round's centre, under
    the pin field) to x1 (behind the face's foot, on the low level): a line, an arc, a line and a line."""
    r = b.radius + d
    s, c = Vector(b.cx, b.cy + r), b.slope
    x_face, y_face = b.cx + r * math.sin(c), b.cy + r * math.cos(c)
    mid = Vector(b.cx + r * math.sin(c / 2), b.cy + r * math.cos(c / 2))
    foot = Vector(x_face + (y_face - b.low - d) / math.tan(c), b.low + d)
    if not x0 < b.cx or not x1 > foot.X:
        raise ValueError("the bank's curve must start in front of its round and end behind its face's foot")
    return [
        Edge.make_line(Vector(x0, b.top + d), s),
        Edge.make_three_point_arc(s, mid, Vector(x_face, y_face)),
        Edge.make_line(Vector(x_face, y_face), foot),
        Edge.make_line(foot, Vector(x1, b.low + d)),
    ]


def counter_bearing(b: string_path.Bank, d: float = 0.0) -> Edge:
    """The counter-bearing alone: the round of the bank's top edge, the arc the string bears on (through the felt),
    or the felt's top over it (d its thickness)."""
    return edges(b, b.cx - 1.0, b.foot + 1.0 + d, d)[1]
