import json
from pathlib import Path
from typing import Any

import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.types.drop_record import DropRecord


@jaxtyped(typechecker=beartype)
def read_drop_record(path: Path) -> DropRecord:
    """Read a gate drop's JSON Lines record (runs/felt_gate_drop.py) into a DropRecord.

    A typed wrapper around json: the header (gate_record_header.py), every step line in
    order, and the end line if there is one. A half-written last line, from a run still
    going, is skipped. Records made before ρ∞ and the integrator's loss were recorded
    read as ρ∞ = 1 and no loss. Raises ValueError if there's no header.
    """
    header: dict[str, Any] | None = None
    steps: list[dict[str, Any]] = []
    end: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if entry.get("kind") == "header":
            header = entry
        elif entry.get("kind") == "step":
            steps.append(entry)
        elif entry.get("kind") == "end":
            end = str(entry["end"])
    if header is None:
        raise ValueError(f"{path} has no header line")
    mesh = header["mesh"]
    counts = [int(count) for count in mesh["elements"]]
    keys = ("time_s", "travel_m", "speed_m_per_s", "force_n", "kinetic_j", "relaxed_j")
    columns = {key: np.array([float(step[key]) for step in steps]) for key in keys}
    columns["instant_j"] = np.array([float(step["instant_j"]) for step in steps])
    columns["wall_s"] = np.array([float(step["wall_s"]) for step in steps])
    loss = [float(step.get("integrator_loss_j", 0.0)) for step in steps]
    return DropRecord(
        law=FeltLaw(**{key: float(value) for key, value in header["law"].items()}),
        elements=(counts[0], counts[1], counts[2], counts[3]),
        width_grading=float(mesh["width_grading"]),
        penalty_pa_per_m=float(mesh["penalty_pa_per_m"]),
        wire_radius_m=float(mesh["wire_radius_m"]),
        unknowns=int(mesh["unknowns"]),
        time_step_s=float(header["time_step_s"]),
        spectral_radius=float(header.get("spectral_radius", 1.0)),
        velocity_m_per_s=float(header["velocity_m_per_s"]),
        hammer_mass_kg=float(header["hammer_mass_kg"]),
        arrival_j=float(header["arrival_j"]),
        stulov_peak_n=float(header["stulov_peak_n"]),
        commit=str(header["commit"]),
        started=str(header["started"]),
        times_s=columns["time_s"],
        travels_m=columns["travel_m"],
        speeds_m_per_s=columns["speed_m_per_s"],
        forces_n=columns["force_n"],
        kinetic_j=columns["kinetic_j"],
        relaxed_j=columns["relaxed_j"],
        instant_j=columns["instant_j"],
        newton_updates=np.array([int(step["newton_updates"]) for step in steps], dtype=np.int64),
        wall_s=columns["wall_s"],
        integrator_loss_j=np.array(loss),
        end=end,
    )
