"""The CAD parts' checks, run by `uv run piano check` (as `python -m cad.check`): every part, the test-only ones
too, builds as many solids as it says, each valid, closed, every face named, listed bass first, and each copy
the same shape as the others of its shape; and each part's solids measure their design, at the defaults and
at the ends of every parameter that changes them. Their exported
files aren't committed, so they aren't checked here; cad/artifacts.py re-exports them when stale."""

import math
import os
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Hashable
from concurrent.futures import ProcessPoolExecutor
from functools import cache

import numpy as np
from build123d import Edge, Face, GeomType, Location, Matrix, Polyline, Solid, Vector, Wire
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface

from cad import (
    agraffe,
    artifacts,
    backcheck,
    bridge,
    felts,
    hammer,
    hammer_check,
    hinge_check,
    hitch_pin,
    overlaps,
    pinblock_check,
    plate,
    plate_check,
    plate_faces,
    string,
    tuning_pin,
)
from cad.posing import moves_trsf, placed, shift, then
from cad.solids import Body, faces_of, own, unplaced
from model import action, keys, mechanism, poses, section, string_path, wire_path
from model.joins import CONTACT_DEPTH, FIT, join_of

EXACT = 1e-6  # mm, or radians: an exact feature against its design value
ROUND = 1e-4  # mm: a fillet's radius (OpenCascade's rolling ball is a B-spline, within about 5e-6 of it)
TOUCH = 0.01  # mm: a wire this close to its bore bears on it (design)
MIN_WALL = 1.0  # mm: the outer holes' walls to the body's side, at the least (design)
MIN_SLANT = 0.04  # mm: a countersink's slant left between its bearing and rim rounds, at the least (design)
WOVEN = 1e-5  # mm: the rear felt is lofted through three exact sections: on its wires within 1e-7 mm
MIN_FELT_CLEAR = 0.5  # mm: the understring felt to the agraffe, the rear felt to the bridge and hitch pins (design)
MIN_BELOW = 0.5  # mm: a pin's hole's bottom above the bridge's base, at the least (design)
MIN_PIN_CLEAR = 0.5  # mm: a bridge pin clear of middle C's other strings, at the least (design)
MIN_WOOD = 0.5  # mm: wood beside a bridge pin's hole where its side bearing pushes it, at the least (design)
MIN_NOTCH_CLEAR = (
    0.05  # mm: a string clear of every facet, slope and step wall (ribs' sides) on the bridge, at least (design)
)
BEND_OFF = 0.1  # mm: how far a string's bends may stand from the model's straight lines' corners, at most (design)
SWEPT = 1e-4  # mm: a winding's swept surface (OpenCascade's B-spline) against its cylinder
SELF_STEP = 0.04  # mm: how finely a string's centre line is sampled for its gap to itself
MIN_STRINGS_APART = 0.3  # mm: middle C's strings from each other, coils too (design; the ties keep EYE_CLEAR, in plan)
MIN_SELF_CLEAR = 0.012  # mm: between the turns of a string's coil and twist, at the least (design)
MIN_STRING_NOTCH = 0.01  # mm: a string's solid clear of the bridge's facets, slopes and step walls, at least (design)
MIN_BECKET_CLEAR = 0.01  # mm: a string's end from the walls of its tuning pin's eye, at the least (design)
MIN_BY_WIRE = 1.5  # mm: the wood between the backcheck's wire and the block's front or back, at the least (design)
MIN_UNDER_TAIL = 1.0  # mm: the cushion below where the hammer's tail lands, at the least (design)
MIN_BEHIND_WIRE = 5.0  # mm: the key's wood between that hole and the key's tail, at the least (design)
KEY_REACHES = 105.0  # mm: the strikePoint up to which the backcheck's straight wire stands in the key (#434)
MIN_UNDER_WIRE = 1.5  # mm: the key's wood left under the backcheck wire's hole, at the least (WNG's 1/16 in)
MIN_ON_FACE = 5.0  # mm: where the tail lands in check, from the catching face's top and bottom edges (design)
IN_CHECK = 1e-3  # mm³: the tail's edge laid on the face overlaps it no more than this, the catch being solved
MIN_HEAD_CLEAR = 0.5  # mm: the block and covering from the hammer head through the slow press, short of check (design)
LET_OFF = 1e-5  # mm: the 3 mm at let-off, the solver's rounding of where the jack trips
UP = Vector(0, 1, 0)
SAME = 1e-6  # mm, and mm³ per mm³ of volume: copies of one shape put back where it was built agree this closely


def closed_problems(body: Solid, where: str) -> list[str]:
    """One valid solid, one closed shell, a positive volume."""
    found = []
    if not body.is_valid:
        found.append(f"{where}: not a valid solid")
    if len(body.solids()) != 1 or len(body.shells()) != 1 or not BRep_Tool.IsClosed_s(body.shells()[0].wrapped):
        found.append(f"{where}: not one closed solid")
    if body.volume <= 0:
        found.append(f"{where}: its volume is {body.volume:g} mm³")
    return found


def solids_problems(label: str, want: int, bodies: list[tuple[str, Body]]) -> list[str]:
    """A part's solids, as built: `want` of them, each closed with every face named, bass first (the lowest
    across, then the nearest the front, by their bounding boxes' middles), and the copies of each shape the same
    shape: equal volumes, equal bounding boxes and the same faces, in the same order, once put back where the
    shape was built (so they carry its feature names)."""
    if len(bodies) != want:
        return [f"part {label}: {len(bodies)} solids, not {want}"]
    found = []
    for name, body in bodies:
        found += closed_problems(body.solid, f"part {label}, solid {name}")
        n = len(faces_of(body.solid))
        if len(body.faces) != n or not all(body.faces):
            found.append(f"part {label}, solid {name}: {n} faces, {len([f for f in body.faces if f])} named")
    middles = [b.solid.bounding_box().center() for _, b in bodies]
    order = [(round(c.Z, 6), round(c.X, 6)) for c in middles]
    if order != sorted(order):
        found.append(f"part {label}: its solids aren't listed bass first: {[n for n, _ in bodies]}")
    shapes: dict[str, list[tuple[str, Body]]] = defaultdict(list)
    for name, body in bodies:
        if body.copy is not None:
            shapes[body.copy.shape].append((name, body))
    for shape, group in shapes.items():
        (first, base), rest = group[0], group[1:]
        home = unplaced(base)
        box, centres = home.bounding_box(), [f.center() for f in faces_of(home)]
        for name, body in rest:
            where = f"part {label}, solid {name} (a copy of {shape}, as {first} is)"
            back = unplaced(body)
            if abs(back.volume - home.volume) > SAME * max(home.volume, 1.0):
                found.append(f"{where}: its volume is {back.volume:.9g} mm³, not {home.volume:.9g}")
            b = back.bounding_box()
            if max((b.min - box.min).length, (b.max - box.max).length) > SAME:
                found.append(f"{where}: its bounding box, put back, isn't the shape's")
            got = [f.center() for f in faces_of(back)]
            if (
                body.faces != base.faces
                or len(got) != len(centres)
                or any((g - c).length > SAME for g, c in zip(got, centres, strict=False))
            ):
                found.append(f"{where}: its faces, put back, aren't the shape's, in order")
    return found


def part_problems(part: artifacts.Part) -> list[str]:
    """A part's solids at the defaults, as solids_problems checks them."""
    try:
        built = part.build(section.defaults())
    except ValueError as e:
        return [f"part {part.label}: {e}"]
    return solids_problems(part.label, part.solids, list(zip(part.labels(), built, strict=False)))


