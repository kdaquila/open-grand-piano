from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.checkpoint_path import checkpoint_path
from fem_study.felt_gate.save_drop_checkpoint import save_drop_checkpoint
from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint
from fem_study.hammer.types.drop_state import DropState


@jaxtyped(typechecker=beartype)
def gate_drop_checkpoint(
    record_path: Path, commit: str, settings_json: str, state: DropState
) -> None:
    """Save the gate drop's state beside its record, replacing the last checkpoint.

    felt_drop.py's checkpoint hook, called after the step's line is in the record, so
    the record's length now marks where a resume from this state cuts it back to. Bind
    the first three with functools.partial. Writes to disk on purpose.
    """
    size = record_path.stat().st_size
    checkpoint = DropCheckpoint(state, commit, settings_json, size)
    save_drop_checkpoint(checkpoint_path(record_path, "checkpoint"), checkpoint)
