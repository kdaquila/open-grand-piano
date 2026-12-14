import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.principal_stiffness import principal_stiffness
from fem_study.felt.principal_stresses import principal_stresses
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def free_side_strain(log_strain: Float[Array, ""], law: FeltLaw) -> Float[Array, ""]:
    """The sideways log strain of felt squeezed (or stretched) along one axis with free sides.

    Both sides take the same log strain εₛ, solved so they carry no stress:
    τ₁(εₛ, εₛ, ε) = 0 (principal_stresses.py), by 30 Newton updates from εₛ = 0 with slope
    ∂τ₁/∂ε₁ + ∂τ₁/∂ε₂ (principal_stiffness.py). With b = 0 the answer is 0 exactly
    (f'(0) = 0, Poisson's ratio 0), returned without solving; with b > 0 the sides bulge
    out as the felt is squeezed. The fixed count keeps it differentiable by jax.
    """
    side = jnp.zeros_like(log_strain)
    if law.poisson_lever == 0:
        return side
    for _ in range(30):
        strains = jnp.stack([side, side, log_strain])
        residual = principal_stresses(strains, law)[0]
        slope = principal_stiffness(strains, law)
        side = side - residual / (slope[0, 0] + slope[0, 1])
    return side
