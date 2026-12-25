"""The plate as a frame of beams under the strings' pull (#452): what each strut carries, how hard it's stressed and
what buckles it. It reports; it changes nothing.

Every dimension is `model/plate.py`'s. The struts (with their ribs over the web), the bar, the treble side's wall, the
front flange and the agraffes' ridge are beams along their sections' centres; the flat iron they stand on, the web and
the hitch plate with its panel, rim flange and openings, is a net of beams (strength/lattice.py). A strut is tied to
the flat iron wherever it stands on it, so the two bend together.

Each string's pull is a pair of equal and opposite forces on one straight line, from the pins over the pinblock, at the
strings' height, to its hitch pin: the strings pull below the struts' centres, which bends them upwards.

What isn't known is an `Assumed` value, an estimate; VARIANTS changes them one at a time to show what depends on them.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from itertools import pairwise

import numpy as np

from model import case, frame, plate, section, shell
from model.placement import TAIL_CLEAR
from model.plate import FrameAt, Strut
from model.shapes import Point
from strength.beams import Array, Frame, Point3, Shape, Solved, Solver, UnsettledError, stiff
from strength.lattice import Net, net

POISSON = 0.26  # grey iron's Poisson's ratio (estimate; it barely matters here)
E_MAPLE = 12_600.0  # N/mm², hard maple along its grain (estimate, a usual handbook figure): the dowels and the beams
NOTES = 88
FRONT_BOLT_K = 50_000.0  # N/mm: how stiffly the case holds the pinblock's ends up and down (estimate)
PINS_X = 300.0  # where the strings' pull enters the web: the middle of the tuning pins' field, and the web screws' line
HITCH_UP = 2.0  # mm: a string's middle over the iron it's hitched on (estimate)
BEHIND_BRIDGE = 60.0  # mm: the least a bass string runs on past its bridge to its hitch pin (estimate)
HITCH_EDGE = 25.0  # mm: iron between a hitch pin and the panel's opening, at least (estimate)

# The limits a casting's steady stress is held against (N/mm²). Neither knows the iron's class.
BREAKS = 207.0  # class 30 grey iron in tension: 30,000 psi (plate.SCHWEITZER; what the class's number means)
TENSION_STRICT = 20.7  # 3,000 psi, the New York City Building Code, 1938, C26-367.0, cast iron in tension, direct or
# in bending, under static stresses (up.codes/s/allowable-working-stresses-for-cast-iron, read 2026-12-25)
TENSION_BRIDGES = 46.0  # tension in a cast-iron bridge, permanent load with or without traffic, and
COMPRESSION = 154.0  # compression: UK Highways Agency, BD 21/97, The Assessment of Highway Bridges and Structures,
# 1997, 4.10 (since superseded; standardsforhighways.co.uk, read 2026-12-25)


@dataclass(frozen=True)
class Assumed:
    """What the frame takes for granted: how finely it's divided, how the plate is held and how the pull is spread."""

    step: float = 30.0  # mm, the beams' pieces
    side: float = 40.0  # mm, the flat iron's net
    nose: float = 1.0  # the nose bolts' stiffness, as a share of their beams' own (nose_spring); 0: none
    dowels: float = 1.0  # the support dowels' stiffness up and down, as a share of a maple dowel's
    sideways: float = 0.0  # N/mm: how stiffly each dowel, and each front bolt, holds the plate level: nothing, so the
    # rim takes none of the pull
    front: str = "ends"  # where the case holds the pinblock up and down: its two "ends", the front "corners" only, or
    # "all" along the front edge
    web: float = 1.0  # the web's thickness, as a share: its pin holes take some away, the pinblock under it adds some
    hitch: float = 1.0  # the hitch plate's and panel's thickness, as a share
    tilt: float = 0.0  # how much more the treble end's strings pull than the middle's, as a share; the bass end's less
    fan: bool = False  # the bass strings start from their own agraffes, nearer the bass strut, not spread evenly
    bearing: float = 0.0  # degrees: how far the strings bend over the bridge, whose push the rim carries
    shear: bool = True


