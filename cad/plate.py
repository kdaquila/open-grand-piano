"""wip"""
import math
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Edge, Face, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.gp import gp_Pln, gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.collections import List_TopoDS_Shape

from cad import bank as bank_curve
from model import agraffe, plate, string_path
from model.shapes import Point

NUMBER, NAME = "73", "Plate"
FAR = 4000.0


@dataclass(frozen=True)
class Inputs:
    at: plate.FrameAt
    bank: string_path.Bank

    def key(self):
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v):
    return Inputs(string_path.frame_at(v), string_path.bank(v))


# plan
def V(p: Point, y=0.0): return Vector(p[0], y, p[1])


def lines(pts): return [Edge.make_line(V(a), V(b)) for a, b in pairwise(pts) if math.dist(a, b) > 1e-6]


def bent(line, r=plate.BEND):
    """polyline, its corners rounded, exact"""
    if len(line) == 2: return lines(line)
    out, at = [], line[0]
    for a, m, b in plate.rounds(tuple(line), r):
        out += lines((at, a)); out.append(Edge.make_three_point_arc(V(a), V(m), V(b))); at = b
    return out + lines((at, line[-1]))


def beside(line, d):
    """polyline d to its left/right, exactly mitred"""
    if d == 0: return tuple(line)
    out = []
    n = []
    for a, b in pairwise(line):
        L = math.dist(a, b); n.append((-(b[1] - a[1]) / L * d, (b[0] - a[0]) / L * d))
    out.append((line[0][0] + n[0][0], line[0][1] + n[0][1]))
    for p, u, w in zip(line[1:-1], n, n[1:]):
        k = d * d / (d * d + u[0] * w[0] + u[1] * w[1])
        out.append((p[0] + (u[0] + w[0]) * k, p[1] + (u[1] + w[1]) * k))
    out.append((line[-1][0] + n[-1][0], line[-1][1] + n[-1][1]))
    return tuple(out)


def region(edges):
    """a flat face in plan, always facing up"""
    f = Face(Wire(edges))
    return f if f.normal_at().Y > 0 else Face(BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0)), f.outer_wire().wrapped, True).Face())


def ribbon(line, wide, r=plate.BEND, nose=False):
    a, b = beside(line, wide / 2), beside(line, -wide / 2)
    left, right = bent(a, r), bent(b, r)
    end = lines((a[-1], b[-1]))
    if nose:
        p, q = line[-2], line[-1]; L = math.dist(p, q)
        tip = (q[0] + (q[0] - p[0]) / L * wide / 2, q[1] + (q[1] - p[1]) / L * wide / 2)
        end = [Edge.make_three_point_arc(V(a[-1]), V(tip), V(b[-1]))]
    return region([*left, *end, *right, *lines((b[0], a[0]))])


def prism(face, y0, y1):
    f = face.moved(Plane((0, y0, 0)).location) if y0 else face
    return Solid.extrude(f, Vector(0, y1 - y0, 0))


def ease(knots, back=False):
    """cast curve edges in xy"""
    out = []
    for (x0, y0), (x1, y1) in pairwise(knots):
        if abs(y1 - y0) < 1e-9: out.append(Edge.make_line((x0, y0, 0), (x1, y1, 0)))
        else:
            h = (x1 - x0) / 3
            out.append(Edge.make_bezier((x0, y0, 0), (x0 + h, y0, 0), (x1 - h, y1, 0), (x1, y1, 0)))
    return out


def slab(under, top, x0, x1):
    """all z, between two curves' knots"""
    def full(k):
        k = [p for p in k]
        if k[0][0] > x0: k = [(x0, k[0][1]), *k]
        if k[-1][0] < x1: k = [*k, (x1, k[-1][1])]
        while k[-2][0] >= x1: k = k[:-1]
        return tuple(k)
    u, t = full(under), full(top)
    e = [*ease(u), *ease(t)]
    a, b = u[0][0], u[-1][0]
    assert a == t[0][0] and b == t[-1][0], (a, b, t)
    e += [Edge.make_line((a, u[0][1], 0), (a, t[0][1], 0)), Edge.make_line((b, u[-1][1], 0), (b, t[-1][1], 0))]
    f = Face(Wire(e)).moved(Plane((0, 0, -FAR / 2)).location)
    return Solid.extrude(f, Vector(0, 0, FAR))


