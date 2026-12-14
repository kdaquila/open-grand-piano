from functools import partial

import jax
import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.felt_pk2_stress import felt_pk2_stress
from fem_study.felt.principal_energy import principal_energy
from fem_study.felt.types.felt_law import FeltLaw


@partial(jax.custom_jvp, nondiff_argnums=(1,))
@jaxtyped(typechecker=beartype)
def felt_energy_density(
    strains: Float[Array, "*points 3 3"], law: FeltLaw
) -> Float[Array, "*points"]:
    """The energy the felt's spring stores per unit of slack volume at Green strain E, in J/m³.

    W(E) = W̃(ε), with εᵢ = ½·ln λᵢ and λᵢ the eigenvalues of C = I + 2E
    (principal_energy.py). Its change is dW = S : dE, with S the spring's stress
    (felt_pk2_stress.py), so its second derivative never differentiates an eigenvector.
    Source: Bonet and Wood (2008), section 6.6.
    """
    eye = jnp.eye(3, dtype=strains.dtype)
    squares = jnp.linalg.eigvalsh(eye + 2 * strains)
    return principal_energy(0.5 * jnp.log(squares), law)


felt_energy_density.defjvp(
    lambda law, primals, tangents: (
        felt_energy_density(primals[0], law),
        jnp.sum(felt_pk2_stress(primals[0], law) * tangents[0], axis=(-2, -1)),
    )
)