BASELINE = Assumed()
VARIANTS: dict[str, Assumed] = {
    "as assumed": BASELINE,
    "no nose bolts": replace(BASELINE, nose=0.0),
    "nose bolts 10 times stiffer": replace(BASELINE, nose=10.0),
    "rim dowels 10 times softer": replace(BASELINE, dowels=0.1),
    "pinblock held along its whole front": replace(BASELINE, front="all"),
    "pinblock held at its front corners only": replace(BASELINE, front="corners"),
    "the rim takes some of the pull (8 kN/mm a dowel)": replace(BASELINE, sideways=8_000.0),
    "the rim takes more (30 kN/mm a dowel)": replace(BASELINE, sideways=30_000.0),
    "web half as thick": replace(BASELINE, web=0.5),
    "web half as thick again (the pinblock helps)": replace(BASELINE, web=1.5),
    "hitch plate half as thick": replace(BASELINE, hitch=0.5),
    "treble strings pull 25 % more, bass less": replace(BASELINE, tilt=0.25),
    "bass strings pull 25 % more, treble less": replace(BASELINE, tilt=-0.25),
    "bass strings from their own agraffes": replace(BASELINE, fan=True),
    "strings bend 1.2° over the bridge": replace(BASELINE, bearing=1.2),
}


@dataclass
class Member:
    """One line of beams in the frame: its joints from front to tail (or bass to treble), and each beam's section."""

    name: str
    joints: list[int]
    beams: list[int] = field(default_factory=list)
    shapes: list[Shape] = field(default_factory=list)


@dataclass
class PlateFrame:
    frame: Frame
    members: dict[str, Member]
    web: Net
    hitch: Net


def stations(ends: list[float], step: float) -> list[float]:
    """Places from the first to the last, through each, about `step` apart."""
    out = [ends[0]]
    for a, b in pairwise(ends):
        n = max(1, math.ceil((b - a) / step - 1e-9))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return out


def strut_shape(s: Strut, at: FrameAt, x: float) -> Shape:
    """A strut's section at x. In front of the bar it's its rib, standing on the web (the bass strut's has its lip too);
    behind it, its foot and rib, the foot reaching down to the web's underside at the web's rear edge (plate.HEEL)."""
    top_front = plate.ease(plate.rise(at), x)
    edge = plate.web_rear(s)
    bass = s is plate.STRUTS[0]
    if x < edge:
        if not bass:
            return Shape(((s.section.rib, at.plate_y, top_front),))
        lo, hi = plate.ease(plate.lip_under(at), x), plate.ease(plate.lip_top(at), x)
        return Shape(((s.section.foot, lo, hi), (s.section.rib, hi, top_front)))
    lo, hi = plate.strut_heights(s, at, x)
    p = plate.profile(s, at)
    foot = min(plate.ease(p.foot, x), hi - 1.0)
    if bass and x < plate.lip_end():
        lo = plate.ease(plate.lip_under(at), x)
    elif not bass:
        level, up = plate.HEEL
        lo = min(lo, plate.ease(((edge + level, at.plate_y - plate.WEB), (edge + level + up, lo)), x))
    wide = s.section.foot if x < p.foot_end or s.onto == "panel" else s.rib(x)  # into the panel, the foot is the panel
    return Shape(((wide, lo, foot), (s.rib(x), foot, hi)))


def _strut_at(s: Strut, at: FrameAt, x: float, _: float) -> Shape:
    return strut_shape(s, at, x)


def bar_shape(at: FrameAt, z: float) -> Shape:
    top = plate.frame_top(at)
    if z < plate.capo_from():
        return Shape(((plate.BAR_WIDE, at.string_y + plate.BAR_OVER, top),))
    root = at.string_y + plate.CAPO_DEEP
    edge = plate.BAR_WIDE / 2 + plate.CAPO_EDGE
    return Shape(((edge, at.string_y, root), (plate.BAR_WIDE, root, top)))


