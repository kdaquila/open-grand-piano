"""What middle C's tuning pins' and the pinblock's solids (cad/tuning_pin.py, cad/pinblock.py) must measure, run by
cad/check.py, against model/'s own numbers:

- each pin exactly: on its string's coil's axis, tilted back TUNING_PIN_TILT; its diameter and length; its crown's
  radius and its shoulder's, in four pieces round its axis; its nose's cone, its length and slope, and its tip's round;
  its thread's end up from its lower end; its four flats a quarter turn apart, each leaning in by half the taper from
  the round at the eye's level; its eye's diameter, its depth under the top, and its axis square to the pin's, along its
  string's end;
- each hole exactly: its pin's axis and diameter, its floor at the pin's end; the pin touching it without cutting in;
- each of the plate's fasteners' holes exactly (model/frame.py's wood_holes): upright on its boss's axis, its fastener's
  diameter, its floor at the fastener's end; with BLOCK_LEFT of wood under it, and MIN_BY_PIN between any two holes;
- the block exactly: its faces where the plate's numbers put them (the web's level underside over it, the front flange
  in front, its rear flat on the plate's pinblock lip up to its planed edge), its treble end the web's, its bass end
  inside the bass strut's lip; its thickness;
- ranges: MIN_UNDER_PIN of wood under each hole and MIN_BY_PIN beside it; the block no further back than the web's
  level underside; each pin's top clear of the plate's front flange, and under the plate's top. In front, both leave
  room for the neighbours' columns, half a pitch farther out than middle C's, though only middle C's pins are built.

What the hammer hangs from keeps its own distance from the block in cad/hinge_check.py, and the strings from the pins in
cad/check.py's string_problems."""

import math
from dataclasses import dataclass
from itertools import combinations

from build123d import Face, Vector
from OCP.BRepAdaptor import BRepAdaptor_Surface

from cad import agraffe, overlaps, pinblock, tuning_pin
from cad.solids import Body, faces_of, unplaced
from model import frame, plate, string_path, wire_path
from model import pinblock as joint
from model.wire_path import Wind

EXACT = 1e-6  # mm, or radians
SEATED = 1e-6  # mm³: solids that share a face overlap no more than a boolean's rounding
BY_FLANGE = 4.0  # mm: a pin from the plate's front flange, at the least, for a tuning lever's socket (design)
BOX = 1e-5  # mm: a bounding box's rounding
UNDER_TOP = (
    5.0  # mm: a pin's top under the level of the plate's top as drawn, which the music rack stands over (design)
)
WANTED = sorted(
    [*tuning_pin.FLATS, "crown", "shoulder", "side, smooth", "side, threaded", "eye", "nose", "nose round", "end"]
)


@dataclass(frozen=True)
class Built:
    pins: list[Body]
    block: Body

    def solids(self) -> list[tuple[str, Body]]:
        return [*((f"pin {k}", p) for k, p in enumerate(self.pins)), ("the pinblock", self.block)]


def build(v: dict[str, float]) -> Built:
    (block,) = pinblock.build(v)
    return Built(tuning_pin.build(v), block)


def cylinder(f: Face) -> tuple[Vector, Vector, float]:
    """A round face's axis (a point on it and its direction) and its radius."""
    c = BRepAdaptor_Surface(f.wrapped).Cylinder()
    return Vector(c.Location()), Vector(c.Axis().Direction()), float(c.Radius())


def named(body: Body) -> dict[str, Face]:
    """Its faces by their names (one of them, where several share a name)."""
    return dict(zip(body.faces, faces_of(body.solid), strict=True))


