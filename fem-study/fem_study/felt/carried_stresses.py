from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
def carried_stresses(
    instant_pa: Float[Array, "*points 3 3"], damper_share: float
) -> Float[Array, "*points 3 3"]:
    """The part of the squeeze stress at the step's end fixed at the step's start, in pascals.

    b = -r·qₙ, with qₙ the spring's squeeze stress at the step's start, paired with the
    strain E (squeeze_pk2_stress.py), and r = η/(E_r·Δt) (damper_share.py). The stress at
    the step's end is then a·q(Eₙ₊₁) + b = E_r·q̂ₙ₊₁ + η·(q̂ₙ₊₁ - q̂ₙ)/Δt (step_factor.py):
    the damper's backward-Euler stress. A tensor, so a squeeze whose direction turns
    damps its change along the felt's undeformed frame, as Simo (1987) pairs it.
    Sources: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6); Simo,
    CMAME 60 (1987), for the stress paired with E.
    """
    return -damper_share * instant_pa
