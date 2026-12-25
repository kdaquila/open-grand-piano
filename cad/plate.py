"""The plate (part 73) as one CAD solid: a single casting of grey iron (#447), every number of it model/plate.py's. Axes
and units are the model's (mm, x towards the tail, y up, z across towards the treble), in the plate's frame as drawn.

It is made as a founder's pattern would be, piece by piece, then its edges are rounded, then it is drilled:

- **The web** is one section run straight from side to side along its slanting bank, its top the bank's exact curve
  (cad/bank.py), with the front flange along its front, the bass strut's foot run on over its bass end as a lip, and
  the treble wall along the plate's edge.
- **The bar** and the struts run into one another with flared corners (joint), one height, so the load has iron to run
  into; its bass end stops inside the bass strut. In the treble its section is the capo's V as well.
- **Each strut** is its outline in plan, straight up, met with its side view, whose curves are the model's (plate.ease:
  a cubic, so an exact Bézier): a rib on a wider foot. Onto the hitch plate the foot runs level to the plate's front
  edge and comes down flush with it, one arch (under a treble strut, lower, onto a short tongue of the plate);
  into the panel the two bass struts' feet are the panel's own plate, one outline with it (tail_outline); the middle
  strut's foot goes on as the step up to the panel. At the web a strut's underside comes down in a heel. The two bass
  struts cross in one plane, and where the one is shallow, over the bass strings, its rib swells into one flat bar
  (heel, meeting, crossing, swell).
- **The tail** is one block cut down to three levels from above (the rim flange, the hitch plate, the raised panel) and
  hollowed from below to the same outlines, PANEL_THICK further in, so its walls are one thickness.
- **The rounds** (cad/rounds.py): the feet's top edges, the upright corners, those that run into one another one at a
  time (IN_TURN), the other roots, the outside edges, then the tops, in groups. What can't be
  rounded is left sharp, and which places those are is listed in ODD.
- **The pinblock lip** under the web (cad/pinblock_lip.py) is rounded by itself and joined to the rounded casting.
- **The holes** last, sharp-edged as a drill leaves them: every fastener's, middle C's three tuning pins', its agraffe's
  and its three hitch pins'.

Every face is named for its feature (cad/plate_faces.py)."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from itertools import pairwise
from pathlib import Path

from build123d import Edge, Face, GeomType, Plane, Shape, Solid, Vector, Wire
from OCP.BRepAlgoAPI import BRepAlgoAPI_BooleanOperation, BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Dir
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

from cad import bank, outline, pinblock_lip, rounds, stored
from cad.outline import (
    bent,
    beside,
    both,
    disc,
    eased,
    joined,
    less,
    lines,
    longer,
    overlaps,
    polygon,
    raised,
    region,
    ribbon,
)  # fmt: skip
from model import agraffe, plate, shell, string_path, wire_path
from model.placement import TAIL_CLEAR
from model.shapes import Point

NUMBER, NAME = "73", "Plate"
FAR = 4000.0  # past everything
LOW, HIGH = 600.0, 1100.0  # below and above it all
OVER_EDGE = 8.0  # mm: how far past the treble edge the wall there stands until it's cut (treble_edge)
HALFWAY = 1500.0  # x: where the tail's long root is split in two (tail)
JOINED = 2e-3  # mm: how near two of the tail's walls are one (tail)
S0, S1 = plate.SPAN
NEAR = 1e-3  # mm: a face is where its feature is


@dataclass(frozen=True)
class Inputs:
    """What the plate is built from: what follows the strings (plate.FrameAt), the bank, and middle C's holes."""

    at: plate.FrameAt
    bank: string_path.Bank
    tuning_pins: tuple[Point, ...]  # each of middle C's, its axis where it passes the raised flat
    hitch_pins: tuple[Point, ...]
    rounded: bool  # whether its edges are rounded: only where the frame and bank stand as at the defaults (inputs)
    collar: float = agraffe.DIAMETER / 2
    shank: float = agraffe.SHANK / 2
    hitch_pin: float = string_path.HITCH_PIN / 2
    hitch_deep: float = string_path.HITCH_PIN_DEPTH
    tuning_hole: float = string_path.TUNING_PIN / 2 + plate.PIN_CLEAR
    tilt: float = string_path.TUNING_PIN_TILT

    def key(self) -> dict[str, object]:
        return {**{k: repr(v) for k, v in asdict(self).items()}, "laid out": self.laid_out()}

    def laid_out(self) -> str:
        """What model/plate.py works out from other modules (the shell, the soundboard, the string path): a change in
        one of those must make this plate, and its kept casting, stale."""
        slope = [plate.rim_under(x) for x in (0.0, FAR)]
        return repr([plate.edge(), plate.rim_line(), slope, plate.bosses(self.at),
                     string_path.web_section(self.bank).pts])  # fmt: skip


def inputs(v: dict[str, float]) -> Inputs:
    """Everything the plate reads of the values. `rounded` compares them with the defaults: OpenCascade's fillets are
    tuned edge by edge to one shape (ODD), and one a few millimetres off fails on some of them, so the plate at a
    parameter's end keeps its edges sharp. What's cut and measured there, the fits, is the same either way."""
    at, bank = string_path.frame_at(v), string_path.bank(v)
    usual = string_path.defaults()
    tuning = tuple((q[0], q[2]) for p in wire_path.tuning_pins(v)
                   for q in [p.on((at.pin_plate - p.eye[1]) / p.axis[1])])  # fmt: skip
    return Inputs(at, bank, tuning,
                  tuple((p.x, p.z) for p in string_path.hitch_pins(v)),
                  (at, bank) == (string_path.frame_at(usual), string_path.bank(usual)))  # fmt: skip


# Booleans on several solids at once, each leaving one.


def listed(solids: Iterable[Solid]) -> List_TopoDS_Shape:
    out = List_TopoDS_Shape()
    for s in solids:
        out.Append(s.wrapped)
    return out


def run(
    op: BRepAlgoAPI_BooleanOperation, a: Sequence[Solid], b: Sequence[Solid], what: str, near: float = 0.0
) -> Solid:
    """A boolean that must leave one solid; faces and edges as `near` as that are taken as one."""
    op.SetArguments(listed(a))
    op.SetTools(listed(b))
    if near:
        op.SetFuzzyValue(near)
    op.Build()
    solids = Shape.cast(op.Shape()).solids()
    if len(solids) != 1:
        raise ValueError(f"the plate: {len(solids)} solids after {what}, not one")
    return solids[0]


def fused(solids: Sequence[Solid], what: str) -> Solid:
    return run(BRepAlgoAPI_Fuse(), solids[:1], solids[1:], what)


def cut(a: Solid, tools: Sequence[Solid], what: str, near: float = 0.0) -> Solid:
    return run(BRepAlgoAPI_Cut(), [a], tools, what, near)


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


def curve(knots: Sequence[plate.Knot]) -> list[Edge]:
    """A cast curve through its knots (plate.ease): each piece an exact Bézier, or a line."""
    out: list[Edge] = []
    for a, b in pairwise(knots):
        (x0, y0), (x1, y1), u, w = a[:2], b[:2], plate.slope(a), plate.slope(b)
        third, on = (x1 - x0) / 3, (y1 - y0) / (x1 - x0) if x1 > x0 else 0.0
        out.append(Edge.make_line((x0, y0, 0), (x1, y1, 0)) if max(abs(u - on), abs(w - on)) < 1e-9 or x1 == x0 else
                   Edge.make_bezier((x0, y0, 0), (x0 + third, y0 + u * third, 0), (x1 - third, y1 - w * third, 0),
                                    (x1, y1, 0)))  # fmt: skip
    return out


def between(under: Sequence[plate.Knot], top: Sequence[plate.Knot], x0: float, x1: float) -> Solid:
    """Everything between two cast curves from x0 to x1, each level on past its own ends."""

    def full(knots: Sequence[plate.Knot]) -> list[plate.Knot]:
        out = [p for p in knots if p[0] < x1]
        if out and out[-1] != knots[-1] and abs(plate.ease(knots, x1) - knots[len(out)][1]) > NEAR:
            raise ValueError(f"a strut's side view is cut through a curve at x = {x1:g}")
        last = plate.ease(knots, x1)
        return [*([(x0, knots[0][1])] if knots[0][0] > x0 else []), *out, (x1, last)]

    u, t = full(under), full(top)
    ends = [Edge.make_line((*u[k][:2], 0), (*t[k][:2], 0)) for k in (0, -1)]
    return across([*curve(u), ends[1], *curve(t), ends[0]])