class Outline:
    """A closed outline in plan, quick to ask whether a point is inside it (plate.inside, on arrays)."""

    def __init__(self, loop: Sequence[Point]) -> None:
        a = np.array(loop)
        b = np.roll(a, -1, axis=0)
        across = a[:, 1] != b[:, 1]
        self.a, self.b = a[across], b[across]

    def has(self, x: float, z: float) -> bool:
        a, b = self.a, self.b
        hit = (a[:, 1] > z) != (b[:, 1] > z)
        at = a[hit, 0] + (b[hit, 0] - a[hit, 0]) * (z - a[hit, 1]) / (b[hit, 1] - a[hit, 1])
        return bool(np.count_nonzero(at > x) % 2)


def iron_web(at: FrameAt, share: float) -> Callable[[float, float], tuple[float, float] | None]:
    """The web's middle height and thickness in plan, raised in front of its bank."""
    loop = Outline(plate.web())

    def iron(x: float, z: float) -> tuple[float, float] | None:
        if not loop.has(x, z):
            return None
        raised = x < plate.WEB_REAR + plate.WEB_SLANT * z - plate.BANK_BEFORE
        return (at.pin_plate if raised else at.plate_y) - plate.WEB / 2, plate.WEB * share

    return iron


def iron_hitch(at: FrameAt, share: float) -> Callable[[float, float], tuple[float, float] | None]:
    """The same of the iron behind the soundboard's open field: the rim flange, the raised panel or the hitch plate."""
    whole, inner, raised = (Outline(p) for p in (plate.hitch_plate(at), plate.rim_line(), plate.panel(at)))
    gaps = [Outline(g) for g in plate.openings()]

    def iron(x: float, z: float) -> tuple[float, float] | None:
        if not whole.has(x, z) or any(g.has(x, z) for g in gaps):
            return None
        if not inner.has(x, z):
            return plate.rim_under(x) + plate.RIM_THICK / 2, plate.RIM_THICK * share
        if raised.has(x, z):
            return plate.panel_top(at) - plate.PANEL_THICK / 2, plate.PANEL_THICK * share
        return at.hitch_top - plate.HITCH_THICK / 2, plate.HITCH_THICK * share

    return iron


def nose_spring(at: Point) -> float:
    """How hard a nose bolt holds its strut up and down (N/mm): its beam's own bending, free to turn at both ends, where
    the bolt goes into it."""
    beam = max(case.outlines(), key=lambda b: plate.margin(at, b))
    front = ((beam[0][0] + beam[-1][0]) / 2, (beam[0][1] + beam[-1][1]) / 2)
    way = (at[0] - front[0], at[1] - front[1])
    a = math.hypot(*way)
    whole = max(((x - front[0]) * way[0] + (z - front[1]) * way[1]) / a for x, z in beam)
    deep = case.top(section.board_offset(section.anchor_offsets({a.key: a.value for a in section.ANCHORS}))) - case.FOOT
    return 3 * E_MAPLE * case.WIDTH * deep**3 / 12 * whole / (a**2 * (whole - a) ** 2)


@dataclass(frozen=True)
class Pull:
    """One note's strings: where they pull at the front and at their hitch pin, and how hard (N)."""

    front: Point3
    back: Point3
    force: float


