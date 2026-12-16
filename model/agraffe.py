"""The agraffe (part 63) as one mesh: a turned brass body, DIAMETER across, its head milled from it, its
collar the whole cylinder below the head, seated on the plate, and its threaded shank below that, screwed
into the plate (the owner's form, 2026-12-15, and the owner's target, 2026-12-16). The pilot of the
meshing standard (.claude/rules/model.md) and its bar for finish.

The head is the body with a notch milled out in front of it and behind it, leaving two flats square to the
string, THICKNESS apart; its sides are the cylinder's own surface, and its top arches over along the
string, its crown HEAD_HIGH above the notches' floors (the collar's top), which lie HOLE_UP below the
holes' centres. Each of its three holes runs on its own axis, sloped in the section and turned in plan as
its string's path sets it (string_path.Geometry.hole_slope, hole_in_plan), HOLE_STEPS facets round,
countersunk at 90° on both flats; its bearing edges (where the bore meets each countersink) and its
countersinks' rims (where they meet the flats) are rounded, the edges the owner's target marks, as real
geometry. Every other edge is sharp, as the target's are.

Laid out as the target is, in quads: each hole's rings; on each flat a cell round each hole and a
frame of quads out to the flat's edges; the top in strips along the arch; the cylinder's sides in a grid;
each floor in rings from the flat's foot out to the collar's rim; the collar, the shank and its end as
rings. The FEM study meshes the whole piece (#85), so no face is longer than FACET_RATIO times its width
(its triangles keep mesh_check.FEM_MIN_ANGLE); triangles only where a coarse ring meets a fine one (the
head's sides above the collar, the collar's seat round the shank) and where each floor pinches out.

Landmarks: for hole k (0 the bass string's, 2 the treble's), "k bore front" and "k bore rear", the bore's
end rings, where its bearing edges' rounds begin; "k edge front" and "k edge rear", each bearing round's
profile from the bore to the countersink, on the bearing side; "k rim front" and "k rim rear", each
countersink's rim round's profile on the bearing side; "k mouth front" and "k mouth rear", the
countersinks' rims on the flats; "k bearing", the bore's top line from front to rear, where its string
bears (its bottom line, if the string turns up there); "sides", the flats' edges up the cylinder; "seat",
the collar's rim on the plate; and "shank end", the shank's end in the plate.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

from model.mesh import Builder, arc_steps, cross3, improved, unit, zipped
from model.shapes import Mesh, Point, Vec3, loop_area

DIAMETER = 14.0  # mm: the turned body, head and collar (the owner's target, 2026-12-16)
THICKNESS = 2.74  # mm: the head's flats apart, along the string (the owner's target)
HEAD_HIGH = 8.0  # mm: the notches' floors to the top's crown (the owner's target)
HOLE_UP = 3.9  # mm: the holes' centres above the notches' floors (the owner's target)
SHANK = 6.35  # mm: the threaded shank, 1/4 in (agraffes are sold as 1/4-36; see string-path.md)
SHANK_DEPTH = 15.0  # mm: the shank's thread in the plate (the owner's target)
AGRAFFE_HOLE = 1.4  # the hole's diameter (design): wide enough for the 1.40 mm cord sold to clean agraffe holes
# (Steve's Piano Service, SH561), so it passes the thickest wire (1.3 mm); the target's 1.25 wouldn't
COUNTERSINK = 2.2  # the countersinks' diameter on both flats, before their rims are rounded, cut at 90° (design)
HOLE_STEPS = 16  # facets round each bore and countersink (design: see string-path.md)
SHANK_STEPS = 16  # facets round the shank (design)
FACET_RATIO = 3.5  # a face at most this long for its width: its triangles over 15° (design)
CELL_TALL = 1.2  # each hole's cell on the flats this much taller than it's wide: room for a steep hole's mouth (design)
LAYER = 1.25  # mm: each flat's frame in layers at most this far apart (design)
FLOOR_RING = 2.0  # mm: each floor's rings at most this far apart: more would split its pinched corners into slivers
UP: Vec3 = (0.0, 1.0, 0.0)


def axis_of(slope: float, plan: float) -> Vec3:
    """A hole's axis (unit, towards the tail): sloped by slope in the section and turned by plan in plan."""
    return unit((1.0, math.tan(slope), math.tan(plan)))


