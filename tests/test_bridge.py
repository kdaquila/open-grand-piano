"""The bridge pins' side bearing (model/string_path.py) and the bridge's parts (cad/bridge.py, cad/artifacts.py)."""

import math

import pytest

from cad import artifacts, bridge
from model import section, string_path
from model.shapes import Vec3
from model.string_path import BRIDGE_PIN


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def lines_apart(p: Vec3, d: Vec3, q: Vec3, e: Vec3) -> float:
    """How far apart two lines (through p along d, through q along e) come, in 3D."""
    n = cross(d, e)
    return abs(dot(sub(q, p), n)) / math.sqrt(dot(n, n))


@pytest.mark.parametrize("setting", [{}, {"sideBearing": 0.0}, {"sideBearing": 20.0}, {"bridgePinSideLean": 30.0},
                                     {"bridgePinSpacing": 10.0}])  # fmt: skip
def test_the_wire_touches_each_leaning_pin(setting: dict[str, float]) -> None:
    """Between its pins each string's centre line comes exactly a wire's and a pin's radius from each pin's axis,
    in 3D: the leaning pin's ellipse, not the spec's 'pin radius / cos 20°', which leaves them overlapping."""
    v = {**string_path.defaults(), **setting}
    reach = v["wireDiameter"] / 2 + BRIDGE_PIN / 2
    pins = string_path.bridge_pins(v)
    for k, (leave, arrive, _, _) in enumerate(string_path.strings_behind(v)):
        run = sub(arrive, leave)
        for p in (pins[2 * k], pins[2 * k + 1]):
            assert lines_apart(leave, run, p.at, p.axis) == pytest.approx(reach, abs=1e-9)


def test_the_pins_are_six_named_copies() -> None:
    pins = next(p for p in artifacts.PARTS if p.number == "79")
    assert pins.labels() == [f"79 Bridge pin [{k}]" for k in range(6)]
    bodies = pins.bodies()
    assert all(b.copy is not None for _, b in bodies)
    assert {tuple(b.faces) for _, b in bodies} == {tuple(bodies[0][1].faces)}


@pytest.mark.parametrize("setting", [{}, {"sideBearing": 6.0}, {"sideBearing": 15.0}, {"bridgePinSpacing": 10.0},
                                     {"bridgePinSpacing": 24.0}, {"bridgePinSideLean": 30.0}])  # fmt: skip
def test_the_strings_step_to_the_treble_at_the_bridge(setting: dict[str, float]) -> None:
    """Measured on the solids, followed from the tuning pin to the hitch pin (the owner's decision, #461): behind the
    bridge each string runs to the treble of its speaking length, by side_bearing's offset (within the 0.1 mm the
    wire's bends take it off its straight lines), its hitch pin on that line; its front bridge pin stands on its
    treble side and its rear one on its bass side."""
    v = {**section.defaults(), **setting}
    parts = {p.number: [b for _, b in p.bodies(v)] for p in artifacts.PARTS if p.number in ("62", "77", "79")}
    pins = bridge.pin_order(bridge.inputs(v))
    front_x, y, _ = string_path.strings_3d(v)[1][-1]
    for k, body in enumerate(parts["62"]):
        faces = dict(zip(body.faces, body.solid.faces(), strict=True))
        speaking, rear = (faces[n].axis_of_rotation for n in ("speaking length", "rear segment"))
        assert speaking is not None and rear is not None
        run = speaking.direction.Z / speaking.direction.X
        at_the_bridge = speaking.position.Z + run * (front_x - speaking.position.X)
        after = string_path.side_bearing(v).after
        assert after > 1.0
        assert rear.position.Z - at_the_bridge == pytest.approx(after, abs=0.1)
        assert parts["77"][k].solid.center().Z - at_the_bridge == pytest.approx(after, abs=0.1)
        for pin, solid in zip(pins, parts["79"], strict=True):
            if pin.k != k:
                continue
            side = next(f for f, n in zip(solid.solid.faces(), solid.faces, strict=True) if n == "side, free")
            axis = side.axis_of_rotation
            assert axis is not None
            at_the_wire = axis.position.Z + axis.direction.Z / axis.direction.Y * (y - axis.position.Y)
            if pin.end == "front":
                assert at_the_wire > at_the_bridge + BRIDGE_PIN / 2
            else:
                assert at_the_wire < rear.position.Z - BRIDGE_PIN / 2
