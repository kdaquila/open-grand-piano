"""The hammer's hinge and what holds it, as CAD solids (#433): the flange (part 44) with its centre pin (44A) and its
screw (44B), the hammer rail it lies on (43), the drop screw through it (45), and the shank rest felt on its rail (40).
Every number is model/string_path.py's (`flange` and the constants over it) or model/action.py's (the drop screw's tip,
`shank_rest`). Axes and units are the model's (mm, x towards the tail, y up, z across towards the treble): the rest felt
and its rail in the keyboard anchor's frame as drawn, the others in the plate's.

- **The flange,** one piece of maple: a foot lying on the whole width of the rail; a body behind the rail, as wide as
  the shank's yoke, its underside relieved to the tongue's level towards the shank; and a tongue, half-round about the
  centre pin, that stands between the arms of the shank's fork. The drop screw goes down through the tongue's root. Its
  edges are sharp.
- **The centre pin,** held fast in the tongue (its hole is the pin's own size), its ends in the shank's two bushings.
- **The flange screw,** down through the foot into the rail, its flat slotted head sunk flush in a recess; plain, with
  no thread, its holes its own size.
- **The drop screw,** plain too: its tip stops the repetition lever, and its slotted top stands above the flange, where
  it's regulated from.

A turned part's side is split where it passes from one neighbour to the next, and the foot's underside from the body's,
so each piece that touches another part has a face, and a name, of its own. Built with cad/hammer.py's booleans."""

import math
from collections.abc import Callable
from dataclasses import asdict, dataclass
from itertools import pairwise

from build123d import Edge, Face, Plane, Solid

from cad.hammer import NEAR, PAST, box, cut, fuse, prism, rod, side, surface
from cad.solids import Body, own
from model import action, section, string_path
from model.placement import SLICE
from model.shapes import Rect

FLANGE, PIN, SCREW, RAIL, DROP, REST = "44", "44A", "44B", "43", "45", "40"
FIXED = (FLANGE, PIN, SCREW, RAIL)  # built from Inputs alone
NAMES = {n: string_path.NAMES[n][0] for n in (FLANGE, PIN, SCREW)} | {
    n: action.NAMES[n][0] for n in (RAIL, DROP, REST)}  # fmt: skip
REST_MATERIALS = ("felt_red", "maple")  # the felt's, then its rail's


@dataclass(frozen=True)
class Inputs:
    """What the flange, its pin, its screw and its rail are built from (mm)."""

    at: string_path.Flange
    drop_x: float  # the drop screw's axis
    wide: float = string_path.YOKE_WIDTH
    tongue: float = string_path.TONGUE
    tongue_half: float = string_path.TONGUE_HALF
    slot: float = string_path.FORK_SLOT  # the shank's, which the pin crosses
    pin: float = string_path.CENTRE_PIN / 2
    screw: float = string_path.FLANGE_SCREW / 2
    head: float = string_path.SCREW_HEAD / 2
    recess: float = string_path.SCREW_RECESS / 2
    screw_slot: tuple[float, float] = string_path.SCREW_SLOT
    drop: float = string_path.DROP_SCREW / 2
    drop_up: float = string_path.DROP_SCREW_UP
    drop_slot: tuple[float, float] = string_path.DROP_SCREW_SLOT
    rail_band: tuple[float, float] = SLICE

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def inputs(v: dict[str, float]) -> Inputs:
    at = string_path.flange(v)
    return Inputs(at, at.pivot[0] - string_path.DROP_SCREW_AT)


@dataclass(frozen=True)
class DropInputs:
    """The drop screw's: the hinge it goes through, and its tip, which the regulation sets."""

    hinge: Inputs
    tip: float

    def key(self) -> dict[str, object]:
        return self.hinge.key() | {"tip": repr(self.tip)}


def drop_inputs(v: dict[str, float]) -> DropInputs:
    rig = section.posed_rig(v)[0]
    return DropInputs(inputs(v), rig.drop_y - rig.rel)


@dataclass(frozen=True)
class RestInputs:
    """The shank rest felt's and its rail's sections, and their band across."""

    felt: Rect
    rail: Rect
    band: tuple[float, float] = SLICE

    def key(self) -> dict[str, object]:
        return {k: repr(v) for k, v in asdict(self).items()}


def rest_inputs(v: dict[str, float]) -> RestInputs:
    return RestInputs(*action.shank_rest(section.posed_rig(v)[0]))


# Building.


def post(x: float, y0: float, y1: float, r: float) -> Solid:
    """An upright cylinder in middle C's plane."""
    return Solid.make_cylinder(r, y1 - y0, Plane(origin=(x, y0, 0), z_dir=(0, 1, 0)))


def bar(x0: float, x1: float, y0: float, y1: float, band: tuple[float, float]) -> Solid:
    """A straight bar across the keyboard."""
    return Solid.make_box(x1 - x0, y1 - y0, band[1] - band[0], Plane(origin=(x0, y0, band[0])))


