import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from fem_study.felt_gate.drop_scores import drop_scores
from fem_study.felt_gate.gate_column_law import gate_column_law
from fem_study.felt_gate.gate_drop_settings import (
    MESH,
    PENALTY_PA_PER_M,
    SPECTRAL_RADIUS,
    TIME_STEP_S,
    WIDTH_GRADING,
    WIRE_RADIUS_M,
)
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.gate_stulov_targets import gate_stulov_targets
from fem_study.felt_gate.material_scores import material_scores
from fem_study.felt_gate.meshed_head_mass import meshed_head_mass
from fem_study.felt_gate.ramp_stress import ramp_stress
from fem_study.felt_gate.read_drop_record import read_drop_record
from fem_study.felt_gate.record_staleness import record_staleness
from fem_study.felt_gate.scorecard_text import scorecard_text
from fem_study.felt_gate.strike_ramp_stress import strike_ramp_stress
from fem_study.felt_gate.types.drop_record import DropRecord
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.materials import middle_c_hammer as h
from fem_study.materials.middle_c_hammer import STULOV_DEVICE_MASS_KG


def test_stulovs_drop_gives_the_requirements_pages_targets() -> None:
    """T-c at 1.3 m/s with 36 g: 0.941 ms above 1%, 158.4 N, 0.554 mm, p 3.13, rebound 0.264."""
    t = gate_stulov_targets(1.3, 0.036)
    assert t.contact_s == pytest.approx(0.941e-3, abs=1e-6)
    assert t.peak_force_n == pytest.approx(158.4, abs=0.1)
    assert t.max_compression_m == pytest.approx(0.554e-3, abs=1e-6)
    assert t.exponent == pytest.approx(3.13, abs=0.01)
    assert t.rebound_ratio == pytest.approx(0.264, abs=0.001)


def test_the_strike_ramp_reproduces_h2s_numbers() -> None:
    """The gate's law gives the old column law's 14.2 MPa through the ramp, pads 0.0002–0.03 (H2).

    The rebuilt law's k and m were fitted to the old gate law's slow squeeze and its damper
    time is the old η/E_r, so through the same squeeze (E_r·cⁿ + η·n·cⁿ/T + E₀·c) it lands
    within the fit's 3%.
    """
    column = gate_column_law()
    c, n, duration = 0.05, column.exponent, 0.85e-3
    old = column.relaxed_modulus_pa * c**n + column.viscosity_pa_s * n * c**n / duration
    ours = ramp_stress(gate_felt_law(), c, duration)
    assert ours == pytest.approx(old + 0.6e6 * c, rel=0.03)
    assert strike_ramp_stress(5e6, 2.5, 0.99, 20e-6, 0.05, 0.85e-3) == pytest.approx(
        0.000185e6, rel=0.01
    )
    assert strike_ramp_stress(60e6, 1.5, 0.99, 20e-6, 0.05, 0.85e-3) == pytest.approx(
        0.0299e6, rel=0.01
    )


def test_the_meshed_head_weighs_what_the_design_does() -> None:
    """At 1000 kg/m³ the meshed felt and the maple head make the design's 8.41 g."""
    assert meshed_head_mass(1000.0) == pytest.approx(8.412e-3, abs=1e-5)


