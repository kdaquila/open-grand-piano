from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_settings import (
    MESH,
    PENALTY_PA_PER_M,
    SPECTRAL_RADIUS,
    TIME_STEP_S,
    VELOCITY_M_PER_S,
    WIDTH_GRADING,
    WIRE_RADIUS_M,
)
from fem_study.felt_gate.types.drop_record import DropRecord
from fem_study.materials.middle_c_hammer import STULOV_DEVICE_MASS_KG


@jaxtyped(typechecker=beartype)
def record_staleness(record: DropRecord, law: FeltLaw) -> str | None:
    """Why a gate record can't be scored against today's gate, or None if it can.

    It must have ended by letting go, and have run with today's law (gate_felt_law.py),
    mesh, contact stiffness, wire, step, ρ∞, speed and mass (gate_drop_settings.py); the
    reason names the first thing that differs.
    """
    if record.end != "let go":
        return f"the drop didn't let go: {record.end or 'still running'}"
    if record.law != law:
        recorded = record.law or "a law of another form, before the Kelvin–Voigt law"
        return f"stale: the law differs (recorded {recorded}, today {law})"
    ran = (record.elements, record.width_grading, record.penalty_pa_per_m, record.wire_radius_m)
    today = (MESH, WIDTH_GRADING, PENALTY_PA_PER_M, WIRE_RADIUS_M)
    if ran != today:
        return f"stale: the mesh or face differs (recorded {ran}, today {today})"
    drop = (record.time_step_s, record.velocity_m_per_s, record.hammer_mass_kg)
    if drop != (TIME_STEP_S, VELOCITY_M_PER_S, STULOV_DEVICE_MASS_KG):
        return f"stale: the step, speed or mass differs (recorded {drop})"
    if record.spectral_radius != SPECTRAL_RADIUS:
        return f"stale: the step's ρ∞ differs (recorded {record.spectral_radius})"
    return None
