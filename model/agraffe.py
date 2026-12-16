"""The agraffe (part 63) as one mesh: a turned brass body, DIAMETER across, its head milled from it, its
collar the whole cylinder below the head, seated on the plate, and its threaded shank below that, screwed
into the plate (the owner's form, 2026-12-15). The pilot of the meshing standard (.claude/rules/model.md)
and its bar for finish: rounded where a real agraffe is, as real geometry, each round a Form value (a slider).

The head is the body with a notch milled out in front of it and behind it, leaving two flats square to the
string, THICKNESS apart; its sides are the cylinder's own surface, and its top is arched across, its crown
HEAD_HIGH above the notches' floors, which lie HOLE_UP below the holes' centres. Each flat runs into its
floor in a concave round and over onto the top in a convex one (body()). Each of its three holes runs on
its own axis, sloped in the section and turned in plan as its string's path sets it
(string_path.Geometry.hole_slope, hole_in_plan), HOLE_STEPS facets round, countersunk at 90° on both
flats, its bearing edges (where the bore meets each countersink) rounded. The FEM study meshes the whole
piece (#85), so its triangles are well shaped (mesh_check.FEM_MIN_ANGLE): its bore is cut into rings at
most BORE_STEP apart, each flat grades from its holes out to its outline through a square cell round each
hole (mesh.zipped), and the rest is quads and graded faces at most WALL_STEP apart.

Landmarks: for hole k (0 the bass string's, 2 the treble's), "k bore front" and "k bore rear", the bore's
end rings, where its bearing edges' rounds begin; "k edge front" and "k edge rear", each round's profile
from the bore to the countersink, on the bearing side; "k mouth front" and "k mouth rear", the
countersinks' rims on the flats; "k bearing", the bore's top line from front to rear, where its string
bears (its bottom line, if the string turns up there); "sides", the flats' edges up the cylinder; "seat",
the collar's rim on the plate; and "shank end", the shank's end in the plate.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

from model.mesh import FILLET_STEPS, Builder, arc_steps, cross3, filled, flat_triangles, improved, unit, zipped
from model.shapes import Mesh, Point, Vec3, loop_area

DIAMETER = 12.0  # mm: the turned body, head and collar (the owner's target's 12, and the owner's form, 2026-12-15)
THICKNESS = 4.0  # mm: the head's flats apart, along the string (the owner's target)
HEAD_HIGH = 7.3  # mm: the notches' floors to the top's crown (the owner's target)
SHANK = 6.35  # mm: the threaded shank, 1/4 in (a Steinway-type agraffe sold as 1/4-36; see string-path.md)
SHANK_DEPTH = 9.5  # mm: the shank's thread in the plate, 1.5 times its diameter (design)
HOLE_UP = 3.5  # the holes' centres above the head's bottom (Bolduc photo)
AGRAFFE_HOLE = 1.4  # the hole's diameter (design): wide enough for the 1.40 mm cord sold to clean agraffe holes
# (Steve's Piano Service, SH561); the photo's about 1 mm is too coarse to read, and can't pass the wire
COUNTERSINK = 2.0  # the countersinks' diameter on both faces (Bolduc photo), cut at 90° (design)
HOLE_STEPS = 32  # facets round each bore and countersink (design, as CIRCLE_STEPS)
BORE_STEP = 0.6  # mm: the bore's rings at most this far apart, for the FEM's triangles (design)
FACET_RATIO = 3.5  # the rounds' quads at most this long for a round's facet's width: triangles over 15° (design)
WALL_STEP = 0.6  # mm: points on the body's faces, rounds and sides at most this far apart (design)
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
    """A rectangle's points in a face's (z, y), anticlockwise from its top-left corner: nz steps along
    its top and bottom, ny up its sides."""
    top = [(z0 + (z1 - z0) * i / nz, y1) for i in range(nz, 0, -1)]
    left = [(z0, y1 - (y1 - y0) * i / ny) for i in range(ny)]
    bottom = [(z0 + (z1 - z0) * i / nz, y0) for i in range(nz)]
    right = [(z1, y0 + (y1 - y0) * i / ny) for i in range(ny)]
    return left + bottom + right + top


def square_points(zc: float, yc: float, h: float, n: int) -> list[Point]:
    """A square cell's points round a hole at (zc, yc), h each way, n steps a side: anticlockwise from the
    middle of its top, as the hole's rim starts."""
    pts = rect_points(zc - h, yc - h, zc + h, yc + h, n, n)
    # rect_points starts at the top-left corner; the top's middle is n / 2 steps back from it.
    k = len(pts) - n // 2
    return pts[k:] + pts[:k]


