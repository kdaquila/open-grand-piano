from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.contact_time import contact_time
from fem_study.felt_gate.gate_drop_settings import CONTACT_FLOOR
from fem_study.felt_gate.rising_exponent import rising_exponent
from fem_study.felt_gate.types.drop_record import DropRecord
from fem_study.felt_gate.types.stulov_targets import StulovTargets


@jaxtyped(typechecker=beartype)
def drop_outcome(record: DropRecord) -> StulovTargets:
    """What a meshed drop did, read from its record as the gate reads it (drop_scores.py).

    Contact above 1% of the peak force (s), peak force (N), maximum head travel (m), the
    rising force's exponent from 10% to 90% of its peak, and the rebound ratio (the last
    step's outgoing speed over the arriving one), in Stulov's targets' shape, so the two
    compare field by field.
    """
    t, u, f = record.times_s, record.travels_m, record.forces_n
    return StulovTargets(
        contact_s=contact_time(t, f, CONTACT_FLOOR),
        peak_force_n=float(f.max()),
        max_compression_m=float(u.max()),
        exponent=rising_exponent(u, f, 0.1, 0.9),
        rebound_ratio=-float(record.speeds_m_per_s[-1]) / record.velocity_m_per_s,
    )
