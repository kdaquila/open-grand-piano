import dataclasses

import pytest

from fem_study.felt_gate.drop_stop_reason import drop_stop_reason
from fem_study.hammer.types.drop_step_report import DropStepReport

ARRIVAL_J = 0.03042
STULOV_PEAK_N = 158.5
HEALTHY = DropStepReport(4e-4, 0.5e-3, 0.3, 150.0, 0.002, 0.025, 0.4, 6, 18.0, 5e-6, 0.0)


def test_a_healthy_step_runs_on() -> None:
    """A step inside every rule doesn't stop the drop."""
    assert drop_stop_reason(HEALTHY, ARRIVAL_J, STULOV_PEAK_N) is None


@pytest.mark.parametrize(
    ("step", "word"),
    [
        (dataclasses.replace(HEALTHY, force_n=3.01 * STULOV_PEAK_N), "force"),
        (dataclasses.replace(HEALTHY, newton_updates=61), "Newton"),
        (dataclasses.replace(HEALTHY, relaxed_j=ARRIVAL_J * 1.0051), "energy"),
        (dataclasses.replace(HEALTHY, deepest_overlap_m=20.1e-6), "into the face"),
        (dataclasses.replace(HEALTHY, mirror_crossing_m=1.1e-6), "symmetry plane"),
        (dataclasses.replace(HEALTHY, travel_m=1.21e-3), "travel"),
        (dataclasses.replace(HEALTHY, time_s=5.01e-3), "time"),
    ],
)
def test_each_rule_trips_just_past_its_limit(step: DropStepReport, word: str) -> None:
    """Each stop rule names itself when its limit is just passed."""
    reason = drop_stop_reason(step, ARRIVAL_J, STULOV_PEAK_N)
    assert reason is not None and word in reason


def test_the_instant_energy_never_stops_a_drop() -> None:
    """Only the relaxed lower bound gates; the instant upper bound may sit far above."""
    step = dataclasses.replace(HEALTHY, instant_j=100 * ARRIVAL_J)
    assert drop_stop_reason(step, ARRIVAL_J, STULOV_PEAK_N) is None


def test_limits_themselves_are_allowed() -> None:
    """The rules trip strictly past their limits, not on them."""
    step = dataclasses.replace(
        HEALTHY, force_n=3 * STULOV_PEAK_N, newton_updates=60, relaxed_j=ARRIVAL_J
    )
    assert drop_stop_reason(step, ARRIVAL_J, STULOV_PEAK_N) is None
