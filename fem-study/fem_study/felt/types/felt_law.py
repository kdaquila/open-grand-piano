from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class FeltLaw:
    """The numbers that define one felt in the felt law (felt/felt_energy_density.py).

    One isotropic energy in the principal log strains εᵢ = ln μᵢ (Hencky's strain):
        W = k/(m + 1)·Q^((m+1)/2) + ½·E₀·|ε|²,
        Q = Σᵢ f(εᵢ) + b·f(Σᵢ εᵢ),
    with f ≈ ε² in squeeze and softer, κ·ε² plus a small linear tail, in tension
    (squeeze_measure.py). Q^((m-1)/2) scales the stiffness in every direction with the
    squeeze, so the felt beside a squeezed direction stiffens with it, which keeps it
    strongly elliptic (.claude/rules/fem-felt-law.md, decision of 2026-12-14). The damper is
    Kelvin–Voigt on the whole energy: S + τ_d·dS/dt, S the stress W gives, so damping
    stays proportional to stiffness. Isotropic: the felt has no axes.
    The form is a design (no felt law of this form was found). k, m and τ_d are pinned by
    data (Stulov's key 40 drop on the 1 mm wire); κ, E₀ and b are free for listening, within
    the admitted box (materials/hammer_felt.py). s is fixed with the fit.
    Sources: Hencky, Z. Tech. Phys. 9 (1928), for the log strain; Chabassier, Chaigne and
    Joly, ESAIM: M2AN 48 (2014), eq. (4.6), for the hammer's Kelvin–Voigt law.
    """

    # k, the power term's modulus, in Pa: in a free-sided squeeze (b = 0, s → 0) the
    # Kirchhoff stress is k·|ε|ᵐ.
    power_modulus_pa: float
    # m, the power term's exponent; 1 or more, so the energy is twice differentiable at rest.
    power_exponent: float
    # κ, how much softer tension is than squeeze in Q, between 0 and 1 (a listening knob).
    tension_share: float
    # s, the log strain over which f turns from squeeze to tension (no unit).
    blend_width: float
    # E₀, the base's Young's modulus, in Pa: a Hencky spring with Poisson's ratio 0
    # (G₀ = E₀/2, K₀ = E₀/3), so no direction is ever without stiffness (a listening knob).
    base_modulus_pa: float
    # b, Q's volume term, 0 or more: 0 gives Poisson's ratio 0; where the power term leads,
    # ν ≈ b/(1 + 2b) at small strain (squeeze_size.py; a listening knob).
    poisson_lever: float
    # τ_d, the damper's time, in seconds: the stress is S + τ_d·dS/dt.
    damper_time_s: float
