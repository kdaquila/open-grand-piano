"""The frame solver (strength/) against cases with a known answer, and the plate's frame against its own sums."""

import math
from collections.abc import Callable
from itertools import pairwise

import numpy as np
import pytest

from model import pinblock, plate, string_path
from strength import plate_frame as pf
from strength.beams import Frame, Shape, Solver, Stiff, stiff
from strength.lattice import net

E, NU = 96_500.0, 0.26
G = E / 2 / (1 + NU)
UP, ALONG, ACROSS = (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
FIXED = 1e12


def row(frame: Frame, n: int, long: float, s: Stiff, slope: float = 0.0) -> list[int]:
    """A straight beam along x (turned in plan by `slope`) in n pieces."""
    c, t = math.cos(slope), math.sin(slope)
    joints = [frame.joint((long * i / n * c, 0.0, long * i / n * t)) for i in range(n + 1)]
    for a, b in pairwise(joints):
        frame.beam(a, b, s)
    return joints


def hold(frame: Frame, joint: int, ways: tuple[tuple[float, float, float], ...]) -> None:
    for way in ways:
        frame.spring([(joint, 1.0)], frame.joints[joint], way, FIXED, "held")


def clamp(frame: Frame, joint: int) -> None:
    """Holds a joint in every way, by three points on stiff arms."""
    x, y, z = frame.joints[joint]
    for at, ways in (((x, y, z), (UP, ALONG, ACROSS)), ((x + 1e2, y, z), (UP, ACROSS)), ((x, y, z + 1e2), (UP,))):
        for way in ways:
            frame.spring([(joint, 1.0)], at, way, FIXED, "held")


SHAPE = Shape(((50.0, 0.0, 16.0), (20.0, 16.0, 50.0)))


def test_a_section_is_the_plates_own() -> None:
    assert SHAPE.area == pytest.approx(plate.LONG.area)
    assert SHAPE.vertical == pytest.approx(plate.LONG.vertical)
    assert SHAPE.sideways == pytest.approx(plate.LONG.sideways)


@pytest.mark.parametrize("slope", [0.0, 0.6])
def test_a_cantilever_bends_and_shears(slope: float) -> None:
    """PL³/3EI + PL/GA up, PL³/3EI across, TL/GJ in twist, at any angle in plan."""
    s, long, p = stiff(SHAPE, E, G), 600.0, 1000.0
    f = Frame()
    joints = row(f, 3, long, s, slope)
    clamp(f, joints[0])
    end = [(joints[-1], 1.0)]
    f.load(end, f.joints[joints[-1]], (0.0, p, 0.0))
    x = Solver(f).solve(bows=False)
    assert x.shifts[joints[-1], 1] == pytest.approx(p * long**3 / 3 / s.vertical + p * long / s.shear, rel=1e-4)
    side = p * long**3 / 3 / s.sideways + p * long / s.shear
    f.loads = [(end, f.joints[joints[-1]], (-p * math.sin(slope), 0.0, p * math.cos(slope)))]
    x = Solver(f).solve(bows=False)
    assert np.linalg.norm(x.shifts[joints[-1], [0, 2]]) == pytest.approx(side, rel=1e-4)


def test_an_off_centre_push_bends_a_strut_more_as_it_bows() -> None:
    """The secant formula: the middle's moment is P·e / cos(L/2·√(P/EI))."""
    s, long, p, off = Stiff(1e9, 3e10, 3e11, 1e10), 1400.0, 60_000.0, 10.0
    f = Frame()
    joints = row(f, 16, long, s)
    hold(f, joints[0], (UP, ALONG, ACROSS))
    hold(f, joints[-1], (UP, ACROSS))
    f.spring([(joints[0], 1.0)], (0.0, 0.0, 100.0), UP, FIXED, "no twist")
    for n, way in ((joints[0], 1.0), (joints[-1], -1.0)):
        x, _, z = f.joints[n]
        f.load([(n, 1.0)], (x, off, z), (way * p, 0.0, 0.0))
    solved = Solver(f).solve()
    assert abs(solved.ends[7, 11]) == pytest.approx(p * off / math.cos(long / 2 * math.sqrt(p / s.vertical)), rel=1e-3)


@pytest.mark.parametrize(("clamped", "k"), [(False, 1.0), (True, 0.699156)])
def test_a_strut_buckles_at_eulers_load(clamped: bool, k: float) -> None:
    """π²EI/(kL)², pinned at both ends and clamped at one; closer as it's divided finer."""
    s, long = Stiff(1e9, 3e10, 3e11, 1e10), 1400.0
    errors = []
    for n in (4, 8, 16):
        f = Frame()
        joints = row(f, n, long, s)
        hold(f, joints[-1], (UP, ACROSS))
        if clamped:
            clamp(f, joints[0])
        else:
            hold(f, joints[0], (UP, ALONG, ACROSS))
            f.spring([(joints[0], 1.0)], (0.0, 0.0, 100.0), UP, FIXED, "no twist")
        f.load([(joints[-1], 1.0)], f.joints[joints[-1]], (-1.0, 0.0, 0.0))
        (load, _), *_ = Solver(f).buckles()
        errors.append(abs(load / (math.pi**2 * s.vertical / (k * long) ** 2) - 1))
    assert errors[0] > errors[1] > errors[2]
    assert errors[2] < 1e-4


def test_a_tied_joint_moves_on_a_stiff_arm() -> None:
    """A load on a tied joint is the same as the load on its arm, and everything balances."""
    f = Frame()
    joints = row(f, 4, 400.0, stiff(SHAPE, E, G))
    clamp(f, joints[0])
    arm = f.joint((400.0, 50.0, 30.0))
    f.tie(arm, [(joints[-1], 0.5), (joints[-2], 0.5)])
    f.load([(arm, 1.0)], (420.0, 50.0, 30.0), (100.0, -200.0, 300.0))
    s = Solver(f)
    x = s.solve(bows=False)
    f.loads = [([(joints[-1], 0.5), (joints[-2], 0.5)], (420.0, 50.0, 30.0), (100.0, -200.0, 300.0))]
    assert x.shifts == pytest.approx(Solver(f).solve(bows=False).shifts, rel=1e-9)
    loads, held = s.balance(x)
    assert loads + held == pytest.approx(np.zeros(6), abs=1e-2)


def flat_iron(long: float, wide: float, thick: float) -> Callable[[float, float], tuple[float, float] | None]:
    return lambda x, z: (0.0, thick) if 0 <= x <= long and 0 <= z <= wide else None


def test_a_net_of_beams_stretches_and_bends_as_a_plate() -> None:
    """A square plate held up at its edges under an even load sinks 0.00406·qL⁴/D in the middle (Poisson's ratio 0.3;
    Timoshenko and Woinowsky-Krieger, Theory of Plates and Shells, 2nd ed., 1959, Table 8),
    closer as the net is finer."""
    long, thick, nu = 1000.0, 10.0, 0.3
    errors = []
    for n in (10, 40):
        f = Frame()
        side = long / n
        plate = net(f, (0.0, long, 0.0, long), side, flat_iron(long, long, thick), E, nu)  # fmt: skip
        flat = [(x, z) for x, z in plate.places.values()]
        hi_x = max(x for x, _ in flat)
        for q, (x, z) in plate.places.items():
            if min(x, hi_x - x) < 0.01 or not -0.01 < z < long + 0.01:  # one line a side: two would clamp it
                hold(f, q, (UP,))
            f.load([(q, 1.0)], (x, 0.0, z), (0.0, -(side**2) * math.sqrt(3) / 2 * 1e-3, 0.0))
        first = next(iter(plate.places))
        hold(f, first, (ALONG, ACROSS))
        hold(f, max(plate.places, key=lambda q: plate.places[q][1]), (ALONG,))
        shifts = Solver(f).solve(bows=False).shifts
        want = 0.00406 * 1e-3 * long**4 / (E * thick**3 / 12 / (1 - nu**2))
        errors.append(abs(-shifts[:, 1].min() / want - 1))
    assert errors[1] < 0.06
    assert errors[1] < errors[0]


def test_a_strip_of_net_stretches_as_iron_does() -> None:
    f = Frame()
    wide, long, thick = 400.0, 1200.0, 9.0
    side = 25.0
    strip = net(f, (0.0, long, 0.0, wide), side, flat_iron(long, wide, thick), E, NU)  # fmt: skip
    ends = {
        k: [q for q, (x, _) in strip.places.items() if abs(x - k) < 1.0] for k in {x for x, _ in strip.places.values()}
    }
    lo, hi = min(ends), max(ends)
    for q in ends[lo]:
        hold(f, q, (ALONG, UP))
    hold(f, ends[lo][0], (ACROSS,))
    for q in ends[hi]:
        hold(f, q, (UP,))
        f.load([(q, 1.0)], f.joints[q], (1e5 / len(ends[hi]), 0.0, 0.0))
    x = Solver(f).solve(bows=False)
    gone = np.mean([x.shifts[q, 0] for q in ends[hi]])
    assert gone == pytest.approx(1e5 * (hi - lo) / (E * wide * thick), rel=0.03)


@pytest.fixture(scope="module")
def at() -> plate.FrameAt:
    return string_path.frame_at(string_path.defaults())


@pytest.fixture(scope="module")
def study(at: plate.FrameAt) -> pf.Result:
    return pf.study(at)


def test_the_strings_pull_is_the_whole_pull_and_lands_on_iron(at: plate.FrameAt) -> None:
    every = pf.pulls(at)
    assert sum(p.force for p in every) == pytest.approx(plate.STRING_LOAD)
    assert all(pf.iron_hitch(at, 1.0)(p.back[0], p.back[2]) for p in every)
    assert all(pf.iron_web(at, 1.0)(p.front[0], p.front[2]) for p in every)


def test_the_struts_push_back_as_hard_as_the_strings_pull(at: plate.FrameAt, study: pf.Result) -> None:
    """Across a cut between the web and the hitch plate: the struts and the wall against the strings, along the piano
    and across the keyboard; and all the loads and supports add up to nothing."""
    iron, strings = pf.across(study, 550.0), pf.strings_across(at)
    assert iron[[0, 2]] == pytest.approx(strings[[0, 2]], abs=200.0)
    loads, held = study.solver.balance(study.solver.solve(bows=False))
    assert loads + held == pytest.approx(np.zeros(6), abs=1.0)


def test_the_plates_frame_settles_as_its_divided_finer(at: plate.FrameAt, study: pf.Result) -> None:
    """Half the beams' length: each strut's push within 1 kN, its highest tension within 6 MPa."""
    fine = pf.study(at, pf.Assumed(step=15.0), buckling=False)
    for s in plate.STRUTS:
        a, b = study.members[s.name], fine.members[s.name]
        assert a.push == pytest.approx(b.push, abs=1000.0)
        assert a.tension == pytest.approx(b.tension, abs=6.0)


def test_what_misses_the_iron_is_an_error(study: pf.Result) -> None:
    x, z = plate.openings()[0][0]
    assert study.frame.hitch.on(x, z)
    with pytest.raises(ValueError, match="flat iron"):
        study.frame.hitch.on(1200.0, 2000.0)


def test_the_iron_breaks_before_the_frame_buckles_or_never(study: pf.Result, monkeypatch: pytest.MonkeyPatch) -> None:
    assert 1.0 < pf.breaks_at(study) < study.buckles
    monkeypatch.setattr(pf, "BREAKS", 1e9)
    assert pf.breaks_at(study) == math.inf


def test_a_strut_alone_buckles_later_than_the_whole_frame(study: pf.Result) -> None:
    assert all(study.members[s.name].buckles >= study.buckles for s in plate.STRUTS)


def test_every_strut_keeps_to_the_owners_limit(study: pf.Result) -> None:
    """70 N/mm² in tension at the most, a third of what the iron breaks at (#465)."""
    assert all(study.members[s.name].tension <= pinblock.IRON_LIMIT for s in plate.STRUTS)


def test_a_treble_struts_bending_is_what_statics_says(at: plate.FrameAt, study: pf.Result) -> None:
    """Its push times how far its centre stands over the strings' line, within a third: the rest is what the hitch plate
    and the other struts hold."""
    s = plate.STRUTS[4]
    c = study.members[s.name]
    shape = pf.strut_shape(s, at, c.tension_at - 1.0)
    near = min(pf.pulls(at), key=lambda p: abs(p.back[2] - s.z(p.back[0])))
    (x0, y0, _), (x1, y1, _) = near.front, near.back
    arm = shape.middle - (y0 + (y1 - y0) * (c.tension_at - x0) / (x1 - x0))
    by_hand = c.push * arm * shape.corners[-1][0] / shape.vertical
    assert c.bend == pytest.approx(by_hand, rel=1 / 3)
