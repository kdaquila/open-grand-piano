from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.hammer.column_integral import column_integral
from fem_study.hammer.types.column_law import ColumnLaw
from fem_study.hammer.winkler_instant_modulus import winkler_instant_modulus
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def stulov_mapped_law() -> ColumnLaw:
    """Stulov's key 40 hammer carried straight over onto columns of felt, along one squeeze.

    By the column estimate (winkler_instant_modulus.py): n = p - 1/2 and E_d from F₀ for
    open-grand-piano's crown (radius R + F) and head width, each column taking its own cⁿ
    as his hammer takes uᵖ. Then his law's limit τ₀ → 0 (types/column_law.py):
        E_r = (1 - ε)·E_d,  η = ε·τ₀·E_d,
    his slow spring and the loss his memory gives when it relaxes far faster than the
    contact (τ₀ = 2.06 µs against about 1 ms).
    Sources: Stulov, Acta Acust. 91, 1086–1097 (2005), eqs. 13–16
    (materials/middle_c_hammer.py); Chabassier, Chaigne and Joly, ESAIM: M2AN 48 (2014),
    eq. (4.6), for the Kelvin–Voigt form.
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
    gamma, tau = hammer.STULOV_HEREDITARY_AMPLITUDE, hammer.STULOV_RELAXATION_TIME_S
    return ColumnLaw(
        relaxed_modulus_pa=(1 - gamma) * e_d,
        exponent=n,
        viscosity_pa_s=gamma * tau * e_d,
    )
