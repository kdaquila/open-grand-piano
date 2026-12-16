"""Cage builders (.claude/rules/model.md's meshing standard): minimal quad cages for the shapes parts are
made of, each with its edges marked for its recipe's modifiers; and the sample cages, which the bake
always bakes (model/bake.py), so the gate's tests and Blender's self-test check a real bevel and a real
subdivision whatever parts have been converted.

- box: a block, 8 corners and 6 quads.
- tube: a ring of quads round an axis with a bore through it: no poles at all.
"""

import math

from model.mesh import Builder, cross3
from model.shapes import Bevel, Mesh, SmoothByAngle, Subdivision, Vec3


def box_builder(lo: Vec3, hi: Vec3) -> tuple[Builder, list[int]]:
    """A block from corner lo to corner hi, square to the axes, as a builder (to mark its edges) and its
    corners: bottom (y = lo) then top, each anticlockwise seen from above from (lo x, lo z)."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    b = Builder()
    c = b.add_all([(x0, y0, z0), (x0, y0, z1), (x1, y0, z1), (x1, y0, z0),
                   (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)])  # fmt: skip
    b.face(c[0], c[3], c[2], c[1])  # bottom, facing down
    b.face(c[4], c[5], c[6], c[7])  # top
    for i in range(4):
        j = (i + 1) % 4
        b.face(c[i], c[j], c[4 + j], c[4 + i])
    return b, c


def tube_builder(
    origin: Vec3, axis: Vec3, e1: Vec3, r_out: float, r_in: float, length: float, steps: int
) -> tuple[Builder, list[list[int]]]:
    """A tube along the unit axis from origin, length long, r_out round with a bore r_in, steps quads
    round, starting from the unit vector e1 (square to the axis): a builder and its four rings, each
    anticlockwise seen from +axis: outer at the start, outer at the end, bore at the start, bore at the end."""
    e2 = cross3(axis, e1)

    def ring(r: float, h: float) -> list[Vec3]:
        out = []
        for k in range(steps):
            a = 2 * math.pi * k / steps
            c, s = r * math.cos(a), r * math.sin(a)
            x, y, z = (origin[i] + h * axis[i] + c * e1[i] + s * e2[i] for i in range(3))
            out.append((x, y, z))
        return out

    b = Builder()
    rings = [b.add_all(ring(r, h)) for r, h in ((r_out, 0.0), (r_out, length), (r_in, 0.0), (r_in, length))]
    o0, o1, i0, i1 = rings
    for k in range(steps):
        n = (k + 1) % steps
        b.face(o0[k], o0[n], o1[n], o1[k])  # outside, facing out
        b.face(i0[k], i1[k], i1[n], i0[n])  # the bore, facing in
        b.face(o0[k], i0[k], i0[n], o0[n])  # the start, facing -axis
        b.face(o1[k], o1[n], i1[n], i1[k])  # the end, facing +axis
    return b, rings


def loop_edges(idx: list[int]) -> list[tuple[int, int]]:
    """A closed loop's edges."""
    return [(idx[k], idx[(k + 1) % len(idx)]) for k in range(len(idx))]


def sample_box() -> Mesh:
    """A block 20 by 6 by 10 mm, its top edges rounded 1.5 mm by a Bevel limited by weight, in 3 segments,
    the rest sharp; its bottom corners a landmark, "bottom". No Subdivision after the Bevel: Blender's Bevel
    gives the edges it makes no crease, so a Subdivision would dome the faces between them (checked in
    Blender 5.3.0, 2026-12-16)."""
    b, c = box_builder((0.0, 0.0, 0.0), (20.0, 6.0, 10.0))
    for e in loop_edges(c[4:]):
        b.bevel(*e)
    b.mark("bottom", c[:4])
    return b.mesh("brass", recipe=(Bevel(1.5, 3),))


def sample_tube() -> Mesh:
    """A tube 12 mm across with a 6 mm bore, 8 mm long, upright: an 8-quad ring made round by a
    Subdivision at level 2, its four rims creased sharp, then Smooth by Angle (shading only, drawn and not
    baked); its bore's top rim a landmark, "bore top". The FEM study's limits hold for it (fem)."""
    b, rings = tube_builder((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 6.0, 3.0, 8.0, 8)
    for r in rings:
        for e in loop_edges(r):
            b.crease(*e)
    b.mark("bore top", rings[3])
    return b.mesh("brass", fem=True, recipe=(Subdivision(2), SmoothByAngle()), smooth=True)


SAMPLES: dict[str, Mesh] = {"box": sample_box(), "tube": sample_tube()}
