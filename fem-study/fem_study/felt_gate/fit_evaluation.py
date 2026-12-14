import json

import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt.felt_law_text import felt_law_text
from fem_study.felt_gate.drop_outcome import drop_outcome
from fem_study.felt_gate.fit_drop import fit_drop
from fem_study.felt_gate.fit_law import fit_law
from fem_study.felt_gate.fit_misses import fit_misses
from fem_study.felt_gate.fit_settings import FIT_MESH, FIT_VELOCITY_M_PER_S
from fem_study.felt_gate.gate_drop_settings import RESULTS_DIR
from fem_study.felt_gate.read_drop_record import read_drop_record
from fem_study.felt_gate.types.stulov_targets import StulovTargets


@jaxtyped(typechecker=beartype)
def fit_evaluation(
    x: Float[np.ndarray, "3"], target: StulovTargets, number: int, label: str
) -> Float[np.ndarray, "3"]:
    """One fit drop at the fit's variables x: its scaled misses (fit_misses.py).

    Runs the drop (fit_drop.py, at T-a on the fit's mesh), prints what it did, and appends
    a line to results/felt_fit_log.txt (JSON Lines, named so the viewer doesn't list it as
    a drop): the drop's number and label, x, the misses and the outcome's contact (s),
    peak force (N), maximum compression (m), p and rebound.
    """
    law = fit_law(x)
    print(f"drop {number} ({label}): {felt_law_text(law)}", flush=True)
    path = fit_drop(law, FIT_VELOCITY_M_PER_S, FIT_MESH, f"fit{number}")
    outcome = drop_outcome(read_drop_record(path))
    misses = fit_misses(outcome, target)
    line: dict[str, object] = {"drop": number, "label": label, "record": path.name}
    line |= {"x": x.tolist(), "misses": misses.tolist()}
    line |= {key: getattr(outcome, key) for key in outcome.__dataclass_fields__}
    with (RESULTS_DIR / "felt_fit_log.txt").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(line) + "\n")
    print(
        f"  contact {outcome.contact_s * 1e3:.3f} ms, peak {outcome.peak_force_n:.2f} N,"
        f" compression {outcome.max_compression_m * 1e3:.4f} mm, p {outcome.exponent:.2f},"
        f" rebound {outcome.rebound_ratio:.3f}; misses {np.round(misses, 2)}",
        flush=True,
    )
    return misses
