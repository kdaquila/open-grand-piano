"""What the plate's solid (cad/plate.py) must measure, run by cad/check.py against model/plate.py's own numbers:

- its iron: its weight inside the sources' range, and close to the slices the model sums (plate.mass);
- every fastener's hole on its axis at its size, counted, open right through, with iron all round it from its seat to
  its underside, and its seat flat at its height as wide as the head;
- middle C's holes: the tuning pins' clearance round each pin and its lean, the agraffe's and the hitch pins' axis, size
  and depth, and the iron left under them;
- the faces other parts touch: the counter-bearing the bank's own round, the capo's edge at the strings' height;
- the pinblock lip: its face on the plane of the pinblock's rear, flat as high and as long as designed, its thickness at
  two heights, its depth, and the web level over the whole of its root;
- how thick the iron is at named places, straight through it: the web, the hitch plate, the panel, the rim flange, the
  bar and every strut's rib and foot, never thinner than designed.

A study's variant whose frame differs is cast with its edges sharp (plate.Inputs.rounded), so its weight isn't held to
the sources' range."""

import math
from collections import defaultdict
from itertools import pairwise

from build123d import Face, GeomType, Solid, Vector
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN

from cad import plate as casting
from cad.solids import Body, faces_of
from model import plate, string_path
from model.shapes import Point

EXACT = 1e-5  # mm
MASS_NEAR = 0.03  # how far the solid's weight may be from the model's slices, as a share: the rounds, the landings
MIN_UNDER_PIN = 3.0  # mm: the iron under a hitch pin's hole (design)
AROUND = 24  # places round a hole


class Probe:
    """Straight lines and points tried against a solid."""

    def __init__(self, solid: Solid) -> None:
        self.lines = IntCurvesFace_ShapeIntersector()
        self.lines.Load(solid.wrapped, 1e-6)
        self.points = BRepClass3d_SolidClassifier(solid.wrapped)

    def cuts(self, at: tuple[float, float, float], way: tuple[float, float, float]) -> list[float]:
        """Where a line through a point crosses the solid's faces: how far along it, in order."""
        self.lines.Perform(gp_Lin(gp_Pnt(*at), gp_Dir(*way)), -4000.0, 4000.0)
        found = sorted(self.lines.WParameter(k) for k in range(1, self.lines.NbPnt() + 1))
        return [w for k, w in enumerate(found) if k == 0 or w - found[k - 1] > 1e-4]  # a line along a seam, once

    def iron(self, at: tuple[float, float, float], way: tuple[float, float, float]) -> list[tuple[float, float]]:
        """The stretches of iron along a line, from one face to the next. A line crosses faces in pairs, in and out,
        unless it runs along an edge: then each stretch is asked for by its middle, which is slower."""
        found = self.cuts(at, way)
        if len(found) % 2 == 0:
            return list(zip(found[::2], found[1::2], strict=True))
        return [(a, b) for a, b in pairwise(found) if self.inside(at, way, (a + b) / 2)]

    def inside(self, at: tuple[float, float, float], way: tuple[float, float, float], w: float) -> bool:
        self.points.Perform(gp_Pnt(*(p + w * d for p, d in zip(at, way, strict=True))), 1e-6)
        return bool(self.points.State() == TopAbs_IN)

    def through(self, at: tuple[float, float, float], way: tuple[float, float, float]) -> float:
        """How thick the iron is at a point inside it, along a line."""
        return next((b - a for a, b in self.iron(at, way) if a < 0 < b), 0.0)


UP, ACROSS = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def ring(p: Point, r: float) -> list[Point]:
    return [(p[0] + r * math.cos(a), p[1] + r * math.sin(a)) for a in (2 * math.pi * k / AROUND for k in range(AROUND))]