def slab(points: Sequence[Point]) -> Solid:
    """A straight-sided side view."""
    return across(Edge.make_line((*a, 0), (*b, 0)) for a, b in pairwise([*points, points[0]]))


# The front: the web, the bar and what holds it.


def web(i: Inputs) -> list[Solid]:
    """The web, its section run straight from side to side along its bank, square to it, so the bank's rounds are true
    cylinders; they pass middle C where the string path has them. Its rear edge's top is round from the start, so the
    root along the web's top beside a strut turns down over it into the corner behind, one line. It ends inside the
    bass strut. And the ridge under the agraffes, which follows them."""
    b, block, x0 = i.bank, i.at.pinblock[2], plate.FRONT - 60.0
    lean = math.hypot(1.0, plate.WEB_SLANT)
    rear = b.cx + (plate.WEB_REAR - b.cx) / lean
    section = string_path.web_section(b).pts[:-4]  # without the ridge
    under = section[next(n for n, p in enumerate(section) if p[1] == block and p[0] > plate.FRONT + 20.0) :]
    r, top = plate.EDGE_ROUND, i.at.plate_y
    loop = [(rear, top - r), (rear, top - plate.WEB), *reversed(under), (x0, block), (x0, b.top)]
    over = Edge.make_tangent_arc((rear - r, top, 0), (1, 0, 0), (rear, top - r, 0))
    edges = [*bank.edges(b, x0, rear - r), over, *(Edge.make_line((*p, 0), (*q, 0)) for p, q in pairwise(loop))]
    whole = bank.across(Face(Wire(edges)), b, plate.WEB_SLANT, -FAR / 4, FAR / 4)
    s = plate.STRUTS[0]
    kept = polygon([(plate.FRONT, s.z(plate.FRONT)), (600.0, s.z(600.0)), (600.0, S1), (plate.FRONT, S1)])
    line = tuple((x, z) for z, x in plate.cut_line(tuple((z, x) for x, z in plate.AGRAFFES), S0, plate.capo_from()))
    ridge = ribbon(line, plate.RIDGE_WIDE, nose=True)
    at_z, z1 = tuple((z, x) for x, z in plate.AGRAFFES), plate.RIDGE_FILLED
    filled = [(plate.bank_foot(z) - plate.RIDGE_BEFORE, z) for z in (S0 - 10.0, z1)]
    back = z1 + plate.RIDGE_BACK  # it eases back there to the ridge's own front
    ends = filled[1], (plate.along(at_z, back) - plate.RIDGE_WIDE / 2, back)
    filled += [ends[1], *((plate.along(at_z, z) + 2.0, z) for z in (back + 5.0, S0 - 10.0))]
    ridge = eased(joined(ridge, polygon(filled), "the agraffes' ridge"), [(p, 2 * plate.RIDGE_WIDE) for p in ends])
    low = top - i.at.agraffe_deep - plate.RIDGE_UNDER
    return [
        met(whole, raised(kept, LOW, HIGH), "the web's sides"),
        met(raised(ridge, low, top - plate.WEB / 2), raised(kept, LOW, HIGH), "the agraffes' ridge"),
    ]


def lip(i: Inputs) -> list[Solid]:
    """The lip outside the bass strut, over the web's end to the front corner, and the strut's own underside behind the
    web's ridge, which is the lip's."""
    s, end = plate.STRUTS[0], plate.lip_end()
    under, top = plate.lip_under(i.at), plate.lip_top(i.at)
    out = plate.lip_line(end)
    strip = region([*bent(out), *lines((out[-1], (end, s.z(end)), (plate.FRONT, s.z(plate.FRONT)), out[0]))])
    (*front, ridge, _, _), back = under, plate.AGRAFFES[0][0]
    foot = ribbon(plate.cut_line(s.line, back - 20.0, end + 20.0), s.section.foot)

    def behind(plan: Face, x: float) -> Face:
        return both(plan, polygon([(x, -FAR), (end, -FAR), (end, FAR), (x, FAR)]), "under the bass strut")

    sole = joined(behind(foot, back), behind(strip, ridge[0]), "under the bass strut")
    level = max(i.at.plate_y - 1.0, i.at.pins_top + plate.STRUT_OVER_PINS + 2.0)
    over = (*front, ridge, *plate.lifted(under[2:], 3.0))
    return [
        met(raised(strip, LOW, HIGH), between(over, top, plate.FRONT, end), "the lip"),
        met(raised(sole, LOW, HIGH), between(under, ((0.0, level),), ridge[0], end), "under the bass strut"),
    ]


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


def along_edge(wide: float, x0: float, x1: float) -> Face:
    """A band in plan along the plate's treble edge, from x0 to square across it at x1, and OVER_EDGE past that edge."""
    outside = -plate.RIM_FLANGE
    band = less(in_from_rim(outside - OVER_EDGE), in_from_rim(outside + wide), "the treble wall in plan")
    line = tuple(p for p in plate.edge()[::-1] if p[1] > 500.0)
    a, b = next((a, b) for a, b in pairwise(line) if b[0] >= x1)
    n = math.dist(a, b)
    t = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    z = plate.along(line, x1)
    corner = [(x1 - t[1] * k, z + t[0] * k) for k in (60.0, -60.0)]
    front = [(x0, S1 - 100.0), (x0, S1 + 60.0 + OVER_EDGE)]
    return both(band, polygon([*front, *corner]), "the treble wall in plan")


def past_edge(x0: float, x1: float, wide: float) -> Face:
    """What lies outside the plate's treble edge from one x to another, `wide` across."""
    out = less(in_from_rim(-plate.RIM_FLANGE - wide), in_from_rim(-plate.RIM_FLANGE), "past the plate's edge")
    return both(out, polygon([(x0, 400.0), (x1, 400.0), (x1, 900.0), (x0, 900.0)]), "past the plate's edge")


def treble_edge(i: Inputs) -> tuple[Solid, Solid]:
    """Along the treble wall the plate's edge is cut once, wall and rim flange together, so its outside is one face: a
    skirt added to the flange there, as far past the edge as the wall comes, and then the cutter that takes both off."""
    x0, x1 = plate.BAR[-1][0], plate.SIDE_TO + plate.SIDE_PAST + 60.0
    y0, y1 = (plate.rim_under(x) for x in (x0, x1))
    deep = plate.RIM_THICK
    flange = slab([(x0, y0), (x1, y1), (x1, y1 + deep), (x0, y0 + deep)])
    skirt = met(raised(past_edge(plate.SIDE_DOWN, x1, OVER_EDGE), LOW, HIGH), flange, "the flange's skirt")
    return skirt, raised(past_edge(x0, x1, 3 * OVER_EDGE), LOW, HIGH)


def bar_plan() -> Face:
    """The bar in plan. Its bass end stops inside the bass strut's rib, whose outer side runs clean past it."""
    s = plate.STRUTS[0]
    side = beside(plate.cut_line(s.line, 300.0, 600.0), -s.section.rib / 4)
    kept = polygon([*side, (600.0, 900.0), (300.0, 900.0)])
    return both(ribbon(longer(plate.BAR), plate.BAR_WIDE), kept, "the bar's end")


def front(i: Inputs) -> list[Solid]:
    """The web, its flange, the bar, the capo and the treble side's wall."""
    at = i.at
    top, inside_web = plate.frame_top(at), (at.pinblock[2] + at.plate_y) / 2
    bar = raised(bar_plan(), at.string_y + plate.BAR_OVER, top)
    x0 = plate.BAR[-1][0]
    over_web = polygon([(plate.FRONT, S1 - plate.SIDE_WIDE), (x0, S1 - plate.SIDE_WIDE), (x0, S1), (plate.FRONT, S1)])
    # Seen from the side: its lower edge under everything (plate.side_low), then the plane of the rim flange's.
    low = plate.side_low(at)
    a, b, *_ = low[0]
    end = plate.SIDE_TO + plate.SIDE_PAST + 40.0
    last = (end, plate.rim_under(end))
    start = [(plate.FRONT, inside_web), (a, inside_web), (a, b)]
    under = [
        *(Edge.make_line((*p, 0), (*q, 0)) for p, q in pairwise(start)),
        *curve(low),
        Edge.make_line((*low[-1][:2], 0), (*last, 0)),
    ]
    rises, up = plate.rise(at)

    def wall(plan: Face, knots: Sequence[plate.Knot]) -> Solid:
        """What stands on that lower edge up to a cast curve, from the front to the end."""
        whole = [(plate.FRONT, knots[0][1]), *knots, (end, knots[-1][1])]
        ends = [Edge.make_line((*whole[-1][:2], 0), (*last, 0)),
                Edge.make_line((*whole[0][:2], 0), (plate.FRONT, inside_web, 0))]  # fmt: skip
        return met(raised(plan, LOW, HIGH), across([*under, *curve(whole), *ends]), "the treble side's wall")

    x1, flange_low = plate.FRONT + plate.FLANGE, at.pinblock[2] - plate.FLANGE_DOWN
    lip_up = plate.lip_top(at)[0][1]  # above the lip the flange ends inside the bass strut, whose side is all there is
    return [
        *web(i),
        *lip(i),
        box(plate.FRONT, x1, flange_low, lip_up, S0, S1),
        box(plate.FRONT, x1, lip_up, at.pin_plate + plate.FLANGE_UP, plate.STRUTS[0].z(plate.FRONT), S1),
        met(bar, box(0, FAR, LOW, HIGH, S0, plate.capo_from()), "the bar"),
        capo(i, top),
        wall(over_web, [rises, up]),
        wall(along_edge(plate.SIDE_BEHIND, x0, plate.SIDE_TO + plate.SIDE_PAST), plate.side_top(at)),
    ]  # fmt: skip


