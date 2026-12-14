from dataclasses import dataclass

import numpy as np
from beartype import beartype
from jaxtyping import Float, Int, jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class DropRecord:
    """A gate drop's record, read back (read_drop_record.py): what it ran with, and each step.

    The steps are the record's per-step lines (types/drop_step_report.py in hammer/), the
    starting state first; a record still being written holds the steps so far and no end.
    """

    # None for a record made with a law of another form (before the Kelvin–Voigt law).
    law: FeltLaw | None
    # Element counts (arc, leg, thickness, width), the width grading, the contact
    # stiffness (Pa/m), the wire's radius (m; 0 for a flat face) and the unknowns.
    elements: tuple[int, int, int, int]
    width_grading: float
    penalty_pa_per_m: float
    wire_radius_m: float
    unknowns: int
    time_step_s: float
    # Generalized-α's ρ∞ (gate_drop_settings.py); 1 for records made before it was named.
    spectral_radius: float
    velocity_m_per_s: float
    hammer_mass_kg: float
    # ½·M·V² (J) and Stulov's peak force at the same speed and mass (N).
    arrival_j: float
    stulov_peak_n: float
    commit: str
    started: str
    times_s: Float[np.ndarray, " steps"]
    travels_m: Float[np.ndarray, " steps"]
    speeds_m_per_s: Float[np.ndarray, " steps"]
    forces_n: Float[np.ndarray, " steps"]
    kinetic_j: Float[np.ndarray, " steps"]
    # Kinetic + stored, and the felt damper's work so far, J (hammer/types/drop_step_report.py).
    # Older records give their relaxed energy as the total and no felt loss.
    total_j: Float[np.ndarray, " steps"]
    felt_loss_j: Float[np.ndarray, " steps"]
    newton_updates: Int[np.ndarray, " steps"]
    wall_s: Float[np.ndarray, " steps"]
    # The integrator's loss so far, J (hammer/types/drop_step_report.py); 0 in older records.
    integrator_loss_j: Float[np.ndarray, " steps"]
    # How the drop ended ("let go", or "stopped: ..."), or None while it runs.
    end: str | None
    # The commit each resume ran under, in order (felt_gate/gate_drop_resume.py); none
    # for a drop run in one go. The gate takes only records made under one commit.
    resume_commits: tuple[str, ...] = ()
