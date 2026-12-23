"""The plate (part 73) as one CAD solid: a single casting of grey iron (#447), every number of it model/plate.py's. Axes
and units are the model's (mm, x towards the tail, y up, z across towards the treble), in the plate's frame as drawn.

It is made as a founder's pattern would be, piece by piece, then its edges are rounded, then it is drilled:

- **The web** is one section swept along its rear edge (plate.WEB_EDGE), its top the bank's exact curve (cad/bank.py),
  with the front flange along its front.
- **The bar** has one post under it at each strut, standing a little out of it front and back, down to the web's
  underside, so the strut's load has iron to run into; in the treble its section is the capo's V as well.
- **Each strut** is its outline in plan, straight up, met with its side view, whose curves are the model's (plate.ease:
  a cubic, so an exact Bézier): a rib on a wider foot, the foot running on round the rib's end, and iron filled in
  under it where it lands on the hitch plate, so no wedge is left between them.
- **The tail** is one block cut down to three levels from above (the rim flange, the hitch plate, the raised panel) and
  hollowed from below to the same outlines, PANEL_THICK further in, so its walls are one thickness.
- **The rounds** (cad/rounds.py): the upright corners, then the roots, then the outside edges, in groups. What can't be
  rounded is left sharp, and which places those are is listed in RUN_OUTS.
- **The holes** last, sharp-edged as a drill leaves them: every fastener's, middle C's three tuning pins', its agraffe's
  and its three hitch pins'.

Every face is named for its feature (`feature`)."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Edge, Face, GeomType, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_BooleanOperation, BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

from cad import bank, outline, rounds
from cad.outline import Arc, beside, bent, both, disc, joined, less, lines, longer, polygon, raised, region, ribbon
from model import agraffe, plate, string_path
from model.shapes import Point

NUMBER, NAME = "73", "Plate"
CHORD = 0.1  # mm: the plate is about 2 m long (.claude/rules/cad.md)
FAR = 4000.0  # past everything
LOW, HIGH = 600.0, 1100.0  # below and above it all
STEP = 90.0  # mm: the outlines' arcs, about two to this much of their length (outline.arcs)
S0, S1 = plate.SPAN
NEAR = 1e-3  # mm: a face is where its feature is


@dataclass(frozen=True)
class Inputs:
    """What the plate is built from: what follows the strings (plate.FrameAt), the bank, and middle C's holes."""

    at: plate.FrameAt
    bank: string_path.Bank
    tuning_pins: tuple[Point, ...]  # each of middle C's, its axis where it passes the raised flat
    hitch_pins: tuple[Point, ...]
    collar: float = agraffe.DIAMETER / 2
    shank: float = agraffe.SHANK / 2
    hitch_pin: float = string_path.HITCH_PIN / 2
    hitch_deep: float = string_path.HITCH_PIN_DEPTH
    tuning_hole: float = string_path.TUNING_PIN / 2 + plate.PIN_CLEAR
    tilt: float = string_path.TUNING_PIN_TILT

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    front, wire = v["frontLength"], v["wireDiameter"]
    tuning = tuple((string_path.AGRAFFE_X - string_path.lane(k, front).front, string_path.pin_z(k, front, wire))
                   for k in range(3))  # fmt: skip
    return Inputs(string_path.frame_at(v), string_path.bank(v), tuning,
                  tuple((p.x, p.z) for p in string_path.hitch_pins(v)))  # fmt: skip


# Booleans on several solids at once, each leaving one.


def listed(solids: Iterable[Solid]) -> List_TopoDS_Shape:
    out = List_TopoDS_Shape()
    for s in solids:
        out.Append(s.wrapped)
    return out


def run(op: BRepAlgoAPI_BooleanOperation, a: Sequence[Solid], b: Sequence[Solid], what: str) -> Solid:
    op.SetArguments(listed(a))
    op.SetTools(listed(b))
    op.Build()
    solids = Shape.cast(op.Shape()).solids()
    if len(solids) != 1:
        raise ValueError(f"the plate: {len(solids)} solids after {what}, not one")
    return solids[0]


