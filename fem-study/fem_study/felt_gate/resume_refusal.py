from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_record_settings import gate_record_settings
from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint


@jaxtyped(typechecker=beartype)
def resume_refusal(
    checkpoint: DropCheckpoint,
    record_header: dict[str, object],
    record_bytes: int,
    today_settings_json: str,
    head_commit: str,
) -> str | None:
    """Why a gate drop can't be resumed from this checkpoint, or None if it can.

    The plan's guardrails (2026-12-13): a resume only from a checkpoint made under the
    same commit, so the code that takes the next step is the code that took the last.
    In order: the working tree must be committed and clean (head_commit from
    io/git_commit.py, without "+changes"); the checkpoint, the record's header and HEAD
    must name one commit; the checkpoint, the record and today's gate must have the same
    settings (gate_record_settings.py); and the record (record_bytes long) must reach the
    checkpoint's step.
    """
    started = record_header.get("commit")
    rules = [
        (
            head_commit == "unknown" or head_commit.endswith("+changes"),
            f"the tree has uncommitted changes or no git ({head_commit}); commit first",
        ),
        (
            checkpoint.commit != head_commit,
            f"the checkpoint was made under {checkpoint.commit}, HEAD is {head_commit}",
        ),
        (
            started != head_commit,
            f"the record was started under {started}, HEAD is {head_commit}",
        ),
        (
            checkpoint.settings_json != gate_record_settings(record_header),
            "the checkpoint's settings differ from its record's: not this record's checkpoint",
        ),
        (
            checkpoint.settings_json != today_settings_json,
            "the drop's settings (law, mesh, step, speed, mass) differ from today's",
        ),
        (
            record_bytes < checkpoint.record_bytes,
            f"the record is {record_bytes} bytes, short of its checkpoint's"
            f" {checkpoint.record_bytes}",
        ),
    ]
    for tripped, reason in rules:
        if tripped:
            return reason
    return None