@dataclass(frozen=True)
class Form:
    """The agraffe's rounds and arch (mm), each a designed parameter (string_path's agraffe... sliders)."""

    bearing: float = 0.3  # each hole's bearing edge, where its bore meets its countersinks, rounded to this
    edge: float = 0.5  # where each flat meets the arched top: a convex round
    seat: float = 0.5  # where each flat meets its notch's floor, the collar's top: a concave round
    rise: float = 1.1  # the arched top's crown above its ends, across the head (the owner's target)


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
) -> Mesh:
    """The agraffe, one turned piece: a cylinder DIAMETER across, its axis upright through (x, middle C's
    plane), standing on the plate at plate_y with its SHANK screwed SHANK_DEPTH into it. Its head is milled
    from it: two flats, square to the string, THICKNESS apart, cut down to the notches' floors HOLE_UP below
    the holes' centres (hole_y), so its sides are the cylinder's own surface; below the floors it's the
    whole cylinder, the collar. Each hole is given as its place across at x and its axis's angle in plan
    (radians), all sloping by slope in the section; top: whether the wires bear on their holes' tops (they
    turn down there), or their bottoms.

    Rounded (form): each flat runs into its notch's floor in a concave round (form.seat), and over onto the
    arched top in a convex one (form.edge), both trimmed by the cylinder; the top is a cylinder's arc along
    the string, its crown HEAD_HIGH above the floors and form.rise above where it meets the sides; each
    hole's bearing edges are rounded (form.bearing). The flats' edges up the sides, the top's edges along
    them and the collar's rims stay sharp, as a turned and milled part's are (deburred, not rounded).

    For the FEM's triangles: the flats grade round their holes (face), the rounds and the top are quads
    at most `step` apart across, and the cylinder's surface, the floors, the collar's seat and the shank's
    end are graded (zipped, filled)."""
    b = Builder()
    q, r, f = form.bearing, form.edge, form.seat
    rc, rs = DIAMETER / 2, SHANK / 2
    half = THICKNESS / 2
    x0, x1 = x - half, x + half
    bottom = hole_y - HOLE_UP  # the notches' floors, the collar's top
    big = (rc * rc + form.rise**2) / (2 * form.rise)  # the arch's radius: its crown form.rise above its ends
    axis_y = bottom + HEAD_HIGH - big  # the arch's axis, along the string at z = 0
    step = min(WALL_STEP, FACET_RATIO * min(r, f) * math.pi / 2 / FILLET_STEPS)

    def at(xx: float, y: float, z: float) -> int:
        """A vertex at xx along from the agraffe's axis."""
        return b.at((x + xx, y, z))

    def on_cyl(xx: float) -> float:
        """How far across the cylinder's surface stands, xx along from its axis."""
        return math.sqrt(max(0.0, rc * rc - xx * xx))

    def arch(z: float) -> float:
        return axis_y + math.sqrt(big * big - z * z)

    # ---- The holes ----
    mouths = [hole(b, k, (x, hole_y, z), axis_of(slope, plan), x0, x1, q, top) for k, (z, plan) in enumerate(holes)]

    # ---- The rounds' profiles, for the front flat (the rear's mirror it): (x along, y, normal along, normal
    # up) at each facet's corner, k = 0 on the floor or the flat.
    a_seat = [-math.pi / 2 + math.pi / 2 * k / FILLET_STEPS for k in range(FILLET_STEPS + 1)]
    seat_rows = [(-half - f + f * math.cos(a), bottom + f + f * math.sin(a), -math.cos(a), -math.sin(a))
                 for a in a_seat]  # fmt: skip
    phis = [math.pi / 2 * k / FILLET_STEPS for k in range(FILLET_STEPS + 1)]

    def crest(k: int, cz: float) -> tuple[Vec3, Vec3]:
        """The top round's row k (0 on the flat) at its ball centre's cz across: a point (x along) and the
        surface's normal there. The ball rolls along the flat's top, inset r from it and from the arch."""
        cy = axis_y + math.sqrt((big - r) ** 2 - cz * cz)
        ny, nz = (cy - axis_y) / (big - r), cz / (big - r)
        c, s = math.cos(phis[k]), math.sin(phis[k])
        return (-half + r - r * c, cy + r * s * ny, cz + r * s * nz), (-c, s * ny, s * nz)

    def crest_end(k: int) -> float:
        """The top round's row k's ball centre across where its point meets the cylinder."""
        xx = -half + r - r * math.cos(phis[k])
        return on_cyl(xx) / (1 + r * math.sin(phis[k]) / (big - r))

    zc = on_cyl(half)  # the flats' edges, across
    ss = spaced(-1.0, 1.0, step / zc, even=True)  # across the flats, rounds and top: fractions of their width

    def mirror(xx: float, sign: float) -> float:
        return xx * sign  # sign 1 the front (x below the axis), -1 the rear

    # The seat's rounds (concave, along each flat's foot) and the top's (convex, along its top).
    for sign in (1.0, -1.0):
        rows = [[at(mirror(sx, sign), sy, s * on_cyl(sx)) for s in ss] for sx, sy, _, _ in seat_rows]
        for k in range(FILLET_STEPS):
            nx = mirror(seat_rows[k][2] + seat_rows[k + 1][2], sign)
            ny = seat_rows[k][3] + seat_rows[k + 1][3]
            for i in range(len(ss) - 1):
                b.quad_out((rows[k][i], rows[k][i + 1], rows[k + 1][i + 1], rows[k + 1][i]), (nx, ny, 0.0))
        for k in range(FILLET_STEPS):
            for i in range(len(ss) - 1):
                quad, out = [], [0.0, 0.0, 0.0]
                for kk, ii in ((k, i), (k, i + 1), (k + 1, i + 1), (k + 1, i)):
                    p, n = crest(kk, ss[ii] * crest_end(kk))
                    quad.append(at(mirror(p[0], sign), p[1], p[2]))
                    out = [out[0] + mirror(n[0], sign), out[1] + n[1], out[2] + n[2]]
                b.quad_out(quad, out)

    # ---- The top: on the arch, between the top's rounds (along) and the cylinder (across).
    xs_top = spaced(-half + r, half - r, step)
    for j in range(len(xs_top) - 1):
        for i in range(len(ss) - 1):
            quad = []
            for xx, s in (
                (xs_top[j], ss[i]),
                (xs_top[j + 1], ss[i]),
                (xs_top[j + 1], ss[i + 1]),
                (xs_top[j], ss[i + 1]),
            ):
                z = s * on_cyl(xx)
                quad.append(at(xx, arch(z), z))
            zm = ss[i] * on_cyl(xs_top[j])
            b.quad_out(quad, (0.0, arch(zm) - axis_y, zm))

    # ---- The flats, graded round the holes: their outlines anticlockwise in (z, y) from the top-left.
    y_foot, y_crest = bottom + f, crest(0, zc)[0][1]
    levels = spaced(y_foot, y_crest, step)
    sides: list[int] = []
    for sign, fx, m in ((1.0, x0, 0), (-1.0, x1, 1)):
        xx = mirror(-half, sign)
        left = [at(xx, y, -zc) for y in levels[::-1]]
        foot = [at(xx, y_foot, s * zc) for s in ss[1:-1]]
        right = [at(xx, y, zc) for y in levels]
        crest_line = [at(xx, crest(0, s * zc)[0][1], s * zc) for s in ss[1:-1]][::-1]
        sides += left + right
        rise = THICKNESS / 2 * math.tan(slope) * sign
        outline = left + foot + right + crest_line
        face(b, fx, bottom, [z for z, _ in holes], HOLE_UP - rise, [mo[m] for mo in mouths], outline, -sign)

    # ---- The cylinder's surface beside the head, each side (zs = 1 the treble's): a grid between the
    # flats' edges at their levels, a strip below it down to the floors (round the seat's rounds' ends),
    # and a strip above it up to the top (round the top's rounds' ends). In (x, y): the surface is z's
    # graph over them.
    xs_wall = spaced(-half, half, step)
    # The floor's line beside the head: a point under each of the first half of the seat's rounds' facets'
    # corners (the round leaves the floor at half a facet's turn, 11.25°, a horn best cut square), then the
    # flats'. Under the steep half of each round, one triangle spans to the flat (horn(), below).
    half_k = FILLET_STEPS // 2
    under = [seat_rows[k][0] for k in range(half_k + 1)]  # the front's, from its foot
    xs_base = [*under, *xs_wall, *[-u for u in under[::-1]]]
    for zs in (1.0, -1.0):

        def cyl(xx: float, y: float, zs: float = zs) -> int:
            return at(xx, y, zs * on_cyl(xx))

        grid = [[cyl(xx, y) for xx in xs_wall] for y in levels]
        for j in range(len(levels) - 1):
            for i in range(len(xs_wall) - 1):
                xm = (xs_wall[i] + xs_wall[i + 1]) / 2
                b.quad_out((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]), (xm, 0.0, zs * on_cyl(xm)))

        def strip(pts: list[tuple[float, float]], zs: float = zs) -> None:
            loop = [cyl(xx, y) for xx, y in pts]
            uv: dict[int, Point] = dict(zip(loop, pts, strict=True))
            for t in flat_triangles(uv, loop):
                xm = sum(uv[i][0] for i in t) / 3
                b.face_out(t, (xm, 0.0, zs * on_cyl(xm)))

        # Below the grid, down to the floor's line: quads under the flats' foot, and under each seat's
        # round's end, a triangle at its foot and two under each facet after.
        foot_row = [cyl(xx, y_foot) for xx in xs_wall]
        base_row = [cyl(xx, bottom) for xx in xs_wall]
        for i in range(1, len(xs_wall) - 2):
            xm = (xs_wall[i] + xs_wall[i + 1]) / 2
            b.quad_out((base_row[i], base_row[i + 1], foot_row[i + 1], foot_row[i]), (xm, 0.0, zs * on_cyl(xm)))
        for sign in (1.0, -1.0):
            arc = [cyl(mirror(sx, sign), sy) for sx, sy, _, _ in seat_rows]
            base = [cyl(mirror(sx, sign), bottom) for sx in under] + [cyl(mirror(-half, sign), bottom)]
            j = 1 if sign > 0 else len(xs_wall) - 2
            for t in horn(arc, base, (base_row[j], foot_row[j])):
                b.face_out(t, (mirror(-half, sign), 0.0, zs * zc))
        ends = []
        for k in range(FILLET_STEPS + 1):
            p, _ = crest(k, crest_end(k))
            ends.append((p[0], p[1]))
        top_edge = [(xx, arch(on_cyl(xx))) for xx in xs_top]
        strip([*[(xx, y_crest) for xx in xs_wall], *[(-ex, ey) for ex, ey in ends[1:-1]], *top_edge[::-1],
               *ends[::-1][1:-1]])  # fmt: skip

    # ---- The collar's side, all round, from the plate up to the floors: its points round the cylinder
    # run through the seat's rounds' feet, so the floors and the strips share them.
    th_foot = math.asin((half + f) / rc)
    arc_back = spaced(th_foot, math.pi - th_foot, step / rc)
    ring_pts: list[tuple[float, float]] = []  # (x along, z across) round the cylinder, anticlockwise from above
    ring_pts += [(xx, on_cyl(xx)) for xx in xs_base[::-1]]  # the treble side, rear to front... (x falling)
    ring_pts += [(-rc * math.sin(t), rc * math.cos(t)) for t in arc_back[1:-1]]  # round the front
    ring_pts += [(xx, -on_cyl(xx)) for xx in xs_base]  # the bass side, front to rear
    ring_pts += [(rc * math.sin(t), -rc * math.cos(t)) for t in arc_back[1:-1]]  # round the rear
    collar_levels = spaced(plate_y, bottom, step)
    rings = [[at(xx, y, zz) for xx, zz in ring_pts] for y in collar_levels]
    n_ring = len(ring_pts)
    for j in range(len(collar_levels) - 1):
        for i in range(n_ring):
            i2 = (i + 1) % n_ring
            mx, mz = (ring_pts[i][0] + ring_pts[i2][0]) / 2, (ring_pts[i][1] + ring_pts[i2][1]) / 2
            b.quad_out((rings[j][i], rings[j][i2], rings[j + 1][i2], rings[j + 1][i]), (mx, 0.0, mz))

    # ---- The floors, each inside its seat's round's foot and the cylinder's rim.
    up: Vec3 = (0.0, 1.0, 0.0)
    n_side, n_arc = len(xs_base), len(arc_back) - 2
    rims = ([n_side - 1, *range(n_side, n_side + n_arc), n_side + n_arc],
            [2 * n_side + n_arc - 1, *range(2 * n_side + n_arc, n_ring), 0])  # fmt: skip
    for sign, rim in zip((1.0, -1.0), rims, strict=True):
        foot_x = mirror(-half - f, sign)
        chord = [at(foot_x, bottom, s * on_cyl(foot_x)) for s in ss[1:-1]]
        floor = chord if sign > 0 else chord[::-1]  # towards the rim's start
        fill(b, floor + [rings[-1][i] for i in rim], step, lambda u, v: (x + u, bottom, v), up)

    # ---- The collar's seat on the plate, round the shank; the shank, down into the plate; its end.
    down: Vec3 = (0.0, -1.0, 0.0)
    n_shank = max(HOLE_STEPS, 4 * math.ceil(2 * math.pi * rs / step / 4))
    shank_pts = [
        (rs * math.sin(2 * math.pi * i / n_shank), rs * math.cos(2 * math.pi * i / n_shank)) for i in range(n_shank)
    ]
    shank_levels = spaced(plate_y - SHANK_DEPTH, plate_y, step)
    shank_rings = [[at(xx, y, zz) for xx, zz in shank_pts[::-1]] for y in shank_levels]  # anticlockwise, as the ring's
    for j in range(len(shank_levels) - 1):
        for i in range(n_shank):
            i2 = (i + 1) % n_shank
            sx, sz = shank_pts[::-1][i]
            b.quad_out(
                (shank_rings[j][i], shank_rings[j][i2], shank_rings[j + 1][i2], shank_rings[j + 1][i]),
                (sx, 0.0, sz),
            )
    annulus(b, rings[0], shank_rings[-1], plate_y, x, rc, rs, step, down)
    fill(b, shank_rings[0], step, lambda u, v: (x + u, plate_y - SHANK_DEPTH, v), down)

    b.mark("sides", sides)
    b.mark("seat", rings[0])
    b.mark("shank end", shank_rings[0])
    return b.mesh("brass", fem=True)


