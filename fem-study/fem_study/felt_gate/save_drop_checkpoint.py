import os
from pathlib import Path

import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint


@jaxtyped(typechecker=beartype)
def save_drop_checkpoint(path: Path, checkpoint: DropCheckpoint) -> None:
    """Write a drop's checkpoint to path (.npz), replacing any there, never half-written.

    A typed wrapper around numpy.savez: every array of the state at full precision, so
    load_drop_checkpoint.py gives back exactly the same numbers, and the scalars beside
    them. It writes to a temporary file next to path and then renames it over path
    (os.replace, atomic on one volume), so a run killed mid-write leaves the previous
    checkpoint whole. Writes to disk on purpose.
    """
    state = checkpoint.state
    temporary = path.with_name(path.name + ".writing")
    with temporary.open("wb") as file:
        np.savez(
            file,
            step=np.int64(state.step),
            time_s=np.float64(state.time_s),
            q_m=state.q_m,
            v_m_per_s=state.v_m_per_s,
            a_m_per_s2=state.a_m_per_s2,
            pulls_n=state.pulls_n,
            strains=np.asarray(state.strains),
            squeeze_pa=np.asarray(state.squeeze_pa),
            damper_pa=np.asarray(state.damper_pa),
            integrator_loss_j=np.float64(state.integrator_loss_j),
            felt_loss_j=np.float64(state.felt_loss_j),
            touched=np.bool_(state.touched),
            free_steps=np.int64(state.free_steps),
            commit=np.str_(checkpoint.commit),
            settings_json=np.str_(checkpoint.settings_json),
            record_bytes=np.int64(checkpoint.record_bytes),
        )
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