# The tail.


def tail_outline(i: Inputs) -> Face:
    """All the iron behind the soundboard's open field, its openings filled, with the two bass struts' feet, which are
    one plate with the panel where they run into it: the corners between them are the outline's own."""
    front_edge = outline.arcs(plate.front_edge(i.at))
    a, m, corner = plate.border()
    edge = shell.RIM + TAIL_CLEAR
    rim, bend, corner = outline.rim(edge, outline.rim_where(edge, corner[1]))
    whole = region([
        *(e.edge() for e in front_edge), *lines((front_edge[0].a, bend)), *rim,
        Edge.make_three_point_arc(outline.at(corner), outline.at(m), outline.at(a)),
        *lines((a, *plate.PANEL_FRONT[::-1], front_edge[-1].b)),
    ])  # fmt: skip
    bass, crossing = plate.STRUTS[:2]
    for s, end in ((bass, bass.line[-1][0] - 100.0), (crossing, plate.BORDER_FROM)):
        x = plate.profile(s, i.at).foot_end
        foot = ribbon(plate.cut_line(s.line, x - 20.0, end), s.section.foot)
        beyond = polygon([(x, -900.0), (3000.0, -900.0), (3000.0, 900.0), (x, 900.0)])  # its foot ends square across
        whole = joined(whole, both(foot, beyond, s.name), f"{s.name}'s foot on the panel")
    (p, q), half, wide = plate.PANEL_FRONT, bass.section.foot / 2, crossing.section.foot / 2
    x = bass.joints[-1]
    return eased(whole, [
        ((x, bass.z(x) + half), plate.CROTCH), ((p[0], bass.z(p[0]) - half), plate.WINDOW),
        ((q[0], crossing.z(q[0]) + wide), plate.WINDOW), (corner, plate.CORNER_BASS),
    ])  # fmt: skip


def panel_side(d: float) -> Face:
    """The raised panel's side of what parts the two levels (plate.levels), d inside it, on over the rim and the bass:
    the step's round is about one centre whatever d is."""
    q = beside(longer(plate.levels(), 0.6), -d)
    ((a, m, b),) = plate.rounds((q[-3], q[-2], q[-1]), plate.STEP_BEND + d)
    turn = Edge.make_three_point_arc(outline.at(a), outline.at(m), outline.at(b))
    on = [b, q[-1], (3000.0, q[-1][1]), (3000.0, -900.0), (q[0][0], -900.0), q[0]]
    return region([*lines([*q[:-2], a]), turn, *lines(on)])


def hollow_side(d: float) -> Face:
    """The same for the hollow under the panel, d inside it, but it starts behind the opening's front end, square to the
    step, so the iron between the two ends in one round and not in a splinter."""
    x, line = plate.HOLLOW_FROM, plate.step_line()
    k = (x, plate.along(line, x) - d)
    n = math.dist(line[0], line[1])
    t = ((line[1][0] - line[0][0]) / n, (line[1][1] - line[0][1]) / n)
    a, b = ((k[0] - t[1] * s, k[1] + t[0] * s) for s in (40.0, -70.0))
    solid = polygon([a, b, (b[0] - 110.0, b[1]), (a[0] - 90.0, a[1])])
    return eased(less(panel_side(d), solid, "the hollow's start"), [(k, plate.HOLLOW_END)])


def in_from_rim(d: float) -> Face:
    """Everything inside the rim flange's inner edge, d further in."""
    inner = shell.RIM + TAIL_CLEAR + plate.RIM_FLANGE
    late = outline.rim_where(inner, -580.0)  # the same place along it whatever d is, so what runs on is parallel
    line, bend, last = outline.rim(inner + d, late)
    on = line[-1] % 1
    end = (last[0] + on.X * 130.0, last[1] + on.Z * 130.0)
    return region([*line, *lines((last, end, (440.0, end[1]), (440.0, bend[1]), bend))])


def shoulder(i: Inputs, d: float) -> Solid:
    """What the raised level's shoulder is cut with, one section swept along the rim flange's inner edge: with d 0 what
    lies outside it, over the flange; else what lies inside it, d under its surface, the hollow of the whole tail."""
    top, r, slope = plate.panel_top(i.at), plate.SHOULDER_ROUND, plate.SHOULDER_SLOPE
    s0, low, near = plate.SHOULDER_FROM, LOW + 60.0, r - d
    inner = shell.RIM + TAIL_CLEAR + plate.RIM_FLANGE
    line, bend, last = outline.rim(inner, outline.rim_where(inner, -580.0))
    on = line[-1] % 1
    path = Wire(
        [*lines(((440.0, bend[1]), bend)), *line, *lines((last, (last[0] + on.X * 130.0, last[1] + on.Z * 130.0)))]
    )

    def on_arc(a: float) -> tuple[float, float]:
        return s0 - near * math.sin(a), top - r + near * math.cos(a)

    (s1, y1), over = on_arc(slope), (s0, top - d)
    down = (s1 - (y1 - low) / math.tan(slope), low)
    far = [(-130.0, low), (-130.0, HIGH), (s0, HIGH)] if d == 0 else [(s0 + 4.0, low), (s0 + 4.0, over[1])]

    def there(p: tuple[float, float]) -> Vector:
        return Vector(440.0, p[1], bend[1] - p[0])

    edges = [Edge.make_three_point_arc(there(over), there(on_arc(slope / 2)), there((s1, y1))),
             *(Edge.make_line(there(p), there(q)) for p, q in pairwise([(s1, y1), down, *far, over]))]  # fmt: skip
    pipe = BRepOffsetAPI_MakePipeShell(path.wrapped)
    pipe.SetMode(gp_Dir(0, 1, 0))
    pipe.Add(Wire(edges).wrapped)
    pipe.Build()
    if not pipe.MakeSolid():
        raise ValueError("the plate's shoulder doesn't close")
    (whole,) = Shape.cast(pipe.Shape()).solids()
    if whole.volume < 0:
        whole = Solid(whole.wrapped.Reversed())
    return whole if d == 0 else fused([whole, raised(in_from_rim(s0 + 2.0), low, over[1])], "the tail's hollow")


def tail(i: Inputs) -> Solid:
    """The hitch plate, the raised panel and the rim flange: one block, cut down to its levels, then hollowed."""
    hitch, panel, wall = i.at.hitch_top, plate.panel_top(i.at), plate.PANEL_THICK
    everywhere = polygon([(400.0, -950.0), (3100.0, -950.0), (3100.0, 950.0), (400.0, 950.0)])
    x0, x1, beneath = 300.0, 3100.0, hitch - plate.HITCH_THICK

    def level(up: float, other: float) -> Solid:
        """Between the rim flange's sloping underside, `up` above it, and a level."""
        return slab([(x0, plate.rim_under(x0) + up), (x1, plate.rim_under(x1) + up), (x1, other), (x0, other)])

    body = raised(tail_outline(i), LOW + 50, panel)
    over = met(shoulder(i, 0.0), level(plate.RIM_THICK, HIGH - 20), "over the rim flange")
    # The shoulder's foot is rounded on the cutter, a half at a time.
    halves = [met(over, box(*xs, LOW, HIGH), "half the rim") for xs in ((0.0, HALFWAY), (HALFWAY, FAR))]
    for k, half in enumerate(halves):
        turn = math.degrees(plate.SHOULDER_SLOPE)
        foot = [f.edge for f in rounds.folds(half) if abs(f.turn - turn) < 8.0 and f.at[1] < panel
                and abs(f.along[1]) < 0.1 and abs(f.at[0] - HALFWAY) > NEAR]  # fmt: skip
        halves[k] = half.fillet(plate.SHOULDER_FOOT, foot)
    body = cut(body, halves, "the shoulder and the rim flange's top")
    body = cut(body, [raised(less(everywhere, panel_side(0.0), "off the panel"), hitch, HIGH)], "the hitch plate's top")
    below = level(0.0, LOW)
    if beneath < plate.rim_under(x0):  # a low bridge: the hitch plate hangs below the flange, whole
        below = cut(below, [raised(in_from_rim(0.0), beneath, HIGH)], "the hitch plate, kept whole")
    body = cut(body, [below], "the rim flange's underside")
    inside = shoulder(i, wall)
    body = cut(body, [met(inside, box(0.0, FAR, LOW, beneath), "under the hitch plate")], "the hitch plate's underside")
    hollow = met(inside, raised(hollow_side(wall), LOW, HIGH), "the panel's hollow")
    body = cut(body, [hollow], "the panel's underside", JOINED)
    more, gone = arches(i)
    whole = fused([body, *more], "the wall under the bass strut")
    return cut(whole, gone, "the ends of the hitch plate's joint with the bass strut")


