import dataclasses
from pathlib import Path

import pytest

from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.load_drop_checkpoint import load_drop_checkpoint
from fem_study.felt_gate.save_drop_checkpoint import save_drop_checkpoint
from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint
from fem_study.hammer.felt_drop import felt_drop
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.types.drop_state import DropState
from fem_study.hammer.types.drop_step_report import DropStepReport
from fem_study.materials import middle_c_hammer as hammer


def without_wall_time(report: DropStepReport) -> dict[str, float | int]:
    """A step's report as a dict, without its wall time, the one thing a rerun may change."""
    fields = dataclasses.asdict(report)
    del fields["wall_s"]
    return fields


@pytest.mark.dormant
def test_a_drop_killed_and_resumed_steps_exactly_as_one_never_stopped(tmp_path: Path) -> None:
    """The medium-mesh wire drop, stopped at step 107 and resumed from step 100's checkpoint.

    About three minutes. The plan's guardrails (2026-12-13) ask a resume to join
    seamlessly: every step after the checkpoint, resumed through an .npz on disk, must
    report bit for bit what the uninterrupted drop reported (all but the wall time), and
    the stopped run's steps up to the stop must too.
    """
    law = gate_felt_law()
    model = middle_c_drop_model(law, 0.036, 4, 2, 2, 4, 2.0, 1e14, 0.5e-3)
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M

    whole: list[DropStepReport] = []
    felt_drop(model, 1.3, 5e-6, crown, whole.append, spectral_radius=0.8)

    stopped: list[DropStepReport] = []
    saved: list[DropState] = []

    def stop_at_107(report: DropStepReport) -> None:
        """Record the step, then stop as Ctrl+C would once step 107 is recorded."""
        stopped.append(report)
        if report.step >= 107:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        felt_drop(
            model, 1.3, 5e-6, crown, stop_at_107, spectral_radius=0.8, checkpoint=saved.append
        )
    assert [state.step for state in saved] == [20, 40, 60, 80, 100]
    path = tmp_path / "drop.checkpoint.npz"
    save_drop_checkpoint(path, DropCheckpoint(saved[-1], "test", "{}", 0))
    start = load_drop_checkpoint(path).state

    resumed: list[DropStepReport] = []
    felt_drop(model, 1.3, 5e-6, crown, resumed.append, spectral_radius=0.8, start=start)

    assert [without_wall_time(r) for r in stopped] == [without_wall_time(r) for r in whole[:108]]
    assert resumed[0].step == 101
    assert len(whole) == 101 + len(resumed)
    assert [without_wall_time(r) for r in resumed] == [without_wall_time(r) for r in whole[101:]]
