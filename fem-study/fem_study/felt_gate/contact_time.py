import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped


@jaxtyped(typechecker=beartype)
def contact_time(
    times_s: Float[np.ndarray, " steps"], forces_n: Float[np.ndarray, " steps"], floor: float
) -> float:
    """How long the force stays above a share of its peak, in seconds.

    From the first to the last sample above floor · F_max, each end placed by straight-
    line interpolation between the samples either side of the crossing, so it doesn't
    move in whole steps. The gate counts above 1% of the peak (the requirements page):
    counted from zero force the time would hang on the felt's last, faint touches, which
    on a mesh arrive node by node.
    """
    level = floor * float(np.max(forces_n))
    above = np.flatnonzero(forces_n > level)
    first, last = int(above[0]), int(above[-1])
    start, end = float(times_s[first]), float(times_s[last])
    if first > 0:
        f0, f1 = forces_n[first - 1], forces_n[first]
        start = float(np.interp(level, [f0, f1], [times_s[first - 1], times_s[first]]))
    if last + 1 < len(forces_n):
        f0, f1 = forces_n[last + 1], forces_n[last]
        end = float(np.interp(level, [f0, f1], [times_s[last + 1], times_s[last]]))
    return end - start