def many(shapes):
    out = List_TopoDS_Shape()
    for s in shapes: out.Append(s.wrapped)
    return out


def run(op, a, b, what, n=1):
    op.SetArguments(many(a)); op.SetTools(many(b)); op.SetRunParallel(True); op.Build()
    if not op.IsDone(): raise ValueError(f"plate: {what} failed")
    got = Shape.cast(op.Shape()).solids()
    if n and len(got) != n: raise ValueError(f"plate: {len(got)} solids after {what}, not {n}")
    return got


def fuse(shapes, what): 
    return run(BRepAlgoAPI_Fuse(), shapes[:1], shapes[1:], what)[0]
def cut(a, tools, what): return run(BRepAlgoAPI_Cut(), [a], tools, what)[0]
def common(a, b, what): return run(BRepAlgoAPI_Common(), [a], [b], what)[0]


def clean(s, what):
    u = ShapeUpgrade_UnifySameDomain(s.wrapped, True, True, True); u.Build()
    got = Shape.cast(u.Shape()).solids()
    assert len(got) == 1, what
    return got[0]


def flat(op, a, b, big=False):
    o = {"+": BRepAlgoAPI_Fuse, "-": BRepAlgoAPI_Cut, "&": BRepAlgoAPI_Common}[op]()
    o.SetArguments(many([a])); o.SetTools(many([b])); o.Build()
    got = o.Shape()
    if op == "+":
        u = ShapeUpgrade_UnifySameDomain(got, True, True, True); u.Build(); got = u.Shape()
    f = Shape.cast(got).faces()
    if big: return max(f, key=lambda q: q.area)
    if len(f) != 1: raise ValueError(f"plan {op}: {len(f)} faces")
    return f[0]


@dataclass(frozen=True)
class Arc:
    """a: start, t: unit tangent there, b: end, u: unit tangent there"""
    a: Point
    t: Point
    b: Point
    u: Point

    def beside(self, d):
        return Arc((self.a[0] - self.t[1] * d, self.a[1] + self.t[0] * d), self.t, (self.b[0] - self.u[1] * d, self.b[1] + self.u[0] * d), self.u)

    def edge(self):
        if abs(self.t[0] * self.u[1] - self.t[1] * self.u[0]) < 1e-9: return Edge.make_line(V(self.a), V(self.b))
        return Edge.make_tangent_arc(V(self.a), V(self.t), V(self.b))


def unit(p): 
    n = math.hypot(*p); return (p[0] / n, p[1] / n)


def biarc(a, t, b, u):
    """two arcs from a (heading t) to b (heading u), tangent to one another"""
    v = (b[0] - a[0], b[1] - a[1]); w = (t[0] + u[0], t[1] + u[1])
    vw, vv, k = v[0] * w[0] + v[1] * w[1], v[0] ** 2 + v[1] ** 2, 2 * (1 - t[0] * u[0] - t[1] * u[1])
    d = vv / (2 * vw) if k < 1e-12 else (-vw + math.sqrt(vw * vw + k * vv)) / k
    p, q = (a[0] + t[0] * d, a[1] + t[1] * d), (b[0] - u[0] * d, b[1] - u[1] * d)
    m, h = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), unit((q[0] - p[0], q[1] - p[1]))
    return [Arc(a, t, m, h), Arc(m, h, b, u)]


TURNED = math.radians(30)


