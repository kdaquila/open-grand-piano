from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class FeltLaw:
    """The numbers that define one felt in the felt law (felt/felt_step_energy.py).

    Squeezing follows a nonlinear Kelvin–Voigt law along each principal squeeze c:
    σ = E_r·cⁿ + η·d(cⁿ)/dt, a nonlinear spring and a damper acting on the same squeeze
    measure. It is Stulov's hereditary law in the limit τ₀ → 0 with E_r = (1 - γ)·E_d and
    η = γ·τ₀·E_d held, and Chabassier, Chaigne and Joly's hammer law. The squeeze is
    measured along the principal stretches, each on its own, so squeezing one direction
    doesn't push on the others (Poisson's ratio 0). Stretching and shear are plain elastic
    springs on the felt's three axes, and every principal stretch has a small elastic
    spring E₀ both ways, so no direction is ever without stiffness.
    Sources: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6); Kartofelev
    and Stulov, Acta Mech. 225, 3103–3113 (2014), eq. (10), for the limit;
    Storåkers, J. Mech. Phys. Solids 34 (1986).
    """

    # E_r, the squeeze's spring: the slow-loading Young's modulus in compression, in Pa.
    relaxed_modulus_pa: float
    # n, the exponent of compression; 1 or more, so the stiffness starts at zero smoothly.
    exponent: float
    # η, the squeeze's damper, in Pa·s: its stress is η·d(cⁿ)/dt.
    viscosity_pa_s: float
    # Young's modulus in tension, in pascals.
    tension_modulus_pa: float
    # Shear modulus, in pascals.
    shear_modulus_pa: float
    # E₀, the felt's small-strain modulus along every principal stretch, both ways, in
    # pascals. E_r·cⁿ has no stiffness at c = 0; E₀ keeps the felt stiff there.
    base_modulus_pa: float