def pulls(at: FrameAt, how: Assumed = BASELINE) -> list[Pull]:
    """The strings' whole pull (plate.STRING_LOAD) spread evenly over the keyboard's width at the bar, as plate.shares
    spreads it, a note at a time. The bass strings, to the bass of the middle strut, fan out to the raised panel as
    plate.bass_room has them; the others to the hitch plate, HITCH_BEFORE behind its front edge, those beside a strut
    along it, middle C's straight back, and between those evenly. An estimate until every note is laid out (#65)."""
    middle = plate.STRUTS[2]
    split = middle.z(plate.at_bar(middle))
    guides = [(split, _slope(middle)), (0.0, 0.0), *((s.z(plate.at_bar(s)), _slope(s)) for s in plate.STRUTS[3:])]
    edge = tuple((q, x) for x, q in reversed(plate.front_edge(at)))  # the hitch plate's, (z, x)
    raised, gap = plate.panel(at), plate.openings()[0]
    wide = shell.KEYBOARD / NOTES
    out: list[Pull] = []
    for n in range(NOTES):
        z = shell.KEYS_BASS + (n + 0.5) * wide
        force = plate.STRING_LOAD / NOTES * (1 + how.tilt * (2 * (n + 0.5) / NOTES - 1))
        bar = plate.bar_x(z)
        if z < split:
            share = (split - z) / (split - shell.KEYS_BASS)
            to = tuple(a + (b - a) * share for a, b in zip(*plate.BASS_BRIDGE, strict=True))
            if how.fan:
                z = plate.BASS_FROM[0] + (plate.BASS_FROM[1] - plate.BASS_FROM[0]) * share
            lean = (to[1] - z) / (to[0] - bar)
            x, y = to[0] + BEHIND_BRIDGE, plate.panel_top(at)
            # On through the opening their bridge stands in, to the panel behind it.
            while not _on_panel((x, z + lean * (x - bar)), raised, gap):
                x += 5.0
        else:
            lean, y = plate.along(tuple(guides), z) if z < guides[-1][0] else guides[-1][1], at.hitch_top
            x = bar + 50.0
            while x < plate.along(edge, z + lean * (x - bar)):
                x += 1.0
            x += plate.HITCH_BEFORE
        back = (x, y + HITCH_UP, z + lean * (x - bar))
        agraffe = plate.along(tuple((q, p) for p, q in plate.AGRAFFES), z)
        rise = (back[1] - at.string_y) / (x - agraffe)
        front = (PINS_X, at.string_y + rise * (PINS_X - agraffe), z + lean * (PINS_X - bar))
        out.append(Pull(front, back, force))
    return out


def _on_panel(p: Point, raised: list[Point], gap: tuple[Point, ...]) -> bool:
    return plate.inside(p, raised) and -plate.margin(p, gap) > HITCH_EDGE


def _slope(s: Strut) -> float:
    (x0, z0), (x1, z1) = s.line[:2]
    return (z1 - z0) / (x1 - x0)


