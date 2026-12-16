"""The agraffe (part 63) as one cage (.claude/rules/model.md's meshing standard): a turned brass body,
DIAMETER across, its head milled from it, its collar the whole cylinder below the head, seated on the plate,
and its threaded shank below that, screwed into the plate (the owner's form, 2026-12-15). The cage keeps the
owner's target's layout (2026-12-16, the object "Cylinder"): RING vertices round the body, eight round each
hole, the same loops on the flats, the top, the sides and the floors. Its recipe makes it final: a
Subdivision at level 1, with every edge where two of its surfaces meet creased, so the round surfaces come
out round and the flat ones flat; then a Bevel limited by weight, rounding each hole's bearing edges alone
(where the bore meets the countersinks: the string bears there); then Smooth by Angle, shading only, so
the round surfaces shade smooth and the flat ones' edges sharp. The countersinks' rims, where they meet
the flats, stay creased and sharp, as the target's are.

The head is the body with a notch milled out in front of it and behind it, leaving two flats square to the
string, THICKNESS apart; its sides are the cylinder's own surface, and its top arches over along the
string, its crown HEAD_HIGH above the notches' floors (the collar's top), which lie HOLE_UP below the
holes' centres. Each of its three holes runs on its own axis, sloped in the section and turned in plan as
its string's path sets it (string_path.Geometry.hole_slope, hole_in_plan), countersunk at 90° on both flats.

Where a Subdivision leaves a vertex is its limit, not where the cage has it: on a round loop, a little
inside it. So each round loop of the cage is set where its limit lands on the circle the part wants (ring,
F8), and the arch's ridge above the crown; the flats, floors and the shank's end are flat, and stay so.
Inside the flats, the floors and the shank's end the cage's vertices are where their neighbours' average
puts them (relaxed): the target's layout, on these dimensions.

Landmarks, which come through the bake (model/bake.py): "sides", the flats' edges up the cylinder; "seat",
the collar's rim on the plate; and "shank end", the shank's end in the plate. A hole's loops are all
moved by the Subdivision and its bearing edges rounded by the Bevel, which loses a landmark on them, so the
holes are measured from the applied mesh's own vertices (measure).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

from model.mesh import Builder, cross3, newell, unit
from model.shapes import Bevel, Mesh, Point, SmoothByAngle, Subdivision, Vec3

DIAMETER = 14.0  # mm: the turned body, head and collar (the owner's target, 2026-12-16)
THICKNESS = 2.74  # mm: the head's flats apart, along the string (the owner's target)
HEAD_HIGH = 8.0  # mm: the notches' floors to the top's crown (the owner's target)
HOLE_UP = 3.9  # mm: the holes' centres above the notches' floors (the owner's target)
SHANK = 6.35  # mm: the threaded shank, 1/4 in (agraffes are sold as 1/4-36; see string-path.md)
SHANK_DEPTH = 15.0  # mm: the shank's thread in the plate (the owner's target)
AGRAFFE_HOLE = 1.4  # the hole's diameter (design): wide enough for the 1.40 mm cord sold to clean agraffe holes
# (Steve's Piano Service, SH561), so it passes the thickest wire (1.3 mm); the target's 1.25 wouldn't
COUNTERSINK = 2.2  # the countersinks' diameter on both flats, cut at 90° (design)
RING = 24  # vertices round the turned body, the collar and the shank (the owner's target)
HOLE_RING = 8  # vertices round each hole (the owner's target)
COLLAR_STRIP = 5.0  # mm: the collar's strips at most this tall, so the FEM's 10° holds when it's tall (design)
SHANK_STRIPS = 4  # the shank's strips of quads down its length: fewer would make the FEM's triangles too thin
LEVELS = 1  # the Subdivision's levels: 48 facets round the body, 16 round a hole
SEGMENTS = 3  # the Bevel's segments in each round
SMOOTH_ANGLE = 30.0  # degrees: Smooth by Angle's, Blender's default (shading only: the owner's review of #307)
END_SQUARE = 0.5  # the shank's end: its grid a square this share of its radius each way from its middle
TURN = math.pi / 4  # the turn each round makes: a 90° countersink meets the bore and its flat at 45°
F8 = (
    4 + 2 * math.cos(2 * math.pi / HOLE_RING)
) / 6  # a Subdivision's limit at a regular octagon's corners, a share of its radius
UP: Vec3 = (0.0, 1.0, 0.0)
DOWN: Vec3 = (0.0, -1.0, 0.0)


def axis_of(slope: float, plan: float) -> Vec3:
    """A hole's axis (unit, towards the tail): sloped by slope in the section and turned by plan in plan."""
    return unit((1.0, math.tan(slope), math.tan(plan)))


