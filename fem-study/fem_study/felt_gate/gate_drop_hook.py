import dataclasses
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.drop_stop_reason import drop_stop_reason
from fem_study.hammer.types.drop_step_report import DropStepReport
from fem_study.io.append_json_line import append_json_line


@jaxtyped(typechecker=beartype)
def gate_drop_hook(
    record_path: Path,
    arrival_j: float,
    stulov_peak_n: float,
    report: DropStepReport,
    stop_after_step: int | None = None,
) -> None:
    """Record one step of the gate's drop, print it, and stop the drop if it goes wrong.

    felt_drop.py's progress hook: appends the step to the record (flushed, so a viewer
    can read it during the run), prints one line, and raises RuntimeError("stopped: ...")
    when a stop rule trips (drop_stop_reason.py). Bind the first three, and
    stop_after_step if wanted, with functools.partial. stop_after_step, for testing a
    resume, raises KeyboardInterrupt once that step is recorded, as Ctrl+C would.
    """
    append_json_line(record_path, {"kind": "step", **dataclasses.asdict(report)})
    gain = report.total_j / arrival_j - 1
    print(
        f"  {report.time_s * 1e3:6.3f} ms {report.travel_m * 1e3:7.4f} mm"
        f" {report.force_n:8.2f} N {report.speed_m_per_s:+7.3f} m/s"
        f"  energy {gain:+7.2%}  Newton {report.newton_updates:3d}  {report.wall_s:5.1f} s",
        flush=True,
    )
    if stop_after_step is not None and report.step >= stop_after_step:
        raise KeyboardInterrupt(f"stopped after step {report.step} (--stop-after)")
    reason = drop_stop_reason(report, arrival_j, stulov_peak_n)
    if reason is not None:
        raise RuntimeError(f"stopped: {reason} at {report.time_s * 1e3:.3f} ms")
