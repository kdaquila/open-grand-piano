"""The bridge pins' side bearing (model/string_path.py) and the bridge's parts (cad/bridge.py, cad/artifacts.py)."""

import math

import pytest

from cad import artifacts
from model import string_path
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
