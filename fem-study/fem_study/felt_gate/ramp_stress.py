from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def ramp_stress(law: FeltLaw, strain: float, duration_s: float) -> float:
    """The felt law's stress after squeezing at a steady rate to strain, in pascals.

    σ = E_r·εⁿ + η·d(εⁿ)/dt with ε = strain·t/T, at t = T:
        σ = E_r·εⁿ + η·n·εⁿ/T,
    the Kelvin–Voigt law (felt/types/felt_law.py) along one squeeze, exactly. The H2 line
    puts felt pads' law through the same squeeze (strike_ramp_stress.py), so the two are
    compared like for like at strike rate.
    Source: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6).
    """
    n = law.exponent
    spring = law.relaxed_modulus_pa * strain**n
    return spring + law.viscosity_pa_s * n * strain**n / duration_s