def axes(x: float, hole_y: float, slope: float, holes: Sequence[tuple[float, float]]) -> list[tuple[Vec3, Vec3]]:
    """Each hole's centre (on the agraffe's axis's plane, x) and axis, as body places them: what measure
    looks for the holes round."""
    return [((x, hole_y, z), axis_of(slope, plan)) for z, plan in holes]


def frame(t: Vec3) -> tuple[Vec3, Vec3]:
    """A hole's ring axes: up, square to its axis t, and across, so its rings run anticlockwise seen
    from +t, starting at the top."""
    d = sum(a * b for a, b in zip(UP, t, strict=True))
    e_up = unit(tuple(u - d * c for u, c in zip(UP, t, strict=True)))
    return e_up, cross3(t, e_up)


def along(p: Vec3, d: Vec3, s: float) -> Vec3:
    return (p[0] + s * d[0], p[1] + s * d[1], p[2] + s * d[2])


def offset(radius: float) -> float:
    """How far along each face a Bevel's round of this radius reaches from its edge, at a TURN."""
    return radius * math.tan(TURN / 2)


@dataclass(frozen=True)
class Form:
    """The agraffe's rounds and arch (mm), each a designed parameter (string_path's agraffe... sliders)."""

    bearing: float = 0.3  # each hole's bearing edge, where its bore meets its countersinks, rounded to this
    rise: float = 0.65  # the arched top's crown above where it meets the flats (the owner's target)


def ring(limits: Sequence[Point], fixed: Sequence[int] = ()) -> list[Point]:
    """A closed loop's cage points (in a plane's two coordinates) whose Subdivision limit is limits: each
    vertex's limit is a sixth of each neighbour and four sixths of itself, along a crease or across a
    cylinder's straight rings alike; the fixed ones (a crease's corners) stay where they are."""
    n = len(limits)
    pts = list(limits)
    free = [i for i in range(n) if i not in fixed]
    for _ in range(200):
        for i in free:
            a, b, c = pts[i - 1], limits[i], pts[(i + 1) % n]
            pts[i] = ((6 * b[0] - a[0] - c[0]) / 4, (6 * b[1] - a[1] - c[1]) / 4)
    return pts


def relax(b: Builder, faces: Sequence[Sequence[int]], free: Sequence[int]) -> None:
    """Moves each free vertex to its neighbours' average (along the faces' edges) until they settle: a flat
    patch's inside, its boundary fixed, evenly spread as the layout lets it (Tutte's)."""
    near: dict[int, set[int]] = {i: set() for i in free}
    for f in faces:
        for a, c in zip(f, (*f[1:], f[0]), strict=True):
            if a in near:
                near[a].add(c)
            if c in near:
                near[c].add(a)
    for _ in range(5000):
        moved = 0.0
        for i in free:
            ps = [b.verts[j] for j in near[i]]
            p = (sum(q[0] for q in ps) / len(ps), sum(q[1] for q in ps) / len(ps), sum(q[2] for q in ps) / len(ps))
            moved = max(moved, math.dist(p, b.verts[i]))
            b.verts[i] = p
        if moved < 1e-12:
            return