def fused(solids: Sequence[Solid], what: str) -> Solid:
    return run(BRepAlgoAPI_Fuse(), solids[:1], solids[1:], what)


def cut(a: Solid, tools: Sequence[Solid], what: str) -> Solid:
    return run(BRepAlgoAPI_Cut(), [a], tools, what)


def met(a: Solid, b: Solid, what: str) -> Solid:
    return run(BRepAlgoAPI_Common(), [a], [b], what)


def merged(s: Solid) -> Solid:
    """The solid with each run of pieces of one surface made one face."""
    unify = ShapeUpgrade_UnifySameDomain(s.wrapped, True, True, True)
    unify.Build()
    (whole,) = Shape.cast(unify.Shape()).solids()
    return whole


# Side views, extruded across the whole keyboard.


def box(x0: float, x1: float, y0: float, y1: float, z0: float = -FAR / 2, z1: float = FAR / 2) -> Solid:
    return Solid.make_box(x1 - x0, y1 - y0, z1 - z0, Plane((x0, y0, z0)))


def across(edges: Iterable[Edge]) -> Solid:
    """A closed side view, extruded across."""
    return Solid.extrude(Face(Wire(edges)).moved(Plane((0, 0, -FAR / 2)).location), Vector(0, 0, FAR))


def curve(knots: Sequence[Point]) -> list[Edge]:
    """A cast curve through its knots (plate.ease): each S an exact Bézier, level at both its ends."""
    out: list[Edge] = []
    for (x0, y0), (x1, y1) in pairwise(knots):
        third = (x1 - x0) / 3
        out.append(Edge.make_line((x0, y0, 0), (x1, y1, 0)) if abs(y1 - y0) < 1e-9 else
                   Edge.make_bezier((x0, y0, 0), (x0 + third, y0, 0), (x1 - third, y1, 0), (x1, y1, 0)))  # fmt: skip
    return out


def between(under: Sequence[Point], top: Sequence[Point], x0: float, x1: float) -> Solid:
    """Everything between two cast curves from x0 to x1, each level on past its own ends."""

    def full(knots: Sequence[Point]) -> list[Point]:
        out = [p for p in knots if p[0] < x1]
        if out and out[-1] != knots[-1] and abs(plate.ease(tuple(knots), x1) - knots[len(out)][1]) > NEAR:
            raise ValueError(f"a strut's side view is cut through a curve at x = {x1:g}")
        last = plate.ease(tuple(knots), x1)
        return [*([(x0, knots[0][1])] if knots[0][0] > x0 else []), *out, (x1, last)]

    u, t = full(under), full(top)
    ends = [Edge.make_line((*u[k], 0), (*t[k], 0)) for k in (0, -1)]
    return across([*curve(u), ends[1], *curve(t), ends[0]])


def slab(points: Sequence[Point]) -> Solid:
    """A straight-sided side view."""
    return across(Edge.make_line((*a, 0), (*b, 0)) for a, b in pairwise([*points, points[0]]))


# The front: the web, the bar and what holds it.


def web(i: Inputs) -> Solid:
    """The web's section, swept along its rear edge without turning."""
    line, rear, x0 = plate.WEB_EDGE, plate.WEB_REAR, plate.FRONT - 60.0
    section, block = string_path.web_section(i.bank).pts, i.at.pinblock[2]
    under = section[next(n for n, p in enumerate(section) if p[1] == block and p[0] > plate.FRONT + 20.0) :]
    loop = [(rear, i.at.plate_y), section[0], *reversed(under), (x0, block), (x0, i.bank.top)]
    edges = [*bank.edges(i.bank, x0, rear), *(Edge.make_line((*p, 0), (*q, 0)) for p, q in pairwise(loop))]
    start = Plane((line[0][0] - rear, 0, S0)).location
    pipe = BRepOffsetAPI_MakePipeShell(Wire(bent(line)).wrapped)
    pipe.SetMode(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)))
    pipe.Add(Face(Wire(edges)).moved(start).outer_wire().wrapped)
    pipe.Build()
    if not pipe.MakeSolid():
        raise ValueError("the plate's web doesn't close")
    (whole,) = Shape.cast(pipe.Shape()).solids()
    if whole.volume < 0:
        whole = Solid(whole.wrapped.Reversed())
    return cut(whole, [box(0, plate.FRONT, LOW, HIGH)], "the web's front")


