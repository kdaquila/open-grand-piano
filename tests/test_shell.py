"""The rim's outline (model/shell.py): one fair curve near its readings, and as smooth wherever a part follows it."""

import math
from itertools import pairwise

import pytest

from model import case, plate, shell
from model.placement import TAIL_CLEAR
from model.shapes import Point

STEP = 20.0  # mm along the line between the places its bend is taken
STILL = 0.05  # degrees a step: a bend smaller than this has no direction
# How far in from the rim's outside each part follows it round the whole edge.
DEPTHS = {
    "the lid": -shell.LID_OVERHANG,
    "the rim's outside": 0.0,
    "the outer rim's inside": shell.RIM,
    "the plate's edge": shell.RIM + TAIL_CLEAR,
    "the plate bolts": shell.RIM + shell.INNER_RIM / 2,
    "the inner rim's inside": shell.RIM_TOTAL,
    "the beams' ends": shell.RIM_TOTAL + case.BACK,
    "the rim flange's inner edge": shell.RIM + TAIL_CLEAR + plate.RIM_FLANGE,
}


def bends(line: list[Point]) -> list[float]:
    """How far the line turns, degrees, at places evenly spaced STEP or so along it (+ round the tail's way)."""
    pts = plate.spaced(line, round(sum(math.dist(a, b) for a, b in pairwise(line)) / STEP) + 1)
    ways = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in pairwise(pts)]
    return [math.degrees(math.remainder(b - a, math.tau)) for a, b in pairwise(ways)]


def turnovers(line: list[Point]) -> int:
    """How many times the line changes the way it bends."""
    signs = [b > 0 for b in bends(line) if abs(b) > STILL]
    return sum(a != b for a, b in pairwise(signs))


def jump(line: list[Point]) -> float:
    """The most its bend changes from one step to the next."""
    return max(abs(a - b) for a, b in pairwise(bends(line)))


def off(p: Point, line: list[Point]) -> float:
    """How far p is from the line."""

    def to(a: Point, b: Point) -> float:
        ex, ez = b[0] - a[0], b[1] - a[1]
        t = ((p[0] - a[0]) * ex + (p[1] - a[1]) * ez) / (ex * ex + ez * ez)
        t = min(max(t, 0.0), 1.0)
        return math.dist(p, (a[0] + t * ex, a[1] + t * ez))

    return min(to(a, b) for a, b in pairwise(line))


@pytest.mark.parametrize("depth", DEPTHS.values(), ids=DEPTHS.keys())
def test_the_line_bends_evenly(depth: float) -> None:
    line = shell.inset(depth)
    assert turnovers(line) == 2  # into the bent side, and out of it towards the treble corner
    assert jump(line) < (3.0 if depth <= 0 else 10.0)  # 1.6 at the rim's outside, 8.0 at the flange's tight corner
    assert len(line) == len(shell.outline())  # no loop had to be cut off it: it never bends tighter than it's deep


def test_the_row_of_round_openings_turns_over_once() -> None:
    row = plate.stretch(shell.inset(plate.HOLES_IN)[::-1], *plate.HOLES_AT)
    assert turnovers(row) == 1
    assert jump(row) < 1.5


def test_a_spline_through_every_reading_fails() -> None:
    """The outline as it was before #459: the checks above must see its waves."""
    pts = [shell.station(x, z) for x, z in shell.STATIONS]
    first, last = shell.outline()[0], shell.outline()[-1]
    ends = (pts[0][0] - 100.0, pts[0][1]), (pts[-1][0] - 100.0, pts[-1][1])
    line = [first, *shell.catmull_rom([ends[0], *pts, ends[1]], 12), last]
    assert turnovers(line) > 2
    assert jump(line) > 10.0


def test_the_outline_keeps_near_its_readings() -> None:
    rim = shell.outline()
    assert max(off(shell.station(x, z), rim) for x, z in shell.STATIONS) < 8.0  # the readings are good to about 10


def test_the_outline_keeps_its_size() -> None:
    rim = shell.outline()
    assert max(x for x, _ in rim) - shell.KEY_SLIP_X == pytest.approx(shell.RIM_LENGTH, abs=0.05)
    assert max(z for _, z in rim) == pytest.approx(shell.TREBLE_SIDE)
    assert min(z for _, z in rim) == pytest.approx(shell.BASS_SIDE)
