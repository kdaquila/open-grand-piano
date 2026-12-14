import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt_gate.fit_settings import FIT_TOLERANCES
from fem_study.felt_gate.types.stulov_targets import StulovTargets


@jaxtyped(typechecker=beartype)
def fit_misses(outcome: StulovTargets, target: StulovTargets) -> Float[np.ndarray, "3"]:
    """The drop's misses on contact time, peak force and maximum compression, scaled.

    Each is ln(ours / Stulov's) over its tolerance (fit_settings.py), so |miss| ≤ 1 is
    inside Stulov's accuracy and the three weigh alike. Logs, so a miss of +x and one of
    -x/(1 + x) count the same.
    """
    ours = [outcome.contact_s, outcome.peak_force_n, outcome.max_compression_m]
    his = [target.contact_s, target.peak_force_n, target.max_compression_m]
    return np.log(np.array(ours) / np.array(his)) / np.array(FIT_TOLERANCES)