def joined(pieces: list[Solid], what: str) -> Solid:
    """Pieces end to end, each keeping its own faces."""
    whole = pieces[0]
    for p in pieces[1:]:
        whole = fuse(whole, p, what)
    return whole


def slotted(whole: Solid, x: float, top: float, r: float, slot: tuple[float, float], what: str) -> Solid:
    """A screwdriver's slot across a screw's top."""
    wide, deep = slot
    return cut(whole, box(x - wide / 2, x + wide / 2, top - deep, top + PAST, r + PAST), what)


def flange(i: Inputs) -> Solid:
    a, half, (px, py) = i.at, i.wide / 2, i.at.pivot
    foot = box(a.front, a.step, a.seat, a.foot_top, half)
    profile = [(a.step, a.seat, 0), (a.relief, a.seat, 0), (a.relief, a.under, 0), (a.shoulder, a.under, 0),
               (a.shoulder, a.top, 0), (a.step, a.top, 0)]  # fmt: skip
    body = prism([Edge.make_line(p, q) for p, q in pairwise([*profile, profile[0]])], half)
    t = i.tongue_half
    corners = [(px, py - t, 0), (a.shoulder, py - t, 0), (a.shoulder, py + t, 0), (px, py + t, 0)]
    outline = [Edge.make_line(p, q) for p, q in pairwise(corners)]
    outline.append(Edge.make_three_point_arc(corners[3], (px + t, py, 0), corners[0]))
    whole = joined([foot, body, prism(outline, i.tongue / 2)], "the flange's pieces joined")
    whole = cut(whole, rod(px, py, i.pin, -half, half), "the centre pin's hole")
    whole = cut(whole, post(a.screw_x, a.seat - PAST, a.foot_top + PAST, i.screw), "the flange screw's hole")
    whole = cut(whole, post(a.screw_x, a.under_head, a.foot_top + PAST, i.recess), "its head's recess")
    return cut(whole, post(i.drop_x, a.seat - PAST, a.top + PAST, i.drop), "the drop screw's hole")


def pin(i: Inputs) -> Solid:
    half, slot, tongue = i.wide / 2, i.slot / 2, i.tongue / 2
    ends = (-half, -slot, -tongue, tongue, slot, half)
    return joined([rod(*i.at.pivot, i.pin, a, b) for a, b in pairwise(ends)], "the pin's lengths")


def screw(i: Inputs) -> Solid:
    a, x = i.at, i.at.screw_x
    whole = joined([post(x, a.screw_end, a.seat, i.screw), post(x, a.seat, a.under_head, i.screw),
                    post(x, a.under_head, a.foot_top, i.head)], "the flange screw's lengths")  # fmt: skip
    return slotted(whole, x, a.foot_top, i.head, i.screw_slot, "the flange screw's slot")


def rail(i: Inputs) -> Solid:
    a = i.at
    whole = bar(a.front, a.step, a.rail_bottom, a.seat, i.rail_band)
    return cut(whole, post(a.screw_x, a.screw_end, a.seat + PAST, i.screw), "the flange screw's hole in the rail")


def drop_screw(d: DropInputs) -> Solid:
    i, x = d.hinge, d.hinge.drop_x
    top = i.at.top + i.drop_up
    whole = joined([post(x, y0, y1, i.drop) for y0, y1 in pairwise((d.tip, i.at.under, i.at.top, top))],
                   "the drop screw's lengths")  # fmt: skip
    return slotted(whole, x, top, i.drop, i.drop_slot, "the drop screw's slot")


# Naming: each face for its feature, by where it lies.


def wall(f: Face, x: float) -> str:
    """Which way along the string a wall lies from x."""
    return "front" if x > f.center().X else "rear"


def flange_feature(f: Face, i: Inputs) -> str:
    """The foot's "foot seat" (on the rail), "foot top", "foot front" and two sides; the body's "underside", "top",
    "step" (over the foot, towards the pinblock), "relief end" and "relief" (where its underside comes up to the
    tongue's), "shoulder" (facing the shank, either side of the tongue) and two sides; the tongue's "tongue
    top", "tongue underside", "tongue round" and its sides, "tongue bass|treble"; and "pin hole", "screw hole", "screw
    recess", "recess floor" and "drop screw hole"."""
    kind, d, p = surface(f)
    a, (px, py) = i.at, i.at.pivot
    where = "foot" if a.step - NEAR > p.X else "body" if a.shoulder - NEAR > p.X else "tongue"
    if kind == "cylinder" and where == "foot":
        name = "screw hole" if math.hypot(p.X - a.screw_x, p.Z) < i.screw + NEAR else "screw recess"
    elif kind == "cylinder" and math.hypot(p.X - i.drop_x, p.Z) < i.drop + NEAR:
        name = "drop screw hole"
    elif kind == "cylinder":
        name = "pin hole" if math.hypot(p.X - px, p.Y - py) < i.tongue_half - NEAR else "tongue round"
    elif abs(d.Z) > 0.99:
        name = f"tongue {side(p.Z)}" if where == "tongue" else f"{where} {side(p.Z)} side"
    elif abs(d.X) > 0.99:
        walls = {a.front: "foot front", a.step: "step", a.relief: "relief end", a.shoulder: "shoulder"}
        name = walls[min(walls, key=lambda x: abs(x - p.X))]
    elif d.Y > 0:
        name = {"foot": "foot top" if abs(p.Y - a.foot_top) < NEAR else "recess floor", "body": "top"}.get(
            where, "tongue top")  # fmt: skip
    else:
        body = "underside" if abs(p.Y - a.seat) < NEAR else "relief"
        name = {"foot": "foot seat", "body": body}.get(where, "tongue underside")
    return name


