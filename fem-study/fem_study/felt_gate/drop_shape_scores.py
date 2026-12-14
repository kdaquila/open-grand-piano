import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import (
    EXPONENT_BAND,
    MAX_ENERGY_GAIN,
    MAX_INTEGRATOR_LOSS,
    MAX_NEWTON_UPDATES,
)
from fem_study.felt_gate.rising_exponent import rising_exponent
from fem_study.felt_gate.score_line import score_line
from fem_study.felt_gate.types.drop_record import DropRecord
from fem_study.felt_gate.types.score_line import ScoreLine


@jaxtyped(typechecker=beartype)
def drop_shape_scores(record: DropRecord) -> list[ScoreLine]:
    """The drop's lines shown on the scorecard but not gated: the curve's shape and cost.

    p from 10% to 50%, from 5% to 15% and from 85% to 95% of the peak force (the curve at
    its foot and near its peak; rising_exponent.py), the most Newton updates in a step, and
    the energy the time integrator took, over the arrival energy (drop_integrator_loss.py),
    the felt damper's (felt/damper_step_work.py), and what the balance leaves unaccounted:
    arrival - (kinetic + stored + the two losses) at the end, the trapezoid's error on the
    felt's spring, which should be tiny. Records made with the old hereditary law kept no
    felt loss, so those two lines are left out for them.
    """
    u, f = record.travels_m, record.forces_n
    arrival = record.arrival_j
    felt_loss = float(record.felt_loss_j[-1])
    left = arrival - float(record.total_j[-1]) - felt_loss - float(record.integrator_loss_j[-1])
    lines = [
        score_line(
            "exponent p, 10–50%",
            rising_exponent(u, f, 0.1, 0.5),
            "",
            None,
            EXPONENT_BAND,
            False,
            "Stulov's: 3.31",
        ),
        score_line(
            "exponent p, 5–15%",
            rising_exponent(u, f, 0.05, 0.15),
            "",
            None,
            EXPONENT_BAND,
            False,
            "the curve's shape near its foot; Stulov's: 3.42",
        ),
        score_line(
            "exponent p, 85–95%",
            rising_exponent(u, f, 0.85, 0.95),
            "",
            None,
            (1.0, EXPONENT_BAND[1]),
            False,
            "the curve's shape near its peak; Stulov's: 1.87",
        ),
        score_line(
            "most Newton updates in a step",
            float(np.max(record.newton_updates)),
            "",
            None,
            (0.0, float(MAX_NEWTON_UPDATES)),
            False,
            "the stop rule's limit is 60",
        ),
        score_line(
            "integrator's loss",
            100 * float(record.integrator_loss_j[-1]) / record.arrival_j,
            "%",
            None,
            (0.0, 100 * MAX_INTEGRATOR_LOSS),
            False,
            f"of the arrival energy, taken by generalized-α (ρ∞ {record.spectral_radius:g})",
        ),
    ]
    if record.law is None:
        return lines
    return [
        *lines,
        score_line(
            "felt's loss",
            100 * felt_loss / arrival,
            "%",
            None,
            (0.0, 100.0),
            False,
            "of the arrival energy, taken by the felt's damper",
        ),
        score_line(
            "energy unaccounted",
            100 * left / arrival,
            "%",
            None,
            (-100 * MAX_ENERGY_GAIN, 100 * MAX_ENERGY_GAIN),
            False,
            "arrival - (kinetic + stored + the two losses) at the end",
        ),
    ]
