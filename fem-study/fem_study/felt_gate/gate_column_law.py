import dataclasses

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import WIRE_STIFFENING
from fem_study.hammer.stulov_mapped_law import stulov_mapped_law
from fem_study.hammer.types.column_law import ColumnLaw


@jaxtyped(typechecker=beartype)
def gate_column_law() -> ColumnLaw:
    """The gate's felt law until 2026-12-14, along one squeeze: the rebuilt law's first target.

    The mapped law (hammer/stulov_mapped_law.py) with its spring E_r and damper η both
    raised by WIRE_STIFFENING, so against a 1 mm wire it starts about as stiff as the mapped
    law against the flat face (the requirements page, the gate). Its slow curve E_r·cⁿ is
    what k and m were first fitted to (runs/fit_uniaxial_squeeze.py), and η/E_r is the
    rebuilt law's first damper time (gate_felt_law.py). Session 2 of the rebuild re-fits all
    three to the drop.
    """
    mapped = stulov_mapped_law()
    return dataclasses.replace(
        mapped,
        relaxed_modulus_pa=mapped.relaxed_modulus_pa * WIRE_STIFFENING,
        viscosity_pa_s=mapped.viscosity_pa_s * WIRE_STIFFENING,
    )
