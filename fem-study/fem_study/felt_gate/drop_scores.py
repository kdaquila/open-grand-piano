import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.band_around import band_around
from fem_study.felt_gate.contact_time import contact_time
from fem_study.felt_gate.drop_shape_scores import drop_shape_scores
from fem_study.felt_gate.gate_drop_settings import (
    COMPRESSION_BAND,
    CONTACT_BAND,
    CONTACT_FLOOR,
    EXPONENT_BAND,
    MAX_ENERGY_GAIN,
    PEAK_FORCE_BAND,
    REBOUND_BAND,
)
from fem_study.felt_gate.rising_exponent import rising_exponent
from fem_study.felt_gate.score_line import score_line
from fem_study.felt_gate.types.drop_record import DropRecord
from fem_study.felt_gate.types.score_line import ScoreLine
from fem_study.felt_gate.types.stulov_targets import StulovTargets


@jaxtyped(typechecker=beartype)
def drop_scores(record: DropRecord, stulov: StulovTargets) -> list[ScoreLine]:
    """The gate's lines read from a drop's record, against Stulov's drop: gated, then shown.

    Gated (the requirements page's gate table): contact time above 1% of the peak force,
    peak force, maximum compression, the rising force's exponent p (10% to 90%), the
    rebound ratio (the last step's outgoing speed over the arriving one; the record ends
    20 force-free steps after letting go) and the largest total energy (kinetic and
    stored) over the arrival energy. Then the lines shown, not gated (drop_shape_scores.py).
    """
    t, u, f = record.times_s, record.travels_m, record.forces_n
    contact, peak, deepest = contact_time(t, f, CONTACT_FLOOR), float(np.max(f)), float(np.max(u))
    rebound = -float(record.speeds_m_per_s[-1]) / record.velocity_m_per_s
    gain = float(np.max(record.total_j)) / record.arrival_j - 1
    target_contact, target_peak = stulov.contact_s * 1e3, stulov.peak_force_n
    target_deepest = stulov.max_compression_m * 1e3

    gated = [
        score_line(
            "contact time",
            contact * 1e3,
            "ms",
            target_contact,
            band_around(target_contact, CONTACT_BAND),
            True,
            "above 1% of the peak force; ±20%, S1's swing",
        ),
        score_line(
            "peak force",
            peak,
            "N",
            target_peak,
            band_around(target_peak, PEAK_FORCE_BAND),
            True,
            "±25%",
        ),
        score_line(
            "maximum compression",
            deepest * 1e3,
            "mm",
            target_deepest,
            band_around(target_deepest, COMPRESSION_BAND),
            True,
            "±20%; reached after the peak force",
        ),
        score_line(
            "exponent p, 10–90%",
            rising_exponent(u, f, 0.1, 0.9),
            "",
            stulov.exponent,
            EXPONENT_BAND,
            True,
            "rising force, up to the peak; R1's range",
        ),
        score_line(
            "rebound ratio",
            rebound,
            "",
            stulov.rebound_ratio,
            REBOUND_BAND,
            True,
            "outgoing over arriving speed; below 1 (H5)",
        ),
        score_line(
            "energy gain",
            gain * 100,
            "%",
            None,
            (-100.0, MAX_ENERGY_GAIN * 100),
            True,
            "largest kinetic + stored energy over arrival",
        ),
    ]
    return gated + drop_shape_scores(record)