def arches(i: Inputs) -> tuple[list[Solid], list[Solid]]:
    """The wall under the bass strut's foot, past either end of the hitch plate's joint with it: iron added, then what's
    cut from it, so from each end the wall's lower edge comes up to the foot's underside in one arch."""
    s = plate.STRUTS[0]
    low, high = i.at.hitch_top - plate.HITCH_THICK, plate.panel_top(i.at) - plate.PANEL_THICK
    r = high - low
    band = [plate.beside_foot(s, x, 1) for x in (1950.0, 2390.0)]

    def strip(out: float, back: float) -> Solid:
        """Along the foot's treble side, from `out` past it to `back` inside."""
        return raised(polygon([*plate.beside(band, out), *plate.beside(band, -back)[::-1]]), LOW, HIGH)

    wall, wider = strip(0.0, plate.PANEL_THICK), strip(1.0, plate.PANEL_THICK + 2.0)
    more, gone = list[Solid](), list[Solid]()
    # In front it starts where the round in the corner between the strut and the narrow end leaves the strut (CROTCH).
    on = [v.X for v in tail_outline(i).vertices() if abs(v.Z - plate.beside_foot(s, v.X, 1)[1]) < NEAR]
    corner = max(x for x in on if x < s.joints[-1])
    for x, way in ((corner, -1), (plate.opening()[1][2][0], 1)):
        a, b, far = (x, low), (x + way * r, high), x + way * 80.0
        k = r * (1 - math.sqrt(0.5))
        arch = Edge.make_three_point_arc((*a, 0), (x + way * k, high - k, 0), (*b, 0))
        side = [arch, *(Edge.make_line((*p, 0), (*q, 0))
                        for p, q in pairwise([b, (far, high), (far, LOW), (x, LOW), a]))]  # fmt: skip
        gone.append(met(wider, across(side), "under an arch"))
        ends = sorted((x - way * 5.0, x + way * r))
        more.append(met(wall, box(ends[0], ends[1], low, high + 1.0), "an arch"))
    return more, gone


# The struts.


def strut(i: Inputs, s: plate.Strut, hitch_plan: Face) -> list[Solid]:
    """One strut: its rib over the web, where it runs into the bar, and behind it its rib, its foot and its landing."""
    at, sec, long, step = i.at, s.section, s.onto == "panel", s.onto == "step"
    bar, end, p = plate.at_bar(s), s.line[-1][0] + 40.0, plate.profile(s, at)
    inside_web = (at.pinblock[2] + at.plate_y) / 2
    bass = s is plate.STRUTS[0]  # its rib's side runs on over the front flange's end
    first = plate.FRONT + (-10.0 if bass else plate.FLANGE / 2)
    ahead = ribbon(((first, s.z(first)), (bar, s.z(bar))), sec.rib)
    ahead = raised(
        both(ahead, polygon([(plate.FRONT, -FAR), (FAR, -FAR), (FAR, FAR), (plate.FRONT, FAR)]), s.name), LOW, HIGH
    )
    inside = max(p.foot_end, bar) + taper(sec) + 8.0  # its foot's tapered end stops inside its rib
    start = min(bar, plate.web_rear(s) - 4.0)  # over the web's rear edge, inside the bar, cut off straight across
    if step:  # it goes on as the panel's own tip
        inside = p.foot_end
    base = ribbon(plate.cut_line(s.line, start - 10.0, p.foot_end + 20.0 if long else inside), sec.foot)
    base = both(base, polygon([(start, -FAR), (FAR, -FAR), (FAR, FAR), (start, FAR)]), f"{s.name}'s foot")
    if s.onto == "hitch":
        base = tapered(base, s, p.foot_end, 1, (-1, 1))
    if step:  # on the treble its foot ends on the hitch plate too: from there on that side of its rib is the step
        bolt = next(
            b.at[0] for b in plate.bosses(at) if b.family == plate.ON_STRUTS and abs(s.z(b.at[0]) - b.at[1]) < 1.0
        )
        base = tapered(base, s, bolt, 1, (1,), inside)
    for b in plate.bosses(at):
        if b.family == plate.ON_STRUTS and abs(s.z(b.at[0]) - b.at[1]) < 1.0 and sec.foot < b.pad + plate.NOSE_ROUND:
            r = b.pad / 2 + plate.NOSE_ROUND
            base = joined(base, disc(b.at, r), f"{s.name}'s foot round its bolt")
            x = b.at[0] - math.sqrt(r * r - (sec.foot / 2) ** 2)  # where its sides run into the round
            base = eased(base, [((x, s.z(x) + k * sec.foot / 2), plate.CORNER_IN) for k in (-1, 1)])
    edge, rib = s.joints[-1], ribs(s, bar)
    # The rib starts inside the foot, and past the hitch plate's front edge goes down into its landing.
    under = [*plate.lifted(p.under, 3.0)]
    if not long:
        down = min(edge + 90.0, p.foot_end) if not step else edge + 90.0
        under[-2:] = [(min(edge + 30.0, down - 30.0), under[-2][1]), (down, p.under[-1][1])]
    out = [
        met(ahead, between(((0.0, inside_web),), plate.rise(at), 0.0, 1000.0), f"{s.name} over the web"),
        met(raised(rib, LOW, HIGH), between(under, p.top, 0.0, end), f"{s.name}'s rib"),
        joint(i, s),
    ]
    if step:  # past the opening's front end its rib stands in the panel, whose own wall goes down behind it
        level = p.foot[-1][1] - plate.PANEL_THICK + 1.5
        on = polygon([(p.foot_end, -900.0), (plate.CREST_TO, -900.0), (plate.CREST_TO, 900.0), (p.foot_end, 900.0)])
        rib = both(ribs(s, bar), on, "the step's crest")
        out[1] = met(out[1], box(0.0, p.foot_end, LOW, HIGH), f"{s.name}'s rib")
        out.append(met(raised(rib, LOW, HIGH), between(((0.0, level),), p.top, 0.0, end), "the step's crest"))
    # The first's is its lip's, the next two meet and share one (meeting), and a notched one's is in its own curves.
    if s not in plate.STRUTS[:3] and not s.notched:
        plan = joined(base, ribbon(plate.cut_line(s.line, bar - 20.0, bar + 120.0), sec.rib), s.name)
        out.append(heel(i, plan, s.name, plate.web_rear(s)))
    foot = raised(base, LOW, HIGH)
    if long:  # into the panel, which goes on from its end
        return [*out, met(foot, between(p.under, p.foot, 0.0, p.foot_end), f"{s.name}'s foot")]
    # Where the plate's front edge dips back across the foot (the longest rearLength), it lands in two places.
    lands = overlaps(base, hitch_plan)
    if not lands:
        raise ValueError(f"{s.name}: its foot misses the hitch plate")
    if s.notched:
        out.append(raised(tongue(i, s, base), at.hitch_top - plate.HITCH_THICK, p.under[-2][1] + 3.0))
    return [
        *out,
        met(foot, between(p.under[:-1], p.foot, 0.0, inside), f"{s.name}'s foot"),
        *(raised(f, at.hitch_top - plate.HITCH_THICK / 2, p.foot[-1][1]) for f in lands),
    ]


