"""The CAD parts' checks, run by `uv run piano check` (as `python -m cad.check`): every part, the test-only ones
too, builds as many solids as it says, each valid, closed, every face named, listed bass first, and each copy
the same shape as the others of its shape; and each part's solids measure their design, at the defaults and
at the ends of every parameter that changes them. Their exported
files aren't committed, so they aren't checked here; cad/artifacts.py re-exports them when stale."""

import sys
import time
from collections import defaultdict
from collections.abc import Callable, Hashable

from build123d import Edge, Face, Solid, Vector, Wire
from OCP.BRep import BRep_Tool

from cad import agraffe, artifacts, counter_bearing, hitch_pin, hump
from cad.solids import Body, faces_of, unplaced
from model import string_path
from model.joins import CONTACT_DEPTH

EXACT = 1e-6  # mm, or radians: an exact feature against its design value
ROUND = 1e-4  # mm: a fillet's radius (OpenCascade's rolling ball is a B-spline, within about 5e-6 of it)
TOUCH = 0.01  # mm: a wire this close to its bore bears on it (design)
MIN_WALL = 1.0  # mm: the outer holes' walls to the body's side, at the least (design)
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


def counter_bearing_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 73B's solid at parameters v: valid, one closed solid, its crest the hump within the spline's tolerance,
    its root and ends as designed."""
    where = f"part 73B (Counter-bearing), its solid{at}"
    i = counter_bearing.inputs(v)
    try:
        body = counter_bearing.solid(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = closed_problems(body, where)
    named = list(zip([counter_bearing.feature(f, i) for f in faces_of(body)], faces_of(body), strict=True))
    want = ["crest", "root front", "root rear", "root bottom", "bass end", "treble end"]
    if sorted(n for n, _ in named) != sorted(want):
        return [*found, f"{where}: its faces are {[n for n, _ in named]}, not one each of {want}"]
    face = {n: f for n, f in named}

    def exact(what: str, got: float, wanted: float, tol: float = EXACT) -> None:
        if abs(got - wanted) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {wanted:.9g}")

    # The crest's highest point: the crest's closest point to a line along z far above it.
    above = i.plate_y + 100.0
    top, _ = face["crest"].closest_points(Edge.make_line((i.x - 50, above, 0), (i.x + 50, above, 0)))
    exact("the crest's height above the plate", top.Y - i.plate_y, i.height, hump.TOLERANCE)
    exact("the crest's place along the string", top.X, i.x, SPLINE_PLACE)
    mid = sum(i.across) / 2
    off = max(face["crest"].distance_to(Vector(p.X, p.Y, mid)) for p in sample_hump(i))
    if off > hump.TOLERANCE:
        found.append(f"{where}: its crest stands {off:.6f} mm off the hump's cosine, over {hump.TOLERANCE:g}")
    exact("the ridge's width at the plate", face["root rear"].center().X - face["root front"].center().X, i.width)
    exact("the root's depth below the plate", i.plate_y - face["root bottom"].center().Y, i.root)
    exact("its bass end (z)", face["bass end"].center().Z, i.across[0])
    exact("its treble end (z)", face["treble end"].center().Z, i.across[1])
    return found


SPLINE_PLACE = 0.05  # mm: the crest's place along the string, a margin (its top is flat to 1e-3 mm over 0.2 mm)


def sample_hump(i: counter_bearing.Inputs, n: int = 97) -> list[Vector]:
    """Points on the hump's cosine (model/'s), evenly along it, in middle C's plane."""
    cb = i.hump
    return [Vector(x, cb.y(x)) for x in (i.front + i.width * k / (n - 1) for k in range(n))]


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


# Each part's own measures, and the inputs whose changes call for them.
MEASURES: list[tuple[str, Callable[[dict[str, float]], Hashable], Callable[[dict[str, float], str], list[str]]]] = [
    ("63", agraffe.inputs, agraffe_problems),
    ("73B", counter_bearing.inputs, counter_bearing_problems),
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
