from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def damper_share(law: FeltLaw, time_step_s: float) -> float:
    """The felt's damper over one time step, as a share of its spring (no unit).

    r = η/(E_r·Δt). Stepped by backward Euler, the damper's stress η·d(cⁿ)/dt becomes
    η·(cⁿₙ₊₁ - cⁿₙ)/Δt, which is r times the spring's E_r·(cⁿₙ₊₁ - cⁿₙ): over a step the
    damper acts as a spring r times the squeeze's own, pulled back to where the squeeze
    started. About 58 for the gate's law at 5 µs: its damper's time η/E_r is 288 µs, so
    within a step the damper, not the spring, sets the felt's stiffness.
    Source: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6), for the law.
    """
    return law.viscosity_pa_s / (law.relaxed_modulus_pa * time_step_s)
