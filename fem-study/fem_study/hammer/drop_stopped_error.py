from fem_study.hammer.types.drop_state import DropState
from fem_study.hammer.types.drop_step_report import DropStepReport


class DropStoppedError(RuntimeError):
    """A meshed drop stopped before letting go, with what's needed to diagnose it.

    A class because Python's exceptions must be (style rule 1's exception). Raised by
    felt_drop.py when a step doesn't converge or the progress hook stops the run (a stop
    rule, felt_gate/drop_stop_reason.py). state is the state the failing step started
    from, its inputs, so drop_advance.py can replay exactly that step; report is the
    failing step's report, or None if the step didn't converge.
    """

    def __init__(self, reason: str, state: DropState, report: DropStepReport | None) -> None:
        """Keep the reason as the message, with the failing step's inputs and report."""
        super().__init__(reason)
        self.state = state
        self.report = report
