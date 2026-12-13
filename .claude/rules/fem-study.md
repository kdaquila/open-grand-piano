---
paths:
  - "fem-study/**"
  - "docs/fem-study-style.md"
  - "docs/fem-study-plan.md"
---

# FEM study (Python)

- **Follow [docs/fem-study-style.md](../../docs/fem-study-style.md)**; read it before writing or changing code here. In short: one function per file, functions of 100 lines or fewer (docstring excluded), a docstring on every function, a fully type-hinted path with typed wrappers around dynamic libraries (Pyrefly, jaxtyping), frozen dataclasses and pure functions, sources cited beside the physics.
- **This is the owner's hands-on lane.** Build in small pieces, explain the physics and maths before the code, and check in with the owner before and after each piece. Never build ahead on your own.
- **Estimate before modelling.** Don't model physics that a simple estimate shows won't meaningfully affect the sound; lead with the estimate.
- Listening to its output is in scope here (unlike piano-lab's reference model in [its plan](https://github.com/kdaquila/piano-lab/blob/main/docs/plan/README.md), which is never listened to).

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
