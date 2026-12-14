import dataclasses
import datetime

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_settings import (
    SPECTRAL_RADIUS,
    TIME_STEP_S,
    VELOCITY_M_PER_S,
)
from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def gate_record_header(
    law: FeltLaw,
    model: DropModel,
    mesh: tuple[int, int, int, int],
    width_grading: float,
    hammer_mass_kg: float,
    arrival_j: float,
    stulov_peak_n: float,
    commit: str,
) -> dict[str, object]:
    """The first line of the gate drop's record: what the drop ran with, to score it by.

    The law (every field), the mesh (element counts, grading, contact stiffness, wire
    radius and unknowns, from the model as run), the step and its ρ∞, speed and mass, the
    arrival energy ½·M·V² (J) and Stulov's peak force at the same speed and mass (N), the
    git commit and the start time. The felt tests compare the law, mesh, step and ρ∞ with
    today's and call the record stale if they differ (docs/fem-felt-requirements.md, the
    gate).
    """
    return {
        "kind": "header",
        "law": dataclasses.asdict(law),
        "mesh": {
            "elements": list(mesh),
            "width_grading": width_grading,
            "penalty_pa_per_m": model.penalty_pa_per_m,
            "wire_radius_m": model.face_radius_m,
            "unknowns": model.masses_kg.shape[0],
        },
        "time_step_s": TIME_STEP_S,
        "spectral_radius": SPECTRAL_RADIUS,
        "velocity_m_per_s": VELOCITY_M_PER_S,
        "hammer_mass_kg": hammer_mass_kg,
        "arrival_j": arrival_j,
        "stulov_peak_n": stulov_peak_n,
        "commit": commit,
        "started": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
    }
