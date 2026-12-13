from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.hammer.column_integral import column_integral
from fem_study.hammer.winkler_instant_modulus import winkler_instant_modulus
from fem_study.materials import hammer_felt as felt
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def stulov_mapped_law() -> FeltLaw:
    """The felt law carried straight over from Stulov's key 40 hammer: the fit's start.

    By the column estimate (winkler_instant_modulus.py): n = p - 1/2, E_d from F₀ for
    open-grand-piano's crown (radius R + F) and head width; γ = ε and τ₀ as his, since
    each column remembers its own cⁿ as his hammer remembers uᵖ. The sideways moduli (tension,
    shear, E₀) are hammer_felt.py's placeholders.
    Source: Stulov, Acta Acust. 91, 1086–1097 (2005), eqs. 13–16 (materials/middle_c_hammer.py).
    """
    p = hammer.STULOV_EXPONENT
    n = p - 0.5
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    e_d = winkler_instant_modulus(
        hammer.STULOV_STIFFNESS_N_PER_MM_P,
        p,
        crown,
        hammer.FELT_THICKNESS_M,
        hammer.HEAD_WIDTH_M,
        column_integral(n),
    )
    return FeltLaw(
        instant_modulus_pa=e_d,
        exponent=n,
        hereditary_amplitude=hammer.STULOV_HEREDITARY_AMPLITUDE,
        relaxation_time_s=hammer.STULOV_RELAXATION_TIME_S,
        tension_modulus_pa=felt.TENSION_MODULUS_PA,
        shear_modulus_pa=felt.SHEAR_MODULUS_PA,
        base_modulus_pa=felt.BASE_MODULUS_PA,
    )
