from dataclasses import dataclass

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.hammer.types.drop_state import DropState


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class DropCheckpoint:
    """A gate drop saved mid-run, to resume from (felt_gate/save_drop_checkpoint.py).

    The drop's state, and what a resume must check before trusting it: the commit the
    run was made under, what it ran with, and how much of its record was written when it
    was saved. A stopped drop's diagnosis bundle (gate_drop_diagnosis.py) has the same
    form, holding the failing step's inputs.
    """

    state: DropState
    # The git commit the run was made under (io/git_commit.py), "+changes" if dirty.
    commit: str
    # What the drop ran with: the record's header without its commit and start time
    # (gate_record_settings.py), as sorted JSON.
    settings_json: str
    # The record's length in bytes when this state's step had been written to it: a
    # resume cuts the record back to here, dropping the steps it will take again.
    record_bytes: int
