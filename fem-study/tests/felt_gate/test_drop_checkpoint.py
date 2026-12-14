import dataclasses
import json
from pathlib import Path

import jax.numpy as jnp
import numpy as np
import pytest

from fem_study.felt_gate.checkpoint_path import checkpoint_path
from fem_study.felt_gate.gate_drop_resume import gate_drop_resume
from fem_study.felt_gate.gate_record_settings import gate_record_settings
from fem_study.felt_gate.load_drop_checkpoint import load_drop_checkpoint
from fem_study.felt_gate.resume_refusal import resume_refusal
from fem_study.felt_gate.save_drop_checkpoint import save_drop_checkpoint
from fem_study.felt_gate.types.drop_checkpoint import DropCheckpoint
from fem_study.hammer.types.drop_state import DropState

HEADER: dict[str, object] = {
    "kind": "header",
    "law": {"relaxed_modulus_pa": 5.4e11},
    "mesh": {"elements": [4, 2, 2, 4], "width_grading": 2.0, "unknowns": 7},
    "time_step_s": 5e-06,
    "arrival_j": 0.1 + 0.2,  # a float that only survives by repr
    "commit": "abc",
    "started": "2026-12-13T00:00:00+00:00",
}


def awkward_state(step: int) -> DropState:
    """A drop state with arrays whose last bits matter: random doubles, shapes as a drop's."""
    rng = np.random.default_rng(step)
    felt = (2, 3, 3, 3)
    return DropState(
        step=step,
        time_s=step * 5e-6 + 1e-21,
        q_m=rng.normal(size=7) * 1e-4,
        v_m_per_s=rng.normal(size=7),
        a_m_per_s2=rng.normal(size=7) * 1e5,
        pulls_n=rng.normal(size=7),
        strains=jnp.asarray(rng.normal(size=felt) * 1e-2),
        squeeze_pa=jnp.asarray(rng.normal(size=felt) * 1e7),
        damper_pa=jnp.asarray(rng.normal(size=felt) * 1e6),
        integrator_loss_j=1e-7 / 3,
        felt_loss_j=0.026 / 7,
        touched=True,
        free_steps=3,
    )


def test_a_checkpoint_comes_back_bit_for_bit(tmp_path: Path) -> None:
    """Saved and loaded, every number of the state is exactly the same; no temporary is left."""
    path = tmp_path / "run.checkpoint.npz"
    saved = DropCheckpoint(awkward_state(40), "abc", gate_record_settings(HEADER), 1234)
    save_drop_checkpoint(path, saved)
    save_drop_checkpoint(path, saved)  # replacing an existing one works too
    loaded = load_drop_checkpoint(path)
    assert [p.name for p in tmp_path.iterdir()] == [path.name]
    assert (loaded.commit, loaded.settings_json, loaded.record_bytes) == (
        "abc",
        saved.settings_json,
        1234,
    )
    for field in dataclasses.fields(DropState):
        before = np.asarray(getattr(saved.state, field.name))
        after = np.asarray(getattr(loaded.state, field.name))
        assert before.dtype == after.dtype or before.shape == (), field.name
        assert np.array_equal(before, after), field.name
        assert before.tobytes() == after.tobytes() or before.shape == (), field.name
    assert loaded.state.time_s == saved.state.time_s


def test_settings_read_back_from_a_record_match_the_run(tmp_path: Path) -> None:
    """A header written to a record and read back gives the same settings string."""
    path = tmp_path / "r.jsonl"
    path.write_text(json.dumps(HEADER) + "\n", encoding="utf-8")
    read = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert gate_record_settings(read) == gate_record_settings(HEADER)
    assert "commit" not in gate_record_settings(HEADER)


def refusal_with(**changes: object) -> str | None:
    """resume_refusal for a healthy case (all under commit abc), with some inputs changed."""
    settings = gate_record_settings(HEADER)
    inputs: dict[str, object] = {
        "checkpoint": DropCheckpoint(awkward_state(20), "abc", settings, 500),
        "record_header": HEADER,
        "record_bytes": 800,
        "today_settings_json": settings,
        "head_commit": "abc",
    }
    inputs.update(changes)
    return resume_refusal(**inputs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"head_commit": "abc+changes"}, "uncommitted"),
        ({"head_commit": "unknown"}, "no git"),
        ({"head_commit": "def"}, "checkpoint was made under abc"),
        ({"record_header": {**HEADER, "commit": "def"}}, "record was started under def"),
        ({"record_header": {**HEADER, "time_step_s": 2.5e-6}}, "not this record's"),
        ({"today_settings_json": "{}"}, "differ from today's"),
        ({"record_bytes": 499}, "short of its checkpoint's"),
    ],
)
def test_a_resume_is_refused_unless_commit_settings_and_record_agree(
    changes: dict[str, object], words: str
) -> None:
    """Each guardrail refuses on its own, saying why; the healthy case passes."""
    assert refusal_with() is None
    reason = refusal_with(**changes)
    assert reason is not None and words in reason


def test_a_resume_cuts_the_record_back_and_says_so(tmp_path: Path) -> None:
    """The steps after the checkpoint and the end line go; a resume line follows."""
    record = tmp_path / "felt_gate_drop_x.jsonl"
    lines = [json.dumps(HEADER)] + [json.dumps({"kind": "step", "n": n}) for n in range(3)]
    kept = "\n".join(lines) + "\n"
    after = json.dumps({"kind": "step", "n": 3}) + "\n" + '{"kind": "end", "end": "interrupted"}\n'
    record.write_text(kept + after, encoding="utf-8", newline="\n")
    settings = gate_record_settings(HEADER)
    checkpoint = DropCheckpoint(awkward_state(2), "abc", settings, len(kept.encode()))
    save_drop_checkpoint(checkpoint_path(record, "checkpoint"), checkpoint)
    with pytest.raises(ValueError, match="uncommitted"):
        gate_drop_resume(record, settings, "abc+changes")
    assert record.read_text(encoding="utf-8") == kept + after  # a refusal changes nothing
    state = gate_drop_resume(record, settings, "abc")
    assert state.step == 2
    text = record.read_text(encoding="utf-8")
    assert text.startswith(kept)
    last = json.loads(text[len(kept) :])
    assert (last["kind"], last["from_step"], last["commit"]) == ("resume", 2, "abc")
