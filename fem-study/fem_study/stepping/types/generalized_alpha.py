from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class GeneralizedAlpha:
    """The weights of Chung and Hulbert's generalized-α time step (generalized_alpha_weights.py).

    In their convention each weight sits on the old step: x_{n+1-α} = (1 - α)·x_{n+1} + α·xₙ.
    """

    # The spectral radius at infinite ω·Δt it was built from: 1 keeps every mode (the
    # trapezoidal rule, Newmark's average acceleration), smaller damps the unresolved ones.
    spectral_radius: float
    # α_m weights the inertia, α_f the forces, between the old and the new step.
    alpha_m: float
    alpha_f: float
    # Newmark's γ and β for the velocity and displacement updates.
    gamma: float
    beta: float
