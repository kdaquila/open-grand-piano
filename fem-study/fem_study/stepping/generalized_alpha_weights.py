from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.stepping.types.generalized_alpha import GeneralizedAlpha


@jaxtyped(typechecker=beartype)
def generalized_alpha_weights(spectral_radius: float) -> GeneralizedAlpha:
    """Chung and Hulbert's generalized-α weights for a chosen high-frequency damping ρ∞.

    α_m = (2ρ∞ - 1)/(ρ∞ + 1), α_f = ρ∞/(ρ∞ + 1), γ = ½ - α_m + α_f, β = ¼·(1 - α_m + α_f)².
    Second-order accurate and unconditionally stable for 0 ≤ ρ∞ ≤ 1. A mode far too fast
    for the step shrinks by ρ∞ each step; a slow one is damped at about
    ξ ≈ ½·((1 - ρ∞)/(1 + ρ∞))³·(ω·Δt)³ (our fit to the step's amplification matrix, not
    a published formula). ρ∞ = 1 gives α_m = α_f = ½, γ = ½, β = ¼: the trapezoidal rule,
    which damps nothing.
    Source: Chung and Hulbert, J. Appl. Mech. 60, 371–375 (1993), as restated by Acary,
    INRIA RR-8602 (2014), eq. 29 (the paper itself not read).
    """
    rho = spectral_radius
    if not 0.0 <= rho <= 1.0:
        raise ValueError(f"the spectral radius must lie in [0, 1], not {rho}")
    alpha_m = (2 * rho - 1) / (rho + 1)
    alpha_f = rho / (rho + 1)
    gamma = 0.5 - alpha_m + alpha_f
    beta = 0.25 * (1 - alpha_m + alpha_f) ** 2
    return GeneralizedAlpha(rho, alpha_m, alpha_f, gamma, beta)
