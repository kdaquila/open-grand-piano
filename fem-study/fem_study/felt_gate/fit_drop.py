import datetime
import functools
from pathlib import Path

import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_hook import gate_drop_hook
from fem_study.felt_gate.gate_drop_settings import (
    PENALTY_PA_PER_M,
    RESULTS_DIR,
    SPECTRAL_RADIUS,
    TIME_STEP_S,
    WIDTH_GRADING,
    WIRE_RADIUS_M,
)
from fem_study.felt_gate.gate_record_header import gate_record_header
from fem_study.felt_gate.gate_stulov_targets import gate_stulov_targets
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_start_velocities import drop_start_velocities
from fem_study.hammer.felt_drop import felt_drop
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.io.append_json_line import append_json_line
from fem_study.io.git_commit import git_commit
from fem_study.materials import middle_c_hammer as hammer


@jaxtyped(typechecker=beartype)
def fit_drop(
    law: FeltLaw, velocity_m_per_s: float, mesh: tuple[int, int, int, int], name: str
) -> Path:
    """Drop the meshed hammer (36 g) on the 1 mm wire with a law and speed; its record's path.

    As the gate's drop (runs/felt_gate_drop.py: the same step, ρ∞, contact, stop rules and
    record lines), but with any law, speed and mesh, no checkpoints, and never copied to
    the gate's record: the fit's drops (runs/fit_felt_drop.py) and its checks at other
    speeds. The record is results/felt_fit_drop_<name>-<start time>.jsonl; its header's
    speed and Stulov's peak are this drop's. A stop rule raises DropStoppedError
    (hammer/drop_stopped_error.py) after writing the record's end line.
    """
    mass = hammer.STULOV_DEVICE_MASS_KG
    peak = gate_stulov_targets(velocity_m_per_s, mass).peak_force_n
    model = middle_c_drop_model(law, mass, *mesh, WIDTH_GRADING, PENALTY_PA_PER_M, WIRE_RADIUS_M)
    masses = np.asarray(model.masses_kg)
    arrival = drop_kinetic_energy(masses, drop_start_velocities(model, velocity_m_per_s))
    commit = git_commit(RESULTS_DIR.parent)
    header = gate_record_header(law, model, mesh, WIDTH_GRADING, mass, arrival, peak, commit)
    header["velocity_m_per_s"] = velocity_m_per_s
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    record = RESULTS_DIR / f"felt_fit_drop_{name}-{stamp}.jsonl"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    append_json_line(record, header)
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    hook = functools.partial(gate_drop_hook, record, arrival, peak)
    try:
        felt_drop(
            model, velocity_m_per_s, TIME_STEP_S, crown, hook, spectral_radius=SPECTRAL_RADIUS
        )
    except BaseException as stop:  # a stop rule, a failed step or Ctrl+C: the record says so
        append_json_line(record, {"kind": "end", "end": str(stop)})
        raise
    append_json_line(record, {"kind": "end", "end": "let go"})
    return record
