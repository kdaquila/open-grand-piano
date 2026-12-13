from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import (
    MAX_ENERGY_GAIN,
    MAX_FORCE_OVER_STULOV,
    MAX_MIRROR_CROSSING_M,
    MAX_NEWTON_UPDATES,
    MAX_OVERLAP_M,
    MAX_TIME_S,
    MAX_TRAVEL_M,
)
from fem_study.hammer.types.drop_step_report import DropStepReport


@jaxtyped(typechecker=beartype)
def drop_stop_reason(report: DropStepReport, arrival_j: float, stulov_peak_n: float) -> str | None:
    """Why the gate's drop should stop after this step, or None if it looks healthy.

    The stop rules (docs/fem-felt-requirements.md, the gate), checked in order:
    - force: F > 3 · Stulov's peak force at the same speed and mass;
    - Newton: more than 60 updates in one step (normal is a handful);
    - energy: kinetic + contact + the felt's relaxed energy above (1 + 0.5%) · ½·M·V².
      The relaxed energy is a lower bound on what the hammer holds
      (types/drop_step_report.py), so this rule can't trip on a healthy drop;
    - a physical answer: no surface node more than 20 µm into the face, or more than 1 µm
      across the y = 0 symmetry plane;
    - backstops: head travel past 1.2 mm or time past 5 ms.
    arrival_j is ½·M·V² in joules, stulov_peak_n Stulov's peak in newtons.
    """
    gain = report.relaxed_j / arrival_j - 1
    rules = [
        (
            report.force_n > MAX_FORCE_OVER_STULOV * stulov_peak_n,
            f"force {report.force_n:.1f} N > {MAX_FORCE_OVER_STULOV:g} × Stulov's peak",
        ),
        (
            report.newton_updates > MAX_NEWTON_UPDATES,
            f"Newton took {report.newton_updates} updates (> {MAX_NEWTON_UPDATES})",
        ),
        (
            gain > MAX_ENERGY_GAIN,
            f"energy {gain:+.2%} above arrival (> {MAX_ENERGY_GAIN:.1%})",
        ),
        (
            report.deepest_overlap_m > MAX_OVERLAP_M,
            f"a node {report.deepest_overlap_m * 1e6:.1f} µm into the face (> 20 µm)",
        ),
        (
            report.mirror_crossing_m > MAX_MIRROR_CROSSING_M,
            f"a node {report.mirror_crossing_m * 1e6:.1f} µm past the symmetry plane",
        ),
        (
            report.travel_m > MAX_TRAVEL_M,
            f"travel {report.travel_m * 1e3:.3f} mm > {MAX_TRAVEL_M * 1e3:.1f} mm",
        ),
        (
            report.time_s > MAX_TIME_S,
            f"time past {MAX_TIME_S * 1e3:.0f} ms without letting go",
        ),
    ]
    for tripped, reason in rules:
        if tripped:
            return reason
    return None
