import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.stepping.types.generalized_alpha import GeneralizedAlpha


@jaxtyped(typechecker=beartype)
def alpha_inertia(
    masses_kg: Float[np.ndarray, " unknowns"], weights: GeneralizedAlpha, time_step_s: float
) -> Float[np.ndarray, " unknowns"]:
    """How stiffly a generalized-α step's inertia holds each unknown to its target, in N/m.

    k = (1 - α_m)·m / ((1 - α_f)·β·Δt²): the step's force balance divided by (1 - α_f),
    so the felt's own forces keep their full weight in the step's potential
    (alpha_target.py). 4m/Δt² for the trapezoidal rule (ρ∞ = 1).
    Source: Chung and Hulbert, J. Appl. Mech. 60, 371–375 (1993), as in Acary, INRIA
    RR-8602 (2014), eqs. 27 and 29.
    """
    scale = (1 - weights.alpha_m) / ((1 - weights.alpha_f) * weights.beta * time_step_s**2)
    return scale * masses_kg