def horn(arc: list[int], base: list[int], beside: tuple[int, int]) -> list[tuple[int, int, int]]:
    """The triangles under a concave round's end on a side face, between its arc (arc[0] its foot on the
    floor, arc[-1] where it meets the flat's edge, tangent to it) and the floor's line below: base, a point
    under each of the arc's first half's corners (base[0] the foot), then one under the flat's edge; and
    beside, the next points along the floor and along the flat's foot (below, above). Square under the
    shallow half; the steep half fanned from the point under the flat's edge, its last facet reaching on
    to beside. Every angle at least half a facet's turn."""
    n, m = len(arc) - 1, len(base) - 2
    under, (low, high) = base[-1], beside
    out = [(arc[0], base[1], arc[1])]
    for k in range(1, m):
        out += [(arc[k], base[k], base[k + 1]), (arc[k], base[k + 1], arc[k + 1])]
    out.append((arc[m], base[m], under))
    out += [(arc[k], under, arc[k + 1]) for k in range(m, n - 1)]
    out += [(arc[n - 1], under, low), (arc[n - 1], low, high), (arc[n - 1], high, arc[n])]
    return out


def fill(b: Builder, loop: list[int], step: float, lift: Callable[[float, float], Vec3], out: Vec3) -> None:
    """A convex flat face through loop, graded inside (mesh.filled), in the plane lift maps (u, v) onto
    from x along and z across."""
    uv: dict[int, Point] = {i: (b.verts[i][0] - lift(0.0, 0.0)[0], b.verts[i][2]) for i in loop}

    def new(p: Point) -> int:
        return b.at(lift(p[0], p[1]))

    for t in filled(uv, loop, step, new):
        b.face_out(t, out)


