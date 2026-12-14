import functools
import json
from pathlib import Path

import numpy as np
import pytest

from fem_study.felt_gate.gate_drop_hook import gate_drop_hook
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.hammer.drop_kinetic_energy import drop_kinetic_energy
from fem_study.hammer.drop_start_velocities import drop_start_velocities
from fem_study.hammer.felt_drop import felt_drop
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.materials import middle_c_hammer as hammer


@pytest.mark.dormant
def test_a_medium_flat_drop_records_every_step_and_never_gains_energy(tmp_path: Path) -> None:
    """The recorded drop's plumbing on the medium mesh against a flat face (about a minute).

    Not the coarse (2, 1, 1, 2) mesh: since its midside nodes were centred (2026-12-13) its
    crown node has mass and meets the stiff contact within one step, which gains about 1%
    of the energy for a step, an artefact of so coarse a crown.

    Every step is in the record, the record's travels and forces match what felt_drop
    returns, the kinetic and stored energy never rises above the arrival energy, the felt
    took energy, and the balance closes: arrival = total + the felt's and the
    integrator's losses, within 0.5% of the arrival energy at every step.
    """
    law = gate_felt_law()
    model = middle_c_drop_model(law, 0.036, 4, 2, 2, 4, 2.0, 1e14, 0.0)
    arrival = drop_kinetic_energy(np.asarray(model.masses_kg), drop_start_velocities(model, 1.3))
    path = tmp_path / "drop.jsonl"
    hook = functools.partial(gate_drop_hook, path, arrival, 158.5)
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    times, travels, forces = felt_drop(model, 1.3, 5e-6, crown, hook, spectral_radius=0.8)
    steps = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(steps) == len(times)
    assert np.allclose([s["travel_m"] for s in steps], travels)
    assert np.allclose([s["force_n"] for s in steps], forces)
    assert max(s["total_j"] for s in steps) <= arrival * (1 + 1e-9)
    assert steps[-1]["felt_loss_j"] > 0.1 * arrival
    for s in steps:
        left = arrival - s["total_j"] - s["felt_loss_j"] - s["integrator_loss_j"]
        assert abs(left) <= 0.005 * arrival
