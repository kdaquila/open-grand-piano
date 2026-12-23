"""What the hammer's hinge's solids (cad/hinge.py) must measure, run by cad/check.py at the defaults and every
parameter's and anchor's ends that change them, against model/'s own numbers:

- exactly: every flat's place and every round's axis and radius; each joined pair sharing its face without cutting into
  it (the pin in the tongue and in the shank's bushings, the foot on the rail, the flange screw in both, the drop screw
  in the tongue's root, the rest felt on its rail);
- the flange's top: one face from the foot's front to the shoulder, level with the tongue's;
- the room: the flange and its screw PLATE_CLEAR under the pinblock, the flange and the drop screw inside FLANGE_ROOM;
- the shank's own solid (cad/hammer.py), swung from rest to the strike: TONGUE_CLEAR from the tongue's sides,
  SHOULDER_GAP from the body, MIN_IN_SLOT behind the tongue and MIN_BY_ARMS from the drop screw between its arms;
- the wood round each hole;
- the regulation: the rest felt REST_CLEAR under the shank at rest; the drop screw's tip on the repetition lever's felt
  with the key at its dip, the crown LET_OFF + DROP under the string."""

import math
from collections import defaultdict
from collections.abc import Hashable
from dataclasses import dataclass

from build123d import Face, GeomType, Vector
from OCP.BRepAdaptor import BRepAdaptor_Surface

from cad import hammer, hinge, overlaps
from cad.hinge import DROP, FIXED, FLANGE, PIN, RAIL, REST, SCREW
from cad.posing import moves_trsf, placed, shift, then
from cad.solids import Body, faces_of
from model import action, section, string_path
from model.placement import SLICE

EXACT = 1e-6  # mm
SEATED = 1e-6  # mm³: solids that share a face overlap no more than a boolean's rounding
SOLVED = 1e-3  # mm: the drop, solved by bisection on the mechanism
MIN_IN_SLOT = 2.0  # mm: the tongue's round from the slot's floor, whatever the hammer's swing (design)
MIN_BY_DROP = 1.0  # mm: the wood round the drop screw (design: 1.35 either side of it in the tongue)
MIN_BY_ARMS = 1.0  # mm: the drop screw from the shank's fork (design)
MIN_BY_PIN = 2.0  # mm: the wood round the centre pin (design)
MIN_BY_SCREW = 1.5  # mm: the wood round the flange screw's recess (design: 1.6 at its sides)
MIN_UNDER_HEAD = 5.0  # mm: the foot under the flange screw's head (design: 7.5)
SHARED = ((PIN, FLANGE), (SCREW, FLANGE), (SCREW, RAIL), (FLANGE, RAIL), (DROP, FLANGE))


@dataclass(frozen=True)
class Built:
    parts: dict[str, list[Body]]  # the rest felt and its rail lifted into the plate's frame, as drawn, with the rest

    def solids(self) -> list[tuple[str, Body]]:
        return [(f"{n} [{k}]", b) for n, bs in self.parts.items() for k, b in enumerate(bs)]


def key(v: dict[str, float]) -> Hashable:
    """What changes these measures: the hinge, the hammer, the strings, and how high the plate stands over the keys (the
    action is solved from these; solving it here would take half a minute in each process)."""
    moved = section.anchor_offsets({a.key: v.get(a.key, a.value) for a in section.ANCHORS})
    g = string_path.geometry(v)
    return hinge.inputs(v), hammer.inputs(v), g.A, g.F, g.r, round(moved["plate"] - moved["keyboard"], 9)


def build(v: dict[str, float]) -> Built:
    i = hinge.inputs(v)
    return Built({n: hinge.bodies(n, i) for n in FIXED} | {DROP: hinge.drop_bodies(hinge.drop_inputs(v)),
                                                          REST: hinge.rest_bodies(hinge.rest_inputs(v))})  # fmt: skip


