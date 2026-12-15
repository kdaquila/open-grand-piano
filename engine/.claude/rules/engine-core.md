---
paths:
  - "sound-engine/engine-core/**"
  - "sound-engine/rt/**"
  - "sound-engine/models/include/pianolab/models/piano_key.hpp"
  - "sound-engine/models/src/piano_key.cpp"
  - "sound-engine/models/tests/harness.hpp"
  - "sound-engine/test-support/**"
---

# The engine's core: keys, keyboard, configuration, performances

- **Key models are a `std::variant` (`models::PianoKey`), never a virtual interface.** Each model is plain data plus free functions that take the key and return the new one: `strike`, `release`, `lift`, `renderAdd`, `isSilent` (the `KeyModel` concept in `engine_core/keyboard.hpp`). All 88 keys sit inline in a fixed-size array; a key's model is swapped by assigning a new value.
- **The keyboard is a template over `KeyModel`;** `models` defines `PianoKey` and `PianoKeyboard = Keyboard<PianoKey>`. `engine-core` never depends on the models; its tests use a trivial test key.
- **Dispatch never throws:** `PianoKey` uses a small non-throwing dispatch that leaves the key unchanged if the variant is empty.
- **The keyboard holds the dampers, not the key models.** A key's damper falls only when its key is up and the sustain pedal is up; the pedal is a note event (`SustainPedal`).
- **Recover and record, never assert.** Oversized blocks render in chunks; out-of-order events move forward; late events apply at the block's end; off-keyboard notes are ignored; velocities clamped; NaN or infinite samples become silence. Each is counted in the keyboard's fixed-size `Diagnostics` (a counter per kind and the last message, a string literal, so recording never allocates). Tests check diagnostics stay at zero in normal use, and trigger each recovery directly.
- **Configuration is declared once.** Each library's config structs hold the built-in settings as default member values; next to each, a table of `Field`s declares every setting once (name, member, range, unit, kind, description). The same tables drive the schema, the settings file, the web API and the web UI.
- **`validate` always returns a usable `Valid<Config>`,** replacing a bad value (out of range, NaN) with the built-in one and adding an `Error` naming it ("string.releaseT60: -0.1 s is outside ...; using the default ..."). **Setup only accepts `Valid` configs,** so it can't fail; `Valid<T>` is made only by validation, and `validPart` hands out a valid part of a valid whole.
- **Constants are facts, not choices:** 88 keys, A0 = MIDI 21, A4 = MIDI 69, 12 semitones an octave, "60 dB is a factor of 1000"; named, with doc comments, in `engine_core/keys.hpp` and beside their use. Choices are settings.
- **A `Performance` is what the hands and feet do, not a score:** a flat list of timed events in seconds (presses, releases, sustain pedal). The engine owns it; file readers convert into it. Validation sorts it, drops events past two hours (a broken file) or off the keyboard, and clamps velocities, reporting each. At one instant: releases ending earlier notes, then the pedal, then presses (repeated notes re-strike, the pedal catches the new harmony); a release of a note pressed at that same instant comes after it, so a zero-length MIDI note sounds briefly.
- **An offline render runs until every key is silent,** with a 30 s cap after the last event, reported if hit. Renders are deterministic: the same input and settings give a byte-identical result, whatever the block size and whatever the CPU.
- **Real-time plumbing:** single-producer/single-consumer queues (`rt::SpscQueue<T>`, wrapping rigtorp/SPSCQueue), one per thread pair, fixed capacity allocated at setup; single numbers are atomics.
- **The no-allocation test counts, it doesn't abort:** its own test binary replaces the global `operator new`/`delete` and counts allocations in a checked region; self-tests prove it catches ordinary and over-aligned allocations.
- **Tests drive the engine through `models/tests/harness.hpp`:** start from the built-in `PianoConfig`, override what the test needs, validate (failing if anything had to be fixed), build the keyboard; the same entry points the audio service uses. Real objects, headless, no mocking framework.

## Why and sources
- A variant over a closed set of models, and a concept for the keyboard, keep `engine-core` independent of the models while every key sits inline with no allocation; `std::visit` can throw on an empty variant, hence the dispatch. The dampers moved to the keyboard with the sustain pedal (step 2.3), so key models gained only `lift`.
- Recovery instead of assertion is "the music never stops" ([architecture.md](architecture.md)). Rejecting a bad *live* change instead of replacing it is the audio service's job ([audio-service.md](audio-service.md)).
- A `Performance` in seconds matches live play, where a key's duration isn't known until it's released, so files and live input share one model (step 0.3). The pedal moves between notes ending and starting as a pianist pedals (2.3).
- The queue: rigtorp/SPSCQueue v2.0.1, MIT, header-only, never allocates after setup (step 0.4).
- Settled in steps 0.2, 0.3, 0.4 and 2.3 (2026-11-21 to 2026-11-30); moved from the plan on 2026-12-15 (#38).
