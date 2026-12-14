import jax
import jax.numpy as jnp
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.uniaxial_squeeze_stress import uniaxial_squeeze_stress


@jaxtyped(typechecker=beartype)
def uniaxial_squeeze_tangent(compression: float, law: FeltLaw) -> float:
    """The felt's slow tangent modulus squeezed along one axis, sides free, in Pa.

    dσ/dc of uniaxial_squeeze_stress.py's nominal stress, by jax.grad: the relaxed tangent
    H3 compares with maple. With b = 0 and s → 0 it is about k·m·|ε|ᵐ⁻¹ for a log strain ε.
    """
    slope = jax.grad(lambda c: uniaxial_squeeze_stress(c, law))(jnp.asarray(compression))
    return float(slope)