def annulus(
    b: Builder, outer: list[int], inner: list[int], y: float, x: float, ro: float, ri: float, step: float, out: Vec3
) -> None:
    """The flat ring between two concentric loops at height y (about the upright axis through x): rings
    between them about step apart, zipped."""
    uv: dict[int, Point] = {i: (b.verts[i][0] - x, b.verts[i][2]) for i in [*outer, *inner]}
    radii = spaced(ri, ro, step)[1:-1][::-1]
    prev = ccw(uv, outer)
    tris: list[tuple[int, int, int]] = []
    for rad in radii:
        n = max(8, round(2 * math.pi * rad / step))
        a0 = math.atan2(uv[prev[0]][0], uv[prev[0]][1])
        pts = [(rad * math.sin(a0 + 2 * math.pi * i / n), rad * math.cos(a0 + 2 * math.pi * i / n)) for i in range(n)]
        idx = [b.at((x + u, y, v)) for u, v in pts]
        for i, p in zip(idx, pts, strict=True):
            uv[i] = p
        ring_ccw = ccw(uv, idx)
        tris += zipped(uv, ring_ccw, prev)
        prev = ring_ccw
    inn = ccw(uv, inner)
    k = min(range(len(inn)), key=lambda k: math.dist(uv[inn[k]], uv[prev[0]]))
    tris += zipped(uv, inn[k:] + inn[:k], prev)
    for t in improved(uv, tris):
        b.face_out(t, out)


