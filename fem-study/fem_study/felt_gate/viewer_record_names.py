from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import FEM_STUDY_DIR

# The folders the viewer may read records from, relative to fem-study/.
VIEWER_FOLDERS: tuple[str, ...] = ("records", "results")


@jaxtyped(typechecker=beartype)
def viewer_record_names() -> list[dict[str, object]]:
    """The drop records the viewer can show: name ("results/x.jsonl") and last change.

    Every .jsonl file in fem-study/records/ (the gate's record, committed), then in
    fem-study/results/ (runs, git-ignored), each folder in reverse name order: runs are
    named by their start time, so the newest comes first and the order stays put while a
    run grows. The last change is in seconds since the epoch.
    """
    names: list[dict[str, object]] = []
    for folder in VIEWER_FOLDERS:
        for path in sorted((FEM_STUDY_DIR / folder).glob("*.jsonl"), reverse=True):
            names.append({"name": f"{folder}/{path.name}", "changed_s": path.stat().st_mtime})
    return names
