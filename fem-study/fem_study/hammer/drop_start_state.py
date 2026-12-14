import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.felt_point_strains import felt_point_strains
from fem_study.felt.squeeze_pk2_stress import squeeze_pk2_stress
from fem_study.felt.stretch_tensor import stretch_tensor
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.drop_start_velocities import drop_start_velocities
from fem_study.hammer.types.drop_model import DropModel
from fem_study.hammer.types.drop_state import DropState


@jaxtyped(typechecker=beartype)
def drop_start_state(model: DropModel, velocity_m_per_s: float) -> DropState:
    """The drop's state at first contact: unstrained, in free flight at Vₕ (m/s).

    No displacement, acceleration or force yet; the felt's squeeze stress is the
    unstrained felt's (zero) and its damper is at rest. Raises ValueError if an unknown
    has no mass, which would make every step singular (a degenerate element?).
    """
    masses = np.asarray(model.masses_kg)
    if np.any(masses <= 0):
        raise ValueError("every unknown needs a positive mass (a degenerate element?)")
    size = masses.shape[0]
    q = np.zeros(size)
    strains = felt_point_strains(drop_displacements(jnp.asarray(q), model), model.geometry)
    eye = jnp.eye(3, dtype=strains.dtype)
    squeeze = squeeze_pk2_stress(stretch_tensor(eye + 2 * strains), model.law)
    return DropState(
        step=0,
        time_s=0.0,
        q_m=q,
        v_m_per_s=drop_start_velocities(model, velocity_m_per_s),
        a_m_per_s2=np.zeros(size),
        pulls_n=np.zeros(size),
        strains=strains,
        squeeze_pa=squeeze,
        damper_pa=jnp.zeros_like(squeeze),
        integrator_loss_j=0.0,
        felt_loss_j=0.0,
        touched=False,
        free_steps=0,
    )