def spaced(a: float, b: float, step: float, even: bool = False) -> list[float]:
    """From a to b at most step apart, evenly, both ends included (an even number of steps, if even)."""
    n = max(1, math.ceil((b - a) / step - 1e-9))
    n += n % 2 if even else 0
    return [a + (b - a) * i / n for i in range(n + 1)]


def hole(
    b: Builder, k: int, c: Vec3, t: Vec3, x0: float, x1: float, q: float, top: bool
) -> tuple[list[int], list[int]]:
    """Hole k, its axis through c along t: its bore, its bearing edges rounded to q at both ends, and its
    countersinks out to the faces at x0 and x1. Returns its mouths, front and rear; marks its landmarks."""
    e_up, e_side = frame(t)
    rho, sink = AGRAFFE_HOLE / 2, COUNTERSINK / 2
    depth = sink - rho  # a 90° countersink is as deep along its axis as it widens
    # The bearing edges (where the bore would meet each cone, along the axis), and the round's reach along
    # the bore and the cone from each: a 45° turn.
    e_front, e_rear = (x0 - c[0]) / t[0] + depth, (x1 - c[0]) / t[0] - depth
    reach = q * math.tan(math.pi / 8)
    s_front, s_rear = e_front + reach, e_rear - reach
    n_seg = 2 * math.ceil((s_rear - s_front) / BORE_STEP / 2)  # even, so a ring stands at the middle
    bore = [ring_points(along(c, t, s_front + (s_rear - s_front) * i / n_seg), e_up, e_side, rho)
            for i in range(n_seg + 1)]  # fmt: skip
    n_arc = arc_steps(math.pi / 4)

    def round_rings(s_edge: float, sign: float) -> list[list[Vec3]]:
        """The bearing edge's round at s_edge along the axis (sign -1 the front's, 1 the rear's): its rings,
        from its touch on the bore round a 45° turn to its touch on the cone. In the plane through the axis
        (s along it, the radius out from it) the round's centre is at (s_edge - sign * reach, rho + q)."""
        cs, cr = s_edge - sign * reach, rho + q
        out = []
        for i in range(n_arc + 1):
            a = 1.5 * math.pi + sign * math.pi / 4 * i / n_arc
            out.append(ring_points(along(c, t, cs + q * math.cos(a)), e_up, e_side, cr + q * math.sin(a)))
        return out

    front = [b.add_all(p) for p in round_rings(e_front, -1.0)[::-1]]
    middle = [b.add_all(p) for p in bore[1:-1]]
    rear = [b.add_all(p) for p in round_rings(e_rear, 1.0)]
    # The bore's end rings are the rounds' first.
    rings = front + middle + rear
    m_front = mouth(b, rings[0], c, t, -1.0, x0)
    m_rear = mouth(b, rings[-1], c, t, 1.0, x1)
    seq = [m_front, *rings, m_rear]
    n = HOLE_STEPS
    for lo, hi in pairwise(seq):
        for j in range(n):
            m = (j + 1) % n
            quad = (lo[j], hi[j], hi[m], lo[m])
            mid = centre([b.verts[i] for i in quad])
            b.quad_out(quad, sub3(axis_point(c, t, mid), mid))
    j = 0 if top else HOLE_STEPS // 2
    bore_front, bore_rear = front[-1], rear[0]
    b.mark(f"{k} bore front", bore_front)
    b.mark(f"{k} bore rear", bore_rear)
    b.mark(f"{k} mouth front", m_front)
    b.mark(f"{k} mouth rear", m_rear)
    b.mark(f"{k} bearing", [r[j] for r in [bore_front, *middle, bore_rear]])
    b.mark(f"{k} edge front", [r[j] for r in front])
    b.mark(f"{k} edge rear", [r[j] for r in rear])
    return m_front, m_rear


