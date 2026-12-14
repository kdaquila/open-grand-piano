import datetime
import functools
import shutil
import sys

import jax
import numpy as np

from fem_study.felt_gate.gate_drop_checkpoint import gate_drop_checkpoint
from fem_study.felt_gate.gate_drop_diagnosis import gate_drop_diagnosis
from fem_study.felt_gate.gate_drop_hook import gate_drop_hook
from fem_study.felt_gate.gate_drop_options import gate_drop_options
from fem_study.felt_gate.gate_drop_resume import gate_drop_resume
from fem_study.felt_gate.gate_drop_settings import (
    GATE_RECORD_PATH,
    MESH,
    PENALTY_PA_PER_M,
    RESULTS_DIR,
    RUN_RECORD_PREFIX,
    SPECTRAL_RADIUS,
    STULOV_TIME_STEP_S,
    TIME_STEP_S,
    VELOCITY_M_PER_S,
    WIDTH_GRADING,
    WIRE_RADIUS_M,
)
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.gate_record_header import gate_record_header
from fem_study.felt_gate.gate_record_settings import gate_record_settings
from fem_study.felt_gate.types.gate_drop_options import GateDropOptions
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_start_velocities import drop_start_velocities
from fem_study.hammer.drop_stopped_error import DropStoppedError
from fem_study.hammer.felt_drop import felt_drop
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.io.append_json_line import append_json_line
from fem_study.io.git_commit import git_commit
from fem_study.materials import middle_c_hammer as hammer


def felt_gate_drop(options: GateDropOptions) -> None:
    """Run the felt's gate drop and write its record: 1.3 m/s with 36 g on a 1 mm wire.

    The meshed hammer, with today's gate law (felt_gate/gate_felt_law.py), is
    dropped once (felt_gate/gate_drop_settings.py). Every step is appended to
    results/felt_gate_drop_[<name>-]<start time>.jsonl as it is taken, after a header
    saying what the drop ran with; a last line says how it ended. Every 20 steps the
    drop's state is saved beside it (<record stem>.checkpoint.npz), and
    --resume <record> carries a killed run on from there, only under the commit it was
    started with (felt_gate/gate_drop_resume.py). Stop rules end it early
    (drop_stop_reason.py), leaving a diagnosis bundle (felt_gate/gate_drop_diagnosis.py)
    and exiting with an error. Only a drop on the gate's mesh, from a clean commit, that
    ends by letting go is copied to records/felt_gate_drop.jsonl, the gate's record,
    which the felt tests score (docs/fem-felt-requirements.md, the gate).
    Run from fem-study/: uv run python -m fem_study.runs.felt_gate_drop [options]
    (felt_gate/gate_drop_options.py).
    """
    jax.config.update("jax_enable_x64", True)
    mass, speed, mesh = hammer.STULOV_DEVICE_MASS_KG, VELOCITY_M_PER_S, options.mesh
    stulov = StulovHammer(
        hammer.STULOV_STIFFNESS_N_PER_MM_P,
        hammer.STULOV_EXPONENT,
        hammer.STULOV_HEREDITARY_AMPLITUDE,
        hammer.STULOV_RELAXATION_TIME_S,
        mass,
    )
    stulov_peak = float(np.max(stulov_hammer_drop(stulov, speed, STULOV_TIME_STEP_S)[2]))
    law = gate_felt_law()
    model = middle_c_drop_model(law, mass, *mesh, WIDTH_GRADING, PENALTY_PA_PER_M, WIRE_RADIUS_M)
    masses = np.asarray(model.masses_kg)
    arrival = drop_kinetic_energy(masses, drop_start_velocities(model, speed))
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    commit = git_commit(RESULTS_DIR.parent)
    header = gate_record_header(law, model, mesh, WIDTH_GRADING, mass, arrival, stulov_peak, commit)
    settings = gate_record_settings(header)
    if options.resume is None:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        label = f"{options.name}-" if options.name else ""
        record = RESULTS_DIR / f"{RUN_RECORD_PREFIX}{label}{stamp}.jsonl"
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        append_json_line(record, header)
        start = None
    else:
        record = options.resume
        start = gate_drop_resume(record, settings, commit)
        print(f"resuming from step {start.step} ({start.time_s * 1e3:.3f} ms)", flush=True)
    print(
        f"{masses.shape[0]} unknowns; E_r {law.relaxed_modulus_pa:.4g} Pa, "
        f"η {law.viscosity_pa_s:.4g} Pa·s",
        flush=True,
    )
    print(f"arrival {arrival * 1e3:.2f} mJ; Stulov's peak {stulov_peak:.1f} N", flush=True)
    print(f"recording to {record} under {commit}", flush=True)
    hook = functools.partial(
        gate_drop_hook, record, arrival, stulov_peak, stop_after_step=options.stop_after_step
    )
    saver = functools.partial(gate_drop_checkpoint, record, commit, settings)
    try:
        felt_drop(
            model,
            speed,
            TIME_STEP_S,
            crown,
            hook,
            spectral_radius=SPECTRAL_RADIUS,
            start=start,
            checkpoint=saver,
        )
    except DropStoppedError as stop:
        bundle = gate_drop_diagnosis(record, commit, settings, stop)
        append_json_line(record, {"kind": "end", "end": str(stop)})
        print(f"{stop}; diagnosis in {bundle}", flush=True)
        raise
    except KeyboardInterrupt as stop:
        append_json_line(record, {"kind": "end", "end": str(stop) or "interrupted"})
        raise
    append_json_line(record, {"kind": "end", "end": "let go"})
    if mesh != MESH or commit == "unknown" or commit.endswith("+changes"):
        print(f"let go; not the gate's record (mesh {mesh}, commit {commit})", flush=True)
        return
    GATE_RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(record, GATE_RECORD_PATH)
    print(f"let go; the gate's record is {GATE_RECORD_PATH}", flush=True)


if __name__ == "__main__":
    felt_gate_drop(gate_drop_options(sys.argv[1:]))