def capo(i: Inputs, top: float) -> Solid:
    """The bar's treble stretch and the capo's V under it, one section: the edge's round, the V's two flanks, each
    rounded into the bar's upright side."""
    (ax, az), (bx, bz) = plate.BAR[-2:]
    z0 = plate.capo_from()
    d = Vector(bx - ax, 0, bz - az).normalized()
    start = (ax + (bx - ax) * (z0 - az) / (bz - az), i.at.string_y, z0)
    r, w, deep, up = plate.CAPO_EDGE, plate.BAR_WIDE / 2, plate.CAPO_DEEP, top - i.at.string_y
    # Where the flank from the V's full width comes down onto the edge's round.
    out, rise = w, deep - r
    turn = math.atan2(rise, out) - math.acos(r / math.hypot(out, rise))
    foot = (r * math.cos(turn), r + r * math.sin(turn))
    ((a, m, b),) = plate.rounds((foot, (w, deep), (w, up)), plate.CAPO_ROUND)
    edges = [Edge.make_three_point_arc((-foot[0], foot[1], 0), (0, 0, 0), (*foot, 0)),
             Edge.make_line((w, up, 0), (-w, up, 0))]  # fmt: skip
    for s in (1, -1):
        p, q, mid, t, u = ((s * x, y, 0) for x, y in (foot, a, m, b, (w, up)))
        edges += [Edge.make_line(p, q), Edge.make_three_point_arc(q, mid, t), Edge.make_line(t, u)]
    square = Plane(origin=start, x_dir=Vector(0, 1, 0).cross(d), z_dir=d)
    whole = Solid.extrude(square.from_local_coords(Face(Wire(edges))), d * (math.dist((ax, az), (bx, bz)) + 40))
    return met(whole, box(0, FAR, LOW, HIGH, z0, S1), "the capo")


def front(i: Inputs) -> list[Solid]:
    """The web, its flange, the bar, the capo and the treble side's wall."""
    at = i.at
    top, inside_web = plate.frame_top(at), (at.pinblock[2] + at.plate_y) / 2
    bar = raised(ribbon(longer(plate.BAR), plate.BAR_WIDE), at.string_y + plate.BAR_OVER, top)
    side = polygon([(x, z) for x, z in ((plate.FRONT, S1 - plate.SIDE_WIDE), (plate.SIDE_TO, S1 - plate.SIDE_WIDE),
                                        (plate.SIDE_TO, S1), (plate.FRONT, S1))])  # fmt: skip
    behind = plate.BAR[-1][0] + plate.BAR_WIDE / 2 + 20.0
    wall = between(((470.0, inside_web), (600.0, at.hitch_top - plate.HITCH_THICK)),
                   (*plate.rise(at), (behind, top), (plate.SIDE_TO, at.hitch_top + plate.NOSE)),
                   plate.FRONT, plate.SIDE_TO)  # fmt: skip
    return [
        web(i),
        box(plate.FRONT, plate.FRONT + plate.FLANGE, at.pinblock[2] - plate.FLANGE_DOWN, at.pin_plate + plate.FLANGE_UP,
            S0, S1),
        met(bar, box(0, FAR, LOW, HIGH, S0, plate.capo_from()), "the bar"),
        capo(i, top),
        met(raised(side, LOW, HIGH), wall, "the treble side's wall"),
    ]  # fmt: skip


# The tail.


