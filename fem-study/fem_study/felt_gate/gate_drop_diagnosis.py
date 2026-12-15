import dataclasses
import json
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.checkpoint_path import checkpoint_path
from fem_study.felt_gate.save_drop_checkpoint import save_drop_checkpoint
from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint
from fem_study.hammer.drop_stopped_error import DropStoppedError


@jaxtyped(typechecker=beartype)
def gate_drop_diagnosis(
    record_path: Path, commit: str, settings_json: str, stop: DropStoppedError
) -> Path:
    """Leave a stopped gate drop's diagnosis bundle beside its record; returns the .json.

    <record stem>.diagnosis.npz holds the state the failing step started from, in a
    checkpoint's form (load_drop_checkpoint.py), so hammer/drop_advance.py can replay
    exactly that step; <record stem>.diagnosis.json says why it stopped, at which step,
    under which commit, and the failing step's report (none if Newton didn't converge).
    Agents diagnose from it and propose; the owner decides (the plan's guardrails).
    Writes to disk on purpose.
    """
    size = record_path.stat().st_size
    bundle = DropCheckpoint(stop.state, commit, settings_json, size)
    save_drop_checkpoint(checkpoint_path(record_path, "diagnosis"), bundle)
    summary = {
        "reason": str(stop),
        "failing_step": stop.state.step + 1,
        "commit": commit,
        "report": None if stop.report is None else dataclasses.asdict(stop.report),
    }
    path = record_path.with_name(f"{record_path.stem}.diagnosis.json")
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return path
