import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped


@jaxtyped(typechecker=beartype)
def rising_exponent(
    compressions_m: Float[np.ndarray, " steps"],
    forces_n: Float[np.ndarray, " steps"],
    low: float,
    high: float,
) -> float:
    """The exponent p of the rising force: F ∝ uᵖ fitted between two shares of the peak.

    A straight-line fit of ln F against ln u over the samples from the start up to the
    peak force whose force lies between low·F_max and high·F_max. It stops at the peak:
    after it the force falls while the felt is still squeezed, as the memory relaxes,
    which would drag the fit down. The gate uses 10% to 90% (Stulov's drop at 1.3 m/s:
    3.13); the requirements page, "How p is read" (decided 2026-12-13).
    """
    peak = int(np.argmax(forces_n))
    rising_u, rising_f = compressions_m[: peak + 1], forces_n[: peak + 1]
    top = float(forces_n[peak])
    chosen = (rising_f >= low * top) & (rising_f <= high * top) & (rising_u > 0)
    slope = np.polyfit(np.log(rising_u[chosen]), np.log(rising_f[chosen]), 1)[0]
    return float(slope)
