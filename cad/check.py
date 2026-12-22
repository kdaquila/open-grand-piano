"""The CAD parts' checks, run by `uv run piano check` (as `python -m cad.check`): every part, the test-only ones
too, builds as many solids as it says, each valid, closed, every face named, listed bass first, and each copy
the same shape as the others of its shape; and each part's solids measure their design, at the defaults and
at the ends of every parameter that changes them. Their exported
files aren't committed, so they aren't checked here; cad/artifacts.py re-exports them when stale."""

import sys
import time
from collections import defaultdict
from collections.abc import Callable, Hashable

from build123d import Edge, Face, GeomType, Solid, Vector, Wire
from OCP.BRep import BRep_Tool

from cad import agraffe, artifacts, felts, hitch_pin
from cad.solids import Body, faces_of, own, unplaced
from model import placement, string_path
from model.joins import CONTACT_DEPTH
from model.shapes import Poly, Rect

EXACT = 1e-6  # mm, or radians: an exact feature against its design value
ROUND = 1e-4  # mm: a fillet's radius (OpenCascade's rolling ball is a B-spline, within about 5e-6 of it)
TOUCH = 0.01  # mm: a wire this close to its bore bears on it (design)
MIN_WALL = 1.0  # mm: the outer holes' walls to the body's side, at the least (design)
WOVEN = 1e-5  # mm: the rear felt is lofted through three exact sections: on its wires within 1e-7 mm
MIN_FELT_CLEAR = 0.5  # mm: the understring felt to the agraffe, the rear felt to the cap and hitch pins (design)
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
        built = part.build()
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
    within GAP; and inside the hitch-pin rail."""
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
    if min(string_path.eye_on_rail(v)) < 0:
        found.append(f"{where}: a tie runs off the hitch-pin rail")
    return found


GAP = 1e-6  # mm: a tie's gap, measured on exact faces, against model/'s golden-section search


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
            exact(f"{what}'s axis along the string", a.position.X, ax)
            exact(f"{what}'s axis's height", a.position.Y, ay)
    if i.on_felt:
        g = string_path.geometry(v)
        wrap = string_path.bearing(v, g.T, g.A)
        for what, (p, q) in (("from the coil", (g.T, wrap.front)), ("to the agraffe", (wrap.rear, g.A))):
            run = Edge.make_line((p[0], p[1], 0.0), (q[0], q[1], 0.0))
            exact(f"the middle string's run {what}, from its top", run.distance_to(body), g.r)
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
    the bridge's cap and every hitch pin (as model/ draws them, until they're CAD) clear of it."""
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
    # The ties (eye and twist, not yet CAD: #411) reach forward from each pin; the felt ends in front of them all.
    tie_front = min(t.b[0] - t.rb for t in (string_path.twist(v, k) for k in range(3)))
    gap = tie_front - body.bounding_box().max.X
    if gap < MIN_FELT_CLEAR:
        found.append(f"{where}: {gap:.3f} mm in front of the strings' twists, under {MIN_FELT_CLEAR:g}")
    return found


def neighbours(v: dict[str, float]) -> list[tuple[str, Solid]]:
    """The rear felt's neighbours: the hitch pins (77, CAD solids) and the bridge's cap (80A) as model/ draws it,
    its outline in the section stood up across its band, a stand-in until it's CAD (#408), when the overlap check
    (cad/overlaps.py) measures the pair."""
    parts = string_path.parts(v)
    out: list[tuple[str, Solid]] = [
        (f"77 Hitch pin [{k}]", s) for k, s in enumerate(hitch_pin.solids(hitch_pin.inputs(v)))
    ]
    for number in ("80A",):
        part = parts[number]
        for k, shape in enumerate(part.shapes):
            if isinstance(shape, Poly):
                pts, band = shape.pts, part.across or placement.SLICE
            elif isinstance(shape, Rect):
                pts = ((shape.x, shape.y), (shape.x + shape.w, shape.y), (shape.x + shape.w, shape.y + shape.h),
                       (shape.x, shape.y + shape.h))  # fmt: skip
                band = shape.z or part.across or placement.SLICE
            else:
                continue
            outline = Wire.make_polygon([Vector(x, y, band[0]) for x, y in pts])
            solid = Solid.extrude(Face(outline), Vector(0, 0, band[1] - band[0]))
            out.append((f"{number} {part.name}" + (f" [{k}]" if len(part.shapes) > 1 else ""), solid))
    return out


def settings(inputs: Callable[[dict[str, float]], Hashable]) -> list[tuple[str, dict[str, float]]]:
    """The defaults, then each parameter's ends that change a part's inputs (once each)."""
    d = string_path.defaults()
    out = [("", d)]
    seen = {inputs(d)}
    for prm in string_path.PARAMS:
        for val in (prm.lo, prm.hi):
            v = d | {prm.key: val}
            try:
                i = inputs(v)
            except ValueError:
                continue  # the string path itself fails there; model/validate.py says so
            if i not in seen:
                seen.add(i)
                out.append((f" (with {prm.key}={val:g})", v))
    return out


def rear_key(v: dict[str, float]) -> Hashable:
    """The rear felt's inputs and its neighbours': what changes its measures."""
    return felts.rear_inputs(v), string_path.parts(v)["80A"].shapes, hitch_pin.inputs(v)


# Each part's measures, and what decides which parameters' ends it's measured at.
MEASURES: list[tuple[str, Callable[[dict[str, float]], Hashable], Callable[[dict[str, float], str], list[str]]]] = [
    ("62A", felts.under_inputs, understring_felt_problems),
    ("62B", rear_key, rear_felt_problems),
    ("63", agraffe.inputs, agraffe_problems),
    ("77", hitch_pin.inputs, hitch_pin_problems),
]


def problems() -> list[str]:
    found = []
    for part in [*artifacts.PARTS, *artifacts.TEST_PARTS]:
        found += part_problems(part)
    for _, inputs, measure in MEASURES:
        for at, v in settings(inputs):
            found += measure(v, at)
    return found


def main() -> None:
    start = time.perf_counter()
    found = problems()
    for p in found:
        print(p)
    measured = ", ".join(f"{len(settings(inputs))} of part {number}" for number, inputs, _ in MEASURES)
    parts = [*artifacts.PARTS, *artifacts.TEST_PARTS]
    counted = ", ".join(f"{p.number} ({p.solids})" for p in parts)
    print(f"CAD: parts {counted} built, their solids counted and checked; settings measured: {measured}; "
          f"in {time.perf_counter() - start:.1f} s")  # fmt: skip
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
