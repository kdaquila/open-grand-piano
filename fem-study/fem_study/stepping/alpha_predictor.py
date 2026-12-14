import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.stepping.types.generalized_alpha import GeneralizedAlpha


@jaxtyped(typechecker=beartype)
def alpha_predictor(
    unknowns: Float[np.ndarray, " unknowns"],
    velocities: Float[np.ndarray, " unknowns"],
    accelerations: Float[np.ndarray, " unknowns"],
    weights: GeneralizedAlpha,
    time_step_s: float,
) -> Float[np.ndarray, " unknowns"]:
    """Where the unknowns would land with no new acceleration: q̂ = qₙ + Δt·vₙ + Δt²·(½ - β)·aₙ.

    Newmark's displacement update is q_{n+1} = q̂ + β·Δt²·a_{n+1}, so the new acceleration
    is (q_{n+1} - q̂)/(β·Δt²) (alpha_kinematics.py). Units follow the unknowns (m, m/s,
    m/s²). Source: Newmark (1959); Chung and Hulbert (1993), eq. 2.
    """
    dt, beta = time_step_s, weights.beta
    return unknowns + dt * velocities + dt**2 * (0.5 - beta) * accelerations