def frame(t: Vec3) -> tuple[Vec3, Vec3]:
    """A hole's ring axes: up, square to its axis t, and across, so its rings run anticlockwise seen
    from +t, starting at the top."""
    d = sum(a * b for a, b in zip(UP, t, strict=True))
    e_up = unit(tuple(u - d * c for u, c in zip(UP, t, strict=True)))
    return e_up, cross3(t, e_up)


def along(p: Vec3, d: Vec3, s: float) -> Vec3:
    return (p[0] + s * d[0], p[1] + s * d[1], p[2] + s * d[2])


def rect_points(z0: float, y0: float, z1: float, y1: float, nz: int, ny: int) -> list[Point]:
    """A rectangle's points in a face's (z, y), anticlockwise from its top-left corner: down its left side
    (ny steps), along its bottom (nz), up its right side and back along its top."""
    top = [(z0 + (z1 - z0) * i / nz, y1) for i in range(nz, 0, -1)]
    left = [(z0, y1 - (y1 - y0) * i / ny) for i in range(ny)]
    bottom = [(z0 + (z1 - z0) * i / nz, y0) for i in range(nz)]
    right = [(z1, y0 + (y1 - y0) * i / ny) for i in range(ny)]
    return left + bottom + right + top


def cell_points(zc: float, yc: float, h: float, hv: float, n: int) -> list[Point]:
    """A hole's cell's points round it at (zc, yc), h each way across and hv up and down, n steps a side:
    anticlockwise from the middle of its top, as the hole's rim starts."""
    pts = rect_points(zc - h, yc - hv, zc + h, yc + hv, n, n)
    # rect_points starts at the top-left corner; the top's middle is n / 2 steps back from it.
    k = len(pts) - n // 2
    return pts[k:] + pts[:k]


def lerp(p: Point, q: Point, t: float) -> Point:
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def levels(a: float, b: float, n: int) -> list[float]:
    """n steps from a to b, both ends exact."""
    return [a, *(a + (b - a) * i / n for i in range(1, n)), b]


@dataclass(frozen=True)
class Form:
    """The agraffe's rounds and arch (mm), each a designed parameter (string_path's agraffe... sliders)."""

    bearing: float = 0.3  # each hole's bearing edge, where its bore meets its countersinks, rounded to this
    rim: float = 0.3  # each countersink's rim, where it meets its flat, rounded to this
    rise: float = 0.65  # the arched top's crown above where it meets the flats (the owner's target)


