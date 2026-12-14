import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.stepping.types.generalized_alpha import GeneralizedAlpha


@jaxtyped(typechecker=beartype)
def alpha_kinematics(
    new_unknowns: Float[np.ndarray, " unknowns"],
    predicted: Float[np.ndarray, " unknowns"],
    velocities: Float[np.ndarray, " unknowns"],
    accelerations: Float[np.ndarray, " unknowns"],
    weights: GeneralizedAlpha,
    time_step_s: float,
) -> tuple[Float[np.ndarray, " unknowns"], Float[np.ndarray, " unknowns"]]:
    """The new step's velocities and accelerations, once its unknowns have converged.

    a_{n+1} = (q_{n+1} - q̂)/(β·Δt²), v_{n+1} = vₙ + Δt·((1 - γ)·aₙ + γ·a_{n+1}), with q̂
    from alpha_predictor.py. Units follow the unknowns (m/s, m/s²).
    Source: Newmark (1959); Chung and Hulbert, J. Appl. Mech. 60 (1993), eq. 2.
    """
    dt = time_step_s
    new_accelerations = (new_unknowns - predicted) / (weights.beta * dt**2)
    gamma = weights.gamma
    new_velocities = velocities + dt * ((1 - gamma) * accelerations + gamma * new_accelerations)
    return new_velocities, new_accelerations