def tongue(i: Inputs, s: plate.Strut, base: Face) -> Face:
    """In plan, what the hitch plate runs on by under a foot that comes in lower than its top (plate.TONGUE): its front
    straight across, along the plate's edge there."""
    line = plate.front_edge(i.at)

    def on_edge(k: int) -> Point:
        """Where the plate's edge passes a foot's side."""
        gap = [(z - plate.beside_foot(s, x, k)[1], x, z) for x, z in line]
        (a, x0, z0), (b, x1, z1) = next((p, q) for p, q in pairwise(gap) if (p[0] > 0) != (q[0] > 0))
        return x0 + (x1 - x0) * a / (a - b), z0 + (z1 - z0) * a / (a - b)

    p, q = longer((on_edge(1), on_edge(-1)), 1.0)
    n = math.dist(p, q)
    way = (q[1] - p[1]) / n, (p[0] - q[0]) / n  # square to it, forward
    front = [(x + way[0] * plate.TONGUE, z + way[1] * plate.TONGUE) for x, z in (p, q)]
    back = [(x - way[0] * plate.TONGUE, z - way[1] * plate.TONGUE) for x, z in (q, p)]
    return both(base, polygon([*front, *back]), f"the hitch plate's tongue under {s.name}")


def ribs(s: plate.Strut, bar: float) -> Face:
    """A strut's rib in plan from the bar to its end: where it swells, each side one curve."""
    whole = ribbon(plate.cut_line(s.line, bar, s.line[-1][0]), s.section.rib, nose=True, bend=s.bend)
    return joined(whole, swell(s), f"{s.name}'s rib") if s.swell else whole


def swell(s: plate.Strut, x0: float = 0.0, x1: float = FAR) -> Face:
    """The stretch of a strut's rib that's wider than its ends, or what of it lies between two x."""
    (ax, az), (bx, bz) = s.line[:2]
    fall, lean = (bz - az) / (bx - ax), math.dist((ax, az), (bx, bz)) / (bx - ax)

    def side(k: int) -> list[Edge]:
        """In plan as in section, a cubic is an exact Bézier: here the strut's own line and half its width."""
        out: list[Edge] = []
        for a, b in pairwise(s.swell):
            third, on = (b[0] - a[0]) / 3, (b[1] - a[1]) / (b[0] - a[0])
            u, w = plate.slope(a), plate.slope(b)
            places = [(a[0], a[1]), (a[0] + third, a[1] + u * third), (b[0] - third, b[1] - w * third), (b[0], b[1])]
            points = [outline.at((x, s.z(a[0]) + fall * (x - a[0]) + k * q / 2 * lean)) for x, q in places]
            line = max(abs(u - on), abs(w - on)) < 1e-3
            out.append(Edge.make_line(points[0], points[-1]) if line else Edge.make_bezier(*points))
        return out

    left, right = side(1), side(-1)
    ends = [Edge.make_line(left[0] @ 0, right[0] @ 0), Edge.make_line(left[-1] @ 1, right[-1] @ 1)]
    whole = region([*left, ends[1], *right, ends[0]])
    if x0 > s.swell[0][0] or x1 < s.swell[-1][0]:
        whole = both(whole, polygon([(x0, -FAR), (x1, -FAR), (x1, FAR), (x0, FAR)]), f"part of {s.name}'s rib")
    return whole


def taper(sec: plate.Section) -> float:
    """How long a foot's end takes to come in to its rib's sides."""
    return (sec.foot - sec.rib) / 2 / math.tan(plate.TAPER)


def tapered(base: Face, s: plate.Strut, x: float, way: int, sides: Iterable[int], to: float = 0.0) -> Face:
    """A foot in plan, its sides come in to its rib's from x on (`way` 1 towards the tail, -1 the keys), and past them:
    it ends inside the rib, or runs on so as far as `to`."""
    sec, slope = s.section, math.tan(plate.TAPER)
    for k in sides:
        line = [(x + way * d, s.z(x + way * d) + k * (sec.foot / 2 - d * slope)) for d in (-20.0, taper(sec) + 8.0)]
        far = max(x + taper(sec) + 90.0, to + 50.0) if way > 0 else x - taper(sec) - 90.0
        wedge = polygon(
            [
                *line,
                (far, line[1][1] + (s.z(far) - s.z(line[1][0]) if to else 0.0)),
                (far, s.z(far) + k * sec.foot),
                (line[0][0], s.z(x) + k * sec.foot),
            ]
        )
        base = eased(less(base, wedge, "a foot's end"), [((x, s.z(x) + k * sec.foot / 2), plate.TAPER_ROUND)])
    return base


def heel(i: Inputs, plan: Face, name: str, x: float) -> Solid:
    """Where struts leave the web, whose rear edge is at x: their underside, down to the web's own and up in a curve."""
    level, rise = plate.HEEL
    low, under = i.at.plate_y - plate.WEB, i.at.pins_top + plate.STRUT_OVER_PINS
    top = max(i.at.plate_y - 1.0, under + 2.0)  # a high bridge: the strut stands clear over the web, its heel up to it
    side = between(((x + level, low), (x + level + rise, under)), ((0.0, top),), x - 15.0, x + level + rise)
    return met(raised(plan, LOW, HIGH), side, f"{name}'s heel")


def joint(i: Inputs, s: plate.Strut) -> Solid:
    """Where a strut runs into the bar: the bar's own width, as wide as the strut's foot, from its underside up to the
    bar's top, its rib's corners with the bar flared in plan. The web's rear edge runs on under it."""
    x, sec = plate.at_bar(s), s.section
    # What fits between the rib and the foot's side, at the sharper of the corners a slanting strut makes with the bar.
    lean = abs(math.atan2(s.z(x + 1.0) - s.z(x - 1.0), 2.0)) + math.radians(2.0)
    room = (sec.foot - sec.rib) / 2 - 2.0  # and leaves iron beside it for the edges' rounds
    flare = min(plate.BAR_FLARE, room / math.tan(math.pi / 4 + lean / 2))
    half = plate.BAR_WIDE / 2
    reach = half + flare + 8.0
    bar = both(bar_plan(), ribbon(plate.cut_line(s.line, x - 60.0, x + 60.0), sec.foot), "the bar at a strut")
    cross = joined(bar, ribbon(plate.cut_line(s.line, x - reach, x + reach), sec.rib), "a strut at the bar")
    whole = raised(cross, i.at.pins_top + plate.STRUT_OVER_PINS, plate.frame_top(i.at))
    for side in (1,) if s is plate.STRUTS[0] else (-1, 1):  # on the solid: a round may run on over a bend of the bar's
        corners = [f.edge for f in rounds.folds(whole) if f.root and f.upright and (f.at[2] - s.z(f.at[0])) * side > 0]
        whole = whole.fillet(flare, corners)
    return whole


