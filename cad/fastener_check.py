"""What the plate's fasteners' solids (cad/fasteners.py) must measure, run by cad/check.py, against model/'s own numbers
(plate.py's bosses, frame.py's shapes) and the plate's and the pinblock's solids:

- one in every boss, upright on its axis, at its diameter, from its seat down to its end, its side split where the wood
  that holds it starts; a bolt's end flat, chamfered at its edge, and a web screw's a point;
- a hex head or nut as wide across the flats and as high as designed, and the nose bolt's end over its nut; the web
  screw's cone at the countersink's angle, its top flush with the iron and its slot as deep as designed;
- the dowel's bore round its bolt's axis, wide enough to clear it;
- each one's fit, on the solids: touching the iron (its head, nut or cone, or a dowel's top) without cutting into it,
  its shank clear of its hole's wall; a front edge bolt and a web screw touching their holes in the pinblock without
  cutting in."""

import math
from dataclasses import dataclass

from build123d import Face, GeomType, Solid, Vector
from OCP.BRepAdaptor import BRepAdaptor_Surface

from cad import fasteners, overlaps, pinblock, plate
from cad.pinblock_check import cylinder
from cad.solids import Body, faces_of
from model import frame, string_path
from model import plate as design
from model.frame import DOWEL, FRONT_EDGE, NOSE, RIM, WEB

EXACT = 1e-6  # mm, or radians
SEATED = 1e-4  # mm³: what a boolean leaves where two solids share a face as large as a head's
MIN_CLEAR = 0.3  # mm: a shank from the iron round it, all round (design)
UP = Vector(0, 1, 0)


@dataclass(frozen=True)
class Built:
    each: dict[str, list[Body]]  # by part
    iron: dict[int, Solid]  # the plate round each (overlaps.surroundings), by its body's id
    block: Solid


def build(v: dict[str, float]) -> Built:
    (block,) = pinblock.build(v)
    each = {n: fasteners.build(n, v) for n in fasteners.NAMES}
    bodies = [b for n in each for b in each[n]]
    iron = overlaps.surroundings(plate.solid(plate.inputs(v)), [b.solid for b in bodies])
    return Built(each, {id(b): i for b, i in zip(bodies, iron, strict=True)}, block.solid)


def named(body: Body) -> dict[str, list[Face]]:
    out: dict[str, list[Face]] = {}
    for name, f in zip(body.faces, faces_of(body.solid), strict=True):
        out.setdefault(name, []).append(f)
    return out


def problems(v: dict[str, float], built: Built) -> list[str]:
    at = string_path.frame_at(v)
    want = sorted(b.name for b in design.bosses(at))
    got = sorted(f.boss for n in (NOSE, RIM, FRONT_EDGE, WEB) for f in frame.fasteners(n, at))
    found = [] if want == got else [f"the plate's bosses are {want}, their fasteners {got}"]
    for number, bodies in built.each.items():
        each = frame.fasteners(number, at)
        if len(each) != len(bodies):
            found.append(f"part {number}: {len(bodies)} solids for {len(each)} places")
            continue
        for f, body in zip(each, bodies, strict=True):
            found += one_problems(number, f, body, built.iron[id(body)], built.block)
    return found


