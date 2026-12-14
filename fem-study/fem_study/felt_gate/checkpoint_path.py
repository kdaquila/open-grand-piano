from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def checkpoint_path(record_path: Path, kind: str) -> Path:
    """Where a drop's record keeps a state beside it: <record stem>.<kind>.npz.

    kind is "checkpoint" (the latest, every 20 steps) or "diagnosis" (the failing step's
    inputs, when a drop stops).
    """
    return record_path.with_name(f"{record_path.stem}.{kind}.npz")