def arcs(pts, step, closed=False):
    """a smooth curve given by many points, as arcs tangent to one another, two for every `step` along it"""
    pts = list(pts)
    n = len(pts)
    if closed: pts = [*pts, pts[0]]
    s = [0.0]
    def turn(j):
        """how far it turns at a point (rad)"""
        if not closed and j in (0, len(pts) - 1): return 0.0
        e, f, g = pts[(j - 1) % n], pts[j % n], pts[(j + 1) % n]
        x, y = unit((f[0] - e[0], f[1] - e[1])), unit((g[0] - f[0], g[1] - f[1]))
        return abs(math.atan2(x[0] * y[1] - x[1] * y[0], x[0] * y[0] + x[1] * y[1]))
    for j, (a, b) in enumerate(pairwise(pts)): s.append(s[-1] + math.dist(a, b) + step * (turn(j) + turn(j + 1)) / 2 / TURNED)
    many_ = max(1, round(s[-1] / step))
    picks = sorted({min(range(len(s)), key=lambda j: abs(s[j] - s[-1] * k / many_)) for k in range(many_ + 1)})
    def head(j):
        if closed: e, f, g = pts[(j - 1) % n], pts[j % n], pts[(j + 1) % n]
        else:
            if j in (0, len(pts) - 1): 
                k = 0 if j == 0 else j - 1
                return unit((pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]))
            e, f, g = pts[j - 1], pts[j], pts[j + 1]
        l, r = math.dist(e, f), math.dist(f, g)  # the tangent of the circle through the three
        return unit(tuple((f[i] - e[i]) / l * r + (g[i] - f[i]) / r * l for i in (0, 1)))
    heads = {j: head(j) for j in picks}
    if closed: heads[picks[-1]] = heads[0]
    out = []
    for j, k in pairwise(picks): out += biarc(pts[j], heads[j], pts[k], heads[k])
    return out


# ---- the pieces
S0, S1 = plate.SPAN


def web(i: Inputs):
    """section swept across, following the rear edge"""
    b, rear = i.bank, plate.WEB_REAR
    sec = string_path.web_section(b).pts
    # underside from the model's section: from PINBLOCK_TOP at (high) on to (r1, low)
    k = next(n for n, p in enumerate(sec) if p[1] == i.at.pinblock[2] and p[0] > plate.FRONT + 20)
    under = sec[k:]
    x0 = plate.FRONT - 60
    top = bank_curve.edges(b, x0, rear)
    low = [(x0, i.at.pinblock[2]), *under, sec[0]]
    e = [*top, Edge.make_line((rear, i.at.plate_y, 0), (*sec[0], 0)),
         *[Edge.make_line((*p, 0), (*q, 0)) for p, q in pairwise(low)],
         Edge.make_line((x0, b.top, 0), (*low[0], 0))]
    line = plate.WEB_EDGE
    d = line[0][0] - rear
    f = Face(Wire(e)).moved(Plane((d, 0, S0)).location)
    spine = Wire(bent(line))
    m = BRepOffsetAPI_MakePipeShell(spine.wrapped)
    m.SetMode(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)))
    m.Add(f.outer_wire().wrapped)
    m.Build(); assert m.MakeSolid()
    s = Solid(m.Shape().TShape() and m.Shape()) if False else Shape.cast(m.Shape()).solids()[0]
    if s.volume < 0: s = Solid(s.wrapped.Reversed())
    return cut(s, [box(x0 - 200, plate.FRONT, 0, 2000, -FAR, FAR)], "web's front")


def box(x0, x1, y0, y1, z0, z1): return Solid.make_box(x1 - x0, y1 - y0, z1 - z0, Plane((x0, y0, z0)))


