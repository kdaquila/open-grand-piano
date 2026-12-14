from dataclasses import dataclass

import numpy as np
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class DropState:
    """Everything a meshed drop carries from one time step to the next (felt_drop.py).

    One step (drop_advance.py) takes a DropState to the next, so a drop can be saved at any
    step and resumed from it exactly (felt_gate/save_drop_checkpoint.py). It holds the
    quarter hammer's unknowns and the felt's carried state at every integration point;
    the strains and spring stress follow from q, but are kept so a resumed step starts
    from exactly the same numbers. The losses are the whole hammer's.
    """

    # The step's number; 0 is the starting state, at first contact.
    step: int
    # Time since first contact, in seconds (summed step by step, as the drop always has).
    time_s: float
    # Displacements (m), velocities (m/s) and accelerations (m/s²) of the unknowns.
    q_m: Float[np.ndarray, " unknowns"]
    v_m_per_s: Float[np.ndarray, " unknowns"]
    a_m_per_s2: Float[np.ndarray, " unknowns"]
    # ∂Π/∂q at this step, in newtons: generalized-α weights the forces between steps.
    pulls_n: Float[np.ndarray, " unknowns"]
    # The felt's Green strains at each integration point, its spring stress Sₙ (the
    # spring's second Piola–Kirchhoff stress, tension positive, Pa) and its damper's
    # stress (Pa): the only memory the Kelvin–Voigt law carries (felt/carried_stresses.py).
    strains: Float[Array, "elements points 3 3"]
    spring_pa: Float[Array, "elements points 3 3"]
    damper_pa: Float[Array, "elements points 3 3"]
    # The energy the integrator and the felt's damper have taken so far, in joules.
    integrator_loss_j: float
    felt_loss_j: float
    # Whether the felt has touched the face yet, and how many steps in a row it has been
    # free of it while moving away (the let-go count).
    touched: bool
    free_steps: int
