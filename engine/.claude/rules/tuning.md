---
paths:
  - "sound-engine/models/src/stretch_tuning.cpp"
  - "sound-engine/models/include/pianolab/models/stretch_tuning.hpp"
  - "sound-engine/engine-core/src/tuning.cpp"
  - "sound-engine/engine-core/include/pianolab/engine_core/tuning.hpp"
  - "sound-engine/models/tests/stretch_tuning_tests.cpp"
  - "sound-engine/models/tests/stretch_tests.cpp"
  - "sound-engine/engine-core/tests/tuning_tests.cpp"
---

# Tuning

- **The piano is stretch-tuned as an aural tuner tunes it, from its own inharmonicity:** the temperament octave A3 to A4 first (A3 an octave below A4 by the model, the keys between dividing it evenly), then every other key by an octave from those, so every octave outside the temperament octave lines up exactly the partials its octave type chooses, C8 included. The model works in cents from equal temperament, apart from `tuning.a4Hz` (440 Hz built in).
- **The octave type** ρ(m) = (κ/2)(1 − erf((m − 60)/25)) + 1 pairs partial 2ρ of the lower note with ρ of the upper: about 6:3 at A3 to A4, nearly 2:1 at the top. `tuning.bassOctave` = κ + 1, built in 4.5; m₀ = 60 and α = 25 fixed.
- **`tuning.stretch` scales the stretch:** 0 strict equal temperament, 1 a tuned piano, up to 2; a scale, not a switch. Harmonic strings (`string.inharmonicity` 0) tune to equal temperament whatever it says. Changes bend ringing notes live.
- **Tuned on the board:** each key's strings are tuned so its struck unison sounds at its pitch, iterated to a millionth of a cent; the stretch lines up each octave's partials as they sound on the board, with the board's widening of each octave averaged over an octave of neighbouring octaves. Tension, inharmonicity and the stretch depend on each other, so tuning repeats until the pitches settle.
- **Invariants (tests):** A4 at `tuning.a4Hz`; every octave's chosen partials meet; the temperament octave divided evenly; the curve rising within the real range; rendered pitches within 0.1 cent of the stretched ones at A0, A1, C4, A4, C7, C8; A3 to A4's 6th and 3rd partials within 0.3 Hz; C7 to C8 beating less than a fifth as fast as in equal temperament; each pitch on the board within 3 cents of the strings' stretch; the octaves' chosen partials 1.9 cents apart on average on the board (5.3 in equal temperament).

## Why and sources
- **Stretch tuning** (step 3.2, 2026-11-30): inharmonic partials make strictly equal-tempered octaves beat. The octave-type model and its κ, m₀ and α are Rigaud, David and Daudet, JASA 2013 (their κ = 3.5). Their interpolation (tuning the A's by octaves and fitting a polynomial through them) was considered and dropped: it can wobble past the last A, and C8 lies beyond A7. A tuned concert grand comes out from about 8.7 cents flat at A0 to 34.8 sharp at C8, gentler in the bass than smaller pianos, dipping a fraction of a cent at the bottom keys and the bass break, as measured tunings do (the strings' own figures, 4.3; tuning on the board then moved the stretch by up to 6.8 cents, at D2).
- **On the board** (6.4, the owner's choice): lined up exactly on the board, one partial sitting on a board mode carried every octave below it (neighbouring keys up to 23 cents apart); averaging the widening leaves a single resonance as a wolf. A partial on a mode is still pulled several cents, three strings three times as hard as one. A fixed few tuning steps had left one key 9.9 cents off, hence iterating.
- Moved from the plan on 2026-12-15 (#38).
