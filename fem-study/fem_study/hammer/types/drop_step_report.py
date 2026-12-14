from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class DropStepReport:
    """What a drop reports after each time step (felt_drop.py), for the whole hammer.

    The energies bracket the hammer's total energy. The felt's memory makes its stored
    energy ambiguous: its stress is (1 - γ)·q + H, a relaxed spring plus a remembered
    stress fading over τ₀. relaxed_j counts only the relaxed spring, so it is a lower
    bound on the true total; instant_j counts the whole squeeze as if nothing had relaxed,
    an upper bound. The gate's energy rule uses the lower bound, which can't raise a
    false alarm (docs/fem-felt-requirements.md, the gate).
    """

    # Time since first contact, in seconds.
    time_s: float
    # The head's travel towards the face since first contact, in metres: the compression
    # at the crown, as Stulov's u.
    travel_m: float
    # The head's speed towards the face, in m/s; negative once it moves away.
    speed_m_per_s: float
    # The face's force on the hammer, in newtons.
    force_n: float
    # ½·Σ m·v², in joules.
    kinetic_j: float
    # Kinetic + contact + the felt's relaxed energy (1 - γ)·ψ and its rate-free springs, J.
    relaxed_j: float
    # Kinetic + contact + the felt's instant energy ψ and its rate-free springs, J.
    instant_j: float
    # Newton updates the step took (drop_step.py); 0 for the starting state.
    newton_updates: int
    # Wall-clock time the step took, in seconds; 0 for the starting state.
    wall_s: float
    # The deepest any surface node has passed into the face, and the furthest any has
    # crossed the y = 0 symmetry plane, in metres: both should stay tiny (a few µm), or
    # the step's answer isn't physical, whatever Newton says.
    deepest_overlap_m: float
    mirror_crossing_m: float
    # The energy the time integrator has taken out of the whole hammer since the start,
    # in joules, beyond what Newmark's average acceleration would (hammer/drop_integrator_loss.py):
    # 0 with ρ∞ = 1. It's part of the fall in relaxed_j that isn't the felt's own loss.
    integrator_loss_j: float = 0.0
