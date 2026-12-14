from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def step_factor(damper_share: float) -> float:
    """How much stiffer than its spring the felt's squeeze is within one time step (no unit).

    a = 1 + r, with r = η/(E_r·Δt) (damper_share.py). The stress at the step's end is
    E_r·cⁿₙ₊₁ + η·(cⁿₙ₊₁ - cⁿₙ)/Δt = a·qₙ₊₁ + b, with q = E_r·cⁿ the spring's stress and
    b the part fixed at the step's start (carried_stresses.py): within a step the felt is
    a spring of stiffness a·∂q/∂c: about 1 for steps much longer than η/E_r, and about
    η/(E_r·Δt) for much shorter ones (59 for the gate's law at 5 µs).
    Source: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6), for the law;
    backward Euler for its rate.
    """
    return 1 + damper_share