def mouth(b: Builder, bore: list[int], c: Vec3, t: Vec3, sign: float, face_x: float) -> list[int]:
    """A countersink's rim on a face at x = face_x: each point of the bore's ring there (about the axis
    through c along t) carried out along the cone, at 45°, to the face (sign -1 the front, 1 the rear)."""
    out = []
    for idx in bore:
        p = b.verts[idx]
        u = unit(sub3(p, axis_point(c, t, p)))
        g = (sign * t[0] + u[0], sign * t[1] + u[1], sign * t[2] + u[2])
        out.append(b.add(along(p, g, (face_x - p[0]) / g[0])))
    return out


def ring_points(ctr: Vec3, e_up: Vec3, e_side: Vec3, r: float) -> list[Vec3]:
    out = []
    for j in range(HOLE_STEPS):
        a = 2 * math.pi * j / HOLE_STEPS
        cu, su = r * math.cos(a), r * math.sin(a)
        out.append((ctr[0] + cu * e_up[0] + su * e_side[0], ctr[1] + cu * e_up[1] + su * e_side[1],
                    ctr[2] + cu * e_up[2] + su * e_side[2]))  # fmt: skip
    return out


def axis_point(c: Vec3, t: Vec3, p: Vec3) -> Vec3:
    """The foot of p on the axis through c along t."""
    s = sum((p[i] - c[i]) * t[i] for i in range(3))
    return along(c, t, s)