# validate and the overlap check build it at every parameter's ends, most leaving it as it is; bounded, so
# a session in Blender dragging a slider doesn't keep every body it drew.
@lru_cache(maxsize=128)
def body(
    x: float,
    plate_y: float,
    hole_y: float,
    slope: float,
    holes: Sequence[tuple[float, float]],
    form: Form = Form(),
) -> Mesh:
    """The agraffe, one turned piece: a cylinder DIAMETER across, its axis upright through (x, middle C's
    plane), standing on the plate at plate_y with its SHANK screwed SHANK_DEPTH into it. Its head is milled
    from it: two flats, square to the string, THICKNESS apart, cut down to the notches' floors HOLE_UP below
    the holes' centres (hole_y), so its sides are the cylinder's own surface; below the floors it's the
    whole cylinder, the collar. Its top arches across the keyboard, its crown HEAD_HIGH above the floors and
    form.rise above the flats' tops. Each hole is given as its place across at x and its axis's angle in
    plan (radians), all sloping by slope in the section; three, evenly spaced, as the target lays them out.
    Each hole's bearing edges are rounded to form.bearing."""
    if form.rise <= 0:
        raise ValueError("the agraffe's top needs an arch: its rise must be over 0")
    zs = [z for z, _ in holes]
    if len(zs) != 3 or any(abs((q - p) - (zs[1] - zs[0])) > 1e-9 for p, q in pairwise(zs)):
        raise ValueError("the agraffe's layout (the owner's target) has three holes, evenly spaced")
    b = Builder()
    faces: list[tuple[tuple[int, ...], Vec3]] = []  # each face and a direction its normal should point along
    free: list[int] = []  # vertices whose places relax sets
    rc, rs, h = DIAMETER / 2, SHANK / 2, THICKNESS / 2
    bottom = hole_y - HOLE_UP  # the notches' floors, the collar's top
    crest = bottom + HEAD_HIGH
    edge_y = crest - form.rise  # the flats' tops
    zc = math.sqrt(rc * rc - h * h)  # the flats' edges, across
    z_side = (6 * rc - 2 * zc) / 4  # the head's sides' middle column: its limit on the cylinder
    if plate_y >= bottom:
        raise ValueError("the agraffe's collar needs height: its floors must stand above the plate")

    def quad(idx: Sequence[int], out: Vec3) -> None:
        faces.append((tuple(idx), out))

    def crease_loop(idx: Sequence[int], closed: bool) -> None:
        for a, c in pairwise((*idx, idx[0]) if closed else idx):
            b.crease(a, c)

    def placeholder() -> int:
        i = b.add((x, bottom, 0.0))
        free.append(i)
        return i

    # ---- The body's rings (angles from the treble side, +z, towards the tail, +x): the side's middle, the
    # rear floor's rim from the treble flat's corner to the bass's, the bass side's middle, the front floor's.
    thc = math.asin(h / rc)
    step = (math.pi - 2 * thc) / 10
    angles = [0.0, *(thc + i * step for i in range(11)), math.pi, *(math.pi + thc + i * step for i in range(11))]
    corners = (1, 11, 13, 23)  # rear treble, rear bass, front bass, front treble: where the flats' edges stand

    def circle(r: float) -> list[Point]:
        return [(r * math.sin(a), r * math.cos(a)) for a in angles]

    def lay(pts: Sequence[Point], y: float) -> list[int]:
        return b.add_all([(x + p[0], y, p[1]) for p in pts])

    top_ring = lay(ring(circle(rc), corners), bottom)  # the collar's top: the floors' rims, the sides' feet
    seat_ring = lay(ring(circle(rc)), plate_y)
    strips = max(1, math.ceil((bottom - plate_y) / COLLAR_STRIP - 1e-9))  # the collar's, round its side
    collar = [seat_ring, *(lay(ring(circle(rc)), plate_y + (bottom - plate_y) * k / strips) for k in range(1, strips)),
              top_ring]  # fmt: skip
    shank_angles = [
        2 * math.pi * i / RING for i in range(RING)
    ]  # evenly round: the seat's and shank's quads wide enough
    shank_rings = [
        lay(ring([(rs * math.sin(a), rs * math.cos(a)) for a in shank_angles]), y)
        for y in (plate_y - SHANK_DEPTH * k / SHANK_STRIPS for k in range(SHANK_STRIPS + 1))
    ]
    ft, fb, rt, rb = top_ring[23], top_ring[13], top_ring[1], top_ring[11]  # the flats' bottom corners

    # ---- The holes: each a front mouth (its countersink's rim on the front flat), the bore's ends (its bearing
    # edges) and the rear mouth, eight round; the loops' limits on the cone and the bore.
    rho, sink = AGRAFFE_HOLE / 2, COUNTERSINK / 2
    depth = sink - rho  # a 90° countersink is as deep along its axis as it widens
    mouths: list[tuple[list[int], list[int]]] = []
    for c, t in axes(x, hole_y, slope, holes):
        e_up, e_side = frame(t)
        dirs: list[Vec3] = []
        for j in range(HOLE_RING):
            ca, sa = math.cos(2 * math.pi * j / HOLE_RING), math.sin(2 * math.pi * j / HOLE_RING)
            dirs.append((ca * e_up[0] + sa * e_side[0], ca * e_up[1] + sa * e_side[1], ca * e_up[2] + sa * e_side[2]))
        loops = []
        for xf, sign in ((x - h, -1.0), (x + h, 1.0)):
            s_edge = (xf - c[0]) / t[0] - sign * depth  # the bearing edge, along the axis from c
            o_edge = along(c, t, s_edge)
            apex = along(c, t, s_edge - sign * rho)  # the countersink's cone, from its apex through the edge
            edge = b.add_all([along(o_edge, d, rho / F8) for d in dirs])
            o = along(c, t, (xf - c[0]) / t[0])  # the axis on the flat
            mouth = []
            for d in dirs:
                on_edge = along(o_edge, d, rho)
                gen = sub3(on_edge, apex)  # the cone's line through it
                on_flat = along(apex, gen, (xf - apex[0]) / gen[0])
                mouth.append(b.add(along(o, sub3(on_flat, o), 1 / F8)))
            loops.append((mouth, edge))
        (mf, ef), (mr, er) = loops
        for lo, hi in ((mf, ef), (ef, er), (er, mr)):
            for j in range(HOLE_RING):
                j2 = (j + 1) % HOLE_RING
                cell = (lo[j], lo[j2], hi[j2], hi[j])
                mc = centre([b.verts[i] for i in cell])
                quad(cell, sub3(along(c, t, dot3(sub3(mc, c), t)), mc))  # into the hole
        for loop in (mf, ef, er, mr):
            crease_loop(loop, closed=True)
        for loop in (ef, er):
            for a, c2 in zip(loop, (*loop[1:], loop[0]), strict=True):
                b.bevel(a, c2)
        mouths.append((mf, mr))

    # ---- The flats (front, then rear), each in its (z across, y up): its top row and foot, its edges up the
    # cylinder, the holes' mouths, a row above them (t1) and below (b1), and one vertex out at each side (xs).
    tops: list[list[int]] = []
    feet: list[list[int]] = []
    flat_sides: list[dict[float, list[int]]] = []
    zs11 = [-zc + 2 * zc * i / 10 for i in range(11)]
    for k_f, (xf, sign, (c_b, c_t)) in enumerate(((x - h, -1.0, (fb, ft)), (x + h, 1.0, (rb, rt)))):
        yc = hole_y + (xf - x) * math.tan(slope)
        rows = ((bottom + yc) / 2, yc, (yc + edge_y) / 2)  # the edges' points up the cylinder
        top_row = b.add_all([(xf, edge_y, z) for z in zs11])
        foot_row = [c_b, *b.add_all([(xf, bottom, z) for z in zs11[1:-1]]), c_t]
        col = {
            sd: [c_b if sd < 0 else c_t, *b.add_all([(xf, y, sd * zc) for y in rows]), top_row[0 if sd < 0 else -1]]
            for sd in (-1.0, 1.0)
        }
        tops.append(top_row)
        feet.append(foot_row)
        flat_sides.append(col)
        m = [mouths[k][k_f] for k in range(3)]
        t1 = [placeholder() for _ in range(9)]
        b1 = [placeholder() for _ in range(9)]
        xb, xt = placeholder(), placeholder()
        chain_top = [i for mm in m for i in (mm[7], mm[0], mm[1])]
        chain_bot = [i for mm in m for i in (mm[5], mm[4], mm[3])]
        out: Vec3 = (sign, 0.0, 0.0)
        upper = [col[-1.0][3], *t1, col[1.0][3]]
        lower = [col[-1.0][1], *b1, col[1.0][1]]
        for i in range(10):
            quad((top_row[i], top_row[i + 1], upper[i + 1], upper[i]), out)
            quad((lower[i], lower[i + 1], foot_row[i + 1], foot_row[i]), out)
        for i in range(8):
            quad((t1[i], t1[i + 1], chain_top[i + 1], chain_top[i]), out)
            quad((chain_bot[i], chain_bot[i + 1], b1[i + 1], b1[i]), out)
        for k in range(2):
            quad((m[k][1], m[k + 1][7], m[k + 1][6], m[k][2]), out)
            quad((m[k][2], m[k + 1][6], m[k + 1][5], m[k][3]), out)
        for sd, mm, (tr, rr, br), t_end, b_end, xx in ((1.0, m[2], (1, 2, 3), t1[8], b1[8], xt),
                                                        (-1.0, m[0], (7, 6, 5), t1[0], b1[0], xb)):  # fmt: skip
            quad((t_end, mm[tr], mm[rr], xx), out)
            quad((xx, mm[rr], mm[br], b_end), out)
            quad((t_end, xx, col[sd][2], col[sd][3]), out)
            quad((xx, b_end, col[sd][1], col[sd][2]), out)
        crease_loop(top_row, closed=False)
        crease_loop(foot_row, closed=False)
        for sd in (-1.0, 1.0):
            crease_loop(col[sd], closed=False)

    # ---- The top: the front flat's top row, the ridge, the rear's; the ridge set where its limit is the crown.
    ridge_y = crest + form.rise / 2
    ridge = b.add_all([(x, ridge_y, z) for z in [-z_side, *zs11[1:-1], z_side]])
    for i in range(10):
        quad((tops[0][i], tops[0][i + 1], ridge[i + 1], ridge[i]), UP)
        quad((ridge[i], ridge[i + 1], tops[1][i + 1], tops[1][i]), UP)
    for e_i in (0, 10):
        crease_loop((tops[0][e_i], ridge[e_i], tops[1][e_i]), closed=False)

    # ---- The head's sides, between the flats' edges, under the ridge's ends: a column in the middle.
    for sd, foot_mid, r_end in ((1.0, top_ring[0], ridge[10]), (-1.0, top_ring[12], ridge[0])):
        fc, rc_ = flat_sides[0][sd], flat_sides[1][sd]
        ys = [(b.verts[fc[j]][1] + b.verts[rc_[j]][1]) / 2 for j in (1, 2, 3)]
        mids = [foot_mid, *b.add_all([(x, y, sd * z_side) for y in ys]), r_end]
        for j in range(4):
            quad((fc[j], fc[j + 1], mids[j + 1], mids[j]), (0.0, 0.0, sd))
            quad((mids[j], mids[j + 1], rc_[j + 1], rc_[j]), (0.0, 0.0, sd))

    # ---- The floors, each between its flat's foot and the collar's rim, as the target fills them: rows across
    # from the foot, the middle ones turning up into the rim at a pole each side (p).
    for k_f, arc in enumerate((top_ring[13:24], top_ring[1:12])):
        a_row = feet[k_f]
        # The rim's vertices by their place across: r(i) for i from -5 (bass) to 5 (treble).
        rim = {i: arc[5 + i] if k_f == 0 else arc[5 - i] for i in range(-5, 6)}
        at_foot = {i: a_row[5 + i] for i in range(-5, 6)}
        bb = {i: placeholder() for i in range(-4, 5)}
        cc = {i: placeholder() for i in range(-2, 3)}
        dd = {i: placeholder() for i in range(-2, 3)}
        pole = {hs: placeholder() for hs in (-1, 1)}
        turn = {hs: placeholder() for hs in (-1, 1)}
        for hs in (-1, 1):  # the treble's half, then the bass's, mirrored
            a0, a1, a2, a3, a4, a5 = (at_foot[hs * i] for i in range(6))
            v0, v1, v2, v3, v4 = (bb[hs * i] for i in range(5))
            c0, c1, c2 = (cc[hs * i] for i in range(3))
            d0, d1, d2 = (dd[hs * i] for i in range(3))
            r0, r1, r2, r3, r4 = (rim[hs * i] for i in range(5))
            pv, qv = pole[hs], turn[hs]
            for fq in ((a0, a1, v1, v0), (a1, a2, v2, v1), (a2, a3, v3, v2), (a3, a4, v4, v3), (a4, a5, r4, v4),
                       (v0, v1, c1, c0), (v1, v2, c2, c1), (v2, v3, pv, c2), (v3, v4, qv, pv), (v4, r4, r3, qv),
                       (c0, c1, d1, d0), (c1, c2, d2, d1), (c2, pv, qv, d2), (qv, r3, r2, d2),
                       (d0, d1, r1, r0), (d1, d2, r2, r1)):  # fmt: skip
                quad(fq, UP)
        crease_loop(arc, closed=False)

    # ---- The collar, its seat on the plate round the shank, the shank and its end (a grid, no fan).
    for i in range(RING):
        i2 = (i + 1) % RING
        radial = (math.sin(angles[i]) + math.sin(angles[i2]), 0.0, math.cos(angles[i]) + math.cos(angles[i2]))
        for lo, hi in pairwise(collar):
            quad((lo[i], lo[i2], hi[i2], hi[i]), radial)
        quad((seat_ring[i], seat_ring[i2], shank_rings[0][i2], shank_rings[0][i]), DOWN)
        for lo, hi in pairwise(shank_rings):
            quad((hi[i], hi[i2], lo[i2], lo[i]), radial)
    end_ring = shank_rings[-1]
    y_end = plate_y - SHANK_DEPTH
    side = RING // 4  # the end's grid, side by side quads, inside a square of RING points round its middle
    a_sq = END_SQUARE * rs
    sq_corners = [(a_sq, a_sq), (a_sq, -a_sq), (-a_sq, -a_sq), (-a_sq, a_sq)]  # (x, z), at the rim's 45°s
    square = [0] * RING
    for k in range(4):
        (x0, z0), (x1, z1) = sq_corners[k], sq_corners[(k + 1) % 4]
        for j in range(side):
            square[(side // 2 + side * k + j) % RING] = b.add(
                (x + x0 + (x1 - x0) * j / side, y_end, z0 + (z1 - z0) * j / side)
            )
    grid = [[-1] * (side + 1) for _ in range(side + 1)]
    first = side // 2  # the square's first corner on the rim's ring
    for j in range(side + 1):
        grid[j][0] = square[(first + j) % RING]
        grid[side][j] = square[(first + side + j) % RING]
        grid[side - j][side] = square[(first + 2 * side + j) % RING]
        grid[0][side - j] = square[(first + 3 * side + j) % RING]
    for i in range(1, side):
        for j in range(1, side):
            grid[i][j] = placeholder()
            b.verts[grid[i][j]] = (x, y_end, 0.0)
    for i in range(RING):
        i2 = (i + 1) % RING
        quad((end_ring[i], end_ring[i2], square[i2], square[i]), DOWN)
    for i in range(side):
        for j in range(side):
            quad((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]), DOWN)
    crease_loop(seat_ring, closed=True)
    crease_loop(shank_rings[0], closed=True)
    crease_loop(end_ring, closed=True)

    # ---- The flats', floors' and end's insides relaxed, each in its plane; then the faces, wound outwards.
    relax(b, [f for f, _ in faces], free)
    for face, toward in faces:
        b.face(*(face if dot3(newell([b.verts[i] for i in face]), toward) > 0 else face[::-1]))
    b.mark("sides", [i for col in flat_sides for sd in (-1.0, 1.0) for i in col[sd]])
    b.mark("seat", seat_ring)
    b.mark("shank end", end_ring)
    recipe = (Subdivision(LEVELS), Bevel(offset(form.bearing), SEGMENTS), SmoothByAngle(SMOOTH_ANGLE))
    return b.mesh("brass", fem=True, recipe=recipe, smooth=True)


