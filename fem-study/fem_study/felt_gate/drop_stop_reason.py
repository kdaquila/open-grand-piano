from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import (
    MAX_ENERGY_GAIN,
    MAX_FORCE_OVER_STULOV,
    MAX_NEWTON_UPDATES,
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
    - backstops: head travel past 1.2 mm or time past 5 ms.
    arrival_j is ½·M·V² in joules, stulov_peak_n Stulov's peak in newtons.
    """
    if report.force_n > MAX_FORCE_OVER_STULOV * stulov_peak_n:
        return f"force {report.force_n:.1f} N > {MAX_FORCE_OVER_STULOV:g} × Stulov's peak"
    if report.newton_updates > MAX_NEWTON_UPDATES:
        return f"Newton took {report.newton_updates} updates (> {MAX_NEWTON_UPDATES})"
    gain = report.relaxed_j / arrival_j - 1
    if gain > MAX_ENERGY_GAIN:
        return f"energy {gain:+.2%} above arrival (> {MAX_ENERGY_GAIN:.1%})"
    if report.travel_m > MAX_TRAVEL_M:
        return f"travel {report.travel_m * 1e3:.3f} mm > {MAX_TRAVEL_M * 1e3:.1f} mm"
    if report.time_s > MAX_TIME_S:
        return f"time past {MAX_TIME_S * 1e3:.0f} ms without letting go"
    return None