# validate and the overlap check build it at every parameter's ends, most leaving it as it is; bounded, so
# a session in Blender dragging a slider doesn't keep every body it drew.
@lru_cache(maxsize=128)
def body(
    x: float,
    plate_y: float,
    hole_y: float,
    slope: float,
    holes: Sequence[tuple[float, float]],
    top: bool = True,
    form: Form = Form(),
    steps: int = HOLE_STEPS,
) -> Mesh:
    """The agraffe, one turned piece: a cylinder DIAMETER across, its axis upright through (x, middle C's
    plane), standing on the plate at plate_y with its SHANK screwed SHANK_DEPTH into it. Its head is milled
    from it: two flats, square to the string, THICKNESS apart, cut down to the notches' floors HOLE_UP below
    the holes' centres (hole_y), so its sides are the cylinder's own surface; below the floors it's the
    whole cylinder, the collar. Its top is a cylinder's arc across the keyboard, its crown HEAD_HIGH above
    the floors and form.rise above the flats' tops. Each hole is given as its place across at x and its
    axis's angle in plan (radians), all sloping by slope in the section; top: whether the wires bear on
    their holes' tops (they turn down there), or their bottoms. Each hole's bearing edges are rounded to
    form.bearing and its countersinks' rims to form.rim; steps: facets round each hole (a multiple of 8)."""
    if steps % 8:
        raise ValueError(
            "the agraffe's holes need a multiple of 8 facets: each hole's cell has 4 sides, and its "
            "rim starts at the middle of the cell's top"
        )
    if form.rise <= 0:
        raise ValueError("the agraffe's top needs an arch: its rise must be over 0")
    zs = [z for z, _ in holes]
    if len(zs) < 2 or any(abs((q - p) - (zs[1] - zs[0])) > 1e-9 for p, q in pairwise(zs)):
        raise ValueError("the agraffe's holes must be evenly spaced: each flat's cells are one width")
    b = Builder()
    rc, rs, h = DIAMETER / 2, SHANK / 2, THICKNESS / 2
    n = steps // 4  # points along each side of a hole's cell
    m = n * len(zs)  # steps along the flats' tops and feet: the cells' tops and bottoms
    bottom = hole_y - HOLE_UP  # the notches' floors, the collar's top
    crest = bottom + HEAD_HIGH
    big = (h * h + form.rise**2) / (2 * form.rise)  # the arch's radius: its crown form.rise above the flats' tops
    axis_y = crest - big  # the arch's axis, across the keyboard at x

    def at(xx: float, y: float, z: float) -> int:
        """A vertex at xx along from the agraffe's axis."""
        return b.at((x + xx, y, z))

    def on_cyl(xx: float) -> float:
        """How far across the cylinder's surface stands, xx along from its axis."""
        return math.sqrt(max(0.0, rc * rc - xx * xx))

    def arch(xx: float) -> float:
        return axis_y + math.sqrt(big * big - xx * xx)

    zc = on_cyl(h)  # the flats' edges, across

    # ---- The holes ----
    mouths = [hole(b, k, (x, hole_y, z), axis_of(slope, plan), x - h, x + h, form, top, steps)
              for k, (z, plan) in enumerate(holes)]  # fmt: skip

    # ---- The top: strips along the string, the arch's facets evenly spaced along it (so the sides' columns
    # under them are too), as many as a round of its turn gets (mesh.arc_steps); across, at the flats' tops'
    # points, out to the cylinder.
    n_arch = arc_steps(2 * math.asin(h / big))
    xs = levels(-h, h, n_arch)
    ss = levels(-1.0, 1.0, m)  # fractions of the way across, -1 the bass side
    tops = [[at(xx, arch(xx), s * on_cyl(xx)) for s in ss] for xx in xs]
    for i in range(n_arch):
        for j in range(m):
            xm = (xs[i] + xs[i + 1]) / 2
            b.quad_out((tops[i][j], tops[i + 1][j], tops[i + 1][j + 1], tops[i][j + 1]), (xm, arch(xm) - axis_y, 0.0))

    # ---- The cylinder's sides beside the head (zs = 1 the treble's): a grid under the arch's facets, its rows
    # the flats' edges' points; its lowest row in triangles down to the flats' feet and the middle, so the
    # collar below keeps few points round.
    grids: dict[float, list[list[int]]] = {}
    for side in (-1.0, 1.0):

        def cyl(xx: float, y: float, side: float = side) -> int:
            return at(xx, y, side * on_cyl(xx))

        # The lowest row's points only at the flats' edges: the triangles below the grid reach down from it.
        grid = [[cyl(xx, y) if k or i in (0, n_arch) else -1 for k, y in enumerate(levels(bottom, arch(xx), n))]
                for i, xx in enumerate(xs)]  # fmt: skip
        grids[side] = grid
        for i in range(n_arch):
            xm = (xs[i] + xs[i + 1]) / 2
            for k in range(1, n):
                quad = (grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1])
                b.quad_out(quad, (xm, 0.0, side * on_cyl(xm)))
        foot = [grid[-1][0], cyl(0.0, bottom), grid[0][0]]  # along the floors' line, from the rear
        above = [grid[i][1] for i in range(n_arch, -1, -1)]  # the grid's lowest row, from the rear
        uv: dict[int, Point] = {i: (b.verts[i][0] - x, b.verts[i][1]) for i in [*foot, *above]}
        for t in improved(uv, zipped(uv, foot, above, closed=False)):
            xm = sum(b.verts[i][0] for i in t) / 3 - x
            b.face_out(t, (xm, 0.0, side * on_cyl(xm)))

    # ---- The flats: each its outline (from its top-left corner, anticlockwise in (z, y)), a cell round each
    # hole (CELL_TALL times taller than wide) joined to its mouth, and a frame of quads in layers from the
    # cells out to the outline.
    hh = (zs[1] - zs[0]) / 2  # each cell's half width
    hv = CELL_TALL * hh  # and half height
    sides: list[int] = []
    feet: list[list[int]] = []
    for col, xf, sign, k_m in ((0, -h, -1.0, 0), (n_arch, h, 1.0, 1)):
        lo, hi = grids[-1.0][col], grids[1.0][col]
        left = [lo[k] for k in range(n, 0, -1)]
        foot_row = [at(xf, bottom, s * zc) for s in ss[:-1]]
        right = [hi[k] for k in range(n)]
        top_row = [tops[col][j] for j in range(m, 0, -1)]
        outline = left + foot_row + right + top_row
        sides += left + right
        feet.append([*foot_row, hi[0]])
        yc = hole_y + xf * math.tan(slope)  # the holes' centres on this flat (their axes slope)
        uv = {i: (b.verts[i][2], b.verts[i][1]) for i in outline}

        def on_flat(p: Point, xf: float = xf, uv: dict[int, Point] = uv) -> int:
            i = at(xf, p[1], p[0])
            uv[i] = p
            return i

        for z, mo in zip(zs, mouths, strict=True):
            for i in mo[k_m]:
                uv[i] = (b.verts[i][2], b.verts[i][1])
            rim = ccw(uv, mo[k_m])
            cell = [on_flat(p) for p in cell_points(z, yc, hh, hv, n)]
            for j in range(steps):
                j2 = (j + 1) % steps
                b.quad_out((rim[j], rim[j2], cell[j2], cell[j]), (sign, 0.0, 0.0))
        block = [on_flat(p) for p in rect_points(zs[0] - hh, yc - hv, zs[-1] + hh, yc + hv, m, n)]
        reach = max(yc - hv - bottom, arch(h) - yc - hv, zc - zs[-1] - hh, zs[0] - hh + zc)
        n_layer = max(1, math.ceil(reach / LAYER))
        loops = [block]
        for k in range(1, n_layer):
            loops.append([on_flat(lerp(uv[p], uv[q], k / n_layer)) for p, q in zip(block, outline, strict=True)])
        loops.append(outline)
        for inner, outer in pairwise(loops):
            for j in range(len(inner)):
                j2 = (j + 1) % len(inner)
                b.quad_out((inner[j], inner[j2], outer[j2], outer[j]), (sign, 0.0, 0.0))

    # ---- The floors, each between its flat's foot and the collar's rim, in rings: quads, but for a triangle
    # at each end of each ring, where the floor pinches out.
    b0 = math.asin(h / rc)
    arcs: list[list[int]] = []
    for chord, sign in zip(feet, (-1.0, 1.0), strict=True):
        betas = levels(b0, math.pi - b0, m)
        arc = [chord[0], *(at(sign * rc * math.sin(be), bottom, -rc * math.cos(be)) for be in betas[1:-1]), chord[-1]]
        arcs.append(arc)
        uv = {i: (b.verts[i][0] - x, b.verts[i][2]) for i in [*chord, *arc]}
        n_ring = max(1, math.ceil((rc - h) / FLOOR_RING))
        rows = [chord]
        for k in range(1, n_ring):
            rows.append([at(*lift(lerp(uv[p], uv[q], k / n_ring), bottom)) for p, q in zip(chord, arc, strict=True)])
        rows.append(arc)
        for inner, outer in pairwise(rows):
            for j in range(m):
                b.quad_out((inner[j], inner[j + 1], outer[j + 1], outer[j]), UP)

    # ---- The collar's side, from the plate up to the floors, round through the floors' rims and the middle of
    # each side; its rings at most FACET_RATIO times its narrowest face's width apart.
    ring_top = [*arcs[0], at(0.0, bottom, rc), *arcs[1][::-1], at(0.0, bottom, -rc)]
    ring_top = [i for k, i in enumerate(ring_top) if i != ring_top[k - 1]]
    ring_xz = [(b.verts[i][0] - x, b.verts[i][2]) for i in ring_top]
    n_c = len(ring_xz)
    narrow = min(math.dist(ring_xz[i], ring_xz[(i + 1) % n_c]) for i in range(n_c))
    collar_levels = levels(plate_y, bottom, max(1, math.ceil((bottom - plate_y) / (FACET_RATIO * narrow))))
    rings = [[at(xx, y, zz) for xx, zz in ring_xz] for y in collar_levels[:-1]] + [ring_top]
    for lo_r, hi_r in pairwise(rings):
        for i in range(n_c):
            i2 = (i + 1) % n_c
            mx, mz = (ring_xz[i][0] + ring_xz[i2][0]) / 2, (ring_xz[i][1] + ring_xz[i2][1]) / 2
            b.quad_out((lo_r[i], lo_r[i2], hi_r[i2], hi_r[i]), (mx, 0.0, mz))

    # ---- The shank, down into the plate; the collar's seat round it; the shank's end.
    down: Vec3 = (0.0, -1.0, 0.0)
    shank_xz = [(rs * math.sin(2 * math.pi * i / SHANK_STEPS), rs * math.cos(2 * math.pi * i / SHANK_STEPS))
                for i in range(SHANK_STEPS)]  # fmt: skip
    width = 2 * rs * math.sin(math.pi / SHANK_STEPS)
    shank_levels = levels(plate_y - SHANK_DEPTH, plate_y, max(1, math.ceil(SHANK_DEPTH / (FACET_RATIO * width))))
    shank_rings = [[at(xx, y, zz) for xx, zz in shank_xz] for y in shank_levels]
    for lo_r, hi_r in pairwise(shank_rings):
        for i in range(SHANK_STEPS):
            i2 = (i + 1) % SHANK_STEPS
            sx, sz = shank_xz[i]
            b.quad_out((lo_r[i], lo_r[i2], hi_r[i2], hi_r[i]), (sx, 0.0, sz))
    seat(b, rings[0], shank_rings[-1], x, down)
    end = shank_rings[0]
    middle = at(0.0, plate_y - SHANK_DEPTH, 0.0)
    for i in range(0, SHANK_STEPS, 2):
        b.quad_out((middle, end[i], end[i + 1], end[(i + 2) % SHANK_STEPS]), down)

    b.mark("sides", sides)
    b.mark("seat", rings[0])
    b.mark("shank end", end)
    return b.mesh("brass", fem=True)