def problems(v: dict[str, float], built: Built) -> list[str]:
    found: list[str] = []

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{what} measures {got:.9g}, not {want:.9g}")

    def least(what: str, got: float, want: float) -> None:
        if got < want - EXACT:
            found.append(f"{what} is {got:.4f} mm, under {want:g}")

    def on_axis(what: str, f: Face, at: Vector, along: Vector, r: float) -> None:
        o, d, radius = cylinder(f)
        exact(f"{what}'s radius", radius, r)
        exact(f"{what}'s axis, its direction", d.cross(along).length, 0.0)
        exact(f"{what}'s axis, from its place", (o - at).cross(along).length, 0.0)

    block = named(built.block)
    holes = [f"hole {k} {part}" for k in range(len(built.pins)) for part in ("bore", "floor")]
    fastened = [h for h in frame.wood_holes(string_path.frame_at(v)) if h.host == pinblock.NUMBER]
    holes += [f"{h.boss} {part}" for h in fastened for part in ("bore", "floor")]
    want = sorted(["top", "underside", "front", "rear", "rear bevel", "bass end", "bass end", "treble end", *holes])
    if sorted(built.block.faces) != want:
        return [f"the pinblock's faces are {sorted(built.block.faces)}, not {want}"]
    r, tilt = string_path.TUNING_PIN / 2, math.radians(string_path.TUNING_PIN_TILT)
    paths = wire_path.wire_paths(v)
    web = string_path.web_section(string_path.bank(v))
    flange_rear = plate.FRONT + plate.FLANGE
    # The plate's top as drawn: the music rack stands over that level, and stays when the bridge's height moves it.
    rack_over = plate.frame_top(string_path.frame_at(string_path.defaults()))

    for k, (body, path) in enumerate(zip(built.pins, paths, strict=True)):
        me, f = f"pin {k}", named(body)
        if sorted(set(body.faces)) != WANTED:
            return [*found, f"{me}'s faces are {sorted(set(body.faces))}, not {WANTED}"]
        coil = path.named("coil")[0]
        assert isinstance(coil, Wind)
        up, at = Vector(*coil.axis), Vector(*coil.origin)
        exact(f"{me}'s tilt back (radians)", math.atan2(up.X, up.Y), -tilt)
        exact(f"{me}'s tilt sideways", up.Z, 0.0)
        for name in ("side, threaded", "side, smooth"):
            on_axis(f"{me}'s {name}", f[name], at, up, r)

        # Its lengths, in its shape's own frame: its eye at the origin, up its axis.
        flat = {n: g.bounding_box() for n, g in zip(body.faces, faces_of(unplaced(body)), strict=True)}
        end = flat["end"].min.Y
        exact(f"{me}'s length", flat["crown"].max.Y - end, string_path.TUNING_PIN_LENGTH, BOX)
        exact(f"{me}'s thread's end", flat["side, threaded"].max.Y - end, string_path.TUNING_PIN_THREAD, BOX)
        exact(f"{me}'s eye below its top", flat["crown"].max.Y, string_path.TUNING_PIN_FLATS, BOX)
        exact(f"{me}'s lower end, square to it", abs(f["end"].normal_at(f["end"].center()).dot(up)), 1.0)
        ball = BRepAdaptor_Surface(f["crown"].wrapped).Sphere()
        exact(f"{me}'s crown's radius", ball.Radius(), string_path.TUNING_PIN_CROWN)
        exact(f"{me}'s crown's middle, off its axis", (Vector(ball.Location()) - at).cross(up).length, 0.0)
        exact(f"{me}'s shoulder's pieces", body.faces.count("shoulder"), len(tuning_pin.FLATS))
        for name, g in zip(body.faces, faces_of(body.solid), strict=True):
            if name == "shoulder":
                ring = BRepAdaptor_Surface(g.wrapped).Torus()
                middle = Vector(ring.Location())
                exact(f"{me}'s shoulder's radius", ring.MinorRadius(), string_path.TUNING_PIN_SHOULDER)
                exact(f"{me}'s shoulder, out to its side", ring.MajorRadius() + ring.MinorRadius(), r)
                exact(f"{me}'s shoulder's middle, off its axis", (middle - at).cross(up).length, 0.0)
        cone = BRepAdaptor_Surface(f["nose"].wrapped).Cone()
        axis = Vector(cone.Axis().Direction())
        slope = math.atan((r - string_path.TUNING_PIN_TIP / 2) / string_path.TUNING_PIN_NOSE)
        exact(f"{me}'s nose's slope (radians)", abs(cone.SemiAngle()), slope)
        exact(f"{me}'s nose's axis, its direction", axis.cross(up).length, 0.0)
        exact(f"{me}'s nose's axis, from its place", (Vector(cone.Location()) - at).cross(up).length, 0.0)
        exact(f"{me}'s nose's length", flat["nose"].max.Y - end, string_path.TUNING_PIN_NOSE, BOX)
        tip = agraffe.min_radius(f["nose round"])
        exact(f"{me}'s nose's round's radius", tip, string_path.TUNING_PIN_TIP_ROUND)
        eye, along, radius = cylinder(f["eye"])
        becket = path.named("becket")[0]
        exact(f"{me}'s eye's radius", radius, string_path.TUNING_PIN_EYE / 2)
        exact(f"{me}'s eye, square to it", along.dot(up), 0.0)
        exact(f"{me}'s eye through its axis", abs((eye - at).dot(up.cross(along))), 0.0)
        level = at + up * (eye - at).dot(up)  # the axis at the eye's level
        exact(f"{me}'s eye above its end", (f["end"].center() - level).length,
              string_path.TUNING_PIN_LENGTH - string_path.TUNING_PIN_FLATS)  # fmt: skip
        for t in (0.0, 1.0):
            exact(f"{me}'s string's end, off its eye's axis", (Vector(*becket.at(t)) - eye).cross(along).length, 0.0)
        lean = math.atan(string_path.TUNING_PIN_TAPER / 2)
        normals = []
        for name in tuning_pin.FLATS:
            n = f[name].normal_at(f[name].center())
            normals.append((n - up * n.dot(up)).normalized())
            exact(f"{me}'s {name}'s lean (radians)", math.asin(n.dot(up)), lean)
            exact(f"{me}'s {name} from its axis at the eye", (f[name].center() - level).dot(n) / math.cos(lean), r)
        exact(f"{me}'s mouth, facing its string's end", normals[0].dot(Vector(*becket.along(0))), 1.0)
        for a, b in zip(normals, [*normals[1:], normals[0]], strict=True):
            exact(f"{me}'s neighbouring flats, square to each other", a.dot(b), 0.0)

        bore, floor = block[f"hole {k} bore"], block[f"hole {k} floor"]
        on_axis(f"hole {k}", bore, at, up, r)
        exact(f"hole {k}'s floor, at its pin's end", (floor.center() - f["end"].center()).length, 0.0)
        exact(f"hole {k}'s floor, square to it", abs(floor.normal_at(floor.center()).dot(up)), 1.0)
        m = overlaps.measure(body.solid, built.block.solid)
        if m.distance > EXACT or m.volume > SEATED:
            found.append(f"{me} and the pinblock don't share a face: {m.distance:.4g} mm apart, overlapping by "
                         f"{m.volume:.4g} mm³")  # fmt: skip
        least(f"the wood under hole {k}", floor.distance_to(block["underside"]), string_path.MIN_UNDER_PIN)
        farther = string_path.PIN_PITCH / 2  # the neighbours' columns
        for side, more in (("front", farther), ("rear", 0.0), ("rear bevel", 0.0)):
            least(f"the wood between hole {k}'s row, or its neighbours', and the {side}",
                  bore.distance_to(block[side]) - more, string_path.MIN_BY_PIN)  # fmt: skip
        box = body.solid.bounding_box()
        least(
            f"{me}'s row, or its neighbours', from the plate's front flange",
            box.min.X - farther - flange_rear,
            BY_FLANGE,
        )
        least(f"{me}'s top under the plate's own", rack_over - box.max.Y, UNDER_TOP)

    for h in fastened:
        floor = block[f"{h.boss} floor"]
        at = Vector(h.at[0], h.floor, h.at[1])
        on_axis(f"{h.boss}'s hole", block[f"{h.boss} bore"], at, Vector(0, 1, 0), h.r)
        exact(f"{h.boss}'s hole's floor, at its fastener's end", (floor.center() - at).length, 0.0)
        least(f"the wood under {h.boss}'s hole", floor.distance_to(block["underside"]), plate.BLOCK_LEFT)
        beside = block[f"{h.boss} bore"].distance_to(block["rear bevel"])
        least(f"the wood between {h.boss}'s hole and the planed edge", beside, string_path.MIN_BY_PIN)
    bores = {name: overlaps.face_box(f.wrapped) for name, f in block.items() if name.endswith(" bore")}
    for one, other in combinations(bores, 2):
        if bores[one].Distance(bores[other]) > string_path.MIN_BY_PIN:
            continue  # surely far enough: measured, the 190 pairs take 6 s
        least(f"the wood between {one} and {other}", block[one].distance_to(block[other]), string_path.MIN_BY_PIN)

    # The block, against the plate's numbers.
    exact("the front, on the plate's front flange", block["front"].center().X, flange_rear)
    rear = block["rear"].center().X
    flat_x = [x for x, y in web.pts if y == string_path.PINBLOCK_TOP]
    exact("the web's level underside's front end, on the front flange", min(flat_x), flange_rear)
    down = max(flat_x) + plate.WEB_SLANT * plate.SPAN[0]  # at the bass end, where the slanting bank is nearest
    least("the web's level underside, past the block's rear", down - rear, plate.MIN_BLOCK_ROOM)
    exact("the top, on the web's level underside", block["top"].center().Y, string_path.PINBLOCK_TOP)
    # Its rear flat on the plate's lip (cad/plate_check.py measures the lip there), its planed edge clear of the root.
    bevel, flat_rear = block["rear bevel"].bounding_box(), block["rear"].bounding_box()
    exact("the planed edge, along the top", bevel.size.X, plate.BLOCK_RELIEF, BOX)
    exact("the planed edge, down the rear", bevel.size.Y, plate.BLOCK_RELIEF, BOX)
    lo, hi = joint.bearing(string_path.frame_at(v))
    exact("the rear, up to where it bears on the lip", flat_rear.max.Y, hi, BOX)
    if lo < flat_rear.min.Y:
        found.append(f"the rear starts {flat_rear.min.Y - lo:.2f} mm above the lip's flat")
    exact("the treble end", block["treble end"].center().Z, plate.SPAN[1])
    # The bass end, inside the lip over it: seen from below, none of the wood shows past the iron.
    lip = plate.lip_line(rear)
    for name, f in zip(built.block.faces, faces_of(built.block.solid), strict=True):
        if name == "bass end":
            for p in f.vertices():
                exact("the bass end, inside the lip's side", p.Z - plate.along(lip, p.X), plate.BLOCK_IN)
    thick = block["top"].center().Y - block["underside"].center().Y
    exact("the thickness", thick, string_path.PINBLOCK_TOP - string_path.pinblock_bottom(v))
    if thick > string_path.PINBLOCK + EXACT:
        found.append(f"the block is {thick:.3f} mm thick, over {string_path.PINBLOCK:g}")
    return found
