---
paths:
  - "analysis/pianolab_analysis/references.py"
  - "analysis/pianolab_analysis/compare.py"
  - "analysis/pianolab_analysis/fit.py"
  - "analysis/tests/reference_gaps.txt"
  - "analysis/tests/test_references.py"
  - "analysis/tests/test_fit.py"
  - "analysis/tests/conftest.py"
  - "scripts/references.ts"
  - "scripts/compare.ts"
  - "scripts/fit.ts"
---

# Real pianos as references, and the fit

- **Real pianos are measured, never played, never used to filter the output:** the engine's physical settings are fitted to open recordings; nothing is equalised toward one. A mismatch no physical setting closes points at missing physics ([modelling.md](modelling.md)).
- **The references live in a local cache outside the repository** (`piano-lab-references` beside it, shared by every worktree), never committed. University of Iowa MIS piano (a Steinway B, pp, mf, ff; free "without restrictions"; no A0 at pp or mf) and bitKlavier Grand (Princeton; a new Steinway D, 16 layers; the Piano Bar close inside, and a binaural head at the pianist's seat; CC BY 4.0; 5 ms fade-ins, so the first 5 ms aren't measured).
- **`npm run references` fetches what's compared:** every minor third A0 to C8 where bitKlavier has samples; Iowa at pp, mf, ff; Piano Bar layers 4, 8, 14 as pp, mf, ff; the binaural head at mf and ff. About 0.95 GB, 190 recordings; a second run fetches nothing.
- **`npm run compare` matches loudness by velocity and compares only differences:** ours plays each loudness at the middle of bitKlavier's layer (MIDI 28, 60, 108). Measured: partials 2 to 6 against the fundamental (50 to 350 ms); brightness early (20 to 120 ms) and a second on; each of partials 1 to 8's decay; the lean (binaural only); `level`, each note's first second against middle C's at the same loudness. It also writes `losses.json` from `piano-lab losses` (each key's first 8 partials' losses: air, steel's viscoelasticity, heat, bridge, and struck together) beside the measured decays.
- **Decay is measured through the beats:** from 0.1 s to 3.1 s after onset, the partial's power averaged over 0.5 s, a line fitted until 10 dB above the recording's noise at that frequency; at least a second to fit, or no rate. Compared notes are held 3.5 s, 4.5 s apart, so the window ends before the damper.
- **The range** is the two Steinways' values widened by 3 dB (levels, the lean), a factor of 1.2 (brightness) and 30% (decay rates, at least 1 dB/s). A note passes inside it.
- **Known gaps are a list the tests keep true:** `analysis/tests/reference_gaps.txt`; each entry is expected to fail, and once it passes it fails until taken off. The gate passes while gaps are open.
- **`npm run fit`** renders the compared notes over the settings that shape the tone, each within physical bounds, scores each try and keeps the best (one setting moved at a time; a try about 6 s). Fitted: the hammer curves (strike position, mass, felt stiffness, exponent), the board's loss factor, the rim's depth; never `unisonDetune` (the owner's) or the felt's loss. Each curve is its published curve times a smooth ratio (level, tilt, bend in logarithms over A1 to A6, flat beyond). Bounds round Chabassier and Duruflé's Steinway D: mass ×1.4, felt stiffness ×4, strike position ×1.3, exponent ±0.5; board loss 0.01 to 0.04; rim 100 to 350 mm. **The score:** how far each measurement lands outside the range, in margins, summed; a measurement ours misses counts 2.
- **`--sensitivity`** steps each setting alone and flags pairs whose effects' cosine passes 0.8; **`--grid A B`** scores a 5 × 5 grid of two settings.
- **Fits to come are staged, physics by physics:** losses first on decays alone; then the felt's exponent on brightness against loudness; then mass, with strike position held at makers' values (#42). The built-in piano keeps 8.1's fit until then.

## Why and sources
- **References** (milestone 7, 2026-12-07, the owner's choice): a piano has too many parameters (felt, damping, radiation) to land on a realistic sound from first principles; the owner heard a brassy "waah" at 6.5 where a piano says "duh". Filtering would hide the sign of missing physics. Licences checked 2026-12-07. The binaural head is what 6.5's ears mean to hear.
- **Differences only, the widened range** (7.1, Claude's calls): two pianos make narrow and wide spreads (Iowa's A2 2nd partial 10 dB over its fundamental, the D's 6 dB under); more references would firm it up. `level` (7.4): without it, a quieter whole bass looked like no change.
- **Decay through the beats** (9.2, 2026-12-08): a unison's upper partials beat 1 to 3 times a second, so a first-second line landed wherever the beats fell (moving its start 0.15 s turned the Piano Bar A4's 5th from −21.8 dB/s to +1.0). Tests: a made-up beating unison at 12 dB/s reads 12 within 1, beats moved six ways; 30 dB/s into hiss reads 30 within 3.
- **The fit** (7.5, 8.1, Claude's calls): a key-by-key fit came out jagged (felt stiffness ×3.3 at G3, ×0.54 at C4); measurements jump, so there are no slopes to follow. Mass ×1.4 because makers differ about 30%. Score 386 to 223 (7.5); 224.4 after 8.1's refit (600 renders). Sensitivity (7.5, the owner's ask) found only the board's loss moves decays, and three pairs standing in for each other (felt stiffness and exponent, strike position and mass, mass and felt stiffness). Grids (7.6) were too rough to mean a better piano, so nothing changed; hence the staged fit.
- **7.6's review, ranked:** unison loss once strings drift (mostly the one-second measure, fixed in 9.2); the underside's single path cancelling A4's fundamental ([body.md](body.md)); bass fundamentals barely decaying below the clamped board's lowest mode; the treble too quiet and thin; the lean too strong; A2 too dark early (strike position or board, not felt). Open gaps: 107 of 289 after 9.3.
- Moved from the plan on 2026-12-15 (#38).