def lift(p: Point, y: float) -> tuple[float, float, float]:
    """A floor's point (x along, z across) at height y."""
    return (p[0], y, p[1])


def seat(b: Builder, outer: list[int], inner: list[int], x: float, out: Vec3) -> None:
    """The flat ring between the collar's rim (outer) and the shank (inner), both about the upright axis
    through x: one band of triangles, zipped."""
    uv: dict[int, Point] = {i: (b.verts[i][0] - x, b.verts[i][2]) for i in [*outer, *inner]}
    o, inn = ccw(uv, outer), ccw(uv, inner)
    k = min(range(len(inn)), key=lambda k: math.dist(uv[inn[k]], uv[o[0]]))
    for t in improved(uv, zipped(uv, inn[k:] + inn[:k], o)):
        b.face_out(t, out)


def hole(
    b: Builder, k: int, c: Vec3, t: Vec3, x0: float, x1: float, form: Form, top: bool, steps: int
) -> tuple[list[int], list[int]]:
    """Hole k, its axis through c along t: its bore, its bearing edges rounded to form.bearing at both ends,
    its countersinks out to the flats at x0 and x1, their rims rounded to form.rim. Returns its mouths on the
    flats, front and rear; marks its landmarks. The bore's, the bearing rounds' and the
    countersinks' rings are circles about the axis, so the quads between them are flat; each rim round's
    rings are copies of one cut, scaled, in planes parallel to its flat (see rim), so its quads are flat too
    and its mouth lies on the flat."""
    e_up, e_side = frame(t)
    rho, sink, q, r = AGRAFFE_HOLE / 2, COUNTERSINK / 2, form.bearing, form.rim
    depth = sink - rho  # a 90° countersink is as deep along its axis as it widens
    # Along the axis from c: where it meets each flat, and the bearing edges (where the bore would meet each
    # cone). Each round turns through 45°, reaching r tan(22.5°) along both faces from its edge.
    f_front, f_rear = (x0 - c[0]) / t[0], (x1 - c[0]) / t[0]
    e_front, e_rear = f_front + depth, f_rear - depth
    tan8 = math.tan(math.pi / 8)
    s_front, s_rear = e_front + q * tan8, e_rear - q * tan8
    n_arc = arc_steps(math.pi / 4)

    def ring(s: float, rad: float) -> list[Vec3]:
        return ring_points(along(c, t, s), e_up, e_side, rad, steps)

    def bearing_rings(s_edge: float, sign: float) -> list[list[Vec3]]:
        """The bearing edge's round at s_edge (sign -1 the front's, 1 the rear's), from its touch on the bore
        round to its touch on the cone. In the plane through the axis (s along it, the radius out from it) its
        centre is at (s_edge - sign q tan(22.5°), rho + q)."""
        cs, cr = s_edge - sign * q * tan8, rho + q
        out = []
        for i in range(n_arc + 1):
            a = 1.5 * math.pi + sign * math.pi / 4 * i / n_arc
            out.append(ring(cs + q * math.cos(a), cr + q * math.sin(a)))
        return out

    def rim(cone: list[int], s_apex: float, xf: float, inward: float) -> list[list[int]]:
        """The countersink out from the bearing round's last ring (cone) to the flat at xf (inward: +1 the
        front's, -1 the rear's), its rim rounded to r: its rings from the flat inwards. The cone runs from its
        apex on the axis (at s_apex) to where a plane parallel to the flat cuts it, as deep inside the flat as
        the round turns away from it; there the round starts. Each of the round's rings lies in a plane
        parallel to the flat, a copy of that cut scaled about the axis, so the last lies on the flat and the
        quads between them are flat (each pair of rings a scaling of the other). Scaled to the round's
        profile at the cut's mean radius: there the round is r's arc, tangent to the cone and the flat.
        Where a sloped hole's cut is longer or shorter than its mean, the round is wider or narrower than r
        (on the bearing side, within 4% at the defaults and about 30% at counterBearingHeight's ends), as a
        deburred edge may be; only the bearing edges' radius is validated."""
        apex = along(c, t, s_apex)

        def on_axis(xp: float) -> Vec3:
            return along(c, t, (xp - c[0]) / t[0])

        x_cut = xf + inward * r * (1 - math.cos(math.pi / 4))
        cut = []
        for i in cone:
            g = sub3(b.verts[i], apex)
            cut.append(along(apex, g, (x_cut - apex[0]) / g[0]))
        c0 = on_axis(x_cut)
        mean = sum(math.dist(p, c0) for p in cut) / len(cut)
        rings = [b.add_all(cut)]
        for step in range(1, n_arc + 1):
            th = 1.25 * math.pi - math.pi / 4 * step / n_arc
            inset = r + r * math.cos(th)  # in from the flat
            scale = (mean + r * math.sin(math.pi / 4) + r * math.sin(th)) / mean
            xk = xf + inward * inset if step < n_arc else xf
            ck = on_axis(xk)
            rings.append(b.add_all([along(ck, sub3(p, c0), scale) for p in cut]))
        return rings[::-1]

    n_seg = max(1, math.ceil((s_rear - s_front) / (FACET_RATIO * 2 * math.pi * rho / steps)))
    bore = [ring(s_front + (s_rear - s_front) * i / n_seg, rho) for i in range(1, n_seg)]
    front_b = [b.add_all(p) for p in bearing_rings(e_front, -1.0)[::-1]]  # cone to bore
    rear_b = [b.add_all(p) for p in bearing_rings(e_rear, 1.0)]  # bore to cone
    front_r = rim(front_b[0], e_front + rho, x0, 1.0)  # from the flat inwards
    rear_r = rim(rear_b[-1], e_rear - rho, x1, -1.0)[::-1]  # outwards to the flat
    m_front, m_rear = front_r[0], rear_r[-1]
    middle = [b.add_all(p) for p in bore]
    seq = [*front_r, *front_b, *middle, *rear_b, *rear_r]
    for lo, hi in pairwise(seq):
        for j in range(steps):
            j2 = (j + 1) % steps
            quad = (lo[j], hi[j], hi[j2], lo[j2])
            mid = centre([b.verts[i] for i in quad])
            b.quad_out(quad, sub3(axis_point(c, t, mid), mid))
    j = 0 if top else steps // 2
    bore_front, bore_rear = front_b[-1], rear_b[0]
    b.mark(f"{k} bore front", bore_front)
    b.mark(f"{k} bore rear", bore_rear)
    b.mark(f"{k} mouth front", m_front)
    b.mark(f"{k} mouth rear", m_rear)
    b.mark(f"{k} bearing", [r_[j] for r_ in [bore_front, *middle, bore_rear]])
    b.mark(f"{k} edge front", [r_[j] for r_ in front_b])
    b.mark(f"{k} edge rear", [r_[j] for r_ in rear_b])
    b.mark(f"{k} rim front", [r_[j] for r_ in front_r])
    b.mark(f"{k} rim rear", [r_[j] for r_ in rear_r])
    return m_front, m_rear