def pieces(i: Inputs):
    at = i.at
    top, inner = at.pin_plate + plate.FLANGE_UP, plate.FRONT + plate.FLANGE
    high, hitch, panel = plate.frame_top(at), at.hitch_top, plate.panel_top(at)
    inweb = (at.pinblock[2] + at.plate_y) / 2
    whole, zone = plan_rear(i)
    lower = flat("-", whole, zone(plate.PANEL_THICK / 2))
    out = {"web": web(i), "flange": box(plate.FRONT, inner, at.pinblock[2] - plate.FLANGE_DOWN, top, S0, S1)}
    rise = ((inner + 15, top), (392.0, high))
    # bar
    bar = plate.BAR
    b0 = beside(bar, plate.BAR_WIDE / 2), beside(bar, -plate.BAR_WIDE / 2)
    on = lambda p, q: (q[0] + (q[0] - p[0]) * 0.2, q[1] + (q[1] - p[1]) * 0.2)
    ext = lambda l: (on(l[1], l[0]), *l[1:-1], on(l[-2], l[-1]))
    low = at.string_y + plate.BAR_OVER
    out["bar"] = common(prism(ribbon(ext(bar), plate.BAR_WIDE), low, high), box(0, FAR, 0, 2000, S0, plate.capo_from()), "bar")
    # capo: the bar and its V in one section, square to its line
    (ax, az), (bx, bz) = bar[-2], bar[-1]
    L = math.dist((ax, az), (bx, bz)); d = Vector((bx - ax) / L, 0, (bz - az) / L)
    k = (plate.capo_from() - az) / (bz - az)
    L *= 1 - k; ax, az = ax + (bx - ax) * k, plate.capo_from()
    pl = Plane(origin=(ax, at.string_y, az) , x_dir=Vector(0, 1, 0).cross(d), z_dir=d)
    r, w, dp, up = plate.CAPO_EDGE, plate.BAR_WIDE / 2, plate.CAPO_DEEP, high - at.string_y
    dx, dy = w, dp - r; D = math.hypot(dx, dy); base = math.atan2(dy, dx); al = math.acos(r / D)
    t = (r * math.cos(base - al), r + r * math.sin(base - al))
    side_ = lambda s: [Edge.make_line((s * a[0], a[1], 0), (s * b[0], b[1], 0)) for a, b in ((t, q0), (q2, (w, up)))] + [Edge.make_three_point_arc(*((s * q[0], q[1], 0) for q in (q0, q1, q2)))]
    ((q0, q1, q2),) = plate.rounds((t, (w, dp), (w, up)), 8.0)
    e = [Edge.make_three_point_arc((-t[0], t[1], 0), (0, 0, 0), (*t, 0)), *side_(1), *side_(-1), Edge.make_line((w, up, 0), (-w, up, 0))]
    sec = pl.from_local_coords(Face(Wire(e)))
    out["capo"] = common(Solid.extrude(sec, d * (L + 40)), box(0, FAR, 0, 2000, plate.capo_from(), S1), "capo")
    # side wall
    wall = region(lines(((plate.FRONT, S1 - plate.SIDE_WIDE), (plate.SIDE_TO, S1 - plate.SIDE_WIDE), (plate.SIDE_TO, S1), (plate.FRONT, S1), (plate.FRONT, S1 - plate.SIDE_WIDE))))
    barend = bar[-1][0] + w + 20
    out["wall"] = common(prism(wall, 700, 1000), slab(((470.0, inweb), (600.0, hitch - plate.HITCH_THICK)), (*rise, (barend, high), (plate.SIDE_TO, hitch + plate.NOSE)), plate.FRONT, plate.SIDE_TO), "wall")
    for s in plate.STRUTS:
        p, sec_ = plate.profile(s, at), s.section
        bx = plate.at_bar(s)
        line = s.line
        front = (plate.FRONT, *line[0][1:])
        rib = ribbon(line, sec_.rib, nose=True)
        n = line[-1][0] + 40
        out[s.name + " front"] = common(prism(region_front(s, bx), 700, 1000), slab(((0.0, inweb),), rise, 0.0, 1000.0), s.name)
        back = plate.cut_line(line, bx, line[-1][0])
        mid = tuple((x, (a + b) / 2) for (x, a), (_, b) in [])  
        lo = tuple((x, y + 3) for x, y in p.under)
        out[s.name + " rib"] = common(prism(ribbon(back, sec_.rib, nose=True), 700, 1000), slab(lo, p.top, 0.0, n), s.name + " rib")
        fe = p.foot_end if sec_ is not plate.LONG else p.foot_end
        long = sec_ is plate.LONG
        foot = back
        base = ribbon(foot, sec_.foot, nose=not long)
        for b in plate.bosses(at):
            if b.family == plate.ON_STRUTS and abs(s.z(b.at[0]) - b.at[1]) < 1 and sec_.foot / 2 < b.pad / 2 + 4:
                k = b.pad / 2 + plate.NOSE_ROUND
                base = flat("+", base, region([Edge.make_circle(k, Plane(V(b.at), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))]))
        if not (s is plate.STRUTS[1]):  # the landing: no wedge between the foot's underside and the hitch plate's top
            fill = flat("&", flat("&", base, lower), region(lines(((p.under[-2][0] - 60, -900.0), (p.under[-1][0] + 5, -900.0), (p.under[-1][0] + 5, 900.0), (p.under[-2][0] - 60, 900.0), (p.under[-2][0] - 60, -900.0)))))
            out[s.name + " landing"] = common(prism(fill, hitch - plate.HITCH_THICK / 2, 1000), slab(((0.0, 700.0),), tuple((x, y + 4) for x, y in p.under), 0.0, 3000.0), "landing")
        out[s.name + " foot"] = common(prism(base, 700, 1000), slab(p.under, p.foot, 0.0, fe if long else n), s.name + " foot")
        # post
        out[s.name + " post"] = common(common(prism(ribbon(ext(bar), plate.BAR_WIDE + 2 * plate.POST_OUT), at.plate_y - plate.WEB, high), prism(ribbon(plate.cut_line(line, bx - 40, bx + 40), sec_.foot), 700, 1000), "post"), box(0, FAR, 0, 2000, S0, S1), "post")
    c, m = plate.STRUTS[1], plate.STRUTS[2]
    xc, xm = plate.at_bar(c), plate.at_bar(m)
    # one post under the bar for the two struts that meet just behind it, no slit between
    a1, b1, a2, b2 = ((x, t.z(x) + 5 * k) for x, t, k in ((400.0, m, 1), (500.0, m, 1), (500.0, c, -1), (400.0, c, -1)))
    out["post between"] = common(prism(ribbon(ext(bar), plate.BAR_WIDE + 2 * plate.POST_OUT), at.plate_y - plate.WEB, high), prism(region(lines((a1, b1, a2, b2, a1))), 700, 1000), "post between")
    out["between"] = prism(region(lines(((xm, m.z(xm)), (xc, c.z(xc)), plate.MEETING, (xm, m.z(xm))))), at.pins_top + plate.STRUT_OVER_PINS, at.pins_top + plate.STRUT_OVER_PINS + plate.MIDDLE.foot_thick)
    out.update(rear(i))
    for b in plate.bosses(at):
        if b.family == plate.ON_WEB: continue
        if b.family == plate.FRONT_EDGE:  # filling the corner between the flange and the rib beside it
            side = min((-1, 1), key=lambda q: min(abs(b.at[1] + q * b.pad / 2 - z) for z in uprights_at(b.at[0])))
            (x, z), h = b.at, b.pad / 2
            x0, z0, z1 = plate.FRONT + plate.FLANGE / 2, z + side * (h + 6), z - side * h
            free = Edge.make_tangent_arc(V((x + h, z)), Vector(0, 0, -side), V((x, z1)))
            out[b.name] = prism(region([*lines(((x, z1), (x0, z1), (x0, z0), (x + h, z0), (x + h, z))), free]), b.under, b.seat)
            continue
        up = b.seat - (plate.NOSE_PAD_UP if b.family == plate.ON_STRUTS else 0.0)
        out[b.name] = Solid.make_cylinder(b.pad / 2, up - b.under, Plane((b.at[0], b.under, b.at[1]), z_dir=(0, 1, 0)))
        if b.family == plate.ON_RIM: 
            out[b.name] = Solid.make_cylinder(b.pad / 2, b.seat - b.under-3, Plane((b.at[0], b.under+3, b.at[1]), z_dir=(0, 1, 0)))
    return out