def build(at: FrameAt, how: Assumed = BASELINE) -> PlateFrame:
    """The plate's frame, held and pulled."""
    f, e = Frame(), plate.E_IRON
    g = e / 2 / (1 + POISSON)
    members: dict[str, Member] = {}

    def line(name: str, places: list[tuple[float, float]], shape: Callable[[float, float], Shape]) -> Member:
        """Beams along a line in plan, at their sections' centres, each with its section at its middle."""
        m = Member(name, [f.joint((x, shape(x, z).middle, z)) for x, z in places])
        for (i, j), ((x0, z0), (x1, z1)) in zip(pairwise(m.joints), pairwise(places), strict=True):
            m.shapes.append(shape((x0 + x1) / 2, (z0 + z1) / 2))
            s = stiff(m.shapes[-1], e, g)
            m.beams.append(f.beam(i, j, s if how.shear else replace(s, shear=np.inf)))
        members[name] = m
        return m

    (z0, z1), front = plate.SPAN, plate.FRONT
    web = net(f, (front, 500.0, z0, z1), how.side, iron_web(at, how.web), e, POISSON)
    ends = max(x for x, _ in plate.hitch_plate(at))
    hitch = net(f, (590.0, ends, z0, z1), how.side, iron_hitch(at, how.hitch), e, POISSON)
    over = 0.75 * how.side  # a joint this near the net stands on it

    def seat(joint: int, n: Net) -> bool:
        """Ties a joint to the flat iron under it, if there is any."""
        x, _, z = f.joints[joint]
        to = n.at(x, z)
        if n.miss(to, x, z) > over:
            return False
        f.tie(joint, to)
        return True

    for s in plate.STRUTS:
        bar, edge = plate.at_bar(s), plate.web_rear(s)
        marks = {front + plate.FLANGE / 2, bar, edge, s.line[-1][0], s.joints[-1],
                 *(x for x in (plate.CROSSING[0], plate.MEETING[0]) if x in s.joints),
                 *(x for _, (x, z) in plate.NOSE_AT if abs(s.z(x) - z) < 1.0)}  # fmt: skip
        xs = stations(sorted(marks), how.step)
        m = line(s.name, [(x, s.z(x)) for x in xs], partial(_strut_at, s, at))
        for x, joint in zip(xs, m.joints, strict=True):
            if x <= edge:
                f.tie(joint, web.on(x, s.z(x)))
            elif x >= s.joints[-1]:
                seat(joint, hitch)

    def nearest(name: str, x: float) -> int:
        return min(members[name].joints, key=lambda q: abs(f.joints[q][0] - x))

    bass, crossing, middle = (s.name for s in plate.STRUTS[:3])
    f.tie(nearest(crossing, plate.CROSSING[0]), [(nearest(bass, plate.CROSSING[0]), 1.0)])
    f.tie(nearest(middle, plate.MEETING[0]), [(nearest(crossing, plate.MEETING[0]), 1.0)])

    posts = sorted((s.z(plate.at_bar(s)), s.name, plate.at_bar(s)) for s in plate.STRUTS)
    side = plate.BAR[-1][0]
    outer = shell.RIM + TAIL_CLEAR
    half = [(plate.SIDE_WIDE / 2, front, side), (plate.SIDE_BEHIND / 2, side, plate.SIDE_TO)]
    wall_at = [tuple(p for p in shell.inset(outer + w)[::-1] if p[1] > 500.0) for w, _, _ in half]

    def wall_z(x: float) -> float:
        return plate.along(wall_at[0 if x < side else 1], x)

    def wall_shape(x: float, _: float) -> Shape:
        if x < side:
            return Shape(((plate.SIDE_WIDE, at.pinblock[2], plate.ease(plate.rise(at), x)),))
        return Shape(((plate.SIDE_BEHIND, plate.ease(plate.side_low(at), x), plate.ease(plate.side_top(at), x)),))

    xs = stations([front + plate.FLANGE / 2, side, plate.SIDE_LANDS, plate.SIDE_TO], how.step)
    wall = line("treble wall", [(x, wall_z(x)) for x in xs], wall_shape)
    edge = plate.WEB_REAR + plate.WEB_SLANT * z1
    for x, joint in zip(xs, wall.joints, strict=True):
        if x <= edge:
            f.tie(joint, web.on(x, wall_z(x)))
        elif x >= plate.SIDE_LANDS:
            seat(joint, hitch)

    zs = stations([*(z for z, _, _ in posts), wall_z(side)], how.step)
    across_bar = line("bar", [(plate.bar_x(z), z) for z in zs], lambda _, z: bar_shape(at, z))
    for z, name, x in posts:
        f.tie(across_bar.joints[zs.index(z)], [(nearest(name, x), 1.0)])
    f.tie(across_bar.joints[-1], [(nearest("treble wall", side), 1.0)])

    flange = Shape(((plate.FLANGE, at.pinblock[2] - plate.FLANGE_DOWN, at.pin_plate + plate.FLANGE_UP),))
    x = front + plate.FLANGE / 2
    places = [(x, z) for z in stations([z0 + 5.0, z1 - 5.0], how.step)]
    for joint in line("front flange", places, lambda *_: flange).joints:
        f.tie(joint, web.on(x, f.joints[joint][2]))
    low = at.plate_y - plate.WEB
    ridge = Shape(((plate.RIDGE_WIDE, at.plate_y - at.agraffe_deep - plate.RIDGE_UNDER, low),))
    stand = tuple((z, x) for x, z in plate.AGRAFFES)
    places = [(plate.along(stand, z), z) for z in stations([z0 + 60.0, plate.capo_from()], how.step)]
    for joint in line("agraffe ridge", places, lambda *_: ridge).joints:
        f.tie(joint, web.on(f.joints[joint][0], f.joints[joint][2]))

    _hold(f, at, how, web, hitch, nearest)
    for p in pulls(at, how):
        a, b = np.array(p.front), np.array(p.back)
        way = (b - a) / np.linalg.norm(b - a)
        # Bent over the bridge, which stands near the back: the front end leans up a little, the back end most of it.
        lift = math.radians(how.bearing)
        up = np.array([0.0, 1.0, 0.0])
        f.load(web.on(a[0], a[2]), p.front, tuple(p.force * (way + 0.15 * lift * up)))
        f.load(hitch.on(b[0], b[2]), p.back, tuple(p.force * (-way + 0.85 * lift * up)))
    return PlateFrame(f, members, web, hitch)