def tail_outline(i: Inputs) -> Face:
    """All the iron behind the soundboard's open field, its openings filled."""
    front_edge = outline.arcs(plate.front_edge(i.at), STEP)
    corner = plate.BASS_BORDER[0]
    rim = [p for p in plate.edge()[::-1] if p[0] > 765.0 and p[1] > corner[1] + 6.0]
    round_it = outline.arcs([(rim[0][0], S1), *rim[1:], corner], STEP)
    return region([
        *(a.edge() for a in front_edge), *lines((front_edge[0].a, round_it[0].a)), *(a.edge() for a in round_it),
        *bent(plate.BASS_BORDER, plate.BORDER_BEND), *lines((plate.BASS_BORDER[-1], front_edge[-1].b)),
    ])  # fmt: skip


def panel_side(d: float) -> Face:
    """The raised panel's side of its step (plate.STEP), d inside it, on over the rim and the bass."""
    a, b, c = plate.STEP
    k = 400.0 / math.dist(b, c)
    beyond = (c[0] + (c[0] - b[0]) * k, c[1] + (c[1] - b[1]) * k)
    q = beside((*plate.STEP_BASS, a, b, beyond), -d)
    n = len(plate.STEP_BASS)
    return region([*lines(q[: n + 1]), *bent(q[n:], plate.STEP_BEND - d),
                   *lines((q[-1], (3000.0, q[-1][1]), (3000.0, -900.0), (q[0][0], -900.0), q[0]))])  # fmt: skip


def in_from_rim(d: float) -> Face:
    """Everything inside the rim flange's inner edge, d further in."""
    line: list[Arc] = [a.beside(-d) for a in
                       outline.arcs([p for p in plate.rim_line()[::-1] if p[0] > 811.0 and p[1] > -580.0], STEP)]  # fmt: skip
    (ax, az), (tx, tz) = line[0].a, line[0].t
    (bx, bz), (ux, uz) = line[-1].b, line[-1].u
    z = S1 - plate.RIM_FLANGE - d
    corner, end = (ax - (az - z) / tz * tx, z), (bx + ux * 130.0, bz + uz * 130.0)
    return region([*bent(((500.0, z), corner, (ax, az)), plate.CORNER_BEND - d), *(a.edge() for a in line),
                   *lines(((bx, bz), end, (500.0, end[1]), (500.0, z)))])  # fmt: skip


def tail(i: Inputs) -> Solid:
    """The hitch plate, the raised panel and the rim flange: one block, cut down to its levels, then hollowed."""
    hitch, panel, wall = i.at.hitch_top, plate.panel_top(i.at), plate.PANEL_THICK
    everywhere = polygon([(400.0, -950.0), (3100.0, -950.0), (3100.0, 950.0), (400.0, 950.0)])
    x0, x1 = 300.0, 3100.0

    def level(up: float, other: float) -> Solid:
        """Between the rim flange's sloping underside, `up` above it, and a level."""
        return slab([(x0, plate.rim_under(x0) + up), (x1, plate.rim_under(x1) + up), (x1, other), (x0, other)])

    over_rim = raised(less(everywhere, in_from_rim(0.0), "outside the rim's inner edge"), LOW, HIGH - 10)
    body = raised(tail_outline(i), LOW + 50, panel)
    body = cut(body, [met(over_rim, level(plate.RIM_THICK, HIGH - 20), "over the rim")], "the rim flange's top")
    body = cut(body, [raised(less(everywhere, panel_side(0.0), "off the panel"), hitch, HIGH)], "the hitch plate's top")
    body = cut(body, [level(0.0, LOW)], "the rim flange's underside")
    # Its root rounded on the cutter: on the casting it would run out where the panel's hollow crosses it.
    under = raised(in_from_rim(wall), LOW, hitch - plate.HITCH_THICK)
    under = under.fillet(plate.ROOT, [e for e in under.edges() if e.center().Y > hitch - plate.HITCH_THICK - NEAR])
    body = cut(body, [under], "the hitch plate's underside")
    pocket = met(raised(in_from_rim(wall), LOW, panel - wall), raised(panel_side(wall), LOW - 10, HIGH), "the hollow")
    return cut(body, [pocket], "the panel's underside")


