"""The named cuts: the planes the 2D sections are cut along, each named for what it cuts and placed from
model/'s numbers, never by hand. To add one, write a function from the parameters to a Cut and list it in
CUTS (.claude/rules/cad.md, "The 2D sections").

A Cut's plane is a build123d Plane in the model's frame (mm, x towards the tail, y up, z across towards the
treble). Its normal points at the viewer: the drawing shows the cut faces in the plane and what lies beyond
it, on the far side. Its x and y directions are the drawing's right and up, so a point's drawing coordinates
are plane.to_local_coords(point). Each cut puts its origin where the drawing reads in the model's own
millimetres: "middle C" at z's zero and "middle C behind the bridge" at x's and y's, so the drawing's (x, y) are
the model's; "across the agraffe" at x's place, so the drawing's (x, y) are the model's (z, y); "plan at the hitch
pins" at y's, so the drawing's (x, y) are the model's (z, x); "across the rear felt" on the middle string, so the
drawing's x is the model's z and its y the height above that string."""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from build123d import Plane

from model import action, agraffe, frame, plate, section, string_path, wire_path


@dataclass(frozen=True)
class Cut:
    name: str
    plane: Plane
    seen: str  # where it's seen from, for the drawing's caption
    beyond: str  # the side drawn beyond the cut
    # What the cut is about, as a box in the plane's frame (x0, y0, x1, y1): the default window, before its
    # margin, when no --frame is given. None: every solid the plane cuts.
    around: tuple[float, float, float, float] | None = None
    frame: tuple[str, ...] = ()  # the parts it frames unless --frame says otherwise (none: every solid it cuts)
    # Parts not in CAD yet drawn as outlines, from their profiles at rest, so the cut's parts read against them; each
    # stops being drawn once it's a CAD part.
    outlined: tuple[str, ...] = ()
    # The anchor (section.ANCHORS) whose drawn frame the plane is written in; parts hanging from another are lifted
    # to where they stand from it.
    anchor: str = "plate"
    # The pose it's drawn in, the action's parts moved with their bodies; None: at rest.
    pose: action.Pose | None = None


def middle_c(v: dict[str, float]) -> Cut:
    """The vertical plane along middle C's middle string (from its agraffe hole to the bridge, where it runs
    straight along x), seen from the treble: the keyboard on the left, the tail on the right."""
    z = string_path.HOLES[1]
    if z != string_path.STRINGS[1]:
        raise ValueError("middle C's middle string doesn't run square to the keyboard: its cut needs a turned plane")
    return Cut("middle C", Plane(origin=(0, 0, z), x_dir=(1, 0, 0), z_dir=(0, 0, 1)), "the treble", "bass")


def middle_c_behind_the_bridge(v: dict[str, float]) -> Cut:
    """The vertical plane along middle C's middle string's rear segment, from its rear bridge pin to its hitch pin
    (it runs straight along x there, offset to the treble by the side bearing: side_bearing's after), seen from the
    treble: the bridge on the left, the tail on the right."""
    z = string_path.STRINGS[1] + string_path.side_bearing(v).after
    (x0, y0, _), (x1, _, _) = string_path.rear_3d(v)[1]
    pin = string_path.hitch_pins(v)[1]
    # The window: the rear segment, from the bridge pin to the hitch pin, and the pin's whole height (the plane
    # may cut parts far forward, at the keyboard end, which would shrink the hitch pin to a speck).
    around = (x0, pin.plate - string_path.HITCH_PIN_DEPTH, x1 + string_path.HITCH_PIN / 2, max(y0, pin.plate +
              string_path.HITCH_PIN_UP))  # fmt: skip
    return Cut("middle C behind the bridge", Plane(origin=(0, 0, z), x_dir=(1, 0, 0), z_dir=(0, 0, 1)), "the treble",
               "bass", around)  # fmt: skip


def plan_at_the_hitch_pins(v: dict[str, float]) -> Cut:
    """The level plane through middle C's hitch pins halfway up their free length, seen from above: the bridge at
    the bottom, the tail at the top, the bass on the left. The drawing's (x, y) are the model's (z, x)."""
    p = string_path.hitch_pins(v)[1]
    y = p.plate + string_path.HITCH_PIN_UP / 2
    return Cut("plan at the hitch pins", Plane(origin=(0, y, 0), x_dir=(0, 0, 1), z_dir=(0, 1, 0)), "above", "below")


