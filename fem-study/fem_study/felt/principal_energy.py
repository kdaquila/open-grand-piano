import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.squeeze_size import squeeze_size
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def principal_energy(
    log_strains: Float[Array, "*points 3"], law: FeltLaw
) -> Float[Array, "*points"]:
    """The felt's stored energy per unit of slack volume, from its principal log strains, in J/m³.

    W = k/(m + 1)·Q^((m+1)/2) + ½·E₀·|ε|² (types/felt_law.py), Q from squeeze_size.py.
    The base ½·E₀·|ε|² is Hencky's G₀·|dev ε|² + ½·K₀·(tr ε)² with G₀ = E₀/2 and
    K₀ = E₀/3, Poisson's ratio 0. In a free-sided squeeze (b = 0, s → 0) W is
    k·|ε|^(m+1)/(m + 1) + ½·E₀·ε².
    Sources: Hencky, Z. Tech. Phys. 9 (1928); our own design for the power term.
    """
    size = squeeze_size(log_strains, law)[0]
    m = law.power_exponent
    power = law.power_modulus_pa / (m + 1) * size ** ((m + 1) / 2)
    return power + 0.5 * law.base_modulus_pa * jnp.sum(log_strains**2, axis=-1)