def ring_points(ctr: Vec3, e_up: Vec3, e_side: Vec3, r: float, steps: int = HOLE_STEPS) -> list[Vec3]:
    out = []
    for j in range(steps):
        a = 2 * math.pi * j / steps
        cu, su = r * math.cos(a), r * math.sin(a)
        out.append((ctr[0] + cu * e_up[0] + su * e_side[0], ctr[1] + cu * e_up[1] + su * e_side[1],
                    ctr[2] + cu * e_up[2] + su * e_side[2]))  # fmt: skip
    return out


def axis_point(c: Vec3, t: Vec3, p: Vec3) -> Vec3:
    """The foot of p on the axis through c along t."""
    s = sum((p[i] - c[i]) * t[i] for i in range(3))
    return along(c, t, s)


def ccw(uv: dict[int, Point], loop: list[int]) -> list[int]:
    """A loop anticlockwise in uv, from the same first point."""
    return loop if loop_area([uv[i] for i in loop]) > 0 else [loop[0], *loop[1:][::-1]]


@dataclass(frozen=True)
class Measured:
    """What the head's landmarks measure (mm and degrees), hole by hole from the bass string's."""

    spacing: tuple[float, ...]  # between neighbouring holes' centres, across the keyboard, at the agraffe's line
    slope: tuple[float, ...]  # each hole's axis in the section, degrees (up towards the tail)
    plan: tuple[float, ...]  # each hole's axis in plan, degrees (towards the treble)
    bearing: tuple[float, ...]  # each wire's gap to its hole's bearing line (negative: they overlap)
    walls: tuple[float, float]  # the outer holes' walls, to the flats' bass and treble edges
    edges: tuple[float, ...]  # each hole's bearing edges' radius, front then rear, hole by hole


