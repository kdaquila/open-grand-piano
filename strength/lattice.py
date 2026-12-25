"""Flat iron as a net of beams: the web and the hitch plate, for the frame they join (strength/beams.py).

A net of equal triangles of beams, all alike, stretches, shears and bends as a plate does, the same every way. Each
beam's stiffness follows from the plate's (stated in `strip`); each triangle gives half of it to each of its sides, so
an edge comes out right too. The equivalence of such a net and a plate is A. Hrennikoff's framework method (Journal of
Applied Mechanics 8, 1941); the sums here are worked out afresh and tested on a plate with a known answer.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from strength.beams import Array, Frame, Held, Stiff

Triangle = tuple[tuple[int, int], ...]  # a triangle's corners, each a row and a place in it


def strip(thick: float, side: float, e: float, nu: float) -> Stiff:
    """One full beam of the net, `side` long, for a plate `thick`. The three ways the beams run, d = side·√3/2 apart,
    give a stretch stiffness (9/8 + 3g/8)·EA/d and a Poisson's ratio (1 - g)/(3 + g), g being 12EI/(EA·side²) for the
    beams' bending in the plate's plane, and the same in bending with g their twist over their bending."""
    d, g = side * math.sqrt(3) / 2, (1 - 3 * nu) / (1 + nu)
    share = d / ((1 - nu**2) * (9 / 8 + 3 * g / 8))
    stretch, bend = e * thick * share, e * thick**3 / 12 * share
    return Stiff(stretch, bend, g * stretch * side**2 / 12, g * bend)


@dataclass(frozen=True)
class Net:
    """A plate's net in a frame: its joints in plan and its triangles, as joint numbers."""

    places: dict[int, tuple[float, float]]
    triangles: Array
    side: float  # its beams' length, mm

    @cached_property
    def corners(self) -> Array:
        """Each triangle's corners in plan."""
        return np.array([[self.places[int(n)] for n in t] for t in self.triangles])

    def at(self, x: float, z: float) -> Held:
        """The place at (x, z), shared between its triangle's corners; off the net, the nearest place on it."""
        p = self.corners
        a, b, c = p[:, 0], p[:, 1], p[:, 2]
        size = _turn(b - a, c - a)
        q = np.array([x, z])
        w = np.stack([_turn(b - q, c - q), _turn(c - q, a - q), _turn(a - q, b - q)], axis=1) / size[:, None]
        w = np.clip(w, 0.0, None)
        w /= w.sum(axis=1)[:, None]
        best = int(np.argmin(np.linalg.norm(np.einsum("ni,nij->nj", w, p) - q, axis=1)))
        return [(int(n), float(s)) for n, s in zip(self.triangles[best], w[best], strict=True) if s > 1e-9]

    def on(self, x: float, z: float) -> Held:
        """The same for something that must stand on the iron: an error if it's further off than a beam is long."""
        to = self.at(x, z)
        if (miss := self.miss(to, x, z)) > self.side:
            raise ValueError(f"nothing to hold on to at x = {x:.0f}, z = {z:.0f}: the flat iron is {miss:.0f} mm away")
        return to

    def miss(self, to: Held, x: float, z: float) -> float:
        """How far a place on the net is from (x, z), mm."""
        px, pz = (sum(w * self.places[q][k] for q, w in to) for k in (0, 1))
        return math.hypot(px - x, pz - z)


def _turn(a: Array, b: Array) -> Array:
    out: Array = a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
    return out


def net(
    frame: Frame,
    box: tuple[float, float, float, float],
    side: float,
    iron: Callable[[float, float], tuple[float, float] | None],
    e: float,
    nu: float,
) -> Net:
    """Lays a net over a box in plan, (x0, x1, z0, z1), where there's iron: `iron` gives the plate's middle height and
    thickness at a point, or None. Pieces that hang by themselves are left out."""
    x0, x1, z0, z1 = box
    d = side * math.sqrt(3) / 2
    rows, cols = math.ceil((x1 - x0) / d) + 1, math.ceil((z1 - z0) / side) + 2

    def place(r: int, c: int) -> tuple[float, float]:
        return x0 + r * d, z0 + (c - 0.5 * (r % 2)) * side

    kept: list[Triangle] = []
    for r in range(rows):
        for c in range(cols):
            k = r % 2
            both: tuple[Triangle, ...] = (
                ((r, c), (r, c + 1), (r + 1, c + 1 - k)),
                ((r, c), (r + 1, c - k), (r + 1, c + 1 - k)),
            )
            for t in both:
                if iron(*np.mean([place(*q) for q in t], axis=0)) is not None:
                    kept.append(t)
    kept = _largest(kept)
    number: dict[tuple[int, int], int] = {}
    half: dict[tuple[int, int], list[float]] = {}
    for t in kept:
        middle = iron(*np.mean([place(*q) for q in t], axis=0))
        assert middle is not None
        for q in t:
            if q not in number:
                x, z = place(*q)
                number[q] = frame.joint((x, (iron(x, z) or middle)[0], z))
        for a, b in ((0, 1), (1, 2), (0, 2)):
            i, j = sorted((number[t[a]], number[t[b]]))
            half.setdefault((i, j), []).append(middle[1])
    for (i, j), thick in half.items():
        s = [strip(t, side, e, nu) for t in thick]
        frame.beam(
            i,
            j,
            Stiff(*(sum(q) / 2 for q in zip(*((p.stretch, p.vertical, p.sideways, p.twist) for p in s), strict=True))),
        )
    return Net({n: place(*q) for q, n in number.items()}, np.array([[number[q] for q in t] for t in kept]), side)


def _largest(triangles: list[Triangle]) -> list[Triangle]:
    """The largest set of triangles joined corner to corner."""
    root: dict[tuple[int, int], tuple[int, int]] = {}

    def find(q: tuple[int, int]) -> tuple[int, int]:
        while root.setdefault(q, q) != q:
            q = root[q]
        return q

    for t in triangles:
        for q in t[1:]:
            root[find(q)] = find(t[0])
    count: dict[tuple[int, int], int] = {}
    for t in triangles:
        count[find(t[0])] = count.get(find(t[0]), 0) + 1
    best = max(count, key=lambda q: count[q])
    return [t for t in triangles if find(t[0]) == best]
