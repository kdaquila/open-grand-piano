from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def step_factor(damper_share: float) -> float:
    """How much stiffer than its spring the felt is within one time step (no unit).

    a = 1 + r, with r = τ_d/Δt (damper_share.py). The stress at the step's end is
    S(Eₙ₊₁) + τ_d·(S(Eₙ₊₁) - Sₙ)/Δt = a·S(Eₙ₊₁) - B, with B the part fixed at the step's
    start (carried_stresses.py): within a step the felt is a spring a times its own: about 1
    for steps much longer than τ_d, and about τ_d/Δt for much shorter ones (59 for the
    gate's law at 5 µs).
    Source: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6), for the law;
    backward Euler for its rate.
    """
    return 1 + damper_share
