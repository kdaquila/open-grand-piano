import re

from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.gate_drop_settings import FEM_STUDY_DIR
from fem_study.felt_gate.viewer_record_names import VIEWER_FOLDERS


@jaxtyped(typechecker=beartype)
def viewer_record_text(name: str) -> str | None:
    """A drop record's text for the viewer, or None if the name isn't one it may read.

    name is "results/<file>.jsonl" or "records/<file>.jsonl" (viewer_record_names.py); any
    other shape, a path that climbs out of those folders included, is refused. A record
    still being written may end in a half-written line, which the page skips.
    """
    folder, _, file = name.partition("/")
    if folder not in VIEWER_FOLDERS or not re.fullmatch(r"[\w.-]+\.jsonl", file):
        return None
    path = FEM_STUDY_DIR / folder / file
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
