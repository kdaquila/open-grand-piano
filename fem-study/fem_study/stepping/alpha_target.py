import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.stepping.types.generalized_alpha import GeneralizedAlpha


@jaxtyped(typechecker=beartype)
def alpha_target(
    predicted: Float[np.ndarray, " unknowns"],
    accelerations: Float[np.ndarray, " unknowns"],
    old_forces_n: Float[np.ndarray, " unknowns"],
    masses_kg: Float[np.ndarray, " unknowns"],
    inertia_n_per_m: Float[np.ndarray, " unknowns"],
    weights: GeneralizedAlpha,
) -> Float[np.ndarray, " unknowns"]:
    """The point a generalized-α step's inertia pulls the unknowns toward, in metres.

    The step's balance, with the forces weighted between the steps (the "generalized
    trapezoidal" form) and fₙ the old step's forces (∂Π/∂q there, so -fₙ pushes):
        (1 - α_m)·m·a_{n+1} + α_m·m·aₙ + (1 - α_f)·f(q_{n+1}) + α_f·fₙ = 0,
    with a_{n+1} = (q_{n+1} - q̂)/(β·Δt²), is ∂/∂q of
        Π(q) + ½·Σ k·(q - q̃)²,  q̃ = q̂ - (α_m·m·aₙ + α_f·fₙ) / ((1 - α_f)·k),
    k from alpha_inertia.py and q̂ from alpha_predictor.py. So the step stays a minimum,
    solved as before (hammer/drop_step.py). With ρ∞ = 1 and m·aₙ = -fₙ, as after a
    converged trapezoidal step, q̃ = q̂: Newmark's average-acceleration target. Every mass
    must be positive.
    Source: Chung and Hulbert, J. Appl. Mech. 60, 371–375 (1993); the generalized
    trapezoidal force, Erlicher, Bonaventura and Bursi, Comput. Mech. 28, 83–104 (2002)
    (abstract read).
    """
    pull = weights.alpha_m * masses_kg * accelerations + weights.alpha_f * old_forces_n
    return predicted - pull / ((1 - weights.alpha_f) * inertia_n_per_m)
