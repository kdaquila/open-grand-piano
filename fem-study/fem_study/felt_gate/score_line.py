from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import GOOD_BAND
from fem_study.felt_gate.types.score_line import ScoreLine


@jaxtyped(typechecker=beartype)
def score_line(
    name: str,
    value: float,
    unit: str,
    target: float | None,
    band: tuple[float, float],
    gating: bool,
    note: str,
) -> ScoreLine:
    """A scorecard line: passes if low ≤ value ≤ high; good if within ±10% of the target."""
    low, high = band
    good = None if target is None else abs(value / target - 1) <= GOOD_BAND
    return ScoreLine(name, value, unit, target, low, high, gating, low <= value <= high, good, note)
