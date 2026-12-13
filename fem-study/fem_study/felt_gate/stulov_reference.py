from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import (
    COMPRESSION_BAND,
    CONTACT_BAND,
    CONTACT_FLOOR,
    GOOD_BAND,
    PEAK_FORCE_BAND,
    STULOV_TIME_STEP_S,
)
from fem_study.felt_gate.stulov_targets import stulov_targets
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def stulov_reference(velocity_m_per_s: float, mass_kg: float, points: int) -> dict[str, object]:
    """Stulov's key 40 drop at this speed and mass, for the viewer: curves, targets, bands.

    His law on a rigid face (hammer/stulov_hammer_drop.py, 20 ns steps), thinned to about
    `points` samples for drawing, in ms, mm and N; with the gate's targets (contact time
    above 1% of the peak force in ms, peak force in N, maximum compression in mm) and its
    bands as shares (felt_gate/gate_drop_settings.py). The targets are stulov_targets.py's,
    as the scorecard's.
    """
    stulov = StulovHammer(
        hammer.STULOV_STIFFNESS_N_PER_MM_P,
        hammer.STULOV_EXPONENT,
        hammer.STULOV_HEREDITARY_AMPLITUDE,
        hammer.STULOV_RELAXATION_TIME_S,
        mass_kg,
    )
    times, compressions, forces = stulov_hammer_drop(stulov, velocity_m_per_s, STULOV_TIME_STEP_S)
    targets = stulov_targets(times, compressions, forces, velocity_m_per_s)
    stride = max(len(times) // points, 1)
    return {
        "time_ms": (times[::stride] * 1e3).tolist(),
        "compression_mm": (compressions[::stride] * 1e3).tolist(),
        "force_n": forces[::stride].tolist(),
        "targets": {
            "contact_ms": targets.contact_s * 1e3,
            "peak_force_n": targets.peak_force_n,
            "max_compression_mm": targets.max_compression_m * 1e3,
            "exponent": targets.exponent,
            "rebound_ratio": targets.rebound_ratio,
        },
        "bands": {
            "contact": CONTACT_BAND,
            "peak_force": PEAK_FORCE_BAND,
            "max_compression": COMPRESSION_BAND,
            "good": GOOD_BAND,
        },
        "contact_floor": CONTACT_FLOOR,
    }
