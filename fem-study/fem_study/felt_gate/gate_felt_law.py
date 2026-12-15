from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_column_law import gate_column_law
from fem_study.felt_gate.gate_drop_settings import POWER_EXPONENT, POWER_MODULUS_PA
from fem_study.materials import hammer_felt as felt


@jaxtyped(typechecker=beartype)
def gate_felt_law() -> FeltLaw:
    """The felt law the gate judges today: the one place it is set.

    k and m as first fitted to the old gate law's slow squeeze (gate_drop_settings.py),
    the damper time τ_d = η/E_r of that law (gate_column_law.py; 289 µs), so along one
    squeeze it damps as the old law did, and the design values κ, s, E₀ and b
    (materials/hammer_felt.py). The drop (runs/felt_gate_drop.py) and the felt tests both
    read it, and a record made with another law is stale.
    """
    column = gate_column_law()
    return FeltLaw(
        power_modulus_pa=POWER_MODULUS_PA,
        power_exponent=POWER_EXPONENT,
        tension_share=felt.TENSION_SHARE,
        blend_width=felt.BLEND_WIDTH,
        base_modulus_pa=felt.BASE_MODULUS_PA,
        poisson_lever=felt.POISSON_LEVER,
        damper_time_s=column.viscosity_pa_s / column.relaxed_modulus_pa,
    )
