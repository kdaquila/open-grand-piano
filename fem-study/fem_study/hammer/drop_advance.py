import time

import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.carried_stresses import carried_stresses
from fem_study.felt.damper_share import damper_share
from fem_study.felt.damper_step_work import damper_step_work
from fem_study.felt.felt_point_strains import felt_point_strains
from fem_study.felt.squeeze_pk2_stress import squeeze_pk2_stress
from fem_study.felt.step_factor import step_factor
from fem_study.felt.stretch_tensor import stretch_tensor
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.drop_gradient import drop_gradient
from fem_study.hammer.drop_integrator_loss import drop_integrator_loss
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_step import drop_step
from fem_study.hammer.drop_stored_energy import drop_stored_energy
from fem_study.hammer.face_force import face_force
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.mirror_overlaps import mirror_overlaps
from fem_study.hammer.surface_points import surface_points
from fem_study.hammer.types.drop_model import DropModel
from fem_study.hammer.types.drop_state import DropState
from fem_study.hammer.types.drop_step_report import DropStepReport
from fem_study.stepping.alpha_inertia import alpha_inertia
from fem_study.stepping.alpha_kinematics import alpha_kinematics
from fem_study.stepping.alpha_predictor import alpha_predictor
from fem_study.stepping.alpha_target import alpha_target
from fem_study.stepping.generalized_alpha_weights import generalized_alpha_weights


@jaxtyped(typechecker=beartype)
def drop_advance(
    state: DropState,
    model: DropModel,
    time_step_s: float,
    face_height_m: float,
    spectral_radius: float,
) -> tuple[DropState, DropStepReport] | None:
    """One time step of the meshed drop: the next state and its report, or None if it fails.

    A pure function of the state, so a drop resumed from a saved state steps exactly as
    the uninterrupted one would. The step is Chung and Hulbert's generalized-α with
    spectral radius ρ∞ (stepping/generalized_alpha_weights.py), minimised by Newton's
    method (drop_step.py, which returns None if it doesn't converge). The felt's damper
    starts from the step's squeeze stress (felt/carried_stresses.py) and is updated once
    the step converges; the work it takes (felt/damper_step_work.py) and the energy the
    integrator removes (drop_integrator_loss.py) are added to the losses. The face's
    force (N) and the losses are the whole hammer's, 4× the quarter's. The let-go count
    goes up for each step with no force while the head moves away, after first contact.
    time_step_s in seconds, face_height_m in metres.
    """
    started = time.perf_counter()
    law, dt, face = model.law, time_step_s, face_height_m
    share = damper_share(law, dt)
    masses = np.asarray(model.masses_kg)
    weights = generalized_alpha_weights(spectral_radius)
    inertia = alpha_inertia(masses, weights, dt)
    q, v, a, pulls = state.q_m, state.v_m_per_s, state.a_m_per_s2, state.pulls_n
    carried = carried_stresses(state.squeeze_pa, share)
    predicted = alpha_predictor(q, v, a, weights, dt)
    target = alpha_target(predicted, a, pulls, masses, inertia, weights)
    step = drop_step(target, inertia, model, carried, step_factor(share), face, 1e-7)
    if step is None:
        return None
    new_q, updates = step
    pull = drop_gradient(jnp.asarray(new_q), model, carried, step_factor(share), face)
    new_pulls = np.asarray(pull, dtype=np.float64)
    new_v, new_a = alpha_kinematics(new_q, predicted, v, a, weights, dt)
    loss = state.integrator_loss_j
    loss += drop_integrator_loss(masses, v, new_v, new_q - q, pulls, new_pulls)
    u = drop_displacements(jnp.asarray(new_q), model)
    strains = felt_point_strains(u, model.geometry)
    eye = jnp.eye(3, dtype=strains.dtype)
    squeeze = squeeze_pk2_stress(stretch_tensor(eye + 2 * strains), law)
    damper = share * (state.squeeze_pa - squeeze)
    volumes = model.geometry.point_volumes
    work = damper_step_work(state.strains, strains, state.damper_pa, damper, volumes)
    felt_loss = state.felt_loss_j + 4 * work
    force = 4 * face_force(jnp.asarray(new_q), model, face)
    touched = state.touched or force > 0
    leaving = touched and force == 0.0 and new_v[-1] < 0
    following = DropState(
        step=state.step + 1,
        time_s=state.time_s + dt,
        q_m=new_q,
        v_m_per_s=new_v,
        a_m_per_s2=new_a,
        pulls_n=new_pulls,
        strains=strains,
        squeeze_pa=squeeze,
        damper_pa=damper,
        integrator_loss_j=loss,
        felt_loss_j=felt_loss,
        touched=touched,
        free_steps=state.free_steps + 1 if leaving else 0,
    )
    kinetic = drop_kinetic_energy(masses, new_v)
    points = surface_points(u, model)
    report = DropStepReport(
        following.time_s,
        float(new_q[-1]),
        float(new_v[-1]),
        force,
        kinetic,
        kinetic + drop_stored_energy(new_q, model, face),
        felt_loss,
        updates,
        time.perf_counter() - started,
        float(jnp.max(face_overlaps(points, face, model.face_radius_m))),
        float(jnp.max(mirror_overlaps(points))),
        loss,
        following.step,
    )
    return following, report
