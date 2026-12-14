import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt_gate.contact_time import contact_time
from fem_study.felt_gate.gate_drop_settings import CONTACT_FLOOR
from fem_study.felt_gate.rising_exponent import rising_exponent
from fem_study.felt_gate.types.stulov_targets import StulovTargets


@jaxtyped(typechecker=beartype)
def stulov_targets(
    times_s: Float[np.ndarray, " steps"],
    compressions_m: Float[np.ndarray, " steps"],
    forces_n: Float[np.ndarray, " steps"],
    velocity_m_per_s: float,
) -> StulovTargets:
    """The gate's targets from Stulov's drop (hammer/stulov_hammer_drop.py's output).

    The rebound ratio is his outgoing speed over the arriving one, the outgoing speed read
    from the compression's last two samples (the felt lets go there).
    """
    dt = float(times_s[1] - times_s[0])
    outgoing = -float(compressions_m[-1] - compressions_m[-2]) / dt
    return StulovTargets(
        contact_s=contact_time(times_s, forces_n, CONTACT_FLOOR),
        peak_force_n=float(np.max(forces_n)),
        max_compression_m=float(np.max(compressions_m)),
        exponent=rising_exponent(compressions_m, forces_n, 0.1, 0.9),
        rebound_ratio=outgoing / velocity_m_per_s,
    )
