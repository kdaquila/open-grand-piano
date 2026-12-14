from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.squeeze_size import squeeze_size
from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def principal_stresses(
    log_strains: Float[Array, "*points 3"], law: FeltLaw
) -> Float[Array, "*points 3"]:
    """The felt's principal Kirchhoff stresses τᵢ = ∂W/∂εᵢ, in pascals (tension positive).

    τᵢ = (k/2)·Q^((m-1)/2)·∂Q/∂εᵢ + E₀·εᵢ, the slope of principal_energy.py's W. In a
    free-sided squeeze (b = 0, s → 0) the squeezed direction's τ is -k·|ε|ᵐ + E₀·ε and the
    sides carry none (f'(0) = 0): Poisson's ratio 0. Kirchhoff's stress is the true stress
    times the volume ratio J; along a principal direction it is the stress paired with the
    log strain.
    Source: Hencky's strain's work pairing, e.g. Bonet and Wood (2008), section 6.6.
    """
    size, gradient, _ = squeeze_size(log_strains, law)
    m = law.power_exponent
    scale = 0.5 * law.power_modulus_pa * size ** ((m - 1) / 2)
    return scale[..., None] * gradient + law.base_modulus_pa * log_strains