def problems(v: dict[str, float], built: Built) -> list[str]:
    found: list[str] = []
    at, s = string_path.flange(v), v["shankThickness"]
    (px, py), rig = at.pivot, section.posed_rig(v)[0]
    drop_x, drop_top = px - string_path.DROP_SCREW_AT, at.top + string_path.DROP_SCREW_UP
    faces: dict[tuple[str, int, str], list[Face]] = defaultdict(list)
    for n, bodies in built.parts.items():
        for k, body in enumerate(bodies):
            for name, f in zip(body.faces, faces_of(body.solid), strict=True):
                faces[n, k, name].append(f)

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{what} measures {got:.9g}, not {want:.9g}")

    def least(what: str, got: float, want: float) -> None:
        if got < want - EXACT:
            found.append(f"{what} is {got:.4f} mm, under {want:g}")

    def named(n: str, name: str, k: int = 0) -> list[Face]:
        out = faces[n, k, name]
        if not out:
            found.append(f"part {n} [{k}] has no face {name!r}")
        return out

    def flat(n: str, name: str, axis: int, want: float, k: int = 0) -> None:
        """A plane square to an axis (0 along the string, 1 up, 2 across), at `want` on it."""
        for f in named(n, name, k):
            p = f.center()
            exact(f"part {n} [{k}]'s {name}, square", abs(tuple(f.normal_at(p))[axis]), 1.0)
            exact(f"part {n} [{k}]'s {name}'s place", tuple(p)[axis], want)

    def round_(n: str, name: str, axis: int, through: tuple[float, float], r: float) -> None:
        """Cylinders along an axis: across, through (x, y), or upright, through (x, z)."""
        for f in named(n, name):
            if f.geom_type != GeomType.CYLINDER:
                found.append(f"part {n}'s {name} isn't a cylinder")
                continue
            c = BRepAdaptor_Surface(f.wrapped).Cylinder()
            o, d = Vector(c.Location()), Vector(c.Axis().Direction())
            exact(f"part {n}'s {name}'s radius", c.Radius(), r)
            exact(f"part {n}'s {name}'s axis, square", abs(tuple(d)[axis]), 1.0)
            exact(
                f"part {n}'s {name}'s axis, from its place", math.dist((o.X, o.Y if axis == 2 else o.Z), through), 0.0
            )

    # The flange, along the string and up.
    half, tongue = string_path.YOKE_WIDTH / 2, string_path.TONGUE / 2
    t = string_path.TONGUE_HALF
    along = {"foot front": at.front, "relief end": at.relief, "shoulder": at.shoulder}
    for name, x in along.items():
        flat(FLANGE, name, 0, x)
    tops = [f.bounding_box() for f in named(FLANGE, "top")]
    exact("the flange's top, in how many faces", len(tops), 1)
    for b_ in tops:
        for end, at_, want in (("front", b_.min.X, at.front), ("rear", b_.max.X, at.shoulder),
                               ("bass", b_.min.Z, -half), ("treble", b_.max.Z, half)):  # fmt: skip
            exact(f"the flange's level top's {end} end", at_, want, 1e-5)
    exact("the rail's rear face, in front of the centre pin", px - at.rail_rear, string_path.FLANGE_FRONT)
    exact("the fork's round ends' gap to the body", px - s / 2 - at.shoulder, string_path.SHOULDER_GAP)
    for name, y in (("foot seat", at.seat), ("underside", at.seat), ("top", at.top),
                    ("relief", py - t),
                    ("recess floor", at.top - string_path.SCREW_HEAD_HIGH), ("tongue top", py + t),
                    ("tongue underside", py - t)):  # fmt: skip
        flat(FLANGE, name, 1, y)
    round_(FLANGE, "tongue round", 2, (px, py), t)
    round_(FLANGE, "pin hole", 2, (px, py), string_path.CENTRE_PIN / 2)
    round_(FLANGE, "screw hole", 1, (at.screw_x, 0), string_path.FLANGE_SCREW / 2)
    round_(FLANGE, "screw recess", 1, (at.screw_x, 0), string_path.SCREW_RECESS / 2)
    round_(FLANGE, "drop screw hole", 1, (drop_x, 0), string_path.DROP_SCREW / 2)
    # The pin, its screws and the rail.
    slot = string_path.FORK_SLOT / 2
    for one, way in (("bass", -1.0), ("treble", 1.0)):
        for name, wide in ((f"{one} side", half), (f"tongue {one}", tongue)):
            flat(FLANGE, name, 2, way * wide)
        flat(PIN, f"{one} end", 2, way * half)
        for name, ends in ((f"bare {one}", (tongue, slot)), (f"in the bushing {one}", (slot, half))):
            for f in named(PIN, name):
                box = f.bounding_box()
                got = sorted((way * box.min.Z, way * box.max.Z))
                exact(f"the centre pin's {name}'s inner end", got[0], ends[0], 1e-5)
                exact(f"the centre pin's {name}'s outer end", got[1], ends[1], 1e-5)
        flat(RAIL, f"{one} end", 2, SLICE[0] if way < 0 else SLICE[1])
    for name in ("in the flange", "bare bass", "bare treble", "in the bushing bass", "in the bushing treble"):
        round_(PIN, name, 2, (px, py), string_path.CENTRE_PIN / 2)
    for name in ("in the rail", "in the flange"):
        round_(SCREW, name, 1, (at.screw_x, 0), string_path.FLANGE_SCREW / 2)
    round_(SCREW, "head side", 1, (at.screw_x, 0), string_path.SCREW_HEAD / 2)
    flat(SCREW, "head top", 1, at.top)
    flat(SCREW, "under the head", 1, at.top - string_path.SCREW_HEAD_HIGH)
    flat(SCREW, "end", 1, at.rail_bottom + string_path.SCREW_IN_RAIL)
    flat(SCREW, "slot floor", 1, at.top - string_path.SCREW_SLOT[1])
    for name, x in (("front", at.front), ("back", at.rail_rear)):
        flat(RAIL, name, 0, x)
    flat(RAIL, "top", 1, at.seat)
    flat(RAIL, "underside", 1, py - string_path.RAIL_BOTTOM)
    flat(RAIL, "screw hole end", 1, at.rail_bottom + string_path.SCREW_IN_RAIL)
    round_(RAIL, "screw hole", 1, (at.screw_x, 0), string_path.FLANGE_SCREW / 2)
    for name in ("below the flange", "in the flange", "above the flange"):
        round_(DROP, name, 1, (drop_x, 0), string_path.DROP_SCREW / 2)
    flat(DROP, "top", 1, drop_top)
    flat(DROP, "slot floor", 1, drop_top - string_path.DROP_SCREW_SLOT[1])
    for n, slots, x in ((SCREW, string_path.SCREW_SLOT, at.screw_x), (DROP, string_path.DROP_SCREW_SLOT, drop_x)):
        flat(n, "slot front", 0, x - slots[0] / 2)
        flat(n, "slot rear", 0, x + slots[0] / 2)
    if found:
        return found

    def between(n: str, a: str, b: str) -> float:
        return float(min(x.distance_to(y) for x in faces[n, 0, a] for y in faces[n, 0, b]))

    # The room, and the wood.
    flange, drop = built.parts[FLANGE][0].solid, built.parts[DROP][0].solid
    under = string_path.pinblock_bottom(v) - max(faces[FLANGE, 0, "top"][0].center().Y,
                                                 built.parts[SCREW][0].solid.bounding_box().max.Y - EXACT)  # fmt: skip
    least("the flange and its screw, under the pinblock", under, string_path.PLATE_CLEAR)
    room = py + string_path.FLANGE_ROOM - max(b.bounding_box().max.Y for b in (flange, drop))
    least("the room over the flange and its drop screw", room, 0.0)
    for n, hole, walls, want in (
        (
            FLANGE,
            "drop screw hole",
            ("tongue bass", "tongue treble", "bass side", "treble side", "relief end"),
            MIN_BY_DROP,
        ),
        (FLANGE, "pin hole", ("tongue round", "tongue top", "tongue underside", "drop screw hole"), MIN_BY_PIN),
        (FLANGE, "screw recess", ("foot front", "bass side", "treble side", "drop screw hole"), MIN_BY_SCREW),
        (FLANGE, "recess floor", ("foot seat",), MIN_UNDER_HEAD),
        (RAIL, "screw hole", ("front", "back"), MIN_BY_SCREW),
        (RAIL, "screw hole end", ("underside",), string_path.SCREW_IN_RAIL),
    ):
        for w in walls:
            least(f"part {n}'s wood from its {hole} to its {w}", between(n, hole, w), want)

    # The fits.
    i = hammer.inputs(v)
    pairs = [(a, x.solid, b, built.parts[b][0].solid) for a, b in SHARED for x in built.parts[a]]
    pairs += [(PIN, built.parts[PIN][0].solid, "46A", b.solid) for b in hammer.bodies("46A", i)]
    pairs.append((REST, built.parts[REST][0].solid, REST, built.parts[REST][1].solid))
    for a, one, b, other in pairs:
        m = overlaps.measure(one, other)
        if m.distance > EXACT or m.volume > SEATED:
            found.append(f"parts {a} and {b} don't share a face: {m.distance:.4g} mm apart, overlapping by "
                         f"{m.volume:.4g} mm³")  # fmt: skip

    # The shank's fork round the tongue, from rest to the strike.
    shank = hammer.shank(i)
    still = [f for n in ("shoulder", "top", "underside", "relief", "relief end") for f in faces[FLANGE, 0, n]]
    for swing in (rig.g.swing, rig.g.swing / 2, 0.0):
        turned = moves_trsf((((px, py), rig.g.swing - swing),))
        there = placed(shank, then(hammer.place(i), turned))
        where = f"the shank, {swing:.1f}° under the strike,"
        exact(f"{where} from the tongue's sides", there.distance_to(flange), string_path.TONGUE_CLEAR)
        least(f"{where} from the body", min(there.distance_to(f) for f in still), string_path.SHOULDER_GAP)
        least(f"{where} from the drop screw", there.distance_to(drop), MIN_BY_ARMS)
        floor = min((f for f in there.faces() if f.geom_type == GeomType.PLANE),
                    key=lambda f: abs((f.center() - Vector(px, py, 0)).length - string_path.SLOT_FLOOR))  # fmt: skip
        least(f"{where} its slot's floor from the tongue", floor.distance_to(flange), MIN_IN_SLOT)

    # The regulation. The shank rest felt is built in the keyboard's frame, the plate's parts lifted onto it by rel.
    resting = placed(shank, then(hammer.place(i), shift(dy=rig.rel)))
    felt = faces[REST, 0, "top"][0].bounding_box()
    line = [f for f in resting.faces() if f.geom_type == GeomType.PLANE and abs(f.normal_at(f.center()).Z) < EXACT]
    below = min(line, key=lambda f: f.normal_at(f.center()).Y if f.area > 100 else 1.0)  # the shank's underside
    c, n_ = below.center(), below.normal_at(below.center())
    gaps = [c.Y - (x - c.X) * n_.X / n_.Y - felt.max.Y for x in (felt.min.X, felt.max.X)]
    exact("the shank rest felt, under the shank at rest", min(gaps), action.REST_CLEAR, 1e-5)
    pose = action.pose(rig, action.DIP)
    exact("the crown under the string at the key's dip", action.crown_gap(rig, pose.swing),
          action.LET_OFF + action.DROP, SOLVED)  # fmt: skip
    tip = faces[DROP, 0, "tip"][0].bounding_box()
    lever = action.moved_loop(action.rep_loops(rig)[1], action.body_moves(rig, pose)["rep"])
    touch = action.top_over(lever, tip.min.X, tip.max.X) - rig.rel
    exact("the drop screw's tip, on the repetition lever's felt at the key's dip", tip.min.Y, touch, SOLVED)
    return found