def problems(v: dict[str, float], body: Body) -> list[str]:
    i, at, found = casting.inputs(v), string_path.frame_at(v), list[str]()
    probe = Probe(body.solid)
    named: dict[str, list[Face]] = defaultdict(list)
    for name, f in zip(body.faces, faces_of(body.solid), strict=True):
        named[name].append(f)

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{what} measures {got:.7g}, not {want:.7g}")

    def least(what: str, got: float, want: float) -> None:
        if got < want - EXACT:
            found.append(f"{what} is {got:.3f} mm, under {want:g}")

    def bore(name: str, p: Point, r: float) -> None:
        """An upright hole's one wall, on its axis."""
        if len(named[name]) != 1:
            found.append(f"{name}: {len(named[name])} faces, not one")
            return
        f = named[name][0]
        axis = f.axis_of_rotation
        assert axis is not None
        exact(f"{name}'s radius", f.radius, r)  # type: ignore[arg-type]
        exact(f"{name}'s place", math.dist((axis.position.X, axis.position.Z), p), 0.0)

    weight, slices = body.solid.volume * plate.IRON_DENSITY, plate.mass(at)
    if i.rounded and not plate.PLATE_MASS[0] <= weight <= plate.PLATE_MASS[1]:
        found.append(f"it weighs {weight:.1f} kg, outside the sources' {plate.PLATE_MASS[0]:g}-{plate.PLATE_MASS[1]:g}")
    if abs(weight / slices - 1) > MASS_NEAR:
        found.append(f"it weighs {weight:.1f} kg, the model's slices {slices:.1f}")

    # The fasteners.
    bosses = plate.bosses(at)
    holes = [name for name in named if name.endswith(" bore")]
    if len(holes) != len(bosses):
        found.append(f"{len(holes)} fastener holes, not {len(bosses)}")
    for b in bosses:
        x, z = b.at
        bore(f"{b.name} bore", b.at, b.hole / 2)
        if probe.cuts((x, b.seat, z), UP):
            found.append(f"{b.name}'s hole isn't open right through")
        sunk = plate.sink(b) if b.family == plate.ON_WEB else 0.0
        wide = b.hole * (0.5 + plate.IRON_ROUND) - 0.05
        top, bottom = b.seat - sunk - 0.5, b.under + 1.0
        around = [probe.iron((px, 0.0, pz), UP) for r in (b.hole / 2 + 0.05, wide) for px, pz in ring(b.at, r)]
        if not all(any(lo < bottom and top < hi for lo, hi in spans) for spans in around):
            found.append(f"{b.name}'s hole hasn't {plate.IRON_ROUND:g} of its width of iron round it all the way down")
        if b.family != plate.ON_WEB:
            seat_over = [probe.iron((px, 0.0, pz), UP) for px, pz in ring(b.at, b.head / 2)]
            if not all(any(abs(hi - b.seat) < 0.01 for _, hi in spans) for spans in seat_over):
                found.append(f"{b.name}'s seat isn't flat under the whole of its head")

    # Middle C's holes.
    needed = ["agraffe hole floor", "counter-bearing", "capo edge"]
    needed += [f"hitch pin hole {k} floor" for k in range(len(i.hitch_pins))]
    if missing := [name for name in needed if not named[name]]:
        return [*found, *(f"it has no face named {name!r}" for name in missing)]
    lean = math.radians(string_path.TUNING_PIN_TILT)
    for k, (x, z) in enumerate(i.tuning_pins):
        if len(walls := named[f"tuning pin hole {k}"]) != 1:
            found.append(f"tuning pin hole {k}: {len(walls)} faces, not one")
            continue
        f = walls[0]
        axis = f.axis_of_rotation
        assert axis is not None
        exact(f"tuning pin hole {k}'s radius", f.radius, string_path.TUNING_PIN / 2 + plate.PIN_CLEAR)  # type: ignore[arg-type]
        want = Vector(-math.sin(lean), math.cos(lean), 0)
        exact(f"tuning pin hole {k}'s lean", axis.direction.cross(want).length, 0.0)
        exact(f"tuning pin hole {k}'s place", (Vector(x, at.pin_plate, z) - axis.position).cross(want).length, 0.0)
    bore("agraffe hole", (string_path.AGRAFFE_X, 0.0), i.shank)
    exact("the agraffe hole's floor", named["agraffe hole floor"][0].center().Y, at.plate_y - at.agraffe_deep)
    seat = named["agraffe seat"]
    exact("the agraffe's seat", sum(f.area for f in seat), math.pi * (i.collar**2 - i.shank**2), 1e-3)
    floor = (string_path.AGRAFFE_X, at.plate_y - at.agraffe_deep - 0.5, 0.0)
    least("the iron under the agraffe's hole", probe.through(floor, UP), plate.RIDGE_UNDER)
    for k, p in enumerate(i.hitch_pins):
        bore(f"hitch pin hole {k}", p, i.hitch_pin)
        exact(
            f"hitch pin hole {k}'s floor", named[f"hitch pin hole {k} floor"][0].center().Y, at.hitch_top - i.hitch_deep
        )
        under = probe.through((p[0], at.hitch_top - i.hitch_deep - 0.5, p[1]), UP)
        least(f"the iron under hitch pin hole {k}", under, MIN_UNDER_PIN)

    # What the strings bear on.
    bank = i.bank
    for turn in (0.1, 0.5, 0.9):
        a = bank.slope * turn
        # Its section is the bank's, square to the web's slanting line.
        across = bank.radius * math.sin(a)
        lean = math.hypot(1.0, plate.WEB_SLANT)
        on = (bank.cx + across / lean, bank.cy + bank.radius * math.cos(a), -across * plate.WEB_SLANT / lean)
        near = min(f.distance_to(Vector(*on)) for f in named["counter-bearing"])
        exact("the counter-bearing, from the bank's round,", near, 0.0)
    radii = [f.radius for f in named["counter-bearing"] if f.geom_type == GeomType.CYLINDER]
    if not any(r is not None and abs(r - bank.radius) < EXACT for r in radii):
        found.append("the counter-bearing in middle C's plane isn't the bank's round")
    exact("the capo's edge", min(f.bounding_box().min.Y for f in named["capo edge"]), at.string_y, 1e-3)

    # The lip the pinblock bears on.
    lips = {name: named[f"pinblock lip {name}"] for name in ("face", "rear", "tip", "end")}
    if (count := {name: len(faces) for name, faces in lips.items()}) != {"face": 1, "rear": 1, "tip": 1, "end": 2}:
        return [*found, f"the pinblock lip's flats are {count}"]
    (x0, web), (_, tip), _, (x1, _) = plate.block_lip(at)
    lo, hi = tip + plate.BLOCK_LIP_ROUND, web - plate.BLOCK_LIP_ROOT  # between its two rounds
    face, (z0, z1) = lips["face"][0].bounding_box(), plate.BLOCK_LIP_Z
    exact("the pinblock lip's face, on the pinblock's rear", face.min.X, at.pinblock[0])
    exact("the pinblock lip's face, upright", face.size.X, 0.0)
    for what, got, height in (("foot", face.min.Y, lo), ("top", face.max.Y, hi)):
        exact(f"the pinblock lip's face's {what}", got, height, 1e-4)
    exact("the pinblock lip's tip", lips["tip"][0].center().Y, tip)
    root, thin = plate.BLOCK_LIP
    for down in (6.0, 16.0):
        for z in (z0 + 40.0, 0.0, z1 - 40.0):
            thick = root - (root - thin) * down / plate.BLOCK_LIP_DOWN
            iron = probe.through((x0 + 2.0, web - down, z), (1.0, 0.0, 0.0))
            exact(f"the pinblock lip's thickness {down:g} mm down at z = {z:.0f}", iron, thick)
    level = max(x for x, y in string_path.web_section(i.bank).pts if y == string_path.PINBLOCK_TOP)
    least("the web's level underside behind the pinblock lip's root, at the bass end",
          level + plate.WEB_SLANT * z0 - x1, plate.BLOCK_LIP_ROOT)  # fmt: skip

    # How thick it is.
    hitch, panel = at.hitch_top, plate.panel_top(at)
    for what, place, way, design in (
        ("the web behind the agraffe", (440.0, at.plate_y - plate.WEB / 2, 20.0), UP, plate.WEB),
        ("the web over the pinblock", (300.0, at.pin_plate - 3.0, 20.0), UP, at.pin_plate - at.pinblock[2]),
        ("the front flange", (plate.FRONT + 2.0, at.pin_plate + 12.0, 20.0), (1.0, 0.0, 0.0), plate.FLANGE),
        ("the hitch plate", (at.hitch_x + 25.0, hitch - 4.0, 10.0), UP, plate.HITCH_THICK),
        ("the panel", (2250.0, panel - 4.0, 80.0), UP, plate.PANEL_THICK),
        ("the rim flange", (2650.0, plate.rim_under(2650.0) + 6.0, -100.0), UP, plate.RIM_THICK * 0.999),
        ("the bar", (plate.bar_x(0.0), plate.frame_top(at) - 12.0, 0.0), (1.0, 0.0, 0.0), plate.BAR_WIDE),
    ):
        least(what, probe.through(place, way), design)
    for s in plate.STRUTS:
        bar = plate.at_bar(s)
        for share in (0.3, 0.5, 0.7):
            x = bar + 30.0 + (min(s.joints[-1], plate.profile(s, at).top[-2][0]) - 40.0 - bar) * share
            under, top = plate.strut_heights(s, at, x)
            z = s.z(x)
            if any(b.family == plate.ON_STRUTS and math.dist((x, z), b.at) < b.pad for b in bosses):
                continue
            least(f"the {s.name}'s rib at x = {x:.0f}", probe.through((x, top - 5.0, z), ACROSS), s.section.rib)
            least(f"the {s.name}'s foot at x = {x:.0f}",
                  probe.through((x, under + s.section.foot_thick / 2, z), ACROSS), s.section.foot)  # fmt: skip
            least(f"the {s.name}'s depth at x = {x:.0f}", probe.through((x, top - 5.0, z), UP), top - under - 1e-3)
    return found
