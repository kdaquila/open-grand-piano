import datetime
import json
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.checkpoint_path import checkpoint_path
from fem_study.felt_gate.load_drop_checkpoint import load_drop_checkpoint
from fem_study.felt_gate.resume_refusal import resume_refusal
from fem_study.hammer.types.drop_state import DropState
from fem_study.io.append_json_line import append_json_line


@jaxtyped(typechecker=beartype)
def gate_drop_resume(record_path: Path, today_settings_json: str, head_commit: str) -> DropState:
    """Ready a gate drop's record to carry on from its checkpoint; returns the state to resume.

    Loads <record stem>.checkpoint.npz and refuses (ValueError, saying why:
    resume_refusal.py) unless it, the record and HEAD agree. Then cuts the record back to
    where it was when the checkpoint was saved, dropping the steps taken since and any
    end line (the resumed run takes those steps again, identically), and appends a line
    {"kind": "resume", "from_step", "commit", "at"}, which the record's readers skip.
    Mutates the record on purpose.
    """
    checkpoint = load_drop_checkpoint(checkpoint_path(record_path, "checkpoint"))
    with record_path.open(encoding="utf-8") as file:
        header = json.loads(file.readline())
    size = record_path.stat().st_size
    refusal = resume_refusal(checkpoint, header, size, today_settings_json, head_commit)
    if refusal is not None:
        raise ValueError(f"can't resume {record_path.name}: {refusal}")
    with record_path.open("r+b") as file:
        file.truncate(checkpoint.record_bytes)
    at = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    line: dict[str, object] = {
        "kind": "resume",
        "from_step": checkpoint.state.step,
        "commit": head_commit,
        "at": at,
    }
    append_json_line(record_path, line)
    return checkpoint.state
