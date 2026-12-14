import dataclasses

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.hammer.stulov_mapped_law import stulov_mapped_law
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def stulov_instant_law() -> FeltLaw:
    """The mapped law with its spring at Stulov's instant modulus E_d: the old slow presses' law.

    E_r / (1 - ε) = E_d, so a slow press gives Stulov's instant curve, F₀·uᵖ for the flat
    face. The slow-press, string-dummy and sideways-bound runs of 2026-12-13 pressed the
    hereditary law with no memory, which is this; they use it so their printed numbers
    still reproduce (docs/fem-study-plan.md, the decisions of that day). The damper doesn't
    act in a slow press. Not the gate's law (felt_gate/gate_felt_law.py).
    """
    mapped = stulov_mapped_law()
    instant = mapped.relaxed_modulus_pa / (1 - hammer.STULOV_HEREDITARY_AMPLITUDE)
    return dataclasses.replace(mapped, relaxed_modulus_pa=instant)
