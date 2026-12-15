import json

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def gate_record_settings(header: dict[str, object]) -> str:
    """What a gate drop ran with, as sorted JSON: its record's header without commit or start.

    Two runs with the same settings step the same drop (gate_record_header.py), so a
    resume compares these strings: the run's own, its checkpoint's and today's. Floats
    are written by repr, so a header read back from its record gives the same string.
    """
    kept = {key: value for key, value in header.items() if key not in ("commit", "started")}
    return json.dumps(kept, sort_keys=True)
