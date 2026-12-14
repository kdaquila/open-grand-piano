from pathlib import Path

import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint
from fem_study.hammer.types.drop_state import DropState


@jaxtyped(typechecker=beartype)
def load_drop_checkpoint(path: Path) -> DropCheckpoint:
    """Read a drop's checkpoint written by save_drop_checkpoint.py, exactly as saved.

    A typed wrapper around numpy.load (no pickles allowed). The felt's arrays come back as
    JAX arrays, as the drop carries them; float64 survives the trip bit for bit.
    """
    with np.load(path, allow_pickle=False) as data:
        state = DropState(
            step=int(data["step"]),
            time_s=float(data["time_s"]),
            q_m=np.array(data["q_m"]),
            v_m_per_s=np.array(data["v_m_per_s"]),
            a_m_per_s2=np.array(data["a_m_per_s2"]),
            pulls_n=np.array(data["pulls_n"]),
            strains=jnp.asarray(data["strains"]),
            squeeze_pa=jnp.asarray(data["squeeze_pa"]),
            damper_pa=jnp.asarray(data["damper_pa"]),
            integrator_loss_j=float(data["integrator_loss_j"]),
            felt_loss_j=float(data["felt_loss_j"]),
            touched=bool(data["touched"]),
            free_steps=int(data["free_steps"]),
        )
        return DropCheckpoint(
            state=state,
            commit=str(data["commit"]),
            settings_json=str(data["settings_json"]),
            record_bytes=int(data["record_bytes"]),
        )
