---
paths:
  - "fem-study/**"
---

# FEM study (Python)

The FEM study (`fem-study/`) is the owner's hands-on lane of the offline finite-element work: a slow, high-accuracy simulation of middle C's string, its supports and its hammer, built together so the owner learns from it and shapes it. How to run it and read its results: the `/fem-guide` skill. Its topic rules: [fem-code-style.md](fem-code-style.md) (read before writing code here), [fem-string-solid.md](fem-string-solid.md), [fem-supports.md](fem-supports.md), [fem-felt-law.md](fem-felt-law.md), [fem-felt-gate.md](fem-felt-gate.md), [fem-hammer.md](fem-hammer.md), [fem-results.md](fem-results.md). Its open work: [the issues labelled `acoustic-simulation`](https://github.com/kdaquila/open-grand-piano/issues?q=is%3Aissue+is%3Aopen+label%3Aacoustic-simulation).

- **This is the owner's hands-on lane.** Build in small pieces, and explain the physics and maths before the code. Never build ahead: each piece is proposed, built, shown and checked in on.
- **Top-down.** Talk through the whole solution first; the owner chooses where to drill into the derivations. Don't walk through textbook derivations unless the owner asks.
- **The owner makes the model and product decisions;** implementation details are the agent's, explained when they matter.
- **Estimate before modelling.** Don't model physics that a simple estimate shows won't meaningfully affect the sound; lead with the estimate, and record it when something is left out. "Meaningful" includes indirect effects: compare an effect against the scale of what it feeds (mode splittings of hundredths of a hertz), not only against pitch thresholds.
- **Include rather than simplify.** The first version includes as much real physics as run time and complexity allow. Pieces can still be switched off in comparison runs, as experiments, not as simplifications.
- **Geometry comes from the reference model** (`model/`), never from FEM-side guesses ([fem-supports.md](fem-supports.md)).
- **Listening is in scope here,** unlike the engine's slow reference model ([#47](https://github.com/kdaquila/open-grand-piano/issues/47)), which is never listened to.

## Admission checks
Turning the owner's model ideas into something that can't blow up is the agent's job. Every new model or model change passes an admission check before any simulation:
- **Stable and well-posed:** strong ellipticity (algebra, acoustic-tensor samples); fuzzing with real histories; no asymptotes or blow-ups across the range; rotation invariance; dissipation ≥ 0; derivatives against finite differences, including degenerate states.
- **Fit for the problem:** estimate the range the problem reaches (energy, Hertz) and check the model there with margin; known limits (small strain, the 1D source law); plausible stresses, moduli and wave speeds; conditioning (stiffness spread across the range).

The verdict goes to the owner in a short note: passes, passes with a fix (say what the fix changes physically), or not viable (why).

## The run ladder
The FEM study's version of the constitution's cheapest check first: point checks → single element → small model, easy case → small model, hard case → full size, stopping at the first failure.
- Long runs log progress as they go (time, Newton iterations, residual, largest stress, smallest stretch, energy), through the real code's reporting, not a debug flag.
- Runs stop themselves on clear failure signs (stress past a physical limit, Newton iterations far above normal), saying what tripped.

## Tests in two bins
- **Fast bin** (default `uv run pytest`): runs after every change, within **2 minutes**. A timer check reports when the fast bin runs over 2 minutes, or under 1 (spare budget). Rebalance by relabelling, speeding up, or adding tests (fuzz example counts are a dial).
- **Dormant bin** (`@pytest.mark.dormant`, run with `-m dormant`): slow and special-purpose checks: deep fuzzing, mesh and time-step convergence, drops against Stulov. Run at milestones and when debugging.
- **The felt set** (`-m felt`) scores the felt gate's recorded drop ([fem-felt-gate.md](fem-felt-gate.md)).

## Why and sources
- **Two lanes of offline FEM work.** The reference model (the engine's plan, after its MVP) checks the real-time engine and is a baseline, never a sound to listen to. This study is the interactive lane: it aims as close to ground truth as is practical, and one of its goals is to hear which modelling choices are audible through the signal chain. What it teaches may later feed the reference model or the engine; it isn't bound by the reference model's constraints (library, run time, the owner's machine).
- **Include rather than simplify:** simplifying a simulation can deviate from reality in unexpected ways; frictionless contact once detuned the horizontal polarisation by about 7 cents ([fem-supports.md](fem-supports.md)). Decided 2026-12-09.
- **Estimate before modelling, with indirect effects:** a detail too small to hear directly can still break a symmetry and seed hard-to-predict behaviour, such as the splitting and coupling of the two polarisations.
- **The study moved into open-grand-piano** (2026-12-12), with its history, from piano-lab's `reference-model` branch: it already took its geometry from this repository, so one repository keeps the dimensions and the simulation together. It stays its own uv project (Python 3.15, JAX), apart from the Blender tooling's Python 3.13.
- **Its working constitution became the repository's** (2026-12-13): the session's life, diligence and subagents moved to `constitution.md`; the admission checks, run ladder and test bins stayed here, loaded whenever FEM files are touched. On 2026-12-15 (#35) "check in with the owner before and after each piece" was dropped here, since interactive mode covers it.
- The full plan these rules came from, with its long diagnoses: `docs/fem-study-plan.md` at commit [345757d](https://github.com/kdaquila/open-grand-piano/blob/345757d/docs/fem-study-plan.md) (moved by #37).