# The struts.


def strut(i: Inputs, s: plate.Strut, hitch_plan: Face) -> list[Solid]:
    """One strut: its rib over the web, its post under the bar, and behind it its rib, its foot and its landing."""
    at, sec, long = i.at, s.section, s.section is plate.LONG
    bar, end, p = plate.at_bar(s), s.line[-1][0] + 40.0, plate.profile(s, at)
    inside_web = (at.pinblock[2] + at.plate_y) / 2
    ahead = raised(ribbon(plate.cut_line(s.line, plate.FRONT + plate.FLANGE / 2, bar), sec.rib), LOW, HIGH)
    behind = plate.cut_line(s.line, bar, s.line[-1][0])
    base = ribbon(behind, sec.foot, nose=not long)
    for b in plate.bosses(at):
        if b.family == plate.ON_STRUTS and abs(s.z(b.at[0]) - b.at[1]) < 1.0 and sec.foot < b.pad + plate.NOSE_ROUND:
            base = joined(base, disc(b.at, b.pad / 2 + plate.NOSE_ROUND), f"{s.name}'s foot round its bolt")
    under = tuple((x, y + 3.0) for x, y in p.under)  # the rib starts inside the foot
    out = [
        met(ahead, between(((0.0, inside_web),), plate.rise(at), 0.0, 1000.0), f"{s.name} over the web"),
        met(raised(ribbon(behind, sec.rib, nose=True), LOW, HIGH), between(under, p.top, 0.0, end), f"{s.name}'s rib"),
        met(raised(base, LOW, HIGH), between(p.under, p.foot, 0.0, p.foot_end if long else end), f"{s.name}'s foot"),
        post(i, ribbon(plate.cut_line(s.line, bar - 60.0, bar + 60.0), sec.foot), plate.POST_CORNER),
    ]
    if s.name != plate.STRUTS[1].name:  # the crossing strut runs into the panel's edge, not over the hitch plate
        (x0, _), (x1, _) = p.under[-2:]
        strip = polygon([(x0 - 60.0, -900.0), (x1 + 5.0, -900.0), (x1 + 5.0, 900.0), (x0 - 60.0, 900.0)])
        landing = both(both(base, hitch_plan, s.name), strip, f"{s.name}'s landing")
        fill = between(((0.0, LOW),), tuple((x, y + 4.0) for x, y in p.under), 0.0, FAR)
        out.append(met(raised(landing, at.hitch_top - plate.HITCH_THICK / 2, HIGH), fill, f"{s.name}'s landing"))
    return out


def post(i: Inputs, plan: Face, corner: float = 0.0) -> Solid:
    """The iron from the web's underside up to the bar's top, across the bar and a little out of it, its corners
    rounded in plan, so the bar's top edge runs on round it."""
    out = both(ribbon(longer(plate.BAR), plate.BAR_WIDE + 2 * plate.POST_OUT), plan, "a post")
    whole = raised(out, i.at.plate_y - plate.WEB, plate.frame_top(i.at))
    if corner:
        whole = whole.fillet(corner, [f.edge for f in rounds.folds(whole) if f.upright and f.turn > 45 and f.at[0] < plan.center().X])
    return met(whole, box(0, FAR, LOW, HIGH, S0, S1), "a post")


def meeting(i: Inputs) -> list[Solid]:
    """Between the crossing and the middle strut, which meet just behind the bar: one post, and their feet one."""
    c, m = plate.STRUTS[1], plate.STRUTS[2]
    xc, xm = plate.at_bar(c), plate.at_bar(m)
    y = i.at.pins_top + plate.STRUT_OVER_PINS
    return [
        post(i, polygon([(400.0, m.z(400.0) + 5), (500.0, m.z(500.0) + 5), (500.0, c.z(500.0) - 5), (400.0, c.z(400.0) - 5)])),
        raised(polygon([(xm, m.z(xm)), (xc, c.z(xc)), plate.MEETING]), y, y + c.section.foot_thick),
    ]  # fmt: skip