@dataclass(frozen=True)
class Measured:
    """What the head measures on its applied mesh (mm and degrees), hole by hole from the bass string's."""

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


BORE_RINGS = 1e-3  # mm: the bore's vertices this close along its axis are one ring
ON_LINE = math.cos(math.radians(0.5))  # a vertex this close in angle to a hole's top (or bottom) lies on that line


@dataclass(frozen=True)
class HolePoint:
    """An applied vertex near a hole, in the hole's terms (from the place and axis body gave it): s along
    the axis, rr out from it, toward how near its bearing line's direction (1: on it)."""

    p: Vec3
    s: float
    rr: float
    toward: float


def hole_points(head: Mesh, c: Vec3, t: Vec3, bear: Vec3, reach: float) -> list[HolePoint]:
    out = []
    for p in head.verts:
        d = sub3(p, c)
        if dot3(d, d) > reach * reach:
            continue
        s = dot3(d, t)
        radial = (d[0] - s * t[0], d[1] - s * t[1], d[2] - s * t[2])
        rr = math.sqrt(dot3(radial, radial))
        out.append(HolePoint(p, s, rr, dot3(radial, bear) / rr if rr > 0 else 0.0))
    return out


def round_radius(profile: Sequence[Point]) -> float:
    """A round's radius from its profile in the plane through its hole's axis ((s, rr), from the bore out,
    the bore's last straight point first): the circle tangent to the bore and the countersink where the
    round leaves them, from its two tangent lengths to the edge the round replaced. The round is the Bevel's
    SEGMENTS segments, and the point after them is on the countersink; Blender's Bevel makes a round close to
    a circle's arc, meeting both faces at its offset from the edge."""
    start = 1  # profile[0] is a bore point before the round, profile[1] the round's start
    end = start + SEGMENTS
    if len(profile) < end + 2:
        raise ValueError("an agraffe's bearing round: too few points up its countersink to measure")
    (s0, r0), (s1, r1) = profile[start], profile[end]
    u = (s0 - profile[0][0], r0 - profile[0][1])  # along the bore, outwards
    v = (profile[end + 1][0] - s1, profile[end + 1][1] - r1)  # along the countersink, outwards
    # The edge: where the bore's line through the start meets the countersink's back through the end.
    den = u[0] * v[1] - u[1] * v[0]
    k = ((s1 - s0) * v[1] - (r1 - r0) * v[0]) / den
    edge = (s0 + k * u[0], r0 + k * u[1])
    phi = math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / math.hypot(*u) / math.hypot(*v))))
    tangent = (math.dist(edge, (s0, r0)) + math.dist(edge, (s1, r1))) / 2
    return tangent / math.tan(phi / 2)


