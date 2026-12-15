---
paths:
  - "sound-engine/models/**"
  - "sound-engine/fem/**"
  - "sound-engine/calibration/**"
  - "analysis/tests/test_references.py"
  - "analysis/tests/reference_gaps.txt"
---

# How the piano is modelled

- **The settings describe the piano; the rest is derived.** Settings are what a piano maker, technician or tuner chooses (a string's length and wire, a hammer's felt, how a unison is tuned, how the board is built), with real pianos' values as defaults. What follows from them (tension, inharmonicity, how a note decays, the board's modes, each key's bridge point) is derived, with **no overall scale to override it.** Where a scale might one day help, record that it was left out, in the modelling-review issue (#46).
- **Settings may go past what's physical,** for A/B/X listening: ranges only keep the engine safe, and an odd design still renders safely (in tune, no instability, partials below Nyquist). Built-in values are the physical default even where the references can't confirm them (a grand plays lid up).
- **The owner decides which settings exist** when something can't be derived (the hammer's unevenness across a unison; the unisons' detune, which the fit never touches), and accepts or refuses known physical shortcuts (the clamped rim, solving capped at 2 kHz, uneven decays). Bring such choices to the owner.
- **Stand-ins that a later step replaces are built in, not settings.**
- **Real pianos are the reference: measured, never played, never used to filter the output.** The engine's physical settings are fitted to open recordings; a mismatch no physical setting closes points at missing physics. Settings stay physical quantities, fitted within physical bounds. The aim is a realistic piano, not a copy of one. How it's measured: [references.md](references.md).
- **Close and dry first:** the close references judge the tone, the binaural head the stereo picture; rooms and lids differ between recordings, so they're compared after the body, never fitted into the strings.
- **Each realism step takes the largest gap left against the references,** finds the physics behind it, **estimates first** (a back-of-the-envelope figure, and a probe with settings where possible, before any code) whether it can close it, then models it and measures it. A change that only chases a flawed measurement is not kept; fix the measurement.
- **Physics the reference piano and the FEM study will give is not guessed:** the rim's stiffness, the plate's weight, the rim's loss and the like wait for them (#41). Fitting them to recordings now would be fitting, not physics.
- **No randomness in the sound.** Anything that varies key to key (a unison's tuning and strike) is drawn from a fixed seed, so every render is the same.
- **Changes that shape a strike are heard from the next strike;** a ringing partial keeps the weight its strike gave it (changing it would click). Pitch settings bend a ringing note live.
- **Cite the source of every modelled value in the code** ([cpp.md](cpp.md)); where none is at hand, say the value is a starting point, an estimate or ours.
- **The default piano is a concert grand.**

## Why and sources
- **Derive, don't add knobs:** as the settings grew, the owner saw that every knob added makes a good sound harder to find, so what can be derived is (2026-12-04, milestone 5); the strings described as a maker chooses them came first (step 4.3, the owner's steer).
- **Recordings as the reference** (2026-12-07, the owner's choice): first principles alone didn't land on a realistic piano. Listening to 6.5, the owner heard a brassy, synthesizer-like "waah" where a piano says "duh"; measured against a Steinway B, the middle's fundamental was weak under loud 2nd to 5th partials, the bass too dark, and the high partials died three to eight times too fast. A piano has too many parameters (felt, damping, radiation) that only a real instrument can tell. Filtering toward a recording would hide the sign of missing physics. Recordings come before a slow reference model, which shares the engine's unknown inputs.
- **Estimate first:** 9.1's first suspect (separate bridge points per string) was dropped by an estimate. **Fix the measurement:** 9.2 found the one-second decay measure had steps 7.3 to 9.1 chasing gaps of its own, and dropped the changes that chased it.
- **On hold for the model:** the engine is one link of a chain: the Blender model pins down the geometry, the FEM study turns it into a ground truth for the frequency structure, and that gives the engine targets that a wide parameter space left hard to pin down (2026-12-12; 9.4 set aside on 2026-12-14, the owner's call).
- **No randomness** keeps renders byte-identical and each key's sound plain to reason about (5.2, 9.1). **A concert grand by default:** the short grand's cabinet only saves living-room space (3.1).
- **Unattended runs:** from step 6.6 through milestone 8 the owner set goals and order and Claude took the building decisions, marked for review, replacing by-ear checks with measurements; the checks are kept for the owner in #60.
- Settled across milestones 3 to 9 (2026-11-30 to 2026-12-14); moved from `engine/docs/vision.md` and the plan on 2026-12-15 (#38).