def uprights_at(x):
    """the faces of the ribs and the treble wall at x"""
    return [*(s.z(x) + k * s.section.rib / 2 for s in plate.STRUTS for k in (-1, 1)), S1 - plate.SIDE_WIDE]


def region_front(s, bx):
    l = plate.cut_line(s.line, plate.FRONT + plate.FLANGE / 2, bx)
    return ribbon(l, s.section.rib)


def plan_rear(i):
    at = i.at
    front = arcs(plate.front_edge(at), 90.0)
    outer = [*(p for p in plate.edge()[::-1] if p[0] > 765.0 and p[1] > plate.BASS_BORDER[0][1] + 6), plate.BASS_BORDER[0]]
    outer[0] = (outer[0][0], S1)
    rim = arcs(outer, 90.0)
    whole = region([*(e.edge() for e in front), *lines((front[0].a, rim[0].a)), *(e.edge() for e in rim), *bent(plate.BASS_BORDER, 300.0), *lines((plate.BASS_BORDER[-1], front[-1].b))])
    def zone(d):
        """the raised panel's side of the step, d inside it; its corner by the opening rounded, the rest under the feet sharp"""
        a, b, c = plate.STEP
        k = 400.0 / math.dist(b, c)
        far = (c[0] + (c[0] - b[0]) * k, c[1] + (c[1] - b[1]) * k)
        line = (*plate.STEP_BASS, a, b, far)
        q = beside(line, -d)
        front = bent(q[3:], plate.STEP_BEND - d)
        return region([*front, *lines((q[-1], (3000.0, q[-1][1]), (3000.0, -900.0), (q[0][0], -900.0), *q[:4]))])
    return whole, zone


