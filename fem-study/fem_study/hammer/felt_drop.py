from collections.abc import Callable

import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.hammer.drop_advance import drop_advance
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_start_state import drop_start_state
from fem_study.hammer.drop_stopped_error import DropStoppedError
from fem_study.hammer.face_force import face_force
from fem_study.hammer.types.drop_model import DropModel
from fem_study.hammer.types.drop_state import DropState
from fem_study.hammer.types.drop_step_report import DropStepReport


@jaxtyped(typechecker=beartype)
def felt_drop(
    model: DropModel,
    velocity_m_per_s: float,
    time_step_s: float,
    face_height_m: float,
    progress: Callable[[DropStepReport], None] | None = None,
    let_go_steps: int = 20,
    spectral_radius: float = 1.0,
    start: DropState | None = None,
    checkpoint: Callable[[DropState], None] | None = None,
    checkpoint_every: int = 20,
) -> tuple[Float[np.ndarray, " steps"], Float[np.ndarray, " steps"], Float[np.ndarray, " steps"]]:
    """The meshed hammer striking a rigid face: times (s), head travels (m), forces (N).

    The hammer starts unstrained in free flight at Vₕ, its crown just touching the face
    (drop_start_state.py), or from a saved state (start), and is stepped one state to the
    next (drop_advance.py) by Chung and Hulbert's generalized-α method with spectral
    radius ρ∞: ρ∞ = 1 is Newmark's average acceleration, which keeps every mode, and
    ρ∞ < 1 damps the modes far too fast for the step (the lightest felt nodes', ringing
    at MHz). The force is the whole hammer's, 4× the quarter's. Runs until the felt has
    let go of the face: no force for let_go_steps steps in a row with the head moving
    away. One step isn't enough, since on a coarse mesh the force can drop to zero
    between nodes while the felt is still squeezed.
    progress, if given, is called with the starting state's report (not when resuming:
    that step is already recorded) and then after each step (types/drop_step_report.py).
    It may raise RuntimeError to stop a run going wrong. checkpoint, if given, is called
    with the state every checkpoint_every steps, after progress has seen the step.
    A step that doesn't converge, or a stop from progress, raises DropStoppedError
    (drop_stopped_error.py) with the state the step started from. The arrays returned start
    at the starting or resumed state. Every unknown must have mass.
    """
    state = drop_start_state(model, velocity_m_per_s) if start is None else start
    force = 0.0
    if start is not None:
        force = 4 * face_force(jnp.asarray(state.q_m), model, face_height_m)
    elif progress is not None:
        kinetic = drop_kinetic_energy(np.asarray(model.masses_kg), state.v_m_per_s)
        speed = float(state.v_m_per_s[-1])
        progress(DropStepReport(0.0, 0.0, speed, 0.0, kinetic, kinetic, 0.0, 0, 0.0, 0.0, 0.0))
    times, travels, forces = [state.time_s], [float(state.q_m[-1])], [force]
    while state.step < 100_000:
        stepped = drop_advance(state, model, time_step_s, face_height_m, spectral_radius)
        if stepped is None:
            reason = f"a drop step didn't converge at {state.time_s * 1e3:.3f} ms"
            raise DropStoppedError(reason, state, None)
        following, report = stepped
        if progress is not None:
            try:
                progress(report)
            except RuntimeError as stop:
                raise DropStoppedError(str(stop), state, report) from stop
        state = following
        times.append(report.time_s)
        travels.append(report.travel_m)
        forces.append(report.force_n)
        if checkpoint is not None and state.step % checkpoint_every == 0:
            checkpoint(state)
        if state.free_steps >= let_go_steps:
            break
    return np.array(times), np.array(travels), np.array(forces)