def middle_c_at_the_counter_bearing(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane, framed on the front segment: from the middle string's coil to just behind the agraffe,
    from below the plate's low level to above the coil, so the bank, its round (the counter-bearing), the felt over
    it and the string coming down into the agraffe read."""
    g = string_path.geometry(v)
    around = (g.T[0] - 5.0, string_path.PLATE_Y - 3.0, string_path.AGRAFFE_X + 8.0, g.T[1] + 5.0)
    return replace(middle_c(v), name="middle C at the counter-bearing", around=around)


def middle_c_at_the_backcheck(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane, framed on the backcheck: from the key its wire stands in to the hammer head's tail, at
    rest, over the wire. The key is outlined from its profile until it's CAD."""
    rig = section.posed_rig(v)[0]
    b = action.backcheck(rig)
    head = action.head_tail(rig, rig.g.swing)
    points = [*(p for s in b.leather for p in s.chords()), *head, b.path[0].at(0)[:2]]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    around = (min(xs) - 12.0, min(ys) - 4.0, max(xs) + 4.0, max(ys) + 14.0)
    return replace(middle_c(v), name="middle C at the backcheck", around=around,
                   outlined=("15",), anchor="keyboard")  # fmt: skip


def middle_c_in_check(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane with the hammer in check (action.caught): the key at its dip and the hammer's tail on the
    backcheck, framed from the key to the string."""
    rig = section.posed_rig(v)[0]
    p = action.caught(rig)
    foot = action.backcheck(rig).path[0].at(0)
    x, crown = action.hammer_at(rig, p.swing, v["hammerDistance"], v["bore"])
    around = (x - 32.0, foot[1] - 4.0, x + 52.0, crown + action.BACKCHECK_CATCH + 4.0)
    return replace(middle_c(v), name="middle C in check", around=around, outlined=("15",), anchor="keyboard", pose=p)


def across_the_agraffe(v: dict[str, float]) -> Cut:
    """The vertical plane square to the strings through the agraffe's axis, seen from the keyboard: the bass on
    the left, the treble on the right."""
    x = string_path.AGRAFFE_X
    return Cut("across the agraffe", Plane(origin=(x, 0, 0), x_dir=(0, 0, 1), z_dir=(-1, 0, 0)), "the keyboard", "tail")


def across_the_rear_felt(v: dict[str, float]) -> Cut:
    """The plane square to middle C's middle string through the rear felt's middle, seen from the keyboard: the
    bass on the left, the treble on the right, the strip woven over and under the strings' crossings. Its origin is
    at z's zero and on the middle string, so the drawing's x is the model's z and its y the height above that
    string, square to it."""
    p, q = string_path.rear_3d(v)[1]
    x = string_path.rear_felt_at(v)
    y = p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0])
    t = (q[0] - p[0], q[1] - p[1], 0.0)
    return Cut("across the rear felt", Plane(origin=(x, y, 0), x_dir=(0, 0, 1), z_dir=(-t[0], -t[1], 0)),
               "the keyboard", "tail")  # fmt: skip


def plan_at_the_bridge(v: dict[str, float]) -> Cut:
    """The level plane through the strings' centres where they lie on the bridge's top, seen from above: the
    bridge pins' sections, the cells' lands, notches, step walls and the ribs between the pockets beyond, and the side
    bearing. The drawing's x is the model's x (the keyboard on the left), its y the model's -z (the bass at the top).
    It frames the pins and the bridge: the plane also cuts the agraffe, far towards the keyboard."""
    y = string_path.geometry(v).F[1]
    return Cut("plan at the bridge", Plane(origin=(0, y, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0)), "above", "below",
               frame=("79", "80"))  # fmt: skip


def across_the_front_bridge_pins(v: dict[str, float]) -> Cut:
    """The upright plane square to the strings through the front bridge pins' contact points (each pin's axis
    there, at the wire's centre height), seen from the keyboard: the pins' sideways lean, the bass on the left."""
    x = string_path.geometry(v).F[0]
    return Cut("across the front bridge pins", Plane(origin=(x, 0, 0), x_dir=(0, 0, 1), z_dir=(-1, 0, 0)),
               "the keyboard", "tail")  # fmt: skip


def across_the_front_notch(v: dict[str, float]) -> Cut:
    """The upright plane square to the strings through middle C's front notch, where it lies beside the treble
    neighbour's rear notch (halfway between middle C's front row and that neighbour's rear row, string_path.cell_step
    along), seen from the keyboard: the two pockets either side of the rib between them (its sides the two rows' step
    walls), and the bass neighbour's deeper front notch beyond the front row's bass step wall. The bass on the left."""
    rows = {e: sum(p.cap[0] for p in string_path.bridge_pins(v) if p.end == e) / 3 for e in ("front", "rear")}
    x = (rows["front"] + rows["rear"] - string_path.cell_step()) / 2
    return Cut("across the front notch", Plane(origin=(x, 0, 0), x_dir=(0, 0, 1), z_dir=(-1, 0, 0)),
               "the keyboard", "tail", frame=("79", "80"))  # fmt: skip


def middle_c_through_its_bridge_pins(v: dict[str, float]) -> Cut:
    """The upright plane along the strings through both of middle C's middle string's bridge pins (halfway across
    between where their axes cross the bridge's top), seen from the treble: the top's roof along the string, its land
    between the pins, the facets and slopes out to the bridge's edges. The drawing's (x, y) are the model's."""
    pins = [p for p in string_path.bridge_pins(v) if p.k == 1]
    z = sum(p.cap[2] for p in pins) / len(pins)
    return Cut("middle C through its bridge pins", Plane(origin=(0, 0, z), x_dir=(1, 0, 0), z_dir=(0, 0, 1)),
               "the treble", "bass", frame=("79", "80"))  # fmt: skip


def along_the_bridge(v: dict[str, float]) -> Cut:
    """The upright plane along the bridge, at its line's angle, through the middle of middle C's land
    (string_path.cell_across), seen from the keyboard's side: the cells' lands at full height and their notches
    stepping between them, the sawtooth the bridge's angle to the strings makes. Its origin is that cell's middle on
    the floor, so the drawing's x runs along the bridge towards the treble from there and its y is the model's."""
    z = string_path.cell_across(v).middle
    a, g = math.radians(string_path.BRIDGE_ANGLE), string_path.geometry(v)
    x = (g.F[0] + g.R[0]) / 2
    plane = Plane(origin=(x, 0, z), x_dir=(-math.cos(a), 0, math.sin(a)), z_dir=(-math.sin(a), 0, -math.cos(a)))
    return Cut("along the bridge", plane, "the keyboard's side", "tail", frame=("79", "80"))


def across_the_hammers_hinge(v: dict[str, float]) -> Cut:
    """The plane square to the hammer's shank at rest, through its centre pin's axis, seen from the keyboard: the
    shank's fork, its bushings on the pin and the flange's tongue between its arms, the bass on the left. Its origin is
    the pin, so the drawing's x is the model's z and its y the height above the pin, square to the shank."""
    u = shank_direction(v)
    w, top = string_path.YOKE_WIDTH / 2, max(v["shankThickness"] / 2, string_path.TONGUE_HALF) + 1.0
    low = string_path.knuckle_at(v["shankThickness"])[1] - string_path.KNUCKLE  # the knuckle, beyond
    return Cut("across the hammer's hinge", Plane(origin=(*string_path.geometry(v).pivot, 0), x_dir=(0, 0, 1),
               z_dir=(-u[0], -u[1], 0)), "the keyboard", "tail", around=(-w, low, w, top))  # fmt: skip


def along_the_hammers_shank(v: dict[str, float]) -> Cut:
    """The plane along the hammer's shank at rest and across it, through its centre pin's axis, seen from above: the
    fork's two arms, their bushings and the slot, its yoke narrowing to the shank, and the tenon through the head on its
    pin. Its origin is the pin, so the drawing's x runs out along the shank from there and its y is the model's -z (the
    bass at the top)."""
    u = shank_direction(v)
    w, end = string_path.YOKE_WIDTH / 2, v["hammerDistance"] + string_path.HEAD_THICK / 2
    return Cut("along the hammer's shank", Plane(origin=(*string_path.geometry(v).pivot, 0), x_dir=(*u, 0),
               z_dir=(-u[1], u[0], 0)), "above", "below", around=(-v["shankThickness"] / 2, -w, end, w))  # fmt: skip


def middle_c_at_the_knuckle(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane at the hammer's knuckle, seen from the treble: its core, the strip up through its covering
    into the shank, and the slot's floor in front of it."""
    k = string_path.geometry(v).hammer(*string_path.knuckle_at(v["shankThickness"]))
    r = string_path.KNUCKLE
    return replace(middle_c(v), name="middle C at the knuckle",
                   around=(k[0] - 1.6 * r, k[1] - 1.1 * r, k[0] + 1.6 * r, k[1] + 3.0 * r))  # fmt: skip


def middle_c_at_the_hammers_flange(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane at the hammer's flange, at rest: its foot screwed down on the hammer rail, the drop screw
    down through its tongue's root, and the tongue round the centre pin. The plate and the pinblock over
    it are cut; the let-off rail, and the repetition lever with its felt under it, are outlined from their profiles
    until they're CAD."""
    at = string_path.flange(v)
    around = (at.front - 3.0, at.rail_bottom - 6.0, at.pivot[0] + 20.0, at.top + 8.0)
    return replace(middle_c(v), name="middle C at the hammer's flange", around=around,
                   outlined=("41", "35", "38"))  # fmt: skip


def middle_c_at_the_pinblock(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane round the whole pinblock: the web over it, the front flange in front, the plate's lip its
    rear presses on, and the hammer's flange under that; the repetition lever and its felt outlined until they're
    CAD."""
    at = string_path.frame_at(v)
    rear, bottom, top = at.pinblock
    around = (plate.FRONT - 8.0, bottom - 14.0, rear + 52.0, top + plate.FLANGE_UP + 14.0)
    return replace(middle_c(v), name="middle C at the pinblock", around=around, outlined=("35", "38"))


def across_a_strut(v: dict[str, float]) -> Cut:
    """The upright plane square to the plate's middle strut, halfway between the bar and the hitch plate, seen from the
    keyboard: the strut's slim rib standing on its wider foot, and the rounds between them."""
    at = string_path.frame_at(v)
    strut = next(s for s in plate.STRUTS if s.name == "middle strut")
    x = (plate.at_bar(strut) + strut.joints[-1]) / 2
    slope = strut.z(x + 1.0) - strut.z(x)
    under, top = plate.strut_heights(strut, at, x)
    square = math.hypot(1.0, slope)
    around = (-strut.section.foot, under - 25.0, strut.section.foot, top + 10.0)
    return Cut("across a strut", Plane(origin=(x, 0, strut.z(x)), x_dir=(-slope / square, 0, 1 / square),
               z_dir=(-1 / square, 0, -slope / square)), "the keyboard", "tail", around)  # fmt: skip


def middle_c_at_the_tuning_pins(v: dict[str, float]) -> Cut:
    """The upright plane along the strings through the middle string's tuning pin's axis, seen from the treble: middle
    C's column of three pins, the outer two's axes PIN_LEAN off it, in their holes in the pinblock and through the
    plate's web, their coils round them."""
    axis = wire_path.tuning_pins(v)[1]
    rear, bottom, _ = string_path.frame_at(v).pinblock
    top = string_path.PIN_PLATE + 31.0
    return replace(middle_c(v), name="middle C at the tuning pins",
                   plane=Plane(origin=(0, 0, axis.eye[2]), x_dir=(1, 0, 0), z_dir=(0, 0, 1)),
                   around=(string_path.PINBLOCK_FRONT - 12.0, bottom - 4.0, rear + 8.0, top))  # fmt: skip


def plan_at_the_tuning_pins(v: dict[str, float]) -> Cut:
    """The level plane just over the coils, seen from above: middle C's three tuning pins in their column, cut, and
    each string leaving its coil on the pin's treble side and running down past the nearer pins to the agraffe. The
    tail is up and the treble on the right, as at the hitch pins."""
    pins = wire_path.tuning_pins(v)
    y = max(p.eye[1] for p in pins) + string_path.TUNING_PIN_EYE + v["wireDiameter"]
    xs, zs = [p.eye[0] for p in pins], [p.eye[2] for p in pins]
    around = (min(zs) - 12.0, min(xs) - 10.0, max(zs) + 14.0, string_path.AGRAFFE_X + agraffe.DIAMETER / 2)
    return Cut("plan at the tuning pins", Plane(origin=(0, y, 0), x_dir=(0, 0, 1), z_dir=(0, 1, 0)), "above", "below",
               around=around)  # fmt: skip


def fastener_at(v: dict[str, float], number: str, boss: str) -> frame.Fastener:
    """The plate's fastener `number` in the boss of that name."""
    return next(f for f in frame.fasteners(number, string_path.frame_at(v)) if f.boss == boss)


def fastener_by_middle_c(v: dict[str, float], number: str) -> frame.Fastener:
    """The plate's fastener `number` nearest middle C's plane."""
    return min(frame.fasteners(number, string_path.frame_at(v)), key=lambda f: abs(f.at[1]))


def along_a_fastener(name: str, f: frame.Fastener, low: float, side: float,
                     outlined: tuple[str, ...] = ()) -> Cut:  # fmt: skip
    """The upright plane along the strings through the axis of one of the plate's fasteners, seen from the treble: from
    `low` under its end to 12 mm over its seat, `side` either way."""
    x, z = f.at
    return Cut(name, Plane(origin=(0, 0, z), x_dir=(1, 0, 0), z_dir=(0, 0, 1)), "the treble", "bass",
               (x - side, f.end - low, x + side, f.seat + 12.0), outlined=outlined)  # fmt: skip


def through_a_front_edge_bolt(v: dict[str, float]) -> Cut:
    """The front edge bolt beside the first treble strut: its head on its pad behind the front flange, its shank clear
    in the iron and held in the pinblock."""
    return along_a_fastener("through a front edge bolt", fastener_at(v, frame.FRONT_EDGE, "front edge 4"), 14.0, 32.0)


def through_a_web_screw(v: dict[str, float]) -> Cut:
    """The web screw nearest middle C, to the bass of its tuning pins, cut across the strings, square to its slot (along
    them the cut would lie in the slot, and the head look sunk): its head flush in its countersink, its shank clear in
    the web and held in the pinblock."""
    f = fastener_by_middle_c(v, frame.WEB)
    x, z = f.at
    return Cut("through a web screw", Plane(origin=(x, 0, 0), x_dir=(0, 0, 1), z_dir=(-1, 0, 0)), "the keyboard",
               "tail", (z - 28.0, f.end - 14.0, z + 28.0, f.seat + 12.0))  # fmt: skip


def through_a_nose_bolt(v: dict[str, float]) -> Cut:
    """The nose bolt at the middle strut's foot: its nut on the strut, its rod down past the soundboard towards its
    beam. The soundboard's section (one all along the board) is outlined from its profile until it's CAD; the beam
    can't be, as its profile is cut at middle C."""
    return along_a_fastener(
        "through a nose bolt", fastener_at(v, frame.NOSE, "middle strut's foot"), 6.0, 60.0, ("81",)
    )


def middle_c_at_the_plate_bolt(v: dict[str, float]) -> Cut:
    """ "middle C"'s plane at the tail: the plate bolt that stands in it, its head on the rim flange, down the middle
    of its support dowel and past its foot. The soundboard and the rim are outlined from their profiles until they're
    CAD."""
    return along_a_fastener(
        "middle C at the plate bolt", fastener_by_middle_c(v, frame.RIM), 8.0, 40.0, ("81", "100A", "100")
    )


def shank_direction(v: dict[str, float]) -> tuple[float, float]:
    """The hammer's shank's direction at rest, in the section, from its centre pin towards the head."""
    g = string_path.geometry(v)
    a = g.slope - math.radians(g.swing)
    return math.cos(a), math.sin(a)


CUTS: dict[str, Callable[[dict[str, float]], Cut]] = {
    "middle C": middle_c,
    "across the agraffe": across_the_agraffe,
    "middle C behind the bridge": middle_c_behind_the_bridge,
    "middle C at the counter-bearing": middle_c_at_the_counter_bearing,
    "middle C at the backcheck": middle_c_at_the_backcheck,
    "middle C in check": middle_c_in_check,
    "plan at the hitch pins": plan_at_the_hitch_pins,
    "across the rear felt": across_the_rear_felt,
    "plan at the bridge": plan_at_the_bridge,
    "across the front bridge pins": across_the_front_bridge_pins,
    "middle C through its bridge pins": middle_c_through_its_bridge_pins,
    "along the bridge": along_the_bridge,
    "across the front notch": across_the_front_notch,
    "across the hammer's hinge": across_the_hammers_hinge,
    "along the hammer's shank": along_the_hammers_shank,
    "middle C at the knuckle": middle_c_at_the_knuckle,
    "middle C at the hammer's flange": middle_c_at_the_hammers_flange,
    "middle C at the pinblock": middle_c_at_the_pinblock,
    "across a strut": across_a_strut,
    "middle C at the tuning pins": middle_c_at_the_tuning_pins,
    "plan at the tuning pins": plan_at_the_tuning_pins,
    "through a front edge bolt": through_a_front_edge_bolt,
    "through a web screw": through_a_web_screw,
    "through a nose bolt": through_a_nose_bolt,
    "middle C at the plate bolt": middle_c_at_the_plate_bolt,
}


def cut(name: str, v: dict[str, float]) -> Cut:
    """A cut by its name, case aside."""
    for known, make in CUTS.items():
        if known.lower() == name.strip().lower():
            return make(v)
    raise KeyError(f"no cut named {name!r}; the cuts: {', '.join(repr(n) for n in CUTS)}")
