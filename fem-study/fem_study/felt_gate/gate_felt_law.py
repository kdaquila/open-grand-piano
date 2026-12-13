import dataclasses

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_settings import WIRE_STIFFENING
from fem_study.hammer.stulov_mapped_law import stulov_mapped_law


@jaxtyped(typechecker=beartype)
def gate_felt_law() -> FeltLaw:
    """The felt law the gate judges today: the one place it is set.

    The mapped law (hammer/stulov_mapped_law.py) with E_d raised by WIRE_STIFFENING, so
    against a 1 mm wire it starts about as stiff as the mapped law against the flat face
    (the requirements page, the gate: the fit starts from E_d × 4.8). Rung (c) adjusts it
    here; the drop (runs/felt_gate_drop.py) and the felt tests both read it, and a record
    made with another law is stale.
    """
    mapped = stulov_mapped_law()
    return dataclasses.replace(
        mapped, instant_modulus_pa=mapped.instant_modulus_pa * WIRE_STIFFENING
    )