def pin_feature(f: Face, i: Inputs) -> str:
    """ "in the flange", "bare bass|treble" (across the clearance), "in the bushing bass|treble", "bass|treble end"."""
    kind, _, p = surface(f)
    if kind == "plane":
        return f"{side(p.Z)} end"
    if abs(p.Z) < i.tongue / 2:
        return "in the flange"
    return f"{'bare' if abs(p.Z) < i.slot / 2 else 'in the bushing'} {side(p.Z)}"


def slot_feature(f: Face, x: float) -> str:
    """A slotted screw's top's faces."""
    _, d, _ = surface(f)
    return "slot floor" if abs(d.Y) > 0.99 else f"slot {wall(f, x)}"


def screw_feature(f: Face, i: Inputs) -> str:
    """ "end", "in the rail", "in the flange", "under the head", "head side", "head top", "slot front|rear|floor"; the
    slot cuts the head's side and top in two."""
    kind, d, p = surface(f)
    a = i.at
    if kind == "cylinder":
        return "in the rail" if a.seat > p.Y else "in the flange" if a.under_head > p.Y else "head side"
    if abs(d.Y) > 0.99 and abs(p.Y - (a.foot_top - i.screw_slot[1])) > NEAR:
        named = {a.screw_end: "end", a.under_head: "under the head", a.foot_top: "head top"}
        return named[min(named, key=lambda y: abs(y - p.Y))]
    return slot_feature(f, a.screw_x)


def rail_feature(f: Face, i: Inputs) -> str:
    """ "top", "underside", "front", "back", "bass|treble end", "screw hole", "screw hole end"."""
    kind, d, p = surface(f)
    if kind == "cylinder":
        return "screw hole"
    if abs(d.Z) > 0.99:
        return f"{side(p.Z)} end"
    if abs(d.X) > 0.99:
        return "front" if wall(f, i.at.screw_x) == "front" else "back"
    return "underside" if d.Y < 0 else "top" if abs(p.Y - i.at.seat) < NEAR else "screw hole end"


def drop_feature(f: Face, d_: DropInputs) -> str:
    """ "tip", "below the flange", "in the flange", "above the flange", "top", "slot front|rear|floor"."""
    kind, d, p = surface(f)
    i = d_.hinge
    top = i.at.top + i.drop_up
    if kind == "cylinder":
        return "below the flange" if i.at.under > p.Y else "in the flange" if i.at.top > p.Y else "above the flange"
    if abs(d.Y) > 0.99 and abs(p.Y - (top - i.drop_slot[1])) > NEAR:
        return "tip" if d.Y < 0 else "top"
    return slot_feature(f, i.drop_x)


def bar_feature(f: Face, x: float) -> str:
    """A plain bar's: "top", "underside", "front", "rear", "bass|treble end"."""
    _, d, p = surface(f)
    if abs(d.Z) > 0.99:
        return f"{side(p.Z)} end"
    return wall(f, x) if abs(d.X) > 0.99 else "top" if d.Y > 0 else "underside"


BUILD: dict[str, tuple[Callable[[Inputs], Solid], Callable[[Face, Inputs], str]]] = {
    FLANGE: (flange, flange_feature),
    PIN: (pin, pin_feature),
    SCREW: (screw, screw_feature),
    RAIL: (rail, rail_feature),
}


def bodies(number: str, i: Inputs) -> list[Body]:
    """Part 43's, 44's, 44A's or 44B's one solid."""
    build, feature = BUILD[number]
    return [own(build(i), lambda f: feature(f, i))]


def drop_bodies(d: DropInputs) -> list[Body]:
    return [own(drop_screw(d), lambda f: drop_feature(f, d))]


def rest_bodies(r: RestInputs) -> list[Body]:
    """The felt, then its rail (one's middle over the other's)."""
    return [own(bar(s.x, s.x + s.w, s.y, s.y + s.h, r.band), lambda f, s=s: bar_feature(f, s.x + s.w / 2))  # type: ignore[misc]
            for s in (r.felt, r.rail)]  # fmt: skip