def meeting(i: Inputs) -> list[Solid]:
    """Where the crossing and the middle strut meet, just behind the bar: filled up to their tops from there to the bar,
    and either side of them, where they cross, one long round from the one strut's side into the other's."""
    c, m = plate.STRUTS[1], plate.STRUTS[2]
    xc, xm = plate.at_bar(c), plate.at_bar(m)
    y, top = i.at.pins_top + plate.STRUT_OVER_PINS, plate.frame_top(i.at)
    under_bar = polygon([(400.0, m.z(400.0)), (500.0, m.z(500.0)), (500.0, c.z(500.0)), (400.0, c.z(400.0))])

    def across_both(foot: bool, high: float) -> Solid:
        def wide(s: plate.Strut, x: float) -> float:
            return s.section.foot if foot else s.rib(x)

        def corner(k: int) -> Point:
            """Where the two struts' sides cross, to the treble (k 1) or the bass (-1)."""
            lo, hi = plate.MEETING[0] - 80.0, plate.MEETING[0] + 80.0
            for _ in range(40):
                x = (lo + hi) / 2
                gap = k * (m.z(x) - c.z(x)) + (wide(m, x) - wide(c, x)) / 2
                lo, hi = (x, hi) if (gap < 0) == (k > 0) else (lo, x)
            return x, c.z(x) + k * wide(c, x) / 2

        to = plate.CROSS_LEVEL[0] - 1.0
        a = ribbon(plate.cut_line(c.line, xc + 40.0, to), c.section.foot if foot else c.section.rib)
        if not foot:
            a = joined(a, swell(c, 0.0, to), "the crossing strut where it leaves the bar")
        b = ribbon(plate.cut_line(m.line, xm + 40.0, plate.MEETING[0] + 110.0), wide(m, 0.0))
        plan = joined(a, b, "the struts where they meet")
        return raised(eased(plan, [(corner(k), plate.MEET) for k in (-1, 1)]), y, high)

    def gap() -> list[Solid]:
        """Behind that the two ribs part at a point: the round their gap starts with, its ends inside them."""
        far = plate.MEETING[0] + 180.0
        sides = joined(swell(c, 0.0, far), ribbon(plate.cut_line(m.line, xm + 40.0, far), wide), "the two ribs")
        lo, hi = plate.MEETING[0], far

        def apart(x: float) -> float:
            return m.z(x) - c.z(x) - (wide + c.rib(x)) / 2

        for _ in range(40):
            x = (lo + hi) / 2
            lo, hi = (x, hi) if apart(x) < 0 else (lo, x)
        round_in = eased(sides, [((lo, c.z(lo) + c.rib(lo) / 2), plate.MEET_GAP)])
        end = lo + 1.2 * plate.MEET_GAP * 2 * 40.0 / apart(lo + 40.0)  # past where the round leaves the ribs
        over = [(lo - 6.0, c.z(lo) + c.rib(lo) / 2), (end, c.z(end) + c.rib(end) / 2 - 2.0),
                (end, m.z(end) - wide / 2 + 2.0)]  # fmt: skip
        fill = both(round_in, polygon(over), "the gap's start")
        # Down into the climbing strut's foot, and over the other's foot down to that, so no slot opens between them.
        floor = plate.lifted(plate.profile(c, i.at).under, c.section.foot_thick / 2)
        climbs = met(raised(fill, LOW, HIGH), between(floor, ((0.0, top),), 0.0, floor[2][0]), "the gap's start")
        below = both(fill, ribbon(plate.cut_line(m.line, xm + 40.0, far), m.section.foot), "the gap's start")
        return [climbs, raised(below, y + plate.LONG.foot_thick / 2, top)]

    wide = m.section.rib
    solid = polygon([(xm, m.z(xm)), (xc, c.z(xc)), plate.MEETING])
    rc, rm = plate.web_rear(c), plate.web_rear(m)
    feet = polygon([(rm - 7.0, m.z(rm - 7.0)), (rc - 7.0, c.z(rc - 7.0)), plate.MEETING])
    for s, x in ((c, rc), (m, rm)):
        foot = ribbon(plate.cut_line(s.line, x - 7.0, x + 120.0), s.section.foot)
        feet = joined(feet, foot, "the struts' feet where they meet")
    return [
        heel(i, feet, "the crossing and the middle strut", max(rc, rm)),
        raised(both(bar_plan(), under_bar, "the bar between two struts"), y, top),
        raised(solid, y, top),
        *gap(),
        across_both(False, top),
        across_both(True, y + plate.LONG.foot_thick),
    ]


def crossing(i: Inputs) -> list[Solid]:
    """Where the two bass struts cross: the four arms run into the bolt's boss, one height, each corner beside it one
    long round, the same on all four, and the gap between two arms ends in a round of its own. Their feet too."""
    b, c = plate.STRUTS[:2]
    x, z = plate.CROSSING
    r = plate.NOSE_PAD / 2 + plate.NOSE_ROUND  # round the pad, and where the two ribs' sides cross
    p = plate.profile(c, i.at)
    ends = 1600.0, 2000.0
    plan = joined(swell(c, *ends), ribbon(plate.cut_line(b.line, *ends), b.section.rib), "the bass struts' ribs")
    plan = joined(plan, disc((x, z), r), "the bass struts' boss")
    corners = []
    for s, way, k in ((b, -1, -1), (c, 1, -1), (c, -1, 1), (b, 1, 1)):  # the outer arm before and behind, each side
        run = math.sqrt(r * r - (s.rib(x) / 2) ** 2)
        corners.append(((x + way * run, s.z(x + way * run) + k * s.rib(x + way * run) / 2), plate.CROSS_ROUND))
    for way in (-1, 1):  # the gaps, where the ribs' inner sides part
        lo, hi = 0.0, 250.0
        for _ in range(40):
            d = (lo + hi) / 2
            at = x + way * d
            lo, hi = (d, hi) if abs(b.z(at) - c.z(at)) < (b.rib(at) + c.rib(at)) / 2 else (lo, d)
        at = x + way * lo
        outer = b if way > 0 else c
        corners.append(((at, outer.z(at) - outer.rib(at) / 2), plate.CROSS_GAP))
    ribs_plan = eased(plan, corners)
    near = 1745.0, 1855.0
    foot, other = (ribbon(plate.cut_line(s.line, *near), s.section.foot) for s in (b, c))
    feet = joined(joined(foot, other, "the bass struts' feet"), disc((x, z), r + 4.0), "the feet round the boss")
    around = []
    for s, way, k in ((b, -1, -1), (c, 1, -1), (c, -1, 1), (b, 1, 1)):
        run = math.sqrt((r + 4.0) ** 2 - (s.section.foot / 2) ** 2)
        around.append(((x + way * run, s.z(x + way * run) + k * s.section.foot / 2), plate.CROSS_ROUND))
    feet = eased(feet, around)
    return [
        met(raised(ribs_plan, LOW, HIGH), between(plate.lifted(p.under, 3.0), p.top, 0.0, 2200.0), "the crossing"),
        raised(feet, p.under[0][1], p.foot[0][1]),
    ]


# The bosses and the holes.


def upright(p: Point, r: float, y0: float, y1: float) -> Solid:
    return Solid.make_cylinder(r, y1 - y0, Plane((p[0], y0, p[1]), z_dir=(0, 1, 0)))


def pad(b: plate.Boss) -> Solid:
    """A boss's pad: round, but along the front edge, where it fills the corner between the flange and the upright iron
    beside it, its free corner round."""
    r = b.pad / 2
    if b.family != plate.FRONT_EDGE:
        top = b.seat - plate.NOSE_PAD_UP if b.family == plate.ON_STRUTS else b.seat
        return upright(b.at, r, b.under + (1.5 if b.family == plate.ON_RIM else 0.0), top)
    x, z = b.at
    faces = [*(s.z(x) + k * s.section.rib / 2 for s in plate.STRUTS for k in (-1, 1)), S1 - plate.SIDE_WIDE]
    side = min((-1, 1), key=lambda k: min(abs(z + k * r - f) for f in faces))
    x0, near, free = plate.FRONT + plate.FLANGE / 2, z + side * (r + 6.0), z - side * r
    corner = Edge.make_tangent_arc(outline.at((x + r, z)), Vector(0, 0, -side), outline.at((x, free)))
    around = lines(((x, free), (x0, free), (x0, near), (x + r, near), (x + r, z)))
    return raised(region([*around, corner]), b.under, b.seat)


def openings() -> list[Solid]:
    """The hitch plate's round openings and the one for the bass strings' bridge."""
    big = region(
        Edge.make_line(outline.at(a), outline.at(b))
        if plate.straight(a, m, b)
        else Edge.make_three_point_arc(outline.at(a), outline.at(m), outline.at(b))
        for a, m, b in plate.opening()
    )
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
    behind = polygon([(400.0, 900.0), (400.0, -330.0), (2140.0, -330.0), (3000.0, -900.0), (3000.0, 900.0)])
    low = both(less(tail_outline(i), panel_side(plate.PANEL_THICK / 2), "the hitch plate"), behind, "the hitch plate")
    pieces = [*front(i), *(p for s in plate.STRUTS for p in strut(i, s, low)), *meeting(i), *crossing(i), tail(i)]
    pieces += [pad(b) for b in plate.bosses(i.at) if b.family != plate.ON_WEB]
    skirt, outside = treble_edge(i)
    whole = rounds.lasting(
        merged(cut(fused([*pieces, skirt], "its pieces joined"), [*openings(), outside], "its openings"))
    )
    if whole is None:  # two faces that only just touch: every round after would fail
        raise ValueError("the plate's sharp casting isn't valid once written out: two of its faces graze")
    return whole


# The rounds, group by group (cad/rounds.py).

FEET, INNER, ROOTS = "the feet's edges", "inner corners", "roots"
FIRST = "rounds that run into one another"  # IN_TURN's
EDGES, OUTER, TOPS = "outside edges", "outer corners", "tops"
BY_BAR = 45.0  # mm: this near the bar's middle, front or back, is at the bar
SHARP = 40.0  # degrees: an outside edge that turns less is blunt already
# mm: an edge no longer than this, all told, is a step where two walls run into one another: left sharp.
SHORT = {FEET: 15.0, INNER: 0.0, ROOTS: 0.0, EDGES: 15.0, OUTER: 5.0, TOPS: 15.0}

FOUND = 3.0  # mm: how far an edge's middle may shift as the rounds before it cut its ends


@dataclass(frozen=True)
class Odd:
    """A chain of edges that isn't rounded with its group: what it is, a point one of its edges' middles is at, its
    radius (none: it can't be rounded, so it's left sharp) and its turn: before the group (below 0, the lowest first),
    with it (0) or after (1)."""

    group: str
    what: str
    at: rounds.XYZ
    radius: float | None = None
    turn: int = 0

    def of(self, chain: rounds.Chain) -> bool:
        return any(math.dist(f.at, self.at) < 1 for f in chain)


