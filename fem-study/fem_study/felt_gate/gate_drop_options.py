import argparse
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import MESH
from fem_study.felt_gate.types.gate_drop_options import GateDropOptions


@jaxtyped(typechecker=beartype)
def gate_drop_options(argv: list[str]) -> GateDropOptions:
    """Read runs/felt_gate_drop.py's command line: a typed wrapper around argparse.

    --mesh A L T W     element counts; the gate's (gate_drop_settings.py) by default
    --name LABEL       put in the record's file name, as "smoke-medium"
    --resume RECORD    carry on a record from its checkpoint (felt_gate/gate_drop_resume.py)
    --stop-after STEP  stop as if interrupted once that step is recorded (to test resuming)
    argparse exits with a usage message on a bad line.
    """
    parser = argparse.ArgumentParser(prog="python -m fem_study.runs.felt_gate_drop")
    parser.add_argument("--mesh", type=int, nargs=4, default=list(MESH))
    parser.add_argument("--name", default="")
    parser.add_argument("--resume", type=Path, default=None)
    parser.add_argument("--stop-after", type=int, default=None)
    parsed = parser.parse_args(argv)
    counts = [int(count) for count in parsed.mesh]
    resume: Path | None = None if parsed.resume is None else Path(parsed.resume)
    stop: int | None = None if parsed.stop_after is None else int(parsed.stop_after)
    return GateDropOptions(
        mesh=(counts[0], counts[1], counts[2], counts[3]),
        name=str(parsed.name),
        resume=resume,
        stop_after_step=stop,
    )
