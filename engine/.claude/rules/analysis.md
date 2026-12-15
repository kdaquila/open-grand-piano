---
paths:
  - "analysis/pyproject.toml"
  - "analysis/pianolab_analysis/measure.py"
  - "analysis/pianolab_analysis/attack.py"
  - "analysis/pianolab_analysis/knock.py"
  - "analysis/pianolab_analysis/spectrogram.py"
  - "analysis/pianolab_analysis/report.py"
  - "analysis/pianolab_analysis/cli.py"
  - "analysis/pianolab_analysis/audio.py"
  - "analysis/tests/**"
  - "scripts/analyze.ts"
  - "scripts/analysis/**"
---

# The sound analysis

- **A Python package, `pianolab_analysis`, a uv project on Python 3.15:** every dependency pinned exactly in `uv.lock` (numpy, scipy, matplotlib, pytest); built with `uv_build`; ruff and mypy (strict) run by `format:analysis`, `lint:analysis`, `check:analysis`. Without uv on the PATH the gate stops and says how to install it.
- **One copy of each measurement:** agents and the sound-quality tests use the same code. The analysis never runs the instrument. One command for agents: `npm run analyze -- <file.wav>` (JSON, and the spectrogram beside the WAV).
- **Test it on synthetic signals with known answers before trusting it on renders** (known pitch, partial sums, decays of known T60, onsets at known times, known envelopes).
- **Measurement conventions:**
  - Onsets: SuperFlux (compressed spectral flux, 85 ms frames, each bin against its neighbours a frame earlier; a bin must grow about 3 dB); found within 5 ms, late rather than early. Exact timing stays a C++ test.
  - A note's pitches are the partials it started (each compared with the same stretch just before onset). A pitch whose first three partials are all 20 dB under the loudest isn't named, and a faint resonance doesn't claim a note's partials.
  - Levels in dB, a full-scale sine 0 dB; partials through a Blackman–Harris window, zero-padded, each over its own 1 s window; each partial's own T60 and `beatHz`.
  - Decay in up to three straight-line stages (first fall, aftersound, release), all split points fitted at once.
  - Overtones by the stiff-string law, numbered from the lowest up, refitting B by least squares as they go; `inharmonicity` null with fewer than two overtones; where two peaks get one number the stronger wins.
  - Cents are from equal temperament at A4 = 440 Hz.
  - The spectrogram is constant-Q: each quarter octave its own Hann window, 34 periods of its lowest frequency (1 ms to 0.4 s), 48 rows an octave from 20 Hz, log axis, notes marked, each column the loudest frame it spans.
  - Rise time 10% to 90% of the peak, the level over whole periods (at least 5 ms). Brightness is the spectral centroid over the note's lowest pitch, every 10 ms for 100 ms over four periods.
  - Stereo: each channel and their sum, note measurements on the sum. The knock is the sound of a note's first moments that isn't its partials (`knock.py`).
- **Sound-quality tests play the real program:** `test_sound.py` writes short MusicXML scores, renders them with `piano-lab render` and the built-in settings (never the user's `settings.toml`), and measures them; the npm task builds piano-lab first, so they never skip in the gate. Expectations come from the references ([references.md](references.md)); tests of what references can't tell (silence, determinism, the pedal) stay as they are. Hand-picked tests the board broke are expected failures in `conftest.py`, each with its reason.
- **The tests compute tension, B and stretch from the presets as the schema lists them,** independently of the engine's code.
- **Tolerances:** pitch to a tenth of a cent (a 0.4-cent mistuning fails); release below −90 dB and renders ending silent; a full strike never clips; partial T60 on synthetic sounds within 2% (a quiet fast partial between loud slow ones 3%); synthetic B within 2%; rendered B within 5% at A0, 3% at A4 and C7; all 88 keys named in one run.
- **Test-piece conventions:** play every key up by fifths (85 ms frames can't part neighbouring bass keys); the naming test holds each key until the next and damps every key; C7 and C8 are measured over their first 0.3 s and 0.1 s; touch tests read peaks from samples, one note a render; unison tests fit their own stages; honky-tonk beats are measured over the whole render; plain-string tests play at MIDI velocity 51 below C7, 89 from C7 and full at C8; each partial within 12 cents of the stiff-string law (`PARTIAL_CENTS`); middle C's hardest-strike stretch within 6 cents (7.3).
- **What stays C++:** exact timing, clicks, determinism, a released key going silent, live settings changes, longitudinal modes' frequencies.

## Why and sources
- **SuperFlux:** Böck and Widmer, 2013. Shorter frames or plain flux took a held A0's beating harmonics or a damper's release for notes (1.1). Limits: notes much below −45 dB are missed; 85 ms frames can't separate neighbouring bass keys' low partials.
- **Pitches from new partials** (1.1): a chord over a held bass note was named for the bass note. **Not naming faint resonances** (6.5, 7.2): one had left A4 with no pitch; lowering the onset threshold found A4 but split a held bass note.
- **Lowest-up overtones** (5.3): the all-at-once fit settled on a smaller B with every partial numbered one too high (A0 read 4.8 × 10⁻⁵ for 5.5 × 10⁻⁵); taking the stronger of two peaks stops phantoms pulling B.
- **Constant-Q** (4.1) replaced one 85 ms window, which blurred onsets by ~85 ms and drew thick low lines from leakage. **Rise over whole periods** (4.1): over one period a stiff string's partials ripple the level; brightness tells the contact better. The strike's noise moved to the knock (6.5): energy between partials read the note's own start as noise.
- **The tests' tolerances and conventions** settled over steps 1.1 to 5.3; measured costs and counts in the old plan at commit 345757d (`engine/docs/plan/`).
- Moved from the plan on 2026-12-15 (#38).
