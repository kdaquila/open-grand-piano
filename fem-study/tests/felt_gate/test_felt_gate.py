import pytest

from fem_study.felt_gate.drop_scores import drop_scores
from fem_study.felt_gate.gate_drop_settings import GATE_RECORD_PATH
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.gate_stulov_targets import gate_stulov_targets
from fem_study.felt_gate.material_scores import material_scores
from fem_study.felt_gate.read_drop_record import read_drop_record
from fem_study.felt_gate.record_staleness import record_staleness
from fem_study.felt_gate.types.score_line import ScoreLine
from fem_study.materials.hammer_felt import DENSITY_KG_PER_M3

# The felt's gate (`uv run pytest -m felt`): the gate's recorded drop, scored against
# Stulov's drop at its speed and mass, line by line (the requirements page, the gate).
# Without a record, or with one that is stale or didn't let go, every test skips and says
# why: run `uv run python -m fem_study.runs.felt_gate_drop` (about 1.3 hours).
# A known miss gets pytest.mark.xfail(strict=True) with its row and recorded bias.
GATED_LINES: list[str] = [
    "contact time",
    "peak force",
    "maximum compression",
    "exponent p, 10–90%",
    "rebound ratio",
    "energy gain",
    "H4 felt density",
    "H4 head mass",
]


@pytest.fixture(scope="module")
def gate_lines() -> dict[str, ScoreLine]:
    """The gate's lines, by name, from the gate's record; skips if it can't be scored."""
    if not GATE_RECORD_PATH.is_file():
        pytest.skip(f"no gate record at {GATE_RECORD_PATH}: run the gate's drop")
    record = read_drop_record(GATE_RECORD_PATH)
    reason = record_staleness(record, gate_felt_law())
    if reason is not None:
        pytest.skip(f"the gate record can't be scored, {reason}: run the gate's drop")
    stulov = gate_stulov_targets(record.velocity_m_per_s, record.hammer_mass_kg)
    lines = drop_scores(record, stulov) + material_scores(gate_felt_law(), DENSITY_KG_PER_M3)
    return {line.name: line for line in lines if line.gating}


@pytest.mark.felt
@pytest.mark.parametrize("name", GATED_LINES)
def test_the_gate_line_lands_in_its_band(gate_lines: dict[str, ScoreLine], name: str) -> None:
    """One gated line of the scorecard lands in its band."""
    line = gate_lines[name]
    assert line.passes, (
        f"{name}: {line.value:.4g} {line.unit} outside {line.low:.4g}–{line.high:.4g}"
    )