def rear(i: Inputs):
    at = i.at
    hitch, panel = at.hitch_top, plate.panel_top(at)
    whole, zone = plan_rear(i)
    inner = arcs([p for p in plate.rim_line()[::-1] if p[0] > 811.0 and p[1] > -580], 90.0)
    def inside(d):
        """everything inside a line d in from the rim flange's inner edge"""
        k = [e.beside(-d) for e in inner]
        b, u = k[-1].b, k[-1].u
        end = (b[0] + u[0] * 130, b[1] + u[1] * 130)
        z = S1 - plate.RIM_FLANGE - d
        # back along the first arc's heading to the side's own edge
        a, t = k[0].a, k[0].t
        a0 = (a[0] - (a[1] - z) / t[1] * t[0], z)
        return region([*bent(((500.0, z), a0, a), 30.0 - d), *(e.edge() for e in k), *lines((b, end, (500.0, end[1]), (500.0, z)))])
    r0, r1 = inside(0.0), inside(plate.PANEL_THICK)
    z0, z1 = zone(0.0), zone(plate.PANEL_THICK)
    everywhere = region(lines([(400.0, -950.0), (3100.0, -950.0), (3100.0, 950.0), (400.0, 950.0), (400.0, -950.0)]))
    u0, u1 = plate.rim_under(500.0), plate.rim_under(3100.0)
    def plane(d, top):  # from d over the rim flange's underside to a level
        return slab_of([(300.0, u0 - (u1 - u0) * 200 / 2600 + d), (3100.0, u1 + d), (3100.0, top), (300.0, top)])
    body = prism(whole, 700.0, panel)
    over = common(prism(flat("-", everywhere, r0), 690.0, 960.0), plane(plate.RIM_THICK, 950.0), "over the rim flange")
    body = cut(body, [over], "the rim flange's top")
    body = cut(body, [prism(flat("-", everywhere, z0), hitch, 960.0)], "the hitch plate's top")
    body = cut(body, [plane(0.0, 600.0)], "the rim flange's underside")
    body = cut(body, [prism(r1, 650.0, hitch - plate.HITCH_THICK)], "the hitch plate's underside")
    body = cut(body, [common(prism(r1, 640.0, panel - plate.PANEL_THICK), prism(z1, 630.0, 970.0), "pocket")], "the panel's underside")
    return {"rear": body}


def slab_of(p):
    e = [Edge.make_line((*a, -FAR / 2), (*b, -FAR / 2)) for a, b in pairwise([*p, p[0]])]
    return Solid.extrude(Face(Wire(e)), Vector(0, 0, FAR))


def holes(i):
    out = [prism(region([e.edge() for e in arcs(plate.smooth(plate.OPENING, closed=True), 70.0, closed=True)]), 700, 1000)]
    for (x, z), d in plate.round_holes():
        out.append(Solid.make_cylinder(d / 2, 300, Plane((x, 700, z), z_dir=(0, 1, 0))))
    return out


def rough(i):
    p = pieces(i)
    s = fuse(list(p.values()), "pieces")
    s = cut(s, holes(i), "holes")
    return clean(s, "rough")
