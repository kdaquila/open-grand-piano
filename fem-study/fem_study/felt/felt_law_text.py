from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def felt_law_text(law: FeltLaw) -> str:
    """The felt law's settings on one line, for run logs and scorecards.

    k in Pa, m, κ, s, E₀ in Pa, b and τ_d in µs (types/felt_law.py).
    """
    return (
        f"k {law.power_modulus_pa:.4g} Pa, m {law.power_exponent:.4g}, "
        f"κ {law.tension_share:g}, s {law.blend_width:g}, E₀ {law.base_modulus_pa:.3g} Pa, "
        f"b {law.poisson_lever:g}, τ_d {law.damper_time_s * 1e6:.4g} µs"
    )
