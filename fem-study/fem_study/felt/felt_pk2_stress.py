from functools import partial

import jax
import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.felt_pk2_stress_tangent import felt_pk2_stress_tangent
from fem_study.felt.principal_stresses import principal_stresses
from fem_study.felt.types.felt_law import FeltLaw


@partial(jax.custom_jvp, nondiff_argnums=(1,))
@jaxtyped(typechecker=beartype)
def felt_pk2_stress(
    strains: Float[Array, "*points 3 3"], law: FeltLaw
) -> Float[Array, "*points 3 3"]:
    """The felt's spring stress S = ∂W/∂E at Green strain E, in pascals (tension positive).

    S = Σᵢ (τᵢ/λᵢ)·NᵢNᵢᵀ, with λᵢ and Nᵢ the eigenvalues and eigenvectors of C = I + 2E
    and τᵢ the principal Kirchhoff stresses at εᵢ = ½·ln λᵢ (principal_stresses.py): the
    second Piola–Kirchhoff stress of an isotropic energy of the principal stretches. Where
    two λ are equal so are their τ, so the choice of eigenvectors doesn't matter. The
    damper carries it from one step to the next (carried_stresses.py). Its derivative is
    felt_pk2_stress_tangent.py, because jax's eigenvector derivatives are NaN at equal
    stretches.
    Source: Bonet and Wood (2008), section 6.6, for isotropic laws in principal directions.
    """
    eye = jnp.eye(3, dtype=strains.dtype)
    squares, directions = jnp.linalg.eigh(eye + 2 * strains)
    values = principal_stresses(0.5 * jnp.log(squares), law) / squares
    return jnp.einsum("...ik,...k,...jk->...ij", directions, values, directions)


felt_pk2_stress.defjvp(
    lambda law, primals, tangents: (
        felt_pk2_stress(primals[0], law),
        felt_pk2_stress_tangent(primals[0], tangents[0], law),
    )
)
