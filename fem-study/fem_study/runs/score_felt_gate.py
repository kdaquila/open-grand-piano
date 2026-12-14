import sys
from pathlib import Path

import jax

from fem_study.felt_gate.drop_scores import drop_scores
from fem_study.felt_gate.gate_drop_settings import GATE_RECORD_PATH
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.gate_stulov_targets import gate_stulov_targets
from fem_study.felt_gate.material_scores import material_scores
from fem_study.felt_gate.read_drop_record import read_drop_record
from fem_study.felt_gate.record_staleness import record_staleness
from fem_study.felt_gate.score_line import score_line
from fem_study.felt_gate.scorecard_text import scorecard_text
from fem_study.felt_gate.wire_over_flat import wire_over_flat
from fem_study.materials.hammer_felt import DENSITY_KG_PER_M3


def score_felt_gate(record_path: Path, presses: bool) -> None:
    """Print the felt gate's scorecard for a drop record: the gate's lines and the rest.

    Reads the record (the gate's own by default, or any run's in results/), scores it
    against Stulov's drop at its speed and mass (drop_scores.py), adds the lines read from
    today's law (material_scores.py), and with presses R4 as well (about two minutes,
    wire_over_flat.py). A record that is stale or didn't let go is still scored, under a
    warning. Run from fem-study/:
        uv run python -m fem_study.runs.score_felt_gate [record.jsonl] [--presses]
    """
    jax.config.update("jax_enable_x64", True)
    law = gate_felt_law()
    record = read_drop_record(record_path)
    stulov = gate_stulov_targets(record.velocity_m_per_s, record.hammer_mass_kg)
    scored = record.law if record.law is not None else law
    lines = drop_scores(record, stulov) + material_scores(scored, DENSITY_KG_PER_M3)
    if presses:
        ratio = wire_over_flat(scored, 0.46e-3)
        note = "slow presses at strike stiffness, to 0.46 mm; Stulov: about 1"
        lines.append(score_line("R4 wire over flat", ratio, "", None, (0.9, 1.0), False, note))
    title = (
        f"Felt gate scorecard: {record_path.name}\n"
        f"E_r {scored.relaxed_modulus_pa:.4g} Pa, η {scored.viscosity_pa_s:.4g} Pa·s, "
        f"n {scored.exponent}, "
        f"{record.unknowns} unknowns, {record.velocity_m_per_s} m/s, "
        f"{record.hammer_mass_kg * 1e3:g} g, commit {record.commit[:12]}"
    )
    print(scorecard_text(title, lines, record_staleness(record, law)))


if __name__ == "__main__":
    arguments = [argument for argument in sys.argv[1:] if argument != "--presses"]
    chosen = Path(arguments[0]) if arguments else GATE_RECORD_PATH
    score_felt_gate(chosen, "--presses" in sys.argv[1:])