# The bosses and the holes.


def upright(p: Point, r: float, y0: float, y1: float) -> Solid:
    return Solid.make_cylinder(r, y1 - y0, Plane((p[0], y0, p[1]), z_dir=(0, 1, 0)))


def pad(b: plate.Boss) -> Solid:
    """A boss's pad: round, but along the front edge, where it fills the corner between the flange and the upright iron
    beside it, its free corner round."""
    r = b.pad / 2
    if b.family != plate.FRONT_EDGE:
        top = b.seat - plate.NOSE_PAD_UP if b.family == plate.ON_STRUTS else b.seat
        return upright(b.at, r, b.under + (3.0 if b.family == plate.ON_RIM else 0.0), top)
    x, z = b.at
    faces = [*(s.z(x) + k * s.section.rib / 2 for s in plate.STRUTS for k in (-1, 1)), S1 - plate.SIDE_WIDE]
    side = min((-1, 1), key=lambda k: min(abs(z + k * r - f) for f in faces))
    x0, near, free = plate.FRONT + plate.FLANGE / 2, z + side * (r + 6.0), z - side * r
    corner = Edge.make_tangent_arc(outline.at((x + r, z)), Vector(0, 0, -side), outline.at((x, free)))
    around = lines(((x, free), (x0, free), (x0, near), (x + r, near), (x + r, z)))
    return raised(region([*around, corner]), b.under, b.seat)


def openings() -> list[Solid]:
    """The hitch plate's round openings and the one for the bass strings' bridge."""
    big = region(a.edge() for a in outline.arcs(plate.smooth(plate.OPENING, closed=True), STEP, closed=True))
    return [raised(big, LOW, HIGH), *(upright(p, d / 2, LOW, HIGH) for p, d in plate.round_holes())]


def tilted(i: Inputs, p: Point) -> Plane:
    """A tuning pin's axis, up, from where it passes the raised flat."""
    t = math.radians(i.tilt)
    return Plane((p[0], i.at.pin_plate, p[1]), z_dir=(-math.sin(t), math.cos(t), 0))


def drilled(i: Inputs, whole: Solid) -> Solid:
    """Every hole and seat, cut."""
    at = i.at
    tools: list[Solid] = []
    for b in plate.bosses(at):
        tools.append(upright(b.at, b.hole / 2, LOW, HIGH))
        if b.family == plate.ON_STRUTS:
            tools.append(upright(b.at, plate.NOSE_SEAT / 2, b.seat, HIGH))
        if b.family == plate.ON_WEB:
            r, deep = b.head / 2, plate.sink(b)
            cone = Solid.make_cone(b.hole / 2, r, deep, Plane((b.at[0], b.seat - deep, b.at[1]), z_dir=(0, 1, 0)))
            tools.append(cone)
    whole = cut(whole, tools, "the fasteners' holes")
    held = [Solid.make_cylinder(i.tuning_hole, 60.0, tilted(i, p).offset(-30.0)) for p in i.tuning_pins]
    held.append(upright((string_path.AGRAFFE_X, 0.0), i.shank, at.plate_y - at.agraffe_deep, at.plate_y + 1.0))
    held += [upright(p, i.hitch_pin, at.hitch_top - i.hitch_deep, at.hitch_top + 1.0) for p in i.hitch_pins]
    whole = cut(whole, held, "middle C's holes")
    # The agraffe's seat, a face of its own on the web's low level.
    level = Plane((string_path.AGRAFFE_X, at.plate_y, 0.0), z_dir=(0, 1, 0))
    centre = Vector(string_path.AGRAFFE_X + i.collar - 1.0, at.plate_y, 0.0)
    (top,) = [f for f in whole.faces() if f.geom_type == GeomType.PLANE and f.normal_at().Y > 0.999
              and abs(f.center().Y - at.plate_y) < NEAR and f.distance_to(centre) < NEAR]  # fmt: skip
    split = BRepFeat_SplitShape(whole.wrapped)
    split.Add(Wire([Edge.make_circle(i.collar, level)]).wrapped, top.wrapped)
    split.Build()
    (out,) = Shape.cast(split.Shape()).solids()
    return out


