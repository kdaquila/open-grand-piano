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

from collections.abc import Callable
from dataclasses import dataclass, replace

from build123d import Plane

from model import string_path


@dataclass(frozen=True)
class Cut:
    name: str
    plane: Plane
    seen: str  # where it's seen from, for the drawing's caption
    beyond: str  # the side drawn beyond the cut
    # What the cut is about, as a box in the plane's frame (x0, y0, x1, y1): the default window, before its
    # margin, when no --frame is given. None: every solid the plane cuts.
    around: tuple[float, float, float, float] | None = None


def middle_c(v: dict[str, float]) -> Cut:
    """The vertical plane along middle C's middle string (from its agraffe hole to the bridge, where it runs
    straight along x), seen from the treble: the keyboard on the left, the tail on the right."""
    z = string_path.HOLES[1]
    if z != string_path.STRINGS[1]:
        raise ValueError("middle C's middle string doesn't run square to the keyboard: its cut needs a turned plane")
    return Cut("middle C", Plane(origin=(0, 0, z), x_dir=(1, 0, 0), z_dir=(0, 0, 1)), "the treble", "bass")


def middle_c_behind_the_bridge(v: dict[str, float]) -> Cut:
    """The vertical plane along middle C's middle string's rear segment, from its rear bridge pin to its hitch pin
    (it runs straight along x there, offset to the bass by the side bearing: side_bearing's after), seen from the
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


CUTS: dict[str, Callable[[dict[str, float]], Cut]] = {
    "middle C": middle_c,
    "across the agraffe": across_the_agraffe,
    "middle C behind the bridge": middle_c_behind_the_bridge,
    "middle C at the counter-bearing": middle_c_at_the_counter_bearing,
    "plan at the hitch pins": plan_at_the_hitch_pins,
    "across the rear felt": across_the_rear_felt,
}


def cut(name: str, v: dict[str, float]) -> Cut:
    """A cut by its name, case aside."""
    for known, make in CUTS.items():
        if known.lower() == name.strip().lower():
            return make(v)
    raise KeyError(f"no cut named {name!r}; the cuts: {', '.join(repr(n) for n in CUTS)}")
