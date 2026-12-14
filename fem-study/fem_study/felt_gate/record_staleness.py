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

    It must have ended by letting go, under one clean commit (resumes included: the
    plan's guardrails, 2026-12-13), and have run with today's law (gate_felt_law.py),
    mesh, contact stiffness, wire, step, ρ∞, speed and mass (gate_drop_settings.py); the
    reason names the first thing that differs.
    """
    ran = (record.elements, record.width_grading, record.penalty_pa_per_m, record.wire_radius_m)
    today = (MESH, WIDTH_GRADING, PENALTY_PA_PER_M, WIRE_RADIUS_M)
    drop = (record.time_step_s, record.velocity_m_per_s, record.hammer_mass_kg)
    others = [commit for commit in record.resume_commits if commit != record.commit]
    rules = [
        (
            record.end != "let go",
            f"the drop didn't let go: {record.end or 'still running'}",
        ),
        (
            record.commit == "unknown" or record.commit.endswith("+changes"),
            f"stale: made from a tree with uncommitted changes or no git ({record.commit})",
        ),
        (
            bool(others),
            f"stale: resumed under another commit ({others[:1]}, started {record.commit})",
        ),
        (
            record.law != law,
            "stale: the law differs (recorded "
            f"{record.law or 'a law of another form, before the 2026-12-14 rebuild'}, "
            f"today {law})",
        ),
        (ran != today, f"stale: the mesh or face differs (recorded {ran}, today {today})"),
        (
            drop != (TIME_STEP_S, VELOCITY_M_PER_S, STULOV_DEVICE_MASS_KG),
            f"stale: the step, speed or mass differs (recorded {drop})",
        ),
        (
            record.spectral_radius != SPECTRAL_RADIUS,
            f"stale: the step's ρ∞ differs (recorded {record.spectral_radius})",
        ),
    ]
    for tripped, reason in rules:
        if tripped:
            return reason
    return None
