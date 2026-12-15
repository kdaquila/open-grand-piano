from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class DropStepReport:
    """What a drop reports after each time step (felt_drop.py), for the whole hammer.

    The energies balance: the arrival's kinetic energy = total_j + felt_loss_j +
    integrator_loss_j, up to the trapezoid's error on the felt's spring. The felt's stored
    energy is its spring's, exactly: the Kelvin–Voigt damper stores nothing
    (docs/fem-felt-requirements.md, the gate).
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
    # Kinetic + contact + the felt's squeeze spring ψ and its rate-free springs, J.
    total_j: float
    # The work the felt's damper has taken since the start, J (felt/damper_step_work.py).
    felt_loss_j: float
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
    # 0 with ρ∞ = 1. It's the part of the fall in total_j that isn't the felt's own loss.
    integrator_loss_j: float = 0.0
    # The step's number, counting the starting state as 0 (a resumed drop carries on
    # counting from its checkpoint's step).
    step: int = 0
