"""How the pinblock hands the strings' pull to the plate (#466): the hand sums (model/pinblock.py) on cases with a known
answer, the lip's fit (model/plate.py), and the frame (strength/pinblock.py) in balance."""

import numpy as np
import pytest

from model import pinblock, plate, string_path
from strength import pinblock as frame
from strength.beams import Frame
from strength.lattice import net


@pytest.fixture(scope="module")
def at() -> plate.FrameAt:
    return string_path.frame_at(string_path.defaults())


def test_the_lip_fits_and_carries_the_pull(at: plate.FrameAt) -> None:
    assert plate.block_lip_problems(at) == []
    assert pinblock.problems(at) == []
    assert all(m > 1.0 for m in pinblock.margins(at).values())


def test_the_lip_bends_as_a_bracket(at: plate.FrameAt, monkeypatch: pytest.MonkeyPatch) -> None:
    """At the web the whole push acts at the bearing's middle: 6 F a / t²."""
    lo, hi = pinblock.bearing(at)
    web = at.pinblock[2]
    want = 6 * 100.0 * (web - (lo + hi) / 2) / plate.BLOCK_LIP[0] ** 2
    assert pinblock.bending(at, 100.0, web) == pytest.approx(want)
    assert pinblock.bending(at, 100.0, lo) == 0.0
    monkeypatch.setattr(plate, "BLOCK_LIP", (10.0, 10.0))
    assert pinblock.bending(at, 100.0, web) == pytest.approx(want * 2.25)


def test_a_lip_too_thin_is_found(at: plate.FrameAt, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plate, "BLOCK_LIP", (12.0, 7.0))
    pinblock.load.cache_clear()
    assert any("bends" in p for p in pinblock.problems(at))
    monkeypatch.undo()
    pinblock.load.cache_clear()


@pytest.mark.parametrize(("name", "value", "says"), [
    ("BLOCK_LIP_DOWN", 40.0, "lower than the pinblock"),
    ("BLOCK_LIP_ROOT", 5.0, "planed edge"),
    ("BLOCK_LIP_Z", (-615.0, 710.0), "ends run into"),
])  # fmt: skip
def test_a_lip_that_does_not_fit_is_found(
    at: plate.FrameAt, monkeypatch: pytest.MonkeyPatch, name: str, value: object, says: str
) -> None:
    monkeypatch.setattr(plate, name, value)
    assert any(says in p for p in plate.block_lip_problems(at))


def test_the_end_grain_counted_is_the_odd_plies(at: plate.FrameAt) -> None:
    lo, hi = pinblock.bearing(at)
    assert 0.0 < pinblock.end_grain(at) < hi - lo


def test_the_webs_tension_in_plain_bending() -> None:
    """A net bent to a round of 10 m along x: E t / 2 / (1 - nu²) / R underneath."""
    f = Frame()
    n = net(f, (0.0, 200.0, 0.0, 200.0), 40.0, lambda x, z: (0.0, plate.WEB), plate.E_IRON, 0.26)
    joints = np.array(f.joints)
    shifts = np.zeros((len(joints), 6))
    shifts[:, 5] = joints[:, 0] / 10_000.0  # turned up more and more along x: hollow above, stretched below
    rows = frame.web_tension(n, joints, shifts, lambda x, z: True)
    assert rows[:, 0] == pytest.approx(plate.E_IRON / (1 - 0.26**2) * plate.WEB / 2 / 10_000.0)


def test_the_lip_the_screws_and_the_bolts_take_the_whole_pull() -> None:
    """On a coarse net: the lip takes most, and it and the fasteners together what the strings pull."""
    found = frame.study(frame.Case(side=30.0))
    assert found.taken > 0.8 * plate.STRING_LOAD
    assert found.taken + sum(found.side.values()) == pytest.approx(plate.STRING_LOAD, rel=0.01)
    assert found.rub <= pinblock.FRICTION[0] * found.taken * 1.06
