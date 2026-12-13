from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import STULOV_TIME_STEP_S
from fem_study.felt_gate.stulov_targets import stulov_targets
from fem_study.felt_gate.types.stulov_targets import StulovTargets
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def gate_stulov_targets(velocity_m_per_s: float, mass_kg: float) -> StulovTargets:
    """Stulov's key 40 law dropped on a rigid face at this speed and mass: the targets.

    His law (materials/middle_c_hammer.py) on hammer/stulov_hammer_drop.py at 20 ns steps,
    about a second; at 1.3 m/s with 36 g it gives T-c (the requirements page).
    """
    stulov = StulovHammer(
        hammer.STULOV_STIFFNESS_N_PER_MM_P,
        hammer.STULOV_EXPONENT,
        hammer.STULOV_HEREDITARY_AMPLITUDE,
        hammer.STULOV_RELAXATION_TIME_S,
        mass_kg,
    )
    times, compressions, forces = stulov_hammer_drop(stulov, velocity_m_per_s, STULOV_TIME_STEP_S)
    return stulov_targets(times, compressions, forces, velocity_m_per_s)
