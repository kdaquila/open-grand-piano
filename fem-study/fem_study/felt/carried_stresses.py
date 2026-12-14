from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
def carried_stresses(
    spring_pa: Float[Array, "*points 3 3"], damper_share: float
) -> Float[Array, "*points 3 3"]:
    """The part of the felt's stress at the step's end fixed at the step's start, in pascals.

    B = r·Sₙ, with Sₙ the spring's stress at the step's start (felt_pk2_stress.py, tension
    positive) and r = τ_d/Δt (damper_share.py). The stress at the step's end is then
    a·S(Eₙ₊₁) - B = S(Eₙ₊₁) + τ_d·(S(Eₙ₊₁) - Sₙ)/Δt (step_energy_density.py): the damper's
    backward-Euler stress. A tensor, so a squeeze whose direction turns damps its change
    along the felt's undeformed frame, as Simo (1987) pairs it.
    Sources: Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014), eq. (4.6); Simo,
    CMAME 60 (1987), for the stress paired with E.
    """
    return damper_share * spring_pa