def one_problems(number: str, f: frame.Fastener, body: Body, iron: Solid, block: Solid) -> list[str]:
    """One solid's: its own measures, then its fit."""
    found: list[str] = []
    me = f"the {fasteners.NAMES[number].lower()} at '{f.boss}'"
    face = named(body)

    def exact(what: str, value: float, wanted: float) -> None:
        if abs(value - wanted) > EXACT:
            found.append(f"{me}: {what} measures {value:.9g}, not {wanted:.9g}")

    def level(name: str) -> float:
        (only,) = face[name]
        return only.center().Y

    def on_axis(name: str, r: float) -> None:
        for one in face[name]:
            o, d, radius = cylinder(one)
            exact(f"its {name}'s radius", radius, r)
            exact(f"its {name}, upright", abs(d.Y), 1.0)
            exact(f"its {name}, from its boss's axis", math.hypot(o.X - f.at[0], o.Z - f.at[1]), 0.0)

    wide = {NOSE: design.NOSE_BOLT, WEB: design.WEB_SCREW, DOWEL: design.DOWEL}.get(number, design.BOLT)
    for name in ("side, clear", "side, held"):
        on_axis(name, wide / 2)
    exact("its lower end", level("end"), f.end)
    exact("where the wood holds it", max(p.Y for p in face["side, held"][0].vertices()), f.wood)

    if number != DOWEL:
        tip, high = (wide / 2 * frame.POINT_TIP, wide * frame.POINT) if number == WEB else (
            wide / 2 - frame.BOLT_CHAMFER, frame.BOLT_CHAMFER)  # fmt: skip
        (cone_face,) = face["point" if number == WEB else "end chamfer"]
        exact("its flat end's radius", face["end"][0].edges()[0].radius, tip)
        exact("its end's cone, high", cone_face.bounding_box().size.Y, high)

    if number == DOWEL:
        on_axis("bore", frame.DOWEL_BORE / 2)
        (top,) = face["top"]
        n = top.normal_at(top.center())
        exact("its top's slope", -n.X / n.Y, design.rim_under(1.0) - design.rim_under(0.0))
        exact("its top, on its axis", f.seat - (f.at[0] - top.center().X) * -n.X / n.Y, top.center().Y)
    elif number == WEB:
        cone = BRepAdaptor_Surface(face["head cone"][0].wrapped).Cone()
        exact("its head's half angle", abs(cone.SemiAngle()), math.radians(design.SINK_ANGLE / 2))
        rim = max(e.radius for e in face["head cone"][0].edges() if e.geom_type == GeomType.CIRCLE)
        exact("its head's diameter", 2 * rim, design.WEB_SCREW_HEAD)
        for one in face["head top"]:
            exact("its head's top, flush with the iron", one.center().Y, f.seat)
        exact("its slot's floor", level("slot floor"), f.seat - frame.SCREW_SLOT[1])
    else:
        what, flats, high = ("nut", design.NUT, frame.NUT_H) if number == NOSE else (
            "head", design.BOLT_HEAD, frame.BOLT_HEAD_H)  # fmt: skip
        exact(f"under its {what}, on its seat", level(f"under the {what}"), f.seat)
        exact(f"its {what}'s top", level(f"{what} top"), f.seat + high)
        exact(f"its {what}'s flats", len(face[f"{what} side"]), 6)
        for side in face[f"{what} side"]:
            n = side.normal_at(side.center())
            out = side.center() - Vector(f.at[0], 0, f.at[1])
            exact(f"its {what}, across the flats", 2 * out.dot(n), flats)
        if number == NOSE:
            exact("its end over its seat", level("top"), f.seat + design.NOSE_BOLT_OVER)

    # Its fit, on the solids.
    def touching(what: str, other: Solid) -> None:
        m = overlaps.measure(body.solid, other)
        if m.distance > EXACT or m.volume > SEATED:
            found.append(f"{me} doesn't sit right on {what}: {m.distance:.4g} mm apart, overlapping by "
                         f"{m.volume:.4g} mm³")  # fmt: skip

    touching("the plate", iron)
    if number in (FRONT_EDGE, WEB):
        touching("the pinblock's hole", block)
    if number != DOWEL:
        bore = {NOSE: design.NOSE_HOLE, WEB: design.WEB_HOLE}.get(number, design.BOLT_HOLE)
        if (gap := (bore - wide) / 2) < MIN_CLEAR:
            found.append(f"{me} has {gap:.2f} mm round it in the iron, under {MIN_CLEAR:g}")
    if number == RIM and (gap := (frame.DOWEL_BORE - wide) / 2) < MIN_CLEAR:
        found.append(f"{me} has {gap:.2f} mm round it in its dowel, under {MIN_CLEAR:g}")
    return found
