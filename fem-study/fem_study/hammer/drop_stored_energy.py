import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.hammer.drop_energy import drop_energy
from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def drop_stored_energy(
    unknowns: Float[np.ndarray, " unknowns"],
    model: DropModel,
    face_height_m: float,
) -> float:
    """The energy the whole hammer's felt and the face's contact spring hold, in joules.

    4 · [Σ_points W·V + Σ_surface ½·k·A·g²]: drop_energy.py
    with no carried stress and the step factor 1, so only the springs count: the felt's
    damper stores nothing (types/drop_step_report.py).
    """
    carried = jnp.zeros((*model.geometry.point_volumes.shape, 3, 3), dtype=model.masses_kg.dtype)
    stored = drop_energy(jnp.asarray(unknowns), model, carried, 1.0, face_height_m)
    return 4 * float(stored)