def centre(pts: Sequence[Vec3]) -> Vec3:
    n = len(pts)
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


def segment_gap(p1: Vec3, q1: Vec3, p2: Vec3, q2: Vec3) -> float:
    """The shortest distance between two segments in 3D."""
    d1, d2, r = sub3(q1, p1), sub3(q2, p2), sub3(p1, p2)
    a, e, f = dot3(d1, d1), dot3(d2, d2), dot3(d2, r)
    c, b = dot3(d1, r), dot3(d1, d2)
    den = a * e - b * b
    s = min(1.0, max(0.0, (b * f - c * e) / den)) if den > 1e-15 else 0.0
    t = (b * s + f) / e
    if t < 0 or t > 1:
        t = min(1.0, max(0.0, t))
        s = min(1.0, max(0.0, (t * b - c) / a))
    return math.dist(along(p1, d1, s), along(p2, d2, t))


def sub3(p: Vec3, q: Vec3) -> Vec3:
    return (p[0] - q[0], p[1] - q[1], p[2] - q[2])


def dot3(p: Vec3, q: Vec3) -> float:
    return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]


def measure(head_mesh: Mesh, wires: Sequence[Sequence[Vec3]], r: float) -> Measured:
    """Measures the head from its landmarks: its holes' centres (halfway between their bore rings), their
    axes (front ring's centre to rear's), each wire's gap to its hole's bearing line (wires: each string's
    centre line through its hole, a polyline; r its radius), the outer holes' walls (to the head's side
    flats' edges, where the walls are thinnest) and each bearing edge's radius (through its round's profile)."""
    n = len(wires)
    fronts = [centre(head_mesh.landmark(f"{k} bore front")) for k in range(n)]
    rears = [centre(head_mesh.landmark(f"{k} bore rear")) for k in range(n)]
    mids = [centre([f, b]) for f, b in zip(fronts, rears, strict=True)]
    axes = [sub3(b, f) for f, b in zip(fronts, rears, strict=True)]
    bearing = []
    for k, wire in enumerate(wires):
        line = head_mesh.landmark(f"{k} bearing")
        gaps = [segment_gap(p, q, a, b) for p, q in pairwise(line) for a, b in pairwise(wire)]
        bearing.append(min(gaps) - r)
    sides = head_mesh.landmark("sides")
    lo, hi = min(p[2] for p in sides), max(p[2] for p in sides)

    def hole(k: int) -> list[Vec3]:
        return [p for name in ("bore front", "bore rear", "mouth front", "mouth rear")
                for p in head_mesh.landmark(f"{k} {name}")]  # fmt: skip

    return Measured(
        tuple(b[2] - a[2] for a, b in pairwise(mids)),
        tuple(math.degrees(math.atan2(a[1], a[0])) for a in axes),
        tuple(math.degrees(math.atan2(a[2], a[0])) for a in axes),
        tuple(bearing),
        (min(p[2] for p in hole(0)) - lo, hi - max(p[2] for p in hole(n - 1))),
        tuple(round_radius(head_mesh.landmark(f"{k} edge {end}")) for k in range(n) for end in ("front", "rear")),
    )


def round_radius(pts: Sequence[Vec3]) -> float:
    """The radius of the circle through a round's first, middle and last points (its arc's, if they're on one)."""
    a, b, c = pts[0], pts[len(pts) // 2], pts[-1]
    ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
    area2 = math.sqrt(dot3(n := cross3(sub3(b, a), sub3(c, a)), n))
    return ab * bc * ca / (2 * area2)
