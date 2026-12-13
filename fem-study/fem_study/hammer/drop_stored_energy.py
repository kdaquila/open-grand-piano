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
    squeeze_share: float,
    face_height_m: float,
) -> float:
    """The energy the whole hammer's felt and the face's contact spring hold, in joules.

    4 · [Σ_points (s·ψ + the rate-free springs)·V + Σ_surface ½·k·A·g²]: drop_energy.py
    with no carried stress and the squeeze's energy ψ scaled by s. s = 1 - γ counts only
    the relaxed spring, a lower bound on what the felt holds; s = 1 counts the whole
    squeeze as if none had relaxed, an upper bound (types/drop_step_report.py).
    """
    carried = jnp.zeros_like(model.axes)
    stored = drop_energy(jnp.asarray(unknowns), model, carried, squeeze_share, face_height_m)
    return 4 * float(stored)
