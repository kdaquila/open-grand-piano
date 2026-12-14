import time
from collections.abc import Callable

import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt.carried_stresses import carried_stresses
from fem_study.felt.felt_point_stretches import felt_point_stretches
from fem_study.felt.squeeze_pk2_stress import squeeze_pk2_stress
from fem_study.felt.step_fraction import step_fraction
from fem_study.felt.updated_memory import updated_memory
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.drop_gradient import drop_gradient
from fem_study.hammer.drop_integrator_loss import drop_integrator_loss
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_start_velocities import drop_start_velocities
from fem_study.hammer.drop_step import drop_step
from fem_study.hammer.drop_stored_energy import drop_stored_energy
from fem_study.hammer.face_force import face_force
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.mirror_overlaps import mirror_overlaps
from fem_study.hammer.surface_points import surface_points
from fem_study.hammer.types.drop_model import DropModel
from fem_study.hammer.types.drop_step_report import DropStepReport
from fem_study.stepping.alpha_inertia import alpha_inertia
from fem_study.stepping.alpha_kinematics import alpha_kinematics
from fem_study.stepping.alpha_predictor import alpha_predictor
from fem_study.stepping.alpha_target import alpha_target
from fem_study.stepping.generalized_alpha_weights import generalized_alpha_weights


@jaxtyped(typechecker=beartype)
def felt_drop(
    model: DropModel,
    velocity_m_per_s: float,
    time_step_s: float,
    face_height_m: float,
    progress: Callable[[DropStepReport], None] | None = None,
    let_go_steps: int = 20,
    spectral_radius: float = 1.0,
) -> tuple[Float[np.ndarray, " steps"], Float[np.ndarray, " steps"], Float[np.ndarray, " steps"]]:
    """The meshed hammer striking a rigid face: times (s), head travels (m), forces (N).

    The hammer starts unstrained in free flight at Vₕ, its crown just touching the face,
    and is stepped by Chung and Hulbert's generalized-α method with spectral radius ρ∞
    (stepping/generalized_alpha_weights.py): ρ∞ = 1 is Newmark's average acceleration,
    which keeps every mode, and ρ∞ < 1 damps the modes far too fast for the step (the
    lightest felt nodes', ringing at MHz). Each step minimises its potential by Newton's
    method with a line search (drop_step.py), starting from the step's target. The energy
    the integrator removes is tallied (drop_integrator_loss.py) and reported.
    The felt's memory starts at zero, is carried into each step's potential and updated
    once the step converges (felt/updated_memory.py). The force is
    the whole hammer's, 4× the quarter's. Runs until the felt has let go of the face: no
    force for let_go_steps steps in a row with the head moving away. One step isn't
    enough, since on a coarse mesh the force can drop to zero between nodes while the
    felt is still squeezed. progress, if given, is called with the starting state and
    then after each step with a report (types/drop_step_report.py): speed, energies,
    Newton updates, wall time and the contact's deepest overlap and symmetry crossing
    besides the three returned, and the integrator's loss so far. It may raise to stop a
    run going wrong. Every unknown must have mass.
    """
    law, dt = model.law, time_step_s
    fraction = step_fraction(law, dt)
    relaxed_share = 1 - law.hereditary_amplitude
    size = model.masses_kg.shape[0]
    masses = np.asarray(model.masses_kg)
    if np.any(masses <= 0):
        raise ValueError("every unknown needs a positive mass (a degenerate element?)")
    weights = generalized_alpha_weights(spectral_radius)
    inertia = alpha_inertia(masses, weights, dt)
    face = face_height_m
    q, a, pulls = np.zeros(size), np.zeros(size), np.zeros(size)  # pulls: ∂Π/∂q, N
    loss = 0.0
    v = drop_start_velocities(model, velocity_m_per_s)
    u = drop_displacements(jnp.asarray(q), model)
    instant = squeeze_pk2_stress(felt_point_stretches(u, model.geometry), law)
    memory = jnp.zeros_like(instant)
    times, travels, forces = [0.0], [0.0], [0.0]
    if progress is not None:
        kinetic = drop_kinetic_energy(masses, v)
        start = DropStepReport(
            0.0, 0.0, float(v[-1]), 0.0, kinetic, kinetic, kinetic, 0, 0.0, 0.0, 0.0
        )
        progress(start)
    touched, free_steps = False, 0
    while len(times) < 100_000:
        started = time.perf_counter()
        carried = carried_stresses(memory, instant, law, dt)
        predicted = alpha_predictor(q, v, a, weights, dt)
        target = alpha_target(predicted, a, pulls, masses, inertia, weights)
        step = drop_step(target, inertia, model, carried, fraction, face, 1e-7)
        if step is None:
            raise RuntimeError(f"a drop step didn't converge at {times[-1] * 1e3:.3f} ms")
        guess, updates = step
        pull = drop_gradient(jnp.asarray(guess), model, carried, fraction, face)
        new_pulls = np.asarray(pull, dtype=np.float64)
        new_v, new_a = alpha_kinematics(guess, predicted, v, a, weights, dt)
        loss += drop_integrator_loss(masses, v, new_v, guess - q, pulls, new_pulls)
        q, v, a, pulls = guess, new_v, new_a, new_pulls
        u = drop_displacements(jnp.asarray(q), model)
        after = squeeze_pk2_stress(felt_point_stretches(u, model.geometry), law)
        memory = updated_memory(memory, instant, after, law, dt)
        instant = after
        force = 4 * face_force(jnp.asarray(q), model, face)
        times.append(times[-1] + dt)
        travels.append(float(q[-1]))
        forces.append(force)
        if progress is not None:
            kinetic = drop_kinetic_energy(masses, v)
            relaxed = kinetic + drop_stored_energy(q, model, relaxed_share, face)
            whole = kinetic + drop_stored_energy(q, model, 1.0, face)
            points = surface_points(u, model)
            deepest = float(jnp.max(face_overlaps(points, face, model.face_radius_m)))
            crossing = float(jnp.max(mirror_overlaps(points)))
            took = time.perf_counter() - started
            report = DropStepReport(
                times[-1],
                travels[-1],
                float(v[-1]),
                force,
                kinetic,
                relaxed,
                whole,
                updates,
                took,
                deepest,
                crossing,
                loss,
            )
            progress(report)
        touched = touched or force > 0
        free_steps = free_steps + 1 if touched and force == 0.0 and v[-1] < 0 else 0
        if free_steps >= let_go_steps:
            break
    return np.array(times), np.array(travels), np.array(forces)
