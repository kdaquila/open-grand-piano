from dataclasses import dataclass
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
@dataclass(frozen=True)
class GateDropOptions:
    """How runs/felt_gate_drop.py is asked to run (felt_gate/gate_drop_options.py)."""

    # Element counts (arc, leg, thickness, width): the gate's mesh, or a smaller one for
    # a smoke run, whose record never becomes the gate's.
    mesh: tuple[int, int, int, int]
    # A label put in the record's file name ("smoke-medium"), or "" for none.
    name: str
    # A record to resume from its checkpoint, or None for a new run.
    resume: Path | None
    # Stop as if interrupted once this step is recorded (to test resuming), or None.
    stop_after_step: int | None