# All of it.


def rough(i: Inputs) -> Solid:
    """The casting with every edge sharp, before it's drilled."""
    low = less(tail_outline(i), panel_side(plate.PANEL_THICK / 2), "the hitch plate")
    pieces = [*front(i), *(p for s in plate.STRUTS for p in strut(i, s, low)), *meeting(i), tail(i)]
    pieces += [pad(b) for b in plate.bosses(i.at) if b.family != plate.ON_WEB]
    return merged(cut(fused(pieces, "its pieces joined"), openings(), "its openings"))


@dataclass(frozen=True)
class RunOut:
    """A place where an edge runs out to nothing, so no round can be drawn along it: what it is, and the box (x, y, z)
    its edges' middles lie in. It's left sharp."""

    what: str
    root: bool
    x: tuple[float, float]
    y: tuple[float, float]
    z: tuple[float, float]


RUN_OUTS: tuple[RunOut, ...] = ()


def casting(i: Inputs) -> tuple[Solid, list[rounds.Left]]:
    """The rounded casting, before it's drilled, and any edges that wouldn't round (none, at the defaults)."""
    whole, left = rough(i), list[rounds.Left]()
    return whole, left


def solid(i: Inputs) -> Solid:
    return drilled(i, casting(i)[0])


# Naming: each face for its feature, by where it lies.

ROUND = "round"  # every blend between two faces, a founder's fillet


def upright_hole(f: Face, i: Inputs) -> str | None:
    """Which upright hole's wall or floor a face is."""
    (x, _, z) = f.axis_of_rotation.position if f.axis_of_rotation else (math.inf, 0, math.inf)
    c = f.center()

    def on(p: Point, r: float) -> bool:
        if f.geom_type == GeomType.CYLINDER:
            return math.dist((x, z), p) < NEAR and abs(f.radius - r) < NEAR
        return f.geom_type == GeomType.PLANE and math.dist((c.X, c.Z), p) < NEAR

    for b in plate.bosses(i.at):
        if f.geom_type == GeomType.CYLINDER and on(b.at, b.hole / 2):
            return f"{b.name} bore"
        if f.geom_type == GeomType.CONE and math.dist((x, z), b.at) < NEAR:
            return f"{b.name} seat"  # a countersink: the screw's head bears on its cone
        if b.family == plate.ON_STRUTS and f.geom_type == GeomType.CYLINDER and on(b.at, plate.NOSE_SEAT / 2):
            return f"{b.name} spot face's side"
        if b.family != plate.ON_WEB and f.geom_type == GeomType.PLANE and f.normal_at().Y > 0.999:
            if abs(c.Y - b.seat) < NEAR and math.dist((c.X, c.Z), b.at) < b.pad / 2:
                return f"{b.name} seat"
    if on((string_path.AGRAFFE_X, 0.0), i.shank) and c.Y < i.at.plate_y - NEAR:
        return "agraffe hole" if f.geom_type == GeomType.CYLINDER else "agraffe hole floor"
    if on((string_path.AGRAFFE_X, 0.0), i.collar) and abs(c.Y - i.at.plate_y) < NEAR:
        return "agraffe seat"
    for k, p in enumerate(i.hitch_pins):
        if on(p, i.hitch_pin):
            return f"hitch pin hole {k}" if f.geom_type == GeomType.CYLINDER else f"hitch pin hole {k} floor"
    return None


