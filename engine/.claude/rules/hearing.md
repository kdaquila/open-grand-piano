---
paths:
  - "sound-engine/models/src/hearing.cpp"
  - "sound-engine/models/include/pianolab/models/hearing.hpp"
  - "sound-engine/models/include/pianolab/models/key_hearing.hpp"
  - "sound-engine/models/src/board_sound.cpp"
  - "sound-engine/models/include/pianolab/models/board_sound.hpp"
  - "sound-engine/models/tests/board_sound_tests.cpp"
  - "sound-engine/engine-core/include/pianolab/engine_core/limiter.hpp"
  - "sound-engine/engine-core/tests/limiter_tests.cpp"
  - "audio-service/live/src/audio_core.cpp"
  - "audio-service/render/src/render.cpp"
---

# Hearing the piano: ears, level and limiter

- **Stereo, from the player's seat:** each board mode's strength to each ear is worked out once when the board is solved; above the modes, each partial reaches each ear by where its bridge point lies. Renders are stereo WAV. Other listening positions come with the room (#43).
- **Two ears either side of a rigid sphere:** a textbook head, nothing measured from anyone; the far ear shaded more as pitch rises. **`soundboard.upright`** sets the board's pose (flat or standing); the head is placed from it by fixed measurements of a seated player, centred on middle C. No listening-position settings.
- **Body changes fade in over 20 ms:** a new level, pose or board crossfades from the old gains to the new; modes a new board lacks fade out. A ringing partial's direct sound is taken at its strike, so a pose change reaches it at the next strike.
- **Each key's loudness comes from the physics:** the strings' force on the bridge in newtons, the board's radiation and the head; never evened out before the board. **`string.gain` is one level for the whole piano,** applied last (gains to the ears are in pascals; the level multiplies everything heard once, fading over 20 ms).
- **Full scale is 7.6 Pa at the ears at volume 1** (`fullScalePressure`): the loudest key played alone just reaches it. Recalibrating doesn't convert a user's volume.
- **The volume runs −60 to +20 dB** (`string.gain` 0.001 to 10, a logarithmic slider in dB; built in 0 dB).
- **The limiter is on the live output only** (`engine_core/limiter.hpp`, as the audio service hands the device its block): the moment a sample would pass 0.95 of full scale it turns both ears down by just enough, at once, and lets them back with a 0.1 s time constant; no lookahead, no latency; what's recorded is what's heard. **Renders are never limited:** they stay the exact sound for analysis and the fit.
- **Sound tests' volume follows the calibration** (1.27 since 9.3), so they hear the same sound.
- **Invariants (tests):** middle leans left (C4 4 dB, C6 6 dB), treble right (C7 5 dB, C8 10 dB), C2 within 0.5 dB of even; at +20 dB, C3, G3, C4, E4, G4 and D6 at velocity 127 peak at the limiter's ceiling and no higher; a sine below it passes unchanged, in one block or many.

## Why and sources
- **Stereo** (milestone 6, 6.5, the owner's choice): mono loses much of a piano's life; from the bench the bass comes from the left and the treble from the right. The sphere head over two bare points 18 cm apart (nearly the same level) and a spaced pair (a recording, not the player); best on headphones, a little narrow on speakers.
- **Loudness from the physics** (6.5, the owner's choice): evening keys out before the board would hide what the board does to the balance.
- **Full scale:** 6 Pa at first (6.5: a fortissimo middle note 85 to 90 dB SPL at the ears, as a grand gives its player), then 15 Pa (7.7, D6 at 15.4 Pa), then 7.6 Pa (9.3, G♯4 on a board mode, once the damped scalloped board radiated the middle more and the treble less).
- **Limiter and range** (7.7, 2026-12-07; the owner chose the limiter and a louder range over recalibrating alone, the rest Claude's calls): the owner found it "still quite quiet" at full volume and full velocity; a strike's first instant stands 14 to 16 dB above its note, and the treble already clipped. No lookahead because it would delay every note; the instant turn-down can slightly roughen a strike it catches; at 0 dB it catches only chords.
- Moved from the plan on 2026-12-15 (#38).