def agraffe_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 63's solid at parameters v: valid, one closed solid, its features as designed."""
    where = f"part 63 (Agraffe), its solid{at}"
    i = agraffe.inputs(v)
    try:
        body = agraffe.solid(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = closed_problems(body, where)
    try:
        m = agraffe.measure(body, i, agraffe.wires(v), string_path.geometry(v).r)
    except ValueError as e:
        return [*found, f"{where}: {e}"]

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    for d in m.spacing:
        exact("the holes' spacing", d, string_path.AGRAFFE_SPACING)
    for k, (_, plan) in enumerate(i.holes):
        exact(f"hole {k}'s axis in the section (radians)", m.slope[k], i.slope)
        exact(f"hole {k}'s axis in plan (radians)", m.plan[k], plan)
        exact(f"hole {k}'s bore", m.bore[k], i.hole)
        if not -CONTACT_DEPTH <= m.bearing[k] <= TOUCH:
            found.append(f"{where}: wire {k} stands {m.bearing[k]:.4f} mm from its bore")
    for got in m.edges:
        exact("a bearing round's radius", got, i.form.bearing)
    for got in m.rims:
        exact("a rim round's radius", got, i.form.rim, ROUND)
    for n, got in enumerate(m.slants):
        if got < MIN_SLANT:
            what = f"hole {n // 2}'s {('front', 'rear')[n % 2]} countersink"
            found.append(f"{where}: {what} keeps {got:.3f} mm of slant between its two rounds, under {MIN_SLANT:g}")
    exact("the body's diameter", m.diameter, i.diameter)
    exact("the flats apart", m.thickness, i.thickness)
    exact("the top's crown above the floors", m.crest, i.head_high)
    if min(m.walls) < MIN_WALL:
        found.append(f"{where}: an outer hole's wall is {min(m.walls):.3f} mm, under {MIN_WALL:g}")
    return found


def hitch_pin_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 77's three solids at parameters v: each valid and closed, on its string's line, upright, its diameter,
    height above the plate and depth in it as designed, its side split at the plate's top; the outer two
    HITCH_STAGGER nearer the bridge; its top's flat and round as designed, the full cylinder PIN_ABOVE_EYE above the
    eye's wire; and each string's eye (model/'s footprint, built here as an exact face) at
    least EYE_CLEAR from every other eye and standing wire, as model/ reports it, and on the rail."""
    where = f"part 77 (Hitch pin){at}"
    i = hitch_pin.inputs(v)
    found = []

    def exact(what: str, got: float, wanted: float, tol: float = EXACT) -> None:
        if abs(got - wanted) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {wanted:.9g}")

    lines = string_path.rear_3d(v)
    xs = []
    for k in range(len(i.axes)):
        try:
            body = hitch_pin.solid(i, k)
        except ValueError as e:
            found.append(f"{where}: {e}")
            continue
        found += closed_problems(body, f"{where}, pin {k}")
        named = [(hitch_pin.feature(f, i), f) for f in faces_of(body)]
        if sorted(n for n, _ in named) != sorted(["side, free", "side, held", "top", "top round", "end"]):
            found.append(f"{where}, pin {k}: its faces are {[n for n, _ in named]}")
            continue
        face = dict(named)
        for side, (lo, hi) in (("side, free", (i.plate_y, i.plate_y + i.up - i.round)),
                               ("side, held", (i.plate_y - i.depth, i.plate_y))):  # fmt: skip
            f = face[side]
            axis = agraffe.turned_axis(f)
            if abs(abs(axis.direction.Y) - 1) > EXACT:
                found.append(f"{where}, pin {k}: its {side} isn't upright")
            exact(f"pin {k}'s {side}'s diameter", 2 * agraffe.radius(f), i.diameter)
            exact(f"pin {k}'s axis along the string", axis.position.X, i.axes[k][0])
            exact(f"pin {k}'s axis across", axis.position.Z, lines[k][1][2])
            box = f.bounding_box()
            exact(f"pin {k}'s {side}'s bottom", box.min.Y, lo, BOX)
            exact(f"pin {k}'s {side}'s top", box.max.Y, hi, BOX)
        exact(f"pin {k}'s top above the plate", face["top"].center().Y - i.plate_y, i.up)
        top = face["top"].bounding_box()
        exact(f"pin {k}'s flat top's diameter", top.max.X - top.min.X, i.diameter - 2 * i.round, BOX)
        exact(f"pin {k}'s top round's radius", agraffe.min_radius(face["top round"]), i.round)
        # The full cylinder stands clear above the eye's wire, which rests on the plate.
        above = i.up - i.round - v["wireDiameter"]
        if above < string_path.PIN_ABOVE_EYE:
            found.append(f"{where}, pin {k}: its full cylinder stands {above:.3f} mm above the eye's wire, under "
                         f"{string_path.PIN_ABOVE_EYE:g}")  # fmt: skip
        exact(f"pin {k}'s depth in the plate", i.plate_y - face["end"].center().Y, i.depth)
        xs.append(face["top"].center().X)
    if len(xs) == 3:
        exact("the bass pin's stagger", xs[1] - xs[0], string_path.HITCH_STAGGER)
        exact("the treble pin's stagger", xs[1] - xs[2], string_path.HITCH_STAGGER)
    found += eye_problems(v, where)
    return found


BOX = 1e-6  # mm: a bounding box's slack (build123d's boxes are within 1e-7 of a cylinder's ends)


def taper_face(t: string_path.Taper) -> Face:
    """A taper (model/'s eye, twist or standing wire) as an exact face in plan, in the plane y = 0 (model x and z): its
    two circles' outer arcs and the two lines tangent to both."""
    pts = t.outline(3)  # each arc's ends and middle

    def p(q: tuple[float, float]) -> Vector:
        return Vector(q[0], 0.0, q[1])

    a0, a1, a2, b0, b1, b2 = (p(q) for q in pts)
    edges = [Edge.make_three_point_arc(a0, a1, a2), Edge.make_line(a2, b0), Edge.make_three_point_arc(b0, b1, b2),
             Edge.make_line(b2, a0)]  # fmt: skip
    return Face(Wire(edges))


def eye_problems(v: dict[str, float], where: str) -> list[str]:
    """Each of middle C's ties (eye and twist), as exact faces in plan: at least EYE_CLEAR from every other
    string's eye, twist and standing wire (its neighbours' too), equal to model/'s gap (string_path.eye_clearances)
    within GAP; and inside the hitch plate's edge."""
    found = []
    ties = {s: [taper_face(t) for t in string_path.tie(v, s)] for s in range(-1, 4)}
    others = {s: [*ties[s], taper_face(string_path.standing(v, s))] for s in range(-1, 4)}
    model_gaps = string_path.eye_clearances(v)
    for k in range(3):
        got = min(mine.distance_to(f) for mine in ties[k] for s, fs in others.items() if s != k for f in fs)
        if got < string_path.EYE_CLEAR:
            found.append(f"{where}: string {k}'s tie stands {got:.4f} mm from its neighbours, under "
                         f"{string_path.EYE_CLEAR:g}")  # fmt: skip
        if abs(got - model_gaps[k]) > GAP:
            found.append(f"{where}: string {k}'s tie's gap measures {got:.9g}, model/ gives {model_gaps[k]:.9g}")
    if string_path.ties_inside(v) < 0:
        found.append(f"{where}: a tie runs off the hitch plate")
    return found


GAP = 1e-6  # mm: a tie's gap, measured on exact faces, against model/'s golden-section search


SLANTED = 2e-4  # mm: a string and the round it wraps aren't quite square to each other where the bank slants


def understring_felt_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 62A's solid at parameters v: valid, one closed solid, every face named; its span and band exact, its
    thickness square to its underside where that lies flat, its underside on the counter-bearing the bank's round
    and its top over it the round FELT bigger (cylinders, their axes the round's); where it covers the
    counter-bearing, the middle string's straight runs either side of its wrap touching it, the wire's radius from
    it and no nearer, and every string crossing the round over its band; and the agraffe clear of it."""
    where = f"part 62A (Understring felt), its solid{at}"
    i = felts.under_inputs(v)
    try:
        body = felts.under_solid(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = closed_problems(body, where)
    named = list(zip(own(body, lambda f: felts.under_feature(f, i)).faces, faces_of(body), strict=True))
    b = i.bank

    def faces(name: str) -> list[Face]:
        return [f for n, f in named if n == name]

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    for name, axis, want in (("front", "X", i.x0), ("rear", "X", i.x1), ("bass side", "Z", i.z0),
                             ("treble side", "Z", i.z1)):  # fmt: skip
        fs = faces(name)
        if len(fs) != 1:
            found.append(f"{where}: {len(fs)} faces named {name!r}, not 1")
            continue
        exact(f"its {name}", getattr(fs[0].center(), axis), want)
    tops = faces("top")
    for name, level in (("underside on the raised flat", b.top), ("underside on the low level", b.low)):
        for f in faces(name):
            exact(f"its {name}", f.center().Y, level)
    # Its level tops, each the thickness above the level beneath it (the raised flat's or the low level's).
    for t in (t for t in tops if t.geom_type == GeomType.PLANE and abs(t.normal_at(t.center()).Y) > 0.99):
        y = t.center().Y
        level = b.top if abs(y - b.top - i.thickness) < abs(y - b.low - i.thickness) else b.low
        exact(f"its thickness on the {'raised flat' if level == b.top else 'low level'}", y - level, i.thickness)
    round_ends = b.breaks()[:2]
    on_round = faces("underside on the counter-bearing")
    if (i.x0 < round_ends[1] and i.x1 > round_ends[0]) != (len(on_round) == 1):
        found.append(f"{where}: {len(on_round)} faces on the counter-bearing, where its span and the round's overlap")
    rounds = [t for t in tops if t.geom_type == GeomType.CYLINDER]
    over = [t for t in rounds if b.breaks(i.thickness)[1] + EXACT > t.center().X]
    fx, fy = b.fillet_centre
    fx = b.cx + (fx - b.cx) * math.hypot(1.0, i.slant)  # true square to the slant, so a hair farther along the string
    for what, fs, want, (ax, ay) in (
        ("its underside on the counter-bearing", on_round, b.radius, (b.cx, b.cy)),
        ("its top over the counter-bearing", over, b.radius + i.thickness, (b.cx, b.cy)),
        ("its underside on the bank's fillet", faces("underside on the bank's fillet"), b.fillet, (fx, fy)),
        ("its top over the bank's fillet", [t for t in rounds if t not in over], b.fillet - i.thickness, (fx, fy)),
    ):
        for f in fs:
            a = f.axis_of_rotation
            if a is None or f.radius is None:
                found.append(f"{where}: {what} isn't a cylinder")
                continue
            exact(f"{what}'s radius", f.radius, want)
            across, on = a.direction, a.position  # it slants with the bank; at middle C it's the round's own
            exact(f"{what}'s axis along the string", on.X - on.Z * across.X / across.Z, ax)
            exact(f"{what}'s axis's height", on.Y - on.Z * across.Y / across.Z, ay)
            exact(f"{what}'s axis's slant", across.X / across.Z, i.slant)
    if i.on_felt:
        g = string_path.geometry(v)
        wrap = string_path.bearing(v, g.T, g.A)
        for what, (p, q) in (("from the coil", (g.T, wrap.front)), ("to the agraffe", (wrap.rear, g.A))):
            run = Edge.make_line((p[0], p[1], 0.0), (q[0], q[1], 0.0))
            exact(f"the middle string's run {what}, from its top", run.distance_to(body), g.r, SLANTED)
        for k, (_, c, _, _) in enumerate(string_path.strings_3d(v)):
            if not i.z0 + g.r <= c[2] <= i.z1 - g.r:
                found.append(f"{where}: string {k} crosses the counter-bearing at z={c[2]:.3f}, off the felt's band")
    gap = body.distance_to(agraffe.solid(agraffe.inputs(v)))
    if gap < MIN_FELT_CLEAR:
        found.append(f"{where}: {gap:.3f} mm from the agraffe, under {MIN_FELT_CLEAR:g}")
    return found


def rear_felt_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 62B's solid at parameters v: valid, one closed solid, every face named once; its width and place along
    the middle string's rear line exact, its edges square to it, its ends its band's; woven over and under middle
    C's strings, string by string, each touching it and none cut into (its centre line the wire's radius from the
    strip, within WOVEN), the strip the right side of each and its wrap its thickness; the neighbours' strings,
    the bridge and every hitch pin (CAD solids) clear of it."""
    where = f"part 62B (Rear felt), its solid{at}"
    i = felts.rear_inputs(v)
    try:
        body = felts.rear_solid(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = closed_problems(body, where)
    named = list(zip(own(body, lambda f: felts.rear_feature(f, i)).faces, faces_of(body), strict=True))
    if sorted(n for n, _ in named) != sorted(felts.FACES_62B):
        found.append(f"{where}: its faces are named {sorted(n for n, _ in named)}, not each of FACES_62B once")
        return found
    face = dict(named)

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    t, c = i.axis, i.centre
    for name, sign in (("front", -1.0), ("rear", 1.0)):
        f = face[name]
        exact(f"its {name} edge along the middle string, from its middle", (f.center() - c).dot(t), sign * i.width / 2)
        exact(f"its {name} edge, square to the string (radians)", felts.angle(f.normal_at(f.center()), t), 0.0)
    for name, want in (("bass end", i.z0), ("treble end", i.z1)):
        f = face[name]
        exact(f"its {name}", f.center().Z, want)
        exact(f"its {name}, square across (radians)", felts.angle(f.normal_at(f.center()), Vector(0, 0, 1)), 0.0)
    for k, line in enumerate(i.strings):
        wire = Edge.make_line(line[0], line[1])
        exact(f"string {k}'s centre line from the strip (touching, not cut into)", wire.distance_to(body), i.r, WOVEN)
        side = 1.0 if felts.over(k) else -1.0
        mid = felts.on_line(line, i.x)
        if not body.is_inside(mid + i.up * side * (i.r + i.thickness / 2)):
            found.append(f"{where}: the strip doesn't run {'over' if side > 0 else 'under'} string {k}")
        # Its thickness, the wrap's inner face to its outer: square to the outer strings' slant it's thinner by
        # 1 - cos of the slant (both faces are rounds in the planes square to the middle string).
        cos = abs((Vector(*line[1]) - Vector(*line[0])).normalized().dot(t))
        thick = face[f"on string {k}"].distance_to(face[f"round string {k}"])
        exact(f"its wrap round string {k}, inner face to outer", thick, i.thickness, i.thickness * (1 - cos) + WOVEN)
    for s, line in (("the bass neighbour's", i.lines[0]), ("the treble neighbour's", i.lines[4])):
        gap = Edge.make_line(line[0], line[1]).distance_to(body) - i.r
        if gap < MIN_FELT_CLEAR:
            found.append(f"{where}: {gap:.3f} mm from {s} string, under {MIN_FELT_CLEAR:g}")
    for name, solid in neighbours(v):
        gap = body.distance_to(solid)
        if gap < MIN_FELT_CLEAR:
            found.append(f"{where}: {gap:.3f} mm from {name}, under {MIN_FELT_CLEAR:g}")
    # The ties (eye and twist) reach forward from each pin; the felt ends in front of them all.
    tie_front = min(t.b[0] - t.rb for t in (string_path.twist(v, k) for k in range(3)))
    gap = tie_front - body.bounding_box().max.X
    if gap < MIN_FELT_CLEAR:
        found.append(f"{where}: {gap:.3f} mm in front of the strings' twists, under {MIN_FELT_CLEAR:g}")
    return found


def neighbours(v: dict[str, float]) -> list[tuple[str, Solid]]:
    """The rear felt's neighbours: the hitch pins (77) and the bridge (80), CAD solids."""
    out: list[tuple[str, Solid]] = [
        (f"77 Hitch pin [{k}]", s) for k, s in enumerate(hitch_pin.solids(hitch_pin.inputs(v)))
    ]
    out.append((f"{bridge.BRIDGE} {bridge.BRIDGE_NAME}", bridge.bridge(bridge.inputs(v))))
    return out


def string_lines(v: dict[str, float]) -> list[list[Vector]]:
    """Each of middle C's strings' centre lines from its agraffe hole to its hitch pin (model/string_path.py):
    the speaking length to the front pin's line, round its bridge pins in plan (where it leaves the front pin
    and reaches the rear one), then behind the bridge, bass first."""
    pairs = zip(string_path.strings_3d(v), string_path.strings_behind(v), strict=True)
    return [[Vector(*p) for p in (*front[2:], *behind)] for front, behind in pairs]


def plane_height(p: Vector, o: Vector, n: Vector) -> float:
    """The height of the plane through o with normal n, under (or over) p."""
    return p.Y - (p - o).dot(n) / n.Y


def bridge_problems(v: dict[str, float], at: str) -> list[str]:
    """Parts 80 and 79 at parameters v: valid, closed, and their features as designed (frame-soundboard.md): each
    pin on its axis (both leans), its diameter, its top up and its end down; each hole on its pin's axis, its pin's
    diameter, its bottom past the pin's end and far enough above the bridge's base; the bridge's width, its line's
    angle to the strings and its height; each cell's facets, slopes and rounds, where its land ends
    and its place along the strings; the step walls, each straight, the rear row's BRIDGE_RIB to the treble of the
    front's, with wood beside the holes the side bearing loads; the ribs between them (width, top, ends); each pin
    clear of middle C's other strings; and the strings on the lands, clear of every notch and step wall."""
    where = f"parts 79 and 80 (the bridge){at}"
    i = bridge.inputs(v)
    try:
        body, pins = bridge.bridge(i), bridge.pin_bodies(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = closed_problems(body, f"{where}, the bridge")
    for k, b in enumerate(pins):
        found += closed_problems(b.solid, f"{where}, pin [{k}]")
    if found:
        return found

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    named = list(zip([bridge.feature(i, f) for f in faces_of(body)], faces_of(body), strict=True))

    def faces(name: str) -> list[Face]:
        out = [f for n, f in named if n == name]
        if not out:
            found.append(f"{where}: the bridge has no face {name!r}")
        return out

    def axis_of(f: Face) -> tuple[Vector, Vector]:
        a = f.axis_of_rotation
        assert a is not None
        return Vector(a.position), Vector(a.direction)

    def leans(d: Vector) -> tuple[float, float]:
        """An axis's two leans, seen in the section and square to the string (radians, up its length)."""
        d = d if d.Y > 0 else -d
        return math.atan2(d.X, d.Y), math.atan2(d.Z, d.Y)

    def off_axis(p: Vector, a: Vector, d: Vector) -> float:
        return ((p - a) - d * (p - a).dot(d)).length

    held = i.length - i.up
    below = Solid.make_box(400.0, 50.0, 400.0).moved(Location(Vector(i.middle - 200.0, i.top - 50.0, -200.0)))
    lines = string_lines(v)
    r = string_path.geometry(v).r
    for b, p in zip(pins, bridge.pin_order(i), strict=True):
        name = f"pin {p.k} {p.end}"
        d, c = bridge.vec(p.axis), bridge.vec(p.cap)
        sides = [f for f, n in zip(faces_of(b.solid), b.faces, strict=True) if n.startswith("side")]
        for f in sides:
            a, ad = axis_of(f)
            for got, want, what in zip(leans(ad), leans(d), ("in the section", "square to the string"), strict=True):
                exact(f"{name}'s lean {what} (radians)", got, want)
            exact(f"{name}'s axis off its contact point", off_axis(bridge.vec(p.at), a, ad), 0.0)
            exact(f"{name}'s diameter", 2 * (f.radius or 0.0), i.pin)
        ends = {n: f for f, n in zip(faces_of(b.solid), b.faces, strict=True) if n in ("top", "end")}
        exact(f"{name}'s top, up its axis from the bridge's top", (ends["top"].center() - c).dot(d), i.up)
        exact(f"{name}'s end, down its axis", (ends["end"].center() - c).dot(d), -held)
        for f in faces(f"pin hole {p.k} {p.end} bore"):
            a, ad = axis_of(f)
            exact(f"{name}'s hole's axis against the pin's (radians)", math.acos(min(1.0, abs(ad.dot(d)))), 0.0)
            exact(f"{name}'s hole's axis off the pin's", off_axis(c, a, ad), 0.0)
            exact(f"{name}'s hole's diameter", 2 * (f.radius or 0.0), i.pin)
        for f in faces(f"pin hole {p.k} {p.end} bottom"):
            exact(f"{name}'s hole's bottom, down its axis", (f.center() - c).dot(d), -(held + i.past))
            for u in faces("base"):
                if f.distance_to(u) < MIN_BELOW:
                    found.append(f"{where}: {name}'s hole's bottom is {f.distance_to(u):.3f} mm above the bridge's "
                                 f"base, under {MIN_BELOW:g}")  # fmt: skip
        inside = bridge.hole_tool(i, p).intersect(below).solids()[0]
        for side in ("front", "rear", "bass end", "treble end"):
            for f in faces(side):
                if inside.distance_to(f) < MIN_WOOD:
                    found.append(f"{where}: {name}'s hole stands {inside.distance_to(f):.3f} mm inside the bridge's "
                                 f"{side}, under {MIN_WOOD:g}")  # fmt: skip
        for k, line in enumerate(lines):
            if k != p.k:
                gap = b.solid.distance_to(Polyline(*line)) - r
                if gap < MIN_PIN_CLEAR:
                    found.append(f"{where}: {name} stands {gap:.3f} mm from string {k}, under {MIN_PIN_CLEAR:g}")
    # Each cell's roof along its strings, at both ends: the facet from the land's edge (middle C's at its row's pin
    # centres, each neighbour's its step along), its depth and angle, the slope's, and the round.
    t = i.round * math.tan(i.facet / 2)
    for place, cell in bridge.CELLS.items():
        for end in bridge.ROWS:
            what, x_c = f"{cell}'s {end} notch", bridge.corner(i, end, place)
            if place == 0:
                exact(f"{what}'s edge off its row's pin centres", x_c, i.land(end))
            exact(f"{what}'s place along the strings, against middle C's", x_c - bridge.corner(i, end, 0),
                  -place * i.share / math.tan(i.angle))  # fmt: skip
            for f in faces(f"{cell} {end} facet"):
                nf, o = f.normal_at(f.center()), f.center()
                exact(f"{what}'s facet to the land (radians)", math.acos(abs(nf.Y)), i.facet)
                exact(f"{what}'s facet at the land's edge", plane_height(Vector(x_c, 0, 0), o, nf), i.top)
                foot = x_c + (-1 if end == "front" else 1) * i.depth / math.tan(i.facet)
                for sl in faces(f"{cell} {end} slope"):
                    ns, os_ = sl.normal_at(sl.center()), sl.center()
                    exact(f"{what}'s slope to the land (radians)", math.acos(abs(ns.Y)), i.slope)
                    exact(f"{what}'s depth, where the facet meets the slope",
                          i.top - plane_height(Vector(foot, 0, 0), os_, ns), i.depth)  # fmt: skip
                    exact(f"{what}'s facet's foot", plane_height(Vector(foot, 0, 0), o, nf),
                          plane_height(Vector(foot, 0, 0), os_, ns))  # fmt: skip
            for f in faces(f"{cell} {end} edge round"):
                exact(f"{what}'s edge round", f.radius or 0.0, i.round, ROUND)
                a, _ = axis_of(f)
                exact(f"{what}'s edge round's axis, back from the edge", abs(a.X - x_c), t)
    # The step walls where the cells meet: on each side of middle C's cell the front row's and the rear row's, each
    # one straight face upright along the strings at its place across (no jog anywhere along it), the rear row's
    # BRIDGE_RIB to the treble of the front's. Wood beside the holes the side bearing loads: it pushes the front pins
    # to the treble and the rear ones to the bass, so it's the land's, out to the neighbours' notches beside it: from
    # the front treble pin's hole to the rear row's treble wall (the treble neighbour's rear notch lies beside the front
    # pins) and from the rear bass pin's to the front row's bass wall (the bass neighbour's front notch), down the
    # cell's top NOTCH_DEPTH, at least MIN_WOOD. Each rib between two pockets: its sides those two walls, their
    # stretch between the lands; the front row's wall running
    # from the front edge to the rib's rear end and the rear row's from the rib's front end to the rear edge (each to
    # its land's round's setback past it); its top at the land's height all along, open at its ends into the lands.
    slab = Solid.make_box(400.0, i.depth + 10.0, 400.0).moved(
        Location(Vector(i.middle - 200.0, i.top - i.depth, -200.0))
    )
    held_by = {"step wall, bass, front row": (0, "rear"), "step wall, treble, rear row": (len(lines) - 1, "front")}
    for wall, z in bridge.walls(i).items():
        walls = faces(wall)
        if len(walls) > 1:
            found.append(f"{where}: the {wall} is {len(walls)} faces, not one straight wall")
        for f in walls:
            nw = f.normal_at(f.center())
            exact(f"the {wall} along the strings (radians)", math.acos(min(1.0, abs(nw.Z))), 0.0)
            for k, p_ in enumerate(f.vertices()):
                exact(f"the {wall}'s corner {k} across", p_.Z, z)
        if wall in held_by and walls:
            pin = next(p for p in i.pins if (p.k, p.end) == held_by[wall])
            hole = bridge.hole_tool(i, pin).intersect(slab).solids()[0]
            gap = min(hole.distance_to(f) for f in walls)
            if gap < MIN_WOOD:
                found.append(f"{where}: pin {pin.k} {pin.end}'s hole stands {gap:.3f} mm from the {wall}, under "
                             f"{MIN_WOOD:g}")  # fmt: skip
    for rib, rb in bridge.ribs(i).items():
        side = rib.removeprefix("rib, ")
        front_row, rear_row = faces(f"step wall, {side}, front row"), faces(f"step wall, {side}, rear row")
        exact(f"the {rib}'s width", rb.treble - rb.bass, i.rib)
        for f in front_row:
            exact(f"the {rib}'s bass side, where it opens into the land behind",
                  max(p_.X for p_ in f.vertices()), rb.rear + t)  # fmt: skip
        for f in rear_row:
            exact(f"the {rib}'s treble side, where it opens into the land in front",
                  min(p_.X for p_ in f.vertices()), rb.front - t)  # fmt: skip
        for x in (rb.front - t, (rb.front + rb.rear) / 2, rb.rear + t):
            probe = Solid.make_box(0.2, 10.0, i.rib - 0.2).moved(Location(Vector(x - 0.1, i.top - 9.0, rb.bass + 0.1)))
            tops = [c.bounding_box().max.Y for c in body.intersect(probe).solids()]
            if not tops:
                found.append(f"{where}: no wood where the {rib} should stand, at x = {x:.3f}")
            else:
                exact(f"the {rib}'s top at x = {x:.3f}, against the lands", max(tops), i.top, 1e-4)
    # The strings: on the lands and nowhere else. Each may touch the bridge (its centre line the wire's radius from
    # it) but never cut in, and stands clear of every facet, slope, step wall and rib; it leaves the land where the
    # edge round begins, so the round's own edge is the nearest it comes.
    notch_faces = [(nm, f) for nm, f in named if any(w in nm for w in (" facet", " slope", "step wall"))]
    rounds = [f for nm, f in named if nm.endswith("edge round")]
    for k, line in enumerate(lines):
        pl = Polyline(*line)
        gap = body.distance_to(pl) - r
        if gap < -EXACT:
            found.append(f"{where}: string {k} cuts {-gap:.4f} mm into the bridge")
        near, nm = min((f.distance_to(pl) - r, nm) for nm, f in notch_faces)
        if near < MIN_NOTCH_CLEAR:
            found.append(f"{where}: string {k} stands {near:.4f} mm from the {nm}, under {MIN_NOTCH_CLEAR:g}")
        if rounds and min(f.distance_to(pl) for f in rounds) - r < -EXACT:
            found.append(f"{where}: string {k} cuts into a land's edge round")

    # The bridge's size: its width square to its line, its line BRIDGE_ANGLE to the strings, its height.
    en = bridge.edge_normal(i)
    front, rear, base = faces("front"), faces("rear"), faces("base")
    if front and rear:
        exact("the bridge's width, square to its line", (rear[0].center() - front[0].center()).dot(en),
              v["bridgeWidth"])  # fmt: skip
        for f in (*front, *rear):
            nf = f.normal_at(f.center())
            exact("the bridge's line to the strings (radians)", math.acos(min(1.0, abs(nf.Z))), i.angle)
    if base:
        g = string_path.geometry(v)
        xc = (g.F[0] + g.R[0]) / 2
        o, n = base[0].center(), base[0].normal_at(base[0].center())
        under_middle = o.Y - (xc - o.X) * n.X / n.Y
        exact("the bridge, high over the soundboard at its middle", i.top - under_middle, v["bridgeHeight"])
    return found


@cache
def supports(
    fit: bridge.Inputs, holes: agraffe.Inputs, pins: hitch_pin.Inputs, under: felts.UnderInputs, rear: felts.RearInputs,
    tuning: tuning_pin.Inputs,
) -> list[tuple[str, str, Solid]]:  # fmt: skip
    """What the strings touch: each solid with its part's number and its name. Kept, as most of the parameters'
    ends change only some of them."""
    return [
        *(("79", f"pin {p.k} {p.end}", b.solid) for p, b in zip(bridge.pin_order(fit), bridge.pin_bodies(fit),
                                                                 strict=True)),
        (bridge.BRIDGE, "the bridge", bridge.bridge(fit)),
        (agraffe.NUMBER, "the agraffe", agraffe.solid(holes)),
        *((hitch_pin.NUMBER, f"hitch pin {k}", s) for k, s in enumerate(hitch_pin.solids(pins))),
        *((tuning_pin.NUMBER, f"tuning pin {k}", b.solid) for k, b in enumerate(tuning_pin.bodies(tuning))),
        (felts.UNDER_NUMBER, "the understring felt", felts.under_solid(under)),
        (felts.REAR_NUMBER, "the rear felt", felts.rear_solid(rear)),
    ]  # fmt: skip


Supports = tuple[
    bridge.Inputs, agraffe.Inputs, hitch_pin.Inputs, felts.UnderInputs, felts.RearInputs, tuning_pin.Inputs
]


def support_inputs(v: dict[str, float]) -> Supports:
    return (bridge.inputs(v), agraffe.inputs(v), hitch_pin.inputs(v), felts.under_inputs(v), felts.rear_inputs(v),
            tuning_pin.inputs(v))  # fmt: skip


def string_key(v: dict[str, float]) -> Hashable:
    """The strings' inputs and their supports': what changes their measures."""
    return string.inputs(v), *support_inputs(v)


def own_clearance(path: wire_path.WirePath, wire: float) -> float:
    """The least gap (mm) between two lengths of one string that pass each other (its coil's turns, its eye's sides, its
    twist round the standing wire): its centre line in points SELF_STEP apart, those nearer than two and a half
    diameters along the wire left out. At most 2e-4 mm over the true gap, as the nearest points may miss the nearest
    places by half a step."""
    looped = ("becket", "becket bend", "coil", "inside the twist", "onto the plate", "eye", "twist")
    ends = [s for s in path.segments if s.name in looped]
    ends += path.named("to the counter-bearing")[:1]
    points, places = [], []
    for s in ends:
        n = math.ceil(min(s.length, 10.0) / SELF_STEP)  # the run leaving the coil: only its start passes the coil
        before = sum(q.length for q in path.segments[: path.segments.index(s)])
        for j in range(n):
            t = j * SELF_STEP / s.length
            if t < 1:
                points.append(s.at(t))
                places.append(before + t * s.length)
    p, at = np.array(points), np.array(places)
    least = math.inf
    for j in range(len(p)):
        far = at > at[j] + 2.5 * wire
        if far.any():
            least = min(least, float(np.sqrt(((p[far] - p[j]) ** 2).sum(axis=1).min())))
    return least - wire


def tie_outside(path: wire_path.WirePath, tie: tuple[string_path.Taper, ...], r: float) -> float:
    """How far (mm) a string's eye and twist reach, in plan, outside model/'s footprint for them, whose clearances to
    every other tie, the neighbour notes' too, eye_problems measures (0 or less: inside)."""
    worst = -math.inf
    for s in path.segments:
        if s.name not in ("onto the plate", "eye", "twist"):
            continue
        for x, _, z in (s.at(j / 40) for j in range(41)):

            def off(f: string_path.Taper, x: float = x, z: float = z) -> float:
                return string_path.golden(lambda t: math.dist((x, z), f.at(t)[:2]) - f.at(t)[2])

            worst = max(worst, min(off(f) for f in tie) + r)
    return worst


def string_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 62's three solids at parameters v: each valid and closed, its faces named, its path smooth and the wire
    round it exact (each run's cylinder and each bend's torus the wire's radius, each bend its path's); its bends no
    further than BEND_OFF from the straight lines' corners in model/ (strings_3d and strings_behind); its end in its
    tuning pin's eye, clear of its walls, its coil on the pin, and its eye and twist on the plate; touching each thing
    it bears on (its two pins, the bridge, its agraffe hole, both felts, its hitch and tuning pins) and nothing else,
    clear of the bridge's notches and step walls, of the other strings and pins, and of itself."""
    where = f"part 62 (String), its solid{at}"
    try:
        i = string.inputs(v)
        solids = string.solids(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found: list[str] = []
    near = supports(*support_inputs(v))
    wire, g = v["wireDiameter"], string_path.geometry(v)
    fit = bridge.inputs(v)
    notches = [(n, f) for f in faces_of(next(s for part, _, s in near if part == bridge.BRIDGE))
               if any(w in (n := bridge.feature(fit, f)) for w in (" facet", " slope", "step wall"))]  # fmt: skip

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    def clear(what: str, gap: float, least: float) -> None:
        if gap < least:
            found.append(f"{where}: {what} is {gap:.4f} mm, under {least:g}")

    for k, (body, path) in enumerate(zip(solids, i.paths, strict=True)):
        me = f"string {k}"
        found += closed_problems(body, f"{where}, {me}")
        step, kink = wire_path.joints(path.segments)
        exact(f"{me}'s worst step between segments", step, 0.0)
        exact(f"{me}'s worst kink between segments (radians)", kink, 0.0)
        faces = [(string.feature(f, path), f) for f in faces_of(body)]
        want = sorted([*(s.name for s in path.segments), "becket end", "twist end"])
        if sorted(n for n, _ in faces) != want:
            found.append(f"{where}, {me}: its faces are {sorted(n for n, _ in faces)}, not {want}")
        for name, f in faces:
            if f.geom_type == GeomType.PLANE:
                continue
            s = string.segment_of(f, path)
            round_wire = 2 * math.pi * i.r * s.length
            exact(f"{me}'s {name}'s area", f.area, round_wire, 1e-5 * round_wire)
            if isinstance(s, wire_path.Wind):
                line = string.edge(s)
                for u, w in ((u / 12 + 0.04, w / 5) for u in range(12) for w in range(5)):
                    exact(f"{me}'s {name}'s wire's radius", line.distance_to(f.position_at(u, w)), i.r, SWEPT)
            if isinstance(s, wire_path.Run):
                exact(f"{me}'s {name}'s radius", f.radius or 0.0, i.r)
            elif isinstance(s, wire_path.Bend):
                torus = BRepAdaptor_Surface(f.wrapped).Torus()
                exact(f"{me}'s {name}'s wire's radius", torus.MinorRadius(), i.r)
                exact(f"{me}'s {name}'s own radius", torus.MajorRadius(), s.radius)
        # Its place: the model's straight lines, but for its bends.
        lines = (*string_path.strings_3d(v)[k][1:], string_path.strings_behind(v)[k][2])
        spine = string.spine(path.segments)
        for name, p in zip(("counter-bearing", "agraffe", "front pin", "rear pin"), lines, strict=True):
            off = spine.distance_to(Vector(*p))
            if off > BEND_OFF:
                found.append(f"{where}: {me} passes {off:.4f} mm from model/'s point at the {name}, over {BEND_OFF:g}")
        # Its coil and its end on and in its tuning pin; its tie on the plate (not yet CAD).
        coil = path.named("coil")[0]
        assert isinstance(coil, wire_path.Wind)
        o, a = Vector(*coil.origin), Vector(*coil.axis)
        axis = Edge.make_line(o - a * 20.0, o + a * 20.0)
        for name, f in faces:
            if name == "coil":
                exact(f"{me}'s coil, from its tuning pin's axis", f.distance_to(axis),
                      string_path.TUNING_PIN / 2 + wire_path.WRAP_GAP, SWEPT)  # fmt: skip
        pin = next(s for part, name, s in near if name == f"tuning pin {k}")
        for name, f in faces:
            if name.startswith("becket"):
                gap = overlaps.shapes_apart(f.wrapped, pin.wrapped, 2 * MIN_BECKET_CLEAR)
                clear(f"{me}'s {name}'s gap to its tuning pin's eye", gap, MIN_BECKET_CLEAR)
        tie = [f for name, f in faces if name in ("eye", "twist", "onto the plate", "inside the twist")]
        low = min(f.bounding_box().min.Y for f in tie)
        exact(f"{me}'s eye and twist's lowest point, over the plate", low - g.plate_hitch, 0.0, SWEPT)
        clear(f"{me}'s gap to itself (its coil, eye and twist)", own_clearance(path, wire), MIN_SELF_CLEAR)
        out = tie_outside(path, string_path.tie(v, k), i.r)
        if out > wire_path.WRAP_GAP + SWEPT:
            found.append(f"{where}: {me}'s eye and twist reach {out:.4f} mm outside their footprint (string_path.tie)")
        # What it touches, and what it doesn't.
        for part, name, other in near:
            if part in ("64", "77", "79") and name not in (f"pin {k} front", f"pin {k} rear", f"hitch pin {k}",
                                                           f"tuning pin {k}"):  # fmt: skip
                clear(f"{me}'s gap to {name}", overlaps.distance(body, other, MIN_PIN_CLEAR), MIN_PIN_CLEAR)
                continue
            if part == felts.UNDER_NUMBER and not felts.under_inputs(v).on_felt:
                continue
            join = join_of("62", part)
            assert join is not None
            reach, depth = FIT[join.kind]
            m = overlaps.measure(body, other)
            if m.distance > reach or m.depth > depth:
                found.append(
                    f"{where}: {me} and {name} don't just touch: {m.distance:.4f} mm apart, {m.depth:.4f} deep"
                )
        for name, f in notches:
            clear(
                f"{me}'s gap to the bridge's {name}",
                overlaps.shapes_apart(body.wrapped, f.wrapped, MIN_STRING_NOTCH),
                MIN_STRING_NOTCH,
            )
        for j in range(k):
            clear(f"{me}'s gap to string {j}", overlaps.distance(body, solids[j], MIN_STRINGS_APART), MIN_STRINGS_APART)
    return found


def head_solid(rig: action.Rig, swing: float) -> Solid:
    """The hammer's head (part 48), swung down by swing, in the keyboard anchor's frame as drawn: where the backcheck,
    built there, meets it."""
    i = hammer.inputs(dict(rig.v))
    turned = action.body_moves(rig, action.Pose(0.0, 0.0, 0.0, 0.0, 0.0, swing))["hammer"]
    return placed(hammer.head(i), then(hammer.place(i), then(moves_trsf(turned), shift(dy=rig.rel))))


def backcheck_key(v: dict[str, float]) -> Hashable:
    """What the backcheck and its measures follow from: the hammer's place, turn and shape, and how high the plate
    stands over the keys (the action is solved from these; solving it for every parameter's ends would take half a
    minute in each process)."""
    g, moved = string_path.geometry(v), section.anchor_offsets({a.key: v.get(a.key, a.value) for a in section.ANCHORS})
    return (g.pivot, g.swing, g.slope, g.A, g.r, string_path.hammer_core(v), v["strikePoint"], v["hammerDistance"],
            v["shankThickness"], round(moved["plate"] - moved["keyboard"], 9))  # fmt: skip


def backcheck_problems(v: dict[str, float], at: str) -> list[str]:
    """Parts 22 and 23's solids at parameters v: the leather, the cushion, the block and the wire each valid and closed,
    their faces named once, touching one another and never overlapping. The leather one even thickness up the catching
    face, round the top and down the back, its round and the one under it on one axis; the cushion's thickness at both
    ends and its blunt lower end; the block's depth behind the face, its front sloping back behind the cushion. The
    wire straight, its diameter along every piece, its ends' depth in the key and the block, its hole, and the wood left
    round it in both (in the key, up to KEY_REACHES). The catching face's plane
    BACKCHECK_CLEAR from the hammer's tail at let-off, and the leather itself action.let_off_gap(); in check
    (action.caught) and not before, the tail touching the flat face, clear of its ends and over the cushion. Through the
    key's stroke, the wire at least BACKCHECK_UNDER from the head and the leather clear of it. All of it within one
    note's share, so clear of the neighbouring notes'."""
    where = f"parts 22 and 23 (Backcheck and its wire){at}"
    try:
        i = backcheck.inputs(v)
        solids = {
            "leather": backcheck.leather(i),
            "cushion": backcheck.cushion(i),
            "block": backcheck.block(i),
            "wire": backcheck.wire(i),
        }
    except ValueError as e:
        return [f"{where}: {e}"]
    found = [p for name, s in solids.items() for p in closed_problems(s, f"{where}, the {name}")]

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    def least(what: str, got: float, want: float) -> None:
        if got < want - EXACT:
            found.append(f"{where}: {what} is {got:.4f} mm, under {want:g}")

    feature = {"leather": backcheck.leather_feature, "cushion": backcheck.cushion_feature,
               "block": backcheck.block_feature, "wire": backcheck.wire_feature}  # fmt: skip
    sides = {"bass side", "treble side"}
    want = {"leather": sides | {"catching face", "top round", "back", "back end", "inside back", "inside round",
                                "inside face", "bottom"},
            "cushion": sides | {"front", "top round", "rear", "lower end"},
            "block": sides | {"front", "step", "slope", "top round", "back", "bottom", "wire hole", "wire hole end"},
            "wire": {"end in the key", *(s.name for s in i.path), "end in the block"}}  # fmt: skip
    faces: dict[str, dict[str, Face]] = {}
    for name, body in solids.items():
        named = [(feature[name](f, i), f) for f in faces_of(body)]
        faces[name] = dict(named)
        if sorted(n for n, _ in named) != sorted(want[name]):
            return [*found, f"{where}: the {name}'s faces are {[n for n, _ in named]}"]

    leather, cushion, block, wire = faces["leather"], faces["cushion"], faces["block"], faces["wire"]
    catching = leather["catching face"]
    n = catching.normal_at(catching.center())
    up = -leather["bottom"].normal_at(leather["bottom"].center())  # up the face

    def back_of(p: Vector) -> float:
        """How far a point lies behind the catching face."""
        return float((catching.center() - p).dot(n))

    def behind(f: Face) -> float:
        """How far a face lies behind the catching face, which it must be parallel to."""
        if abs(abs(f.normal_at(f.center()).dot(n)) - 1) > EXACT:
            found.append(f"{where}: a face isn't parallel to the catching face")
        return back_of(f.center())

    skin, thick, width = action.BACKCHECK_LEATHER, action.BACKCHECK_THICK, i.band[1] - i.band[0]
    exact("the leather's thickness on the face", behind(leather["inside face"]), skin)
    exact("the cushion's front behind the catching face", behind(cushion["front"]), skin)
    exact("the block's front behind the catching face", behind(block["front"]), skin)
    exact("the block's back behind the catching face", behind(block["back"]), thick)
    exact("the leather's inside down the back, behind the catching face", behind(leather["inside back"]), thick)
    exact("the leather's outside down the back, behind the catching face", behind(leather["back"]), thick + skin)
    exact("the leather's length down the back", leather["back"].area / width, action.BACKCHECK_WRAP)
    # The rounds, all on one axis, the leather's inside the cushion's and the wood's.
    tail0 = Vector(*action.backcheck(section.posed_rig(v)[0]).tail, 0.0)  # its level the key at rest
    radius, above = action.backcheck_round()
    for name, f, want_r in (("leather's outside", leather["top round"], radius),
                            ("leather's inside", leather["inside round"], radius - skin),
                            ("cushion's", cushion["top round"], radius - skin),
                            ("block's", block["top round"], radius - skin)):  # fmt: skip
        axis = f.axis_of_rotation
        assert axis is not None
        exact(f"the {name} round's radius", agraffe.radius(f), want_r)
        exact(f"the {name} round's axis behind the catching face", back_of(axis.position), radius)
        exact(f"the {name} round's axis up from the tail's level at let-off", (axis.position - tail0).dot(up), above)
    exact("the catching face's length", catching.area / width, above + action.BACKCHECK_BELOW)
    # The cushion: its lower end square to the face, its rear on the block's slope.
    low, slope = cushion["lower end"], cushion["rear"]
    exact("the cushion's lower end, square to the face", abs(low.normal_at(low.center()).dot(up)), 1.0)
    exact("the cushion's thickness at its lower end", low.area / width, action.BACKCHECK_FELT_LOW)
    exact("the cushion's lower end down from the tail's level", (tail0 - low.center()).dot(up),
          action.BACKCHECK_FELT_DOWN)  # fmt: skip
    m, on = slope.normal_at(slope.center()), slope.center()
    at_round = tail0 + up * above
    at_round += n * back_of(at_round)  # moved onto the catching face's plane
    exact("the cushion's thickness where the round begins", (on - at_round).dot(m) / -n.dot(m) - skin,
          action.BACKCHECK_FELT_HIGH)  # fmt: skip
    pairs = [("leather", "cushion"), ("leather", "block"), ("cushion", "block")]
    for a, b in pairs:
        exact(f"the {a} from the {b}", solids[a].distance_to(solids[b]), 0.0)
        exact(f"the {a}'s overlap with the {b} (mm³)", sum(s.volume for s in solids[a].intersect(solids[b]) or []), 0.0)
    exact("the block's slope from the cushion's rear, their areas", block["slope"].area - slope.area, 0.0, SAME * 100)

    r = action.BACKCHECK_WIRE / 2
    for s in i.path:
        exact(f"the wire's radius along {s.name!r}", agraffe.radius(wire[s.name]), r)
    step, kink = wire_path.joints(i.path)
    exact("the wire's path's steps", step, 0.0)
    exact("the wire's path's kinks (radians), as it's straight", kink, 0.0, 1e-5)
    sunk, out = wire["end in the key"].center(), Vector(*i.path[1].at(0))
    exact("the wire's foot from the key's top", action.key_top(out.X) - out.Y, 0.0)
    exact("the wire's depth in the key, along it", (out - sunk).length, action.BACKCHECK_IN_KEY)
    if v["strikePoint"] <= KEY_REACHES:  # further back than that the wire's foot runs off the key's tail (#434)
        rim = wire["end in the key"].edges()[0].positions([k / 72 for k in range(72)])
        least("the wood under the wire in the key", min(p.Y - keys.underside(p.X) for p in rim), MIN_UNDER_WIRE)
        across = r / math.sin(math.atan2(out.Y - sunk.Y, out.X - sunk.X))
        least("the wood behind the wire in the key", keys.TAIL - out.X - across, MIN_BEHIND_WIRE)
    end = wire["end in the block"].center()
    bottom = block["bottom"]
    exact("the wire's depth in the block", (end - bottom.center()).dot(-bottom.normal_at(bottom.center())),
          action.BACKCHECK_IN_BLOCK)  # fmt: skip
    exact("the wire hole's radius", agraffe.radius(block["wire hole"]), r)
    exact("the wire hole's end from the wire's", (block["wire hole end"].center() - end).length, 0.0)
    exact("the wire's end behind the catching face", back_of(end), action.BACKCHECK_LINE)
    exact("the wire's lean beyond the block's (degrees)", math.degrees(math.asin((end - out).normalized().dot(-n))),
          action.BACKCHECK_TILT)  # fmt: skip
    bore = block["wire hole"]
    for side in ("slope", "back"):
        least(f"the wood between the wire and the block's {side}", bore.distance_to(block[side]), MIN_BY_WIRE)

    for name, body in solids.items():
        box = body.bounding_box()
        if max(i.band[0] - box.min.Z, box.max.Z - i.band[1]) > BOX:
            found.append(f"{where}: the {name} reaches out of its note's share")

    # Against the hammer head, the key pressed through its stroke: the backcheck moved with the key.
    rig = section.posed_rig(v)[0]
    trip = rig.escape

    def pressed(p: action.Pose, name: str) -> Solid:
        return placed(solids[name], moves_trsf(mechanism.body_moves(rig, p)["key"]))

    let_off = action.pose_with(rig, trip - 1e-6, False)
    there = pressed(let_off, "leather")
    head = head_solid(rig, let_off.swing)
    face = next(g for f, g in zip(faces_of(solids["leather"]), faces_of(there), strict=True)
                if backcheck.leather_feature(f, i) == "catching face")  # fmt: skip
    tail = Vector(*action.head_tail(rig, let_off.swing)[-1], 0.0)
    exact("the catching face's plane from the hammer's tail at let-off",
          float((tail - face.center()).dot(face.normal_at(face.center()))), action.BACKCHECK_CLEAR,
          LET_OFF)  # fmt: skip
    exact("the leather from the hammer's tail at let-off", there.distance_to(tail), action.let_off_gap(), LET_OFF)
    # The head's flats either side of the tail may come a hair nearer the round than the tail itself.
    least("the leather from the hammer head at let-off", head.distance_to(there), action.let_off_gap() - 0.01)
    # In check: the tail on the catching face, clear of its ends, and off it until the hammer has fallen that far.
    check = action.caught(rig)
    head, cover_there = head_solid(rig, check.swing), pressed(check, "leather")
    exact("the hammer's tail in check from the catching face", head.distance_to(cover_there), 0.0, LET_OFF)
    common = head.intersect(cover_there)
    exact("the hammer's tail in check, its overlap with the leather (mm³)", sum(s.volume for s in common or []), 0.0,
          IN_CHECK)  # fmt: skip
    turned = moves_trsf(mechanism.body_moves(rig, check)["key"])
    tail = Vector(*action.head_tail(rig, check.swing)[-1], 0.0)
    for side in ("top round", "bottom"):
        edge = min(leather[side].edges(), key=lambda e: catching.distance_to(e.center()))
        there = edge.center().to_pnt().Transformed(turned)
        least(f"the tail in check from the catching face's {side} edge",
              math.dist((there.X(), there.Y()), (tail.X, tail.Y)), MIN_ON_FACE)  # fmt: skip
    lands = (tail0 - tail.transform(Matrix(turned.Inverted()))).dot(up)
    least("the cushion below where the tail lands", action.BACKCHECK_FELT_DOWN - lands, MIN_UNDER_TAIL)
    early = action.swing_at_gap(rig, action.BACKCHECK_CATCH - 1.0)
    least("the tail from the catching face with the hammer 1 mm above check",
          head_solid(rig, early).distance_to(cover_there), LET_OFF)  # fmt: skip
    for depth in sorted({0.0, *poses.STROKE, trip - 0.01, trip + 0.01}):
        p = action.pose(rig, depth)
        head = head_solid(rig, p.swing)
        least(f"the wire from the hammer head, the key at {depth:.2f} mm,", head.distance_to(pressed(p, "wire")),
              action.BACKCHECK_UNDER)  # fmt: skip
        # The leather covers the front and the top, so what's behind it is further.
        least(f"the leather from the hammer head, the key at {depth:.2f} mm,",
              head.distance_to(pressed(p, "leather")), MIN_HEAD_CLEAR)  # fmt: skip
    return found


def hammer_problems(v: dict[str, float], at: str) -> list[str]:
    """The moving hammer's parts (46 to 48B) at parameters v: each solid valid and closed, and what cad/hammer_check.py
    measures."""
    where = f"parts 46-48B (the hammer), their solids{at}"
    try:
        built = hammer_check.build(v)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = [p for name, body in built.solids() for p in closed_problems(body.solid, f"{where}, {name}")]
    return found + [f"{where}: {p}" for p in hammer_check.problems(v, built)]


def hinge_problems(v: dict[str, float], at: str) -> list[str]:
    """What the hammer hangs from (parts 43, 44, 44A, 44B and 45) at values v: each solid valid and closed, and what
    cad/hinge_check.py measures."""
    where = f"the hammer's hinge (parts 43 to 45), its solids{at}"
    try:
        built = hinge_check.build(v)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = [p for name, body in built.solids() for p in closed_problems(body.solid, f"{where}, {name}")]
    return found + [f"{where}: {p}" for p in hinge_check.problems(v, built)]


def plate_problems(v: dict[str, float], at: str) -> list[str]:
    """The plate (part 73) at values v: its solid valid and closed, every edge rounded that should be, and what
    cad/plate_check.py measures."""
    where = f"the plate (part 73), its solid{at}"
    i = plate.inputs(v)
    try:
        whole, sharp = plate.casting(i)
        body = own(plate.drilled(i, whole), lambda f: plate_faces.feature(f, i))
    except ValueError as e:
        return [f"{where}: {e}"]
    found = sharp + plate_check.problems(v, body)
    return closed_problems(body.solid, where) + [f"{where}: {p}" for p in found]


def pinblock_problems(v: dict[str, float], at: str) -> list[str]:
    """Middle C's tuning pins (part 64) and the pinblock (71) at values v: each solid valid and closed, and what
    cad/pinblock_check.py measures."""
    where = f"parts 64 and 71 (the tuning pins and the pinblock), their solids{at}"
    try:
        built = pinblock_check.build(v)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = [p for name, body in built.solids() for p in closed_problems(body.solid, f"{where}, {name}")]
    return found + [f"{where}: {p}" for p in pinblock_check.problems(v, built)]


def settings(inputs: Callable[[dict[str, float]], Hashable]) -> list[tuple[str, dict[str, float]]]:
    """The defaults, then each parameter's ends, and each anchor's, that change a part's inputs (once each)."""
    d = string_path.defaults()
    out = [("", d)]
    seen = {inputs(d)}
    ends = [(p.key, p.lo, p.hi) for p in string_path.PARAMS] + [(a.key, a.lo, a.hi) for a in section.ANCHORS]
    for key, lo, hi in ends:
        for val in (lo, hi):
            v = d | {key: val}
            try:
                i = inputs(v)
            except ValueError:
                continue  # the string path itself fails there; model/validate.py says so
            if i not in seen:
                seen.add(i)
                out.append((f" (with {key}={val:g})", v))
    return out


def rear_key(v: dict[str, float]) -> Hashable:
    """The rear felt's inputs and its neighbours': what changes its measures."""
    return felts.rear_inputs(v), bridge.inputs(v), hitch_pin.inputs(v)


# Each part's measures, and what decides which parameters' ends it's measured at.
MEASURES: list[tuple[str, Callable[[dict[str, float]], Hashable], Callable[[dict[str, float], str], list[str]]]] = [
    ("22 and 23", backcheck_key, backcheck_problems),
    ("62", string_key, string_problems),
    ("62A", felts.under_inputs, understring_felt_problems),
    ("62B", rear_key, rear_felt_problems),
    ("63", agraffe.inputs, agraffe_problems),
    ("73", plate.inputs, plate_problems),
    ("77", hitch_pin.inputs, hitch_pin_problems),
    ("79 and 80", bridge.inputs, bridge_problems),
    ("46 to 48B", hammer_check.key, hammer_problems),
    ("43 to 45", hinge_check.key, hinge_problems),
    ("64 and 71", pinblock_check.key, pinblock_problems),
]


WORKERS = 6  # processes the settings are measured in, at the most (about 300 MB each), and half the computer's cores


@cache
def settings_of(m: int) -> list[tuple[str, dict[str, float]]]:
    """The settings MEASURES' entry m is measured at."""
    return settings(MEASURES[m][1])


def measured(job: tuple[int, int, int]) -> list[tuple[int, int, list[str]]]:
    """One share of the measures: MEASURES' entry m at its settings from `start`, every `step`-th."""
    m, start, step = job
    return [(m, n, MEASURES[m][2](v, at)) for n, (at, v) in list(enumerate(settings_of(m)))[start::step]]


def problems(workers: int | None = None) -> list[str]:
    """Every part's problems, in the parts' and the settings' order. The settings are shared out among processes, as
    no setting's measures need another's (`workers` 1: all in this one)."""
    workers = workers or max(1, min(WORKERS, (os.cpu_count() or 2) // 2))
    shares = 2 * workers  # more shares than workers, so none waits long on the last
    jobs = [(m, k, shares) for m in range(len(MEASURES)) for k in range(shares)]
    parts = [*artifacts.PARTS, *artifacts.TEST_PARTS]
    for part in parts:
        if part.prepare:  # once, before the processes would each make their own
            part.prepare(section.defaults())
    if workers == 1:
        found = [p for part in parts for p in part_problems(part)]
        done = [r for job in jobs for r in measured(job)]
    else:
        with ProcessPoolExecutor(workers) as pool:
            results = pool.map(measured, jobs)
            found = [p for part in parts for p in part_problems(part)]
            done = [r for rs in results for r in rs]
    return found + [p for _, _, there in sorted(done, key=lambda r: r[:2]) for p in there]


def main() -> None:
    start = time.perf_counter()
    found = problems()
    for p in found:
        print(p)
    counts = ", ".join(f"{len(settings_of(m))} of part {number}" for m, (number, _, _) in enumerate(MEASURES))
    parts = [*artifacts.PARTS, *artifacts.TEST_PARTS]
    counted = ", ".join(f"{p.number} ({p.solids})" for p in parts)
    print(f"CAD: parts {counted} built, their solids counted and checked; settings measured: {counts}; "
          f"in {time.perf_counter() - start:.1f} s")  # fmt: skip
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