def level_faces(i: Inputs) -> tuple[tuple[str, float, float], ...]:
    """The flat faces that lie level: name, height, and which way they face (1 up, -1 down)."""
    at = i.at
    return (
        ("raised flat", at.pin_plate, 1), ("low level", at.plate_y, 1), ("flange top", at.pin_plate + plate.FLANGE_UP, 1),
        ("flange underside", at.pinblock[2] - plate.FLANGE_DOWN, -1), ("pinblock seat", at.pinblock[2], -1),
        ("web underside", at.plate_y - plate.WEB, -1),
        ("ridge underside", at.plate_y - at.agraffe_deep - plate.RIDGE_UNDER, -1),
        ("bar top", plate.frame_top(at), 1), ("bar underside", at.string_y + plate.BAR_OVER, -1),
        ("hitch rail top", at.hitch_top, 1), ("hitch plate underside", at.hitch_top - plate.HITCH_THICK, -1),
        ("panel top", plate.panel_top(at), 1), ("panel underside", plate.panel_top(at) - plate.PANEL_THICK, -1),
    )  # fmt: skip


def bank_piece(f: Face, i: Inputs) -> str | None:
    """Which piece of the bank a face is, anywhere across the web: the section follows the web's rear edge."""
    p, b = f.position_at(0.5, 0.5), i.bank
    if not (S0 < p.Z < S1 and i.at.plate_y + NEAR < p.Y < b.top - NEAR and p.X < plate.WEB_REAR):
        return None
    if f.normal_at(p).Y < 0.5:
        return None
    x = p.X + plate.WEB_REAR - plate.along(tuple((z, x) for x, z in plate.WEB_EDGE), p.Z)
    if not b.cx < x < b.foot or abs(b.y(x) - p.Y) > 0.5:
        return None
    face_from, face_to = b.cx + b.radius * math.sin(b.slope), b.fillet_centre[0] - b.fillet * math.sin(b.slope)
    return "counter-bearing" if x < face_from else "bank face" if x < face_to else "bank fillet"


def feature(f: Face, i: Inputs) -> str:
    """A face's name: its hole, its level, the bank's piece, the capo's, or which way a cast surface looks."""
    if hole := upright_hole(f, i):
        return hole
    kind, c = f.geom_type, f.center()
    if piece := bank_piece(f, i):
        return piece
    if kind == GeomType.CYLINDER and f.axis_of_rotation is not None:
        d, p, r = f.axis_of_rotation.direction, f.axis_of_rotation.position, f.radius
        if abs(r - i.tuning_hole) < NEAR and abs(d.Y) < 1 - 1e-6:
            k = min(range(3), key=lambda k: abs(i.tuning_pins[k][1] - p.Z))
            return f"tuning pin hole {k}"
        if abs(r - plate.CAPO_EDGE) < NEAR and abs(d.Y) < NEAR and abs(p.Y - r - i.at.string_y) < NEAR:
            return "capo edge"
    if kind == GeomType.PLANE:
        n = f.normal_at()
        for name, y, way in level_faces(i):
            if n.Y * way > 0.999999 and abs(c.Y - y) < NEAR:
                return name
        if abs(n.X) > 0.999999:
            for name, x, way in (("flange front", plate.FRONT, -1), ("flange back", plate.FRONT + plate.FLANGE, 1)):
                if abs(c.X - x) < NEAR and n.X * way > 0:
                    return name
        if abs(n.Y) > 0.99:
            over = plate.rim_under(c.X) + (plate.RIM_THICK if n.Y > 0 else 0.0)
            if abs(c.Y - over) < NEAR:
                return "rim flange top" if n.Y > 0 else "rim flange underside"
        if abs(n.Y) < NEAR:
            return "bass side" if abs(c.Z - S0) < NEAR else "treble side" if abs(c.Z - S1) < NEAR else "wall"
        return "bank underside" if n.Y < -0.8 else "capo flank"
    if kind == GeomType.CYLINDER and abs(f.axis_of_rotation.direction.Y) > 0.999999:  # type: ignore[union-attr]
        return "wall"
    if kind == GeomType.EXTRUSION:
        n = f.normal_at()
        return "wall" if abs(n.Y) < NEAR else "strut top" if n.Y > 0 else "strut underside"
    return ROUND
