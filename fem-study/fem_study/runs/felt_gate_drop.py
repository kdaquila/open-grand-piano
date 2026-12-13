import dataclasses
import functools
import shutil

import jax
import numpy as np

from fem_study.felt_gate.gate_drop_hook import gate_drop_hook
from fem_study.felt_gate.gate_drop_settings import (
    GATE_RECORD_PATH,
    MESH,
    PENALTY_PA_PER_M,
    RUN_RECORD_PATH,
    STULOV_TIME_STEP_S,
    TIME_STEP_S,
    VELOCITY_M_PER_S,
    WIDTH_GRADING,
    WIRE_RADIUS_M,
    WIRE_STIFFENING,
)
from fem_study.felt_gate.gate_record_header import gate_record_header
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_start_velocities import drop_start_velocities
from fem_study.hammer.felt_drop import felt_drop
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.stulov_mapped_law import stulov_mapped_law
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.io.append_json_line import append_json_line
from fem_study.io.git_commit import git_commit
from fem_study.materials import middle_c_hammer as hammer


def felt_gate_drop() -> None:
    """Run the felt's gate drop and write its record: 1.3 m/s with 36 g on a 1 mm wire.

    The meshed hammer, with the mapped law stiffened for the wire (WIRE_STIFFENING), is
    dropped once (felt_gate/gate_drop_settings.py). Every step is appended to
    results/felt_gate_drop.jsonl as it is taken, after a header saying what the drop ran
    with; a last line says how it ended. Stop rules end it early (drop_stop_reason.py).
    Only a drop that ends by letting go is copied to records/felt_gate_drop.jsonl, the
    gate's record, which the felt tests score (docs/fem-felt-requirements.md, the gate).
    Run from fem-study/: uv run python -m fem_study.runs.felt_gate_drop
    """
    jax.config.update("jax_enable_x64", True)
    mass, speed = hammer.STULOV_DEVICE_MASS_KG, VELOCITY_M_PER_S
    stulov = StulovHammer(
        hammer.STULOV_STIFFNESS_N_PER_MM_P,
        hammer.STULOV_EXPONENT,
        hammer.STULOV_HEREDITARY_AMPLITUDE,
        hammer.STULOV_RELAXATION_TIME_S,
        mass,
    )
    stulov_peak = float(np.max(stulov_hammer_drop(stulov, speed, STULOV_TIME_STEP_S)[2]))
    mapped = stulov_mapped_law()
    law = dataclasses.replace(
        mapped, instant_modulus_pa=mapped.instant_modulus_pa * WIRE_STIFFENING
    )
    model = middle_c_drop_model(law, mass, *MESH, WIDTH_GRADING, PENALTY_PA_PER_M, WIRE_RADIUS_M)
    masses = np.asarray(model.masses_kg)
    arrival = drop_kinetic_energy(masses, drop_start_velocities(model, speed))
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    commit = git_commit(RUN_RECORD_PATH.parent.parent)
    header = gate_record_header(law, model, MESH, WIDTH_GRADING, mass, arrival, stulov_peak, commit)
    RUN_RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    RUN_RECORD_PATH.unlink(missing_ok=True)
    append_json_line(RUN_RECORD_PATH, header)
    print(f"{masses.shape[0]} unknowns; E_d {law.instant_modulus_pa:.4g} Pa", flush=True)
    print(f"arrival {arrival * 1e3:.2f} mJ; Stulov's peak {stulov_peak:.1f} N", flush=True)
    print(f"recording to {RUN_RECORD_PATH}", flush=True)
    hook = functools.partial(gate_drop_hook, RUN_RECORD_PATH, arrival, stulov_peak)
    try:
        felt_drop(model, speed, TIME_STEP_S, crown, hook)
    except (RuntimeError, KeyboardInterrupt) as stop:
        append_json_line(RUN_RECORD_PATH, {"kind": "end", "end": str(stop) or "interrupted"})
        raise
    append_json_line(RUN_RECORD_PATH, {"kind": "end", "end": "let go"})
    GATE_RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(RUN_RECORD_PATH, GATE_RECORD_PATH)
    print(f"let go; the gate's record is {GATE_RECORD_PATH}", flush=True)


if __name__ == "__main__":
    felt_gate_drop()
