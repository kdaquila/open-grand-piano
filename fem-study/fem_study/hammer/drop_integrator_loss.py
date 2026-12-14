import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy


@jaxtyped(typechecker=beartype)
def drop_integrator_loss(
    masses_kg: Float[np.ndarray, " unknowns"],
    old_velocities: Float[np.ndarray, " unknowns"],
    new_velocities: Float[np.ndarray, " unknowns"],
    step_m: Float[np.ndarray, " unknowns"],
    old_forces_n: Float[np.ndarray, " unknowns"],
    new_forces_n: Float[np.ndarray, " unknowns"],
) -> float:
    """The energy one drop step's integrator took out of the whole hammer, in joules.

    D = -(T_{n+1} - Tₙ) - 4·Δq·½(fₙ + f_{n+1}), with T the whole hammer's kinetic energy
    (drop_kinetic_energy.py), Δq the step and f = ∂Π/∂q the quarter's forces at each end.
    Average-acceleration Newmark (ρ∞ = 1) makes the change in kinetic energy equal the
    forces' trapezoidal work exactly, so D = 0 there; generalized-α with ρ∞ < 1 removes D
    besides. For a linear spring the trapezoidal work is the exact change in stored
    energy, so D is the whole numerical loss; for the felt it is the loss beyond what
    Newmark's own scheme would do, which is what tells the integrator's loss from the
    felt's (docs/fem-felt-requirements.md, the gate).
    Source: our own bookkeeping; compare Acary, INRIA RR-8602 (2014), eqs. 67–68.
    """
    kinetic_change = drop_kinetic_energy(masses_kg, new_velocities) - drop_kinetic_energy(
        masses_kg, old_velocities
    )
    work = 4 * float(step_m @ (0.5 * (old_forces_n + new_forces_n)))
    return -kinetic_change - work
