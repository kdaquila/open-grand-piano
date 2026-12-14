import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.free_side_strain import free_side_strain
from fem_study.felt.principal_stresses import principal_stresses
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def uniaxial_squeeze_stress(compression: Float[Array, ""], law: FeltLaw) -> Float[Array, ""]:
    """The felt's slow nominal stress squeezed by `compression` along one axis, sides free, in Pa.

    Compression c = 1 - μ (0.05 is 5% thinner), log strain ε = ln(1 - c), the sides at
    free_side_strain.py's. The nominal stress (force over slack area, compression positive)
    is -τ/μ, τ the squeezed direction's Kirchhoff stress (principal_stresses.py): the first
    Piola–Kirchhoff stress along a principal direction. This is the felt's slow curve, the
    one the old column law's E_r·cⁿ was (felt_gate/gate_column_law.py), and H1's stress.
    Source: Bonet and Wood (2008), section 5.5, for the nominal stress.
    """
    log_strain = jnp.log(1 - compression)
    side = free_side_strain(log_strain, law)
    kirchhoff = principal_stresses(jnp.stack([side, side, log_strain]), law)[2]
    return -kirchhoff / (1 - compression)
