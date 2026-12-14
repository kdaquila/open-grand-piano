import json
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def append_json_line(path: Path, entry: dict[str, object]) -> None:
    """Append one JSON object as one line to a JSON Lines file, and flush it to disk.

    The file is opened, written and closed each time, so every complete line is on disk
    when this returns and a reader of a run still going (a viewer) never sees a torn one,
    except perhaps a last line being written. Mutates the file on purpose.
    Format: https://jsonlines.org/ (read 2026-12-13).
    """
    with path.open("a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(entry) + "\n")
        file.flush()
