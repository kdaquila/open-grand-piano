import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped


@jaxtyped(typechecker=beartype)
def drop_kinetic_energy(
    masses_kg: Float[np.ndarray, " unknowns"], velocities_m_per_s: Float[np.ndarray, " unknowns"]
) -> float:
    """The whole hammer's kinetic energy, in joules, from its meshed quarter's.

    T = 4 · ½·Σ m·v², the masses and velocities those of the quarter's unknowns
    (types/drop_model.py).
    """
    return float(4 * 0.5 * np.sum(masses_kg * velocities_m_per_s**2))