def stulov_like_record(path: Path, end: str) -> Path:
    """A gate record written from Stulov's own drop, sampled at the gate's step, to score."""
    law = gate_felt_law()
    hammer = StulovHammer(
        h.STULOV_STIFFNESS_N_PER_MM_P,
        h.STULOV_EXPONENT,
        h.STULOV_HEREDITARY_AMPLITUDE,
        h.STULOV_RELAXATION_TIME_S,
        STULOV_DEVICE_MASS_KG,
    )
    t, u, f = stulov_hammer_drop(hammer, 1.3, TIME_STEP_S)
    v = np.gradient(u, t)
    arrival = 0.5 * STULOV_DEVICE_MASS_KG * 1.3**2
    header = {
        "kind": "header",
        "law": dataclasses.asdict(law),
        "mesh": {
            "elements": list(MESH),
            "width_grading": WIDTH_GRADING,
            "penalty_pa_per_m": PENALTY_PA_PER_M,
            "wire_radius_m": WIRE_RADIUS_M,
            "unknowns": 6281,
        },
        "time_step_s": TIME_STEP_S,
        "spectral_radius": SPECTRAL_RADIUS,
        "velocity_m_per_s": 1.3,
        "hammer_mass_kg": STULOV_DEVICE_MASS_KG,
        "arrival_j": arrival,
        "stulov_peak_n": 158.4,
        "commit": "test",
        "started": "2026-12-13T00:00:00+00:00",
    }
    lines = [json.dumps(header)]
    for k in range(len(t)):
        kinetic = 0.5 * STULOV_DEVICE_MASS_KG * v[k] ** 2
        step = {
            "kind": "step",
            "time_s": t[k],
            "travel_m": u[k],
            "speed_m_per_s": v[k],
            "force_n": f[k],
            "kinetic_j": kinetic,
            "total_j": min(kinetic, arrival),
            "felt_loss_j": arrival - min(kinetic, arrival),
            "newton_updates": 5,
            "wall_s": 18.0,
            "deepest_overlap_m": 5e-6,
            "mirror_crossing_m": 0.0,
        }
        lines.append(json.dumps(step))
    lines.append(json.dumps({"kind": "end", "end": end}))
    lines.append('{"kind": "step", "time_')  # a torn last line, as from a run still writing
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_stulovs_own_drop_passes_every_gated_line(tmp_path: Path) -> None:
    """Scored against itself, Stulov's drop passes the gate, every line good or close."""
    record = read_drop_record(stulov_like_record(tmp_path / "r.jsonl", "let go"))
    assert record_staleness(record, gate_felt_law()) is None
    lines = drop_scores(record, gate_stulov_targets(1.3, STULOV_DEVICE_MASS_KG))
    failed = [line.name for line in lines if line.gating and not line.passes]
    assert failed == []
    contact = next(line for line in lines if line.name == "contact time")
    assert contact.good


def test_a_record_with_another_law_or_no_let_go_is_named_stale(tmp_path: Path) -> None:
    """Staleness names what differs; the scorecard shouts it on top."""
    record = read_drop_record(stulov_like_record(tmp_path / "r.jsonl", "stopped: Newton"))
    reason = record_staleness(record, gate_felt_law())
    assert reason is not None and "didn't let go" in reason
    finished = dataclasses.replace(record, end="let go")
    softer = dataclasses.replace(gate_felt_law(), power_modulus_pa=1.0)
    other = record_staleness(finished, softer)
    assert other is not None and "law differs" in other
    text = scorecard_text("t", material_scores(gate_felt_law(), 1000.0), reason)
    assert "DIDN'T LET GO" in text


def test_a_record_is_read_whole(tmp_path: Path) -> None:
    """Every step line is read, in order, and the torn last line skipped."""
    record: DropRecord = read_drop_record(stulov_like_record(tmp_path / "r.jsonl", "let go"))
    assert record.times_s[0] == 0.0 and np.all(np.diff(record.times_s) > 0)
    assert record.law == gate_felt_law() and record.end == "let go"


def test_a_record_from_a_dirty_tree_or_resumed_under_another_commit_is_stale(
    tmp_path: Path,
) -> None:
    """The gate takes only records made under one clean commit (the plan's guardrails)."""
    record = read_drop_record(stulov_like_record(tmp_path / "r.jsonl", "let go"))
    dirty = record_staleness(dataclasses.replace(record, commit="abc+changes"), gate_felt_law())
    assert dirty is not None and "uncommitted" in dirty
    same = dataclasses.replace(record, resume_commits=("test", "test"))
    assert record_staleness(same, gate_felt_law()) is None
    other = record_staleness(dataclasses.replace(record, resume_commits=("x",)), gate_felt_law())
    assert other is not None and "another commit" in other