def measure(
    head: Mesh,
    design: Sequence[tuple[Vec3, Vec3]],
    wires: Sequence[Sequence[Vec3]],
    r: float,
    top: bool,
) -> Measured:
    """Measures the head's applied mesh (model/bake.py) round each hole: design gives each hole's centre and
    axis as body was asked to make it, only to find its vertices. Its bore's vertices (as far out from its
    axis as the hole's radius) lie in rings; their centres give the hole's centre (the middle ring's) and
    its axis (the end rings'). Along the hole's top (top: the wires bear there; else its bottom) its
    vertices make its bearing line, each wire's gap to it (wires: each string's centre line through its
    hole, a polyline; r its radius), and each bearing edge's round (round_radius). The outer holes' walls
    run to the flats' edges ("sides"), where the walls are thinnest, from the holes' rounded mouths."""
    rho = AGRAFFE_HOLE / 2
    h = THICKNESS / 2
    reach = math.hypot(h / min(t[0] for _, t in design) + 0.1, COUNTERSINK / 2 + 0.5)
    mouth = COUNTERSINK / 2 + 0.05  # the mouths' reach on the flats
    centres, axes_, bearing, edges, extents = [], [], [], [], []
    for k, (c, t) in enumerate(design):
        e_up, _ = frame(t)
        bear = e_up if top else (-e_up[0], -e_up[1], -e_up[2])
        pts = hole_points(head, c, t, bear, reach)
        bore = sorted((q for q in pts if 0.99 * rho <= q.rr <= rho + 1e-3), key=lambda q: q.s)
        rings: list[list[HolePoint]] = []
        for q in bore:
            if rings and q.s - rings[-1][-1].s < BORE_RINGS:
                rings[-1].append(q)
            else:
                rings.append([q])
        mids = [centre([q.p for q in rg]) for rg in rings]
        centres.append(min(zip(rings, mids, strict=True), key=lambda rm: abs(sum(q.s for q in rm[0]) / len(rm[0])))[1])
        axes_.append(sub3(mids[-1], mids[0]))
        line = [q.p for q in bore if q.toward > ON_LINE]
        wire = wires[k]
        bearing.append(min(segment_gap(p, q, a, b) for p, q in pairwise(line) for a, b in pairwise(wire)) - r)
        along_top = [q for q in pts if q.toward > ON_LINE]
        for sign in (-1.0, 1.0):
            prof = sorted(
                ((sign * q.s, q.rr) for q in along_top if sign * q.s >= -BORE_RINGS and q.rr < mouth),
                key=lambda sr: sr[0],
            )
            last = max(i for i, (_, rr) in enumerate(prof) if rr - rho < 1e-4)
            edges.append(round_radius(prof[last - 1 :]))
        extents.append([q.p[2] for q in pts if q.rr <= mouth and abs(q.s) <= h / t[0] + 0.05])
    sides = head.landmark("sides")
    lo, hi = min(p[2] for p in sides), max(p[2] for p in sides)
    return Measured(
        tuple(b[2] - a[2] for a, b in pairwise(centres)),
        tuple(math.degrees(math.atan2(a[1], a[0])) for a in axes_),
        tuple(math.degrees(math.atan2(a[2], a[0])) for a in axes_),
        tuple(bearing),
        (min(extents[0]) - lo, hi - max(extents[-1])),
        tuple(edges),
    )
