from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class ColumnLaw:
    """Stulov's hammer law mapped onto columns of felt, along one squeeze (stulov_mapped_law.py).

    σ = E_r·cⁿ + η·d(cⁿ)/dt, with c the engineering compression: the Kelvin–Voigt limit of
    Stulov's law, the felt law until 2026-12-14. Kept as the curve the rebuilt law's k and
    m are first fitted to (runs/fit_uniaxial_squeeze.py) and its damper time η/E_r.
    """

    # E_r, the slow spring, in Pa.
    relaxed_modulus_pa: float
    # n, the exponent.
    exponent: float
    # η, the damper, in Pa·s.
    viscosity_pa_s: float
