import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
def damper_step_work(
    strains_before: Float[Array, "elements points 3 3"],
    strains_after: Float[Array, "elements points 3 3"],
    damper_before_pa: Float[Array, "elements points 3 3"],
    damper_after_pa: Float[Array, "elements points 3 3"],
    point_volumes_m3: Float[Array, "elements points"],
) -> float:
    """The work the felt's damper took over one time step, in joules (this mesh's felt).

    W = Σ_points ½·(dₙ + dₙ₊₁) : (Eₙ₊₁ - Eₙ)·V, with d = r·(Sₖ₋₁ - Sₖ) the damper's
    stress at each step's end (S = -∂ψ/∂E is the squeeze stress with compression positive,
    so the damper's stress, ∂Π/∂E's share, is -r·ΔS; carried_stresses.py) and E the
    strain, both paired. The
    trapezoid, the same rule the drop's integrator loss counts the forces' work by
    (hammer/drop_integrator_loss.py), so the hammer's energy balance closes: arrival =
    kinetic + stored + the damper's work + the integrator's loss, up to the trapezoid's
    error on the spring. One step's W can dip below zero where the damper's stress lags
    its strain; the backward-Euler work r·(Sₙ₊₁ - Sₙ) : (Eₙ₊₁ - Eₙ) never does
    (step_energy_density.py), and the two add up to nearly the same over a strike.
    Source: our own bookkeeping.
    """
    middle = 0.5 * (damper_before_pa + damper_after_pa)
    change = strains_after - strains_before
    return float(jnp.sum(jnp.sum(middle * change, axis=(-2, -1)) * point_volumes_m3))