def _hold(f: Frame, at: FrameAt, how: Assumed, web: Net, hitch: Net, nearest: Callable[[str, float], int]) -> None:
    """The supports, each a spring that both pushes and pulls: the case under the pinblock, the rim's dowels with their
    bolts, and the nose bolts. Level, only what stops the plate sliding off: the strings' pull balances itself."""
    up, along, across = (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    corners = [b.at for b in plate.bosses(at) if b.family == plate.FRONT_EDGE]
    block = at.pinblock[2]

    def on_web(p: Point, way: Point3, k: float, name: str) -> None:
        f.spring(web.on(*p), (p[0], block, p[1]), way, k, name)

    ends = (corners[0], corners[-1])
    for p in corners if how.front == "all" else ends:
        on_web(p, up, FRONT_BOLT_K, "pinblock")
        if how.front == "ends":
            on_web((at.pinblock[0] - 10.0, p[1]), up, FRONT_BOLT_K, "pinblock")
    for p, way in ((ends[0], along), (ends[1], along), (ends[1], across)):
        on_web(p, way, FRONT_BOLT_K, "level")
    if how.sideways:
        for p in corners:
            for way in (along, across):
                on_web(p, way, how.sideways * 5, "rim, level")
    for b in plate.bosses(at):
        x, z = b.at
        if b.family == plate.ON_RIM:
            iron = math.pi / 4 * (plate.DOWEL**2 - frame.DOWEL_BORE**2)
            tall = b.under - (b.end + plate.BOLT_IN)
            f.spring(hitch.on(x, z), (x, b.under, z), up, how.dowels * E_MAPLE * iron / tall, "rim dowels")
            if how.sideways:
                for way in (along, across):
                    f.spring(hitch.on(x, z), (x, b.under, z), way, how.sideways, "rim, level")
        elif b.family == plate.ON_STRUTS and how.nose:
            name = next(s.name for s in plate.STRUTS if abs(s.z(x) - z) < 1.0)
            f.spring([(nearest(name, x), 1.0)], (x, b.under, z), up, how.nose * nose_spring(b.at), "nose bolts")


@dataclass(frozen=True)
class Carried:
    """What one member carries between where it leaves the iron in front and where it lands behind."""

    name: str
    push: float  # N, its greatest compression, and
    push_least: float  # its least: another strut may take some over where they meet
    tension: float  # N/mm², its greatest pull at any corner of its section, and
    tension_at: float  # mm, where (x)
    compression: float  # N/mm², its greatest push, and
    compression_at: float
    bend: float  # N/mm², of the tension's stress, what bending up and down gives
    buckles: float  # how many times its own push buckles it, the rest of the frame holding it and not buckling


@dataclass(frozen=True)
class Result:
    frame: PlateFrame
    solver: Solver
    solved: Solved
    members: dict[str, Carried]
    buckles: float  # the whole frame's lowest buckling load, as times the strings' pull, and
    buckles_at: Point3  # where it moves most


def free(p: PlateFrame, name: str) -> list[int]:
    """The places in a member's beams between its supports in the flat iron, front and back; all of the bar."""
    tied = {n for n, to in p.frame.ties if len(to) > 1 or to[0][0] in p.web.places or to[0][0] in p.hitch.places}
    m = p.members[name]
    pairs = list(pairwise(m.joints))
    return [q for q, (i, j) in enumerate(pairs) if not (i in tied and j in tied)]


def stresses(p: PlateFrame, solved: Solved, name: str) -> list[tuple[float, float, float, float]]:
    """At each end of each free beam of a member: x, the greatest tension and compression at its section's corners, and
    what up-and-down bending gives at the first."""
    m, out = p.members[name], []
    for q in free(p, name):
        ends, shape = solved.ends[m.beams[q]], m.shapes[q]
        for k, sign in ((0, -1.0), (6, 1.0)):
            pull, up, side = sign * ends[k], sign * ends[k + 5], sign * ends[k + 4]
            each = []
            for y, z in shape.corners:
                bend = -up * y / shape.vertical
                each.append((pull / shape.area + bend + side * z / shape.sideways, bend))
            x = p.frame.joints[m.joints[q + (k > 0)]][0]
            out.append((x, max(each)[0], -min(each)[0], max(each)[1]))
    return out


def study(at: FrameAt, how: Assumed = BASELINE, buckling: bool = True) -> Result:
    p = build(at, how)
    solver = Solver(p.frame)
    solved = solver.solve()
    members = {}
    for name, m in p.members.items():
        if not (every := stresses(p, solved, name)):
            continue
        most, least = max(every, key=lambda s: s[1]), max(every, key=lambda s: s[2])
        push = [float(solved.push[m.beams[q]]) for q in free(p, name)]
        alone = solver.buckles(only=m.beams)[0][0] if buckling and name != "bar" else math.inf
        members[name] = Carried(name, max(push), min(push), most[1], most[0], least[2], least[0], most[3], alone)
    if not buckling:
        return Result(p, solver, solved, members, math.inf, (0.0, 0.0, 0.0))
    load, shape = solver.buckles()[0]
    return Result(p, solver, solved, members, load, p.frame.joints[int(np.linalg.norm(shape[:, :3], axis=1).argmax())])


def across(r: Result, x: float) -> Array:
    """What the iron pushes back with across the piano at x, between the web and the hitch plate: the force of all the
    struts and the wall there on what's behind the cut (N)."""
    joints, out = r.frame.frame.joints, np.zeros(3)
    for name in (*(s.name for s in plate.STRUTS), "treble wall"):
        m = r.frame.members[name]
        for q, (i, j) in zip(m.beams, pairwise(m.joints), strict=True):
            if joints[i][0] <= x < joints[j][0]:
                out += -(r.solver.turn[q][:3, :3].T @ r.solved.ends[q][6:9])
    return out


def strings_across(at: FrameAt, how: Assumed = BASELINE) -> Array:
    """The strings' whole pull on what's in front of a cut across them (N)."""
    ways = [(p.force, np.subtract(p.back, p.front)) for p in pulls(at, how)]
    out: Array = sum((f * w / np.linalg.norm(w) for f, w in ways), np.zeros(3))
    return out


def breaks_at(r: Result) -> float:
    """How many times the strings' pull brings the first strut's tension to where the iron breaks (BREAKS); infinite if
    the frame gives way before that."""
    end = r.buckles if math.isfinite(r.buckles) else r.solver.buckles()[0][0]

    def holds(share: float) -> tuple[bool, bool]:
        """Whether the frame stands under this share of the pull, and whether its iron does."""
        if share >= end:
            return False, True
        try:
            solved = r.solver.solve(share=share)
        except UnsettledError:
            return False, True
        most = max(t for s in plate.STRUTS for _, t, _, _ in stresses(r.frame, solved, s.name))
        return True, most < BREAKS

    lo, hi = 0.0, 1.0
    while all(last := holds(hi)):
        lo, hi = hi, 2 * hi
    while hi - lo > 0.005:
        middle = (lo + hi) / 2
        if all(now := holds(middle)):
            lo = middle
        else:
            hi, last = middle, now
    return lo if last[0] else math.inf