ODD: tuple[Odd, ...] = (
    Odd(INNER, "the treble wall over the web's end, underneath", (476.7, 846.6, 774.9)),
    # Roots with less room than the casting's own radius takes.
    Odd(ROOTS, "the second treble strut's bass side", (621.1, 856.6, 495.3), 1.8),
    Odd(ROOTS, "the step's end at the crossing", (1976.9, 875.0, -432.6), 2.4),
    # A seat, square by design: the pinblock's top front edge stands in it.
    Odd(ROOTS, "the pinblock's corner, under the web behind the front flange", (239.7, 861.2, 58.8)),
    # Underneath, short, or in the bar's shadow over the strings: a round there has nowhere to run out.
    Odd(ROOTS, "the web's bass end, under the lip", (345.3, 861.2, -636.9)),
    Odd(
        ROOTS,
        "the crossing strut's underside, where it comes down beside the bass strut's foot",
        (1650.9, 864.1, -433.2),
    ),
    Odd(ROOTS, "the crossing strut's side over the hitch plate's arches, underneath", (2199.1, 866.6, -353.6)),
    Odd(
        ROOTS, "the end of the gap between those two, under the crossing strut's foot", (709.6, 879.4, -273.9), 1.5, -1
    ),
    Odd(ROOTS, "the capo's flanks at the second treble strut, treble side", (475.5, 879.6, 513.1)),
    Odd(ROOTS, "the capo's flanks at the second treble strut, bass side", (463.5, 879.6, 486.7)),
    Odd(ROOTS, "the capo's flanks at the first treble strut", (468.1, 879.6, 214.8)),
    Odd(ROOTS, "the capo's flank at the treble wall", (486.9, 900.4, 757.0)),
    # Underneath, out of sight in the piano: long chains OpenCascade won't round at any radius, alone or in any turn.
    Odd(EDGES, "the web's and the bass strut's outer side, underneath", (1106.8, 859.6, -507.5)),
    Odd(EDGES, "the hitch plate's hollow along the rim flange, underneath", (1506.9, 823.9, 204.3)),
    Odd(EDGES, "the treble wall's foot in the web, underneath", (476.7, 842.0, 766.0)),
    Odd(EDGES, "the treble wall in front of it, underneath", (431.0, 842.1, 774.9)),
    Odd(EDGES, "the hitch plate under the crossing strut's arch", (2199.1, 837.1, -353.6)),
    Odd(
        OUTER, "a 17 degree bend in the opening's wall, where the middle strut's side joins it", (1741.9, 859.8, -21.5)
    ),
)


# Where three or more rounds run into one another, only one order takes them all: these go one at a time, in this order,
# after the inner corners and before the other roots. Moving one can stop another several lines on.
IN_TURN: tuple[Odd, ...] = (
    Odd(ROOTS, "the bass struts' and the tail's", (1094.3, 875.6, -544.6), 3.2),
    # Broad, so the rounds of the edges beside it run over it whole: at 4 mm it ended in a splinter between them.
    Odd(ROOTS, "the treble wall's top, where it runs down into the rim flange's", (868.0, 840.1, 734.5), 40.0),
    Odd(EDGES, "the plate's outer edge, on top", (2153.3, 827.6, 210.6), 1.5),
    Odd(EDGES, "the treble wall's top", (580.9, 909.6, 756.9), 1.5),
    Odd(EDGES, "the front flange's bass corner", (231.7, 885.1, -662.5), 1.5),
    Odd(
        EDGES,
        "the tops of the front flange, the bar and the bass, crossing and middle struts",
        (231.7, 874.5, 787.0),
        1.5,
    ),
    Odd(EDGES, "the front flange's foot at the treble end", (239.7, 856.2, 787.0), 1.5),
    Odd(EDGES, "the capo's corner at the first treble strut", (473.4, 882.8, 215.0), 1.5),
    Odd(EDGES, "the capo's corner at the second treble strut", (480.2, 882.2, 487.2), 1.5),
    Odd(EDGES, "the step's end, underneath", (1916.2, 837.1, 85.4), 2.0),
    Odd(EDGES, "the rim of the opening for the bass strings' bridge", (1997.1, 846.1, -216.4), 2.0),
    Odd(ROOTS, "the middle strut on the hitch plate, bass side", (1595.5, 846.1, -57.5), 5.0),
    Odd(ROOTS, "the middle strut on the hitch plate, treble side", (1602.0, 846.1, -28.1), 5.0),
    Odd(ROOTS, "the middle strut round its nose bolt, on the hitch plate", (1368.0, 846.1, -76.4), 4.0),
    Odd(EDGES, "the hitch plate's edge along the rim flange", (1232.5, 846.1, 295.5), 0.8),
    Odd(ROOTS, "the crossing strut over the opening's end", (2194.1, 846.1, -345.4), 4.0),
    Odd(EDGES, "the hitch plate's edge beside the crossing strut", (1786.4, 846.1, -242.4), 2.0),
    Odd(EDGES, "the web's rear edge, between the bass and the middle strut", (452.3, 851.1, -467.5), 2.0),
    Odd(EDGES, "the crossing strut's foot beside the tail's opening, underneath", (2117.9, 866.6, -49.1), 1.8),
    Odd(ROOTS, "the middle strut's bass side", (1060.3, 875.6, -179.7), 2.5),
    Odd(ROOTS, "the crossing strut's underside, climbing off the middle strut's foot", (671.9, 865.3, -284.4), 1.5),
    Odd(ROOTS, "the bass strut's outer side, from the bar to the tail's shoulder", (1049.9, 875.6, -530.5), 4.0),
    Odd(ROOTS, "the bass and the crossing strut's inner sides", (1050.0, 899.8, -369.0), 2.0),
    Odd(ROOTS, "the middle strut's nose bolt, bass side", (1401.0, 846.1, -105.3), 4.0),
    Odd(ROOTS, "the step, on the hitch plate", (1894.1, 866.6, 71.3), 1.5),
    Odd(EDGES, "the crossing strut's foot, treble side", (1130.5, 884.3, -325.7), 2.0),
    Odd(EDGES, "the bar's underside behind, by the bass strut", (456.3, 881.1, -466.7), 2.0),
    Odd(EDGES, "the bar's underside in front, by the bass strut", (434.2, 881.1, -471.0), 2.0),
    Odd(EDGES, "the bar's underside behind, by the middle strut", (467.3, 881.1, -26.4), 2.0),
    Odd(EDGES, "the bar's underside in front, by the middle strut", (445.4, 881.1, -25.4), 2.0),
    Odd(EDGES, "the crossing strut's foot, bass side", (1130.5, 884.3, -382.1), 0.6),
    Odd(EDGES, "the hitch plate's underside, round its openings", (1786.4, 837.1, -242.4), 1.0),
    Odd(EDGES, "the plate's outer edge, underneath", (2153.8, 817.6, 210.6), 2.0),
    # The hitch plate's edge last, so the treble feet's roots, which come next, run down over it into the corners beside
    # its tongues; any sooner, the middle strut's won't take.
    Odd(EDGES, "the hitch plate's edge between the treble struts", (661.5, 846.1, 425.5), 2.0),
    # Smaller than its neighbour along the rim flange, or the two spoil each other's end at the treble wall.
    Odd(ROOTS, "the treble wall, behind, on the rim flange", (771.3, 841.0, 753.4), 4.0),
    Odd(EDGES, "the hitch plate's edge past the second treble strut", (603.9, 846.1, 675.2), 0.7),
    Odd(
        ROOTS,
        "the arch under the middle strut, where it meets the hitch plate's edge",
        (1370.0, 859.6, -96.0),
        plate.ARCH,
    ),
    Odd(EDGES, "the hitch plate's edge before the first treble strut", (872.3, 846.1, 150.8), 2.0),
)


