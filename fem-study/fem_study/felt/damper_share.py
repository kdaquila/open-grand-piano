from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def damper_share(law: FeltLaw, time_step_s: float) -> float:
    """The felt's damper over one time step, as a share of its spring (no unit).

    r = τ_d/Δt. Stepped by backward Euler, the damper's stress τ_d·dS/dt becomes
    τ_d·(Sₙ₊₁ - Sₙ)/Δt, which is r times the spring's change: over a step the damper acts as
    a spring r times the felt's own, pulled back to where the step started. About 58 for
    the gate's law at 5 µs (τ_d = 289 µs), so within a step the damper, not the spring,
    sets the felt's stiffness.
    Source: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6), for the law.
    """
    return law.damper_time_s / time_step_s
