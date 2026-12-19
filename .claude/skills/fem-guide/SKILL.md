---
name: fem-guide
description: "How to run and check the FEM study (fem-study/): its tests and their bins, the type check, the run scripts (stringing, the felt gate's drop, resuming it, its live viewer and scorecard, the press and ellipticity checks, the benchmarks), what they print and save, and where to look at the results (ParaView files, the record). Use when asked how to run, test, view or read the FEM study, or what a run or its record shows."
---

# Using the FEM study

Everything runs from `fem-study/`, its own uv project (Python 3.15, JAX). The decisions behind it are the `fem-*.md` rules in the root `.claude/rules/`; start at `fem-study.md`.

## Check it
- `uv run pytest`: the fast bin, after every change, within a 2-minute budget (it ran 1.5–2.7 minutes in recent sessions; slower when the machine is busy); a timer check reports if it runs over 2 minutes or under 1.
- `uv run pytest -m dormant`: the slow bin (deep fuzzing, the felt's box corners, mesh and time-step convergence, drops against Stulov), at milestones and when debugging.
- `uv run pytest -m felt`: scores the felt gate's recorded drop (`records/felt_gate_drop.jsonl`); it skips, saying why, when there's no record or it is stale (made under another law or a dirty tree).
- `uv run pyrefly check`: the type check. Ruff runs from the root's `uv run piano check`, under the study's own settings.
- Cheapest first (the run ladder in `fem-study.md`): one test file (`uv run pytest tests/felt/test_x.py`) before the bin.

## Run it
Each script is `uv run python -m fem_study.runs.<name> [options]`; add `-u` to see progress unbuffered.

| Script | What it does |
|---|---|
| `write_middle_c_mesh` | Builds middle C's wire mesh, saves it for ParaView, prints its size and shape quality |
| `string_middle_c <max_steps> [resume]` | Strings the wire by dynamic relaxation, turning the tuning pin to 741 N (hours; `resume` carries on from the last save). The independent check on the static Newton stringing |
| `check_middle_c_strung` | Checks the strung wire against simple statics and saves it for ParaView |
| `benchmark_stepping 64` / `mixed` | Explicit and implicit stepping's cost per second of sound |
| `benchmark_banded_implicit` | The banded implicit step's cost |
| `felt_gate_drop [--mesh A L T W] [--name LABEL] [--resume RECORD] [--stop-after STEP]` | The felt's gate: the meshed hammer dropped at 1.3 m/s with 36 g on the 1 mm wire (about 10 minutes on the gate's mesh). It appends a JSON Lines record every step and a checkpoint every 20 steps, and stops itself on its stop rules, leaving a diagnosis bundle. `--mesh` and `--name` make smoke drops; `--resume` carries on a killed run only under the same clean commit and settings |
| `score_felt_gate [record.jsonl] [--presses]` | Prints the scorecard for a record (the gate's by default): each gated line against its band, the scorecard lines, the margins; `--presses` adds R4 from slow presses (about two minutes) |
| `view_felt_gate [port]` | A live local viewer, http://127.0.0.1:8765/ by default: records overlaid against Stulov's drop, with the bands |
| `check_press_convergence [--mesh A L T W]...` | Slow presses on the flat face and the wire on three meshes: R4, convergence, and an ellipticity scan |
| `check_felt_ellipticity [--press MM] [--checkpoint PATH]` | Scans the felt law for loss of strong ellipticity: over the admitted box, after a slow press, or at every Gauss point of a drop's checkpoint |
| `check_slow_press`, `check_string_dummies` | The calibration's slow presses against the flat face and the string dummies |
| `fit_uniaxial_squeeze`, `fit_felt_drop` | The felt's fits: to the gate's column curve, and to Stulov's drop (stalled; the values stand) |

Long runs print progress as they go (time, Newton updates, residual, largest stress, energy); watch them and stop one at the first clear sign of failure.

## Read it
- **The gate's record:** one JSON line per step (speed, energies, the felt's loss, Newton updates, wall time, the contact's deepest overlap and symmetry crossing), a header naming the law, the mesh, ρ∞ and the commit. What each band means and where it comes from: `docs/fem-felt-requirements.md`, *The gate*.
- **3D results:** the scripts write VTU files for ParaView. Future runs' outputs (traces, WAV, snapshots, under `fem-study/results/<run>/`, git-ignored) and how they are read are in `fem-results.md`.
- **Sound analysis:** the engine's `engine/analysis/` (`npm run analyze`, from `engine/`), so FEM runs and the engine's renders are measured alike.
