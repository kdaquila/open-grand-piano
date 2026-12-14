import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped
from scipy.sparse import diags_array
from scipy.sparse.linalg import spsolve

from fem_study.hammer.drop_energy import drop_energy
from fem_study.hammer.drop_gradient import drop_gradient
from fem_study.hammer.drop_stiffness import drop_stiffness
from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def drop_step(
    target: Float[np.ndarray, " unknowns"],
    inertia_n_per_m: Float[np.ndarray, " unknowns"],
    model: DropModel,
    carried_pa: Float[Array, "elements points 3 3"],
    fraction: float,
    face_height_m: float,
    tolerance_n: float,
    max_move_m: float = 25e-6,
) -> tuple[Float[np.ndarray, " unknowns"], int] | None:
    """One time step's unknowns and its Newton updates, by minimising its potential.

    Returns the unknowns and how many Newton updates it took (0 if the target already
    balanced), or None if it fails.

    A generalized-α step (Newmark's average acceleration when ρ∞ = 1) is the minimum of
        Φ(q) = Π(q) + ½·Σ k·(q - q̃)²,
    with Π the drop's step potential (drop_energy.py), k the inertia's stiffness
    (stepping/alpha_inertia.py; 4m/Δt² for average acceleration) and q̃ the target the
    inertia pulls q toward (stepping/alpha_target.py; q + Δt·v + Δt²/4·a for average
    acceleration). ∂Φ/∂q = 0 is the step's force balance.
    Each Newton update is halved until Φ falls (an Armijo line search): felt stiffens as
    cᵖ, so a full update can land deep in the steep part and the next ones then crawl back
    by a factor of about p each. Near the answer Φ's changes sink below its roundoff, so an
    update that at least halves the largest force left is taken as well. Far from the
    answer the felt can be squeezed so hard that the exact stiffness has negative
    curvature and its update points uphill; then the update is solved again with each
    element's negative curvature clamped to zero (downhill_stiffnesses.py) and the wire
    contact's softening left out (face_contact_blocks.py), which always points downhill.
    A loud blow's first steps into the felt can take some 50 damped
    updates before Newton's fast finish. Gives up (None) after 200 updates.
    Two guards keep Newton near the physical answer. Each update is scaled down so no
    unknown moves more than max_move_m (25 µm, about 4× the head's travel in a 5 µs step
    at 1.3 m/s, ρ/20 of a 1 mm wire): unscaled, contact nodes roamed 100–450 µm per
    update and converged into a false solution, threaded through the wire (2026-12-13).
    And the "halves the force left" acceptance applies only if Φ hasn't risen beyond
    roundoff, so Φ never climbs into another basin; it rose there twice before.
    Sources: Kane, Marsden, Ortiz and West, "Variational integrators and the Newmark
    algorithm" (2000); Nocedal and Wright, "Numerical Optimization" (2006),
    section 3.1.
    """
    face, inertia = face_height_m, inertia_n_per_m
    inertia_matrix = diags_array(inertia)

    q = target.copy()
    start = float(drop_energy(jnp.asarray(q), model, carried_pa, fraction, face))
    for updates in range(200):
        gradient = np.asarray(
            drop_gradient(jnp.asarray(q), model, carried_pa, fraction, face), dtype=np.float64
        )
        residual = inertia * (q - target) + gradient
        if float(np.max(np.abs(residual))) < tolerance_n:
            return q, updates
        stiffness = drop_stiffness(jnp.asarray(q), model, carried_pa, fraction, face, False)
        update = -np.asarray(spsolve((stiffness + inertia_matrix).tocsc(), residual))
        slope = float(residual @ update)
        if not slope < 0:
            stiffness = drop_stiffness(jnp.asarray(q), model, carried_pa, fraction, face, True)
            update = -np.asarray(spsolve((stiffness + inertia_matrix).tocsc(), residual))
            slope = float(residual @ update)
        largest = float(np.max(np.abs(update)))
        if largest > max_move_m:
            update, slope = update * (max_move_m / largest), slope * (max_move_m / largest)
        alpha = 1.0
        while alpha > 1e-8:
            trial = q + alpha * update
            felt = float(drop_energy(jnp.asarray(trial), model, carried_pa, fraction, face))
            value = felt + 0.5 * float(inertia @ (trial - target) ** 2)
            if value <= start + 1e-4 * alpha * slope:
                break
            pull = drop_gradient(jnp.asarray(trial), model, carried_pa, fraction, face)
            left = inertia * (trial - target) + np.asarray(pull, dtype=np.float64)
            halved = float(np.max(np.abs(left))) <= 0.5 * float(np.max(np.abs(residual)))
            if halved and value <= start + 1e-12 * abs(start):
                break
            alpha /= 2
        else:
            return None
        q, start = trial, value
    return None