def group_chains(whole: Solid, group: str, i: Inputs) -> list[rounds.Chain]:
    """A group's chains: inner corners and roots fold in, the others out (an outside edge by SHARP or more)."""
    upright = group in (INNER, OUTER)
    found = rounds.folds(whole)
    if group in (INNER, ROOTS):  # an upright corner that a root turns down into goes with the root
        whole_roots = rounds.chains([f for f in found if f.root])
        # So do those beside the hitch plate's tongues, once its edge is rounded (IN_TURN).
        chains = [c for c in whole_roots if all(f.upright and not by_tongue(f, i.at) for f in c) == upright]
    else:
        found = [f for f in found if not f.root and f.upright == upright]
        chains = rounds.chains([f for f in found if f.turn > SHARP] if group in (FEET, EDGES, TOPS) else found)
    chains = [c for c in chains if sum(f.long for f in c) > SHORT[group]]

    def top(chain: rounds.Chain) -> bool:
        level = max(f.at[1] for f in chain) > plate.frame_top(i.at) - 1
        return level and min(f.at[0] - plate.bar_x(f.at[2]) for f in chain) < BY_BAR

    if group == FEET:  # before the roots, so a root turns down over a foot's edge where the foot ends against its rib
        return [c for c in chains if 2 * sum(f.long for f in c if on_foot(f, i.at)) > sum(f.long for f in c)]
    return [c for c in chains if top(c) == (group == TOPS)] if group in (EDGES, TOPS) else chains


def by_tongue(f: rounds.Fold, at: plate.FrameAt) -> bool:
    """Whether an upright corner is one of those where the hitch plate's edge meets a foot lower than its top."""
    x, y, z = f.at
    return y < at.hitch_top and any(
        s.notched and abs(x - s.joints[-1]) < s.section.foot and abs(z - s.z(x)) < s.section.foot for s in plate.STRUTS
    )


def on_foot(f: rounds.Fold, at: plate.FrameAt) -> bool:
    """Whether an edge runs along the top of a strut's foot, or of the round about its bolt."""
    (x, y, z), pad = f.at, plate.NOSE_PAD / 2 + plate.NOSE_ROUND
    round_bolt = any(abs(math.dist((x, z), p) - pad) < 1.0 for _, p in plate.NOSE_AT[1:])
    for s in plate.STRUTS:
        beside = round_bolt or abs(abs(z - s.z(x)) - s.section.foot / 2) < 1.5
        top = abs(y - plate.ease(plate.profile(s, at).foot, x)) < 1.0
        if beside and top and plate.bar_x(z) < x < s.line[-1][0]:
            return True
    return False


def root_radius(chain: rounds.Chain, i: Inputs) -> float:
    """A root's radius: smaller where the iron is too small for the casting's own."""
    x, y, z = chain[0].at
    for s in plate.STRUTS[2:]:
        under = plate.strut_heights(s, i.at, s.joints[-1] - 1.0)[0]
        if abs(y - under) < 0.1 and abs(x - s.joints[-1]) < 40 and abs(z - s.z(x)) < 20:
            return plate.ARCH_LOW if s.notched else plate.ARCH
    under_bar = i.at.string_y + plate.BAR_OVER
    if abs(x - plate.bar_x(z)) < BY_BAR and abs(y - under_bar) < 1 and len(chain) < 6:
        return plate.BAR_ROOT
    on_web = max(f.at[1] for f in chain) < i.at.string_y + 3 and min(f.at[0] for f in chain) < plate.WEB_REAR
    if on_web and len(chain) > 8:
        return plate.WEB_ROOT
    short = z > plate.STRUTS[3].z(x) - plate.SHORT.foot and 640 < x < 1000 and y > i.at.hitch_top - 1
    return plate.SHORT_ROOT if short else plate.ROOT


def radius(group: str, chain: rounds.Chain, i: Inputs) -> float:
    """The radius a chain is rounded to: its group's, or a smaller one where the iron is too small for it."""
    x, y, z = chain[0].at
    if group == INNER:
        at_bar = abs(x - plate.bar_x(z)) < BY_BAR and y > i.at.string_y + plate.BAR_OVER - 1
        return plate.BAR_CORNER if at_bar else plate.CORNER_IN
    pads = [b for b in plate.bosses(i.at) if b.family == plate.ON_RIM]
    if group in (ROOTS, EDGES) and len(chain) == 1 and any(math.dist((x, z), b.at) < b.pad for b in pads):
        return plate.RIM_ROOT if group == ROOTS else plate.RIM_EDGE
    if group == ROOTS:
        return root_radius(chain, i)
    slim = [s for s in plate.STRUTS if s.section is plate.SHORT]
    if group in (FEET, EDGES) and any(abs(abs(f.at[2] - s.z(f.at[0])) - s.section.foot / 2) < 1 and x < s.line[-1][0]
                              for f in chain if f.long > 100.0 for s in slim):  # fmt: skip
        return plate.SHORT_EDGE
    return {
        FEET: plate.EDGE_ROUND,
        EDGES: plate.EDGE_ROUND,
        OUTER: plate.CORNER_OUT,
        TOPS: plate.TOP_ROUND,
    }[group]


def in_turn(whole: Solid) -> tuple[Solid, list[str]]:
    """IN_TURN's rounds, each found on the solid the last one left; those that wouldn't, or aren't there any more."""
    left: list[str] = []
    for o in IN_TURN:
        folds = [f for f in rounds.folds(whole) if (f.root if o.group == ROOTS else not f.root and f.turn > SHARP)]
        away = [(min(math.dist(f.at, o.at) for f in chain), chain) for chain in rounds.chains(folds)]
        near, chain = min(away, key=lambda a: a[0])
        if near > FOUND:
            left.append(f"IN_TURN's {o.what!r} has no edge at {o.at}")
        elif (out := rounds.fillet(whole, [(chain, o.radius or 0.0)])) is None:
            left.append(f"an edge that should be rounded is sharp, {rounds.Left(FIRST, chain)}")
        else:
            whole = out
    return whole, left


def stage(i: Inputs, whole: Solid, group: str) -> tuple[Solid, list[str]]:
    """One group's rounds; what should have rounded and wouldn't, and any entry of ODD that fits no edge any more."""
    if group == FIRST:
        return in_turn(whole)
    odd = [o for o in ODD if o.group == group]
    tasks: list[tuple[int, rounds.Task]] = []
    fits: set[int] = set()
    for chain in group_chains(whole, group, i):
        k = next((k for k, o in enumerate(odd) if o.of(chain)), None)
        if k is not None:
            o = odd[k]
            fits.add(k)
            if o.radius is not None:
                tasks.append((k, rounds.Task(chain, o.radius, o.turn)))
        else:
            tasks.append((-1, rounds.Task(chain, radius(group, chain, i))))
    out, left = rounds.staged(whole, group, [t for _, t in sorted(tasks, key=lambda t: t[0])])
    lost = [f"ODD's {o.what!r} has no edge at {o.at}" for k, o in enumerate(odd) if k not in fits]
    return out, [*(f"an edge that should be rounded is sharp, {s}" for s in left), *lost]


ORDER = (FEET, INNER, FIRST, ROOTS, EDGES, OUTER, TOPS)


def cast(i: Inputs) -> tuple[Solid, list[str]]:
    """The casting before it's drilled, made afresh, and any edges that should have rounded and wouldn't."""
    whole, left = rough(i), list[str]()
    if i.rounded:
        for group in ORDER:
            whole, more = stage(i, whole, group)
            left += more
    return whole, left


CODE = [Path(m.__file__ or "") for m in (plate, bank, outline, rounds)] + [Path(__file__)]


def casting(i: Inputs) -> tuple[Solid, list[str]]:
    """The same, kept between runs (cad/stored.py): the holes change nothing in it."""
    return stored.keep("plate", [repr(i.at), repr(i.bank), i.laid_out(), i.rounded], CODE, lambda: cast(i))


def lipped(i: Inputs, whole: Solid) -> Solid:
    """The casting with the pinblock lip under its web, already rounded. The lip comes with a skin of the web, whose
    underside is made one face with the web's again, and nothing else in the casting is touched."""
    whole = fused([whole, pinblock_lip.solid(i.at)], "the pinblock lip")
    (x, y), _, _, (x1, _) = plate.block_lip(i.at)
    seam = plate.BLOCK_LIP_ROOT + pinblock_lip.BESIDE
    z0, z1 = plate.BLOCK_LIP_Z
    unify = ShapeUpgrade_UnifySameDomain(whole.wrapped, True, True, False)
    for e in whole.edges():
        c = e.position_at(0.5)
        on = any(abs(c.X - at) < NEAR for at in (x - seam, x1 + seam)) or any(
            abs(c.Z - at) < NEAR for at in (z0 - seam, z1 + seam))  # fmt: skip
        if abs(c.Y - y) > NEAR or not on:
            unify.KeepShape(e.wrapped)
    unify.Build()
    (out,) = Shape.cast(unify.Shape()).solids()
    if rounds.lasting(out) is None:
        raise ValueError("the plate isn't one sound solid with its pinblock lip")
    return out


def solid(i: Inputs) -> Solid:
    return drilled(i, lipped(i, casting(i)[0]))