def face(
    b: Builder,
    fx: float,
    bottom: float,
    zs: list[float],
    yc: float,
    mouths: list[list[int]],
    edge: list[int],
    outward: float,
) -> None:
    """One of the head's walls, at x = fx, through its holes' rims (mouths) and out to its outline (edge,
    anticlockwise in (z, y) from its top-left corner): its triangles, graded from a square cell round each
    hole (centred yc above the bottom and at its place across, zs, as wide as the holes are apart) to its
    outline. outward: -1 the front wall, 1 the rear."""
    h = (zs[1] - zs[0]) / 2 if len(zs) > 1 else COUNTERSINK / 2 + 0.5
    if any(abs(q - p - 2 * h) > 1e-9 for p, q in pairwise(zs)):
        raise ValueError("the agraffe's holes must be evenly spaced: each wall's cells are one width")
    uv: dict[int, Point] = {}

    def at(p: Point) -> int:
        i = b.at((fx, bottom + p[1], p[0]))
        uv[i] = p
        return i

    for i in [*edge, *(i for m in mouths for i in m)]:
        uv[i] = (b.verts[i][2], b.verts[i][1] - bottom)
    n_cell = 8  # points per side of a cell: its rim's 32 points face 32 of its edges'
    tris: list[tuple[int, int, int]] = []
    for z, m in zip(zs, mouths, strict=True):
        cell = [at(p) for p in square_points(z, yc, h, n_cell)]
        tris += zipped(uv, ccw(uv, m), cell)
    bz0, bz1, by0, by1 = zs[0] - h, zs[-1] + h, yc - h, yc + h
    per = 2 * h / n_cell
    block = [at(p) for p in rect_points(bz0, by0, bz1, by1, round((bz1 - bz0) / per), n_cell)]
    tris += zipped(uv, block, ccw(uv, edge))
    for t in improved(uv, tris):
        b.face_out(t, (outward, 0.0, 0.0))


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
