import jax.numpy as jnp
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.uniaxial_squeeze_stress import uniaxial_squeeze_stress
from fem_study.felt.uniaxial_squeeze_tangent import uniaxial_squeeze_tangent


@jaxtyped(typechecker=beartype)
def ramp_stress(law: FeltLaw, strain: float, duration_s: float) -> float:
    """The felt law's nominal stress after squeezing at a steady rate to strain, in pascals.

    Kelvin–Voigt on the whole energy (felt/types/felt_law.py): the stress paired with E is
    S + τ_d·dS/dt. Along a free-sided squeeze c = strain·t/T, S = σ/(1 - c) with σ the slow
    nominal stress (felt/uniaxial_squeeze_stress.py), so at t = T the nominal stress is
        (1 - c)·[S + τ_d·S'(c)·c/T],  S' = σ'/(1 - c) + σ/(1 - c)².
    The sides are taken at their slow free position, exact for b = 0. The H2 line puts felt
    pads' law through the same squeeze (strike_ramp_stress.py), so the two are compared
    like for like at strike rate.
    Source: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6), for the law.
    """
    slow = float(uniaxial_squeeze_stress(jnp.asarray(strain), law))
    tangent = uniaxial_squeeze_tangent(strain, law)
    thinner = 1 - strain
    paired = slow / thinner
    slope = tangent / thinner + slow / thinner**2
    return thinner * (paired + law.damper_time_s * slope * strain / duration_s)
