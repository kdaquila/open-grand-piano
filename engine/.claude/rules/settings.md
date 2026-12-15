---
paths:
  - "web-server/src/settings/**"
  - "web-server/src/apply-settings.ts"
  - "web-api/src/settings.ts"
  - "audio-service/settings/**"
  - "sound-engine/engine-core/include/pianolab/engine_core/config.hpp"
  - "sound-engine/engine-core/include/pianolab/engine_core/curve.hpp"
  - "sound-engine/engine-core/src/curve.cpp"
  - "web-ui/src/curves.ts"
  - "web-ui/src/CurveSetting.tsx"
---

# Settings: one layer, many owners

- **Each part owns its settings, as data:** the part that uses a setting declares it once (name, kind, range, unit, built-in value, description). The audio service's come from its field tables and are printed by `piano-lab-audio schema`; the web server's own (`[server]`) are declared the same way in TypeScript. A new setting reaches the file, the web API and the web UI with no other change, under the same name everywhere.
- **The settings layer (`web-server/src/settings/`) is the only reader and writer of `settings.toml`.** It knows schemas, not pianos. Parts are given their values (the audio service by `settings.init` and `settings.set`); `piano-lab render`, `losses` and `directivity` read the file through the layer. Never give the audio service a file reader again.
- **The schema is read at runtime from the program it describes;** a captured copy is for tests only, and checked against what the program prints.
- **`settings.toml` lives in the install folder,** beside the program, never `%APPDATA%`, and holds only what the user changed. No file is normal. No environment variables.
- **Reading never stops the piano:** unknown settings, wrong kinds, out-of-range values and bad TOML are reported with their line, and the built-in value used. Retired settings are reported as no longer used, with why, and dropped at the next save; old low/high pairs (`massLow`/`massHigh`) are read into their curve's ends.
- **The starter file** lists every setting, commented out, with its description, range and built-in value, generated from the schemas; uncommented, it reads back as the built-ins with nothing reported.
- **Saving regenerates the whole file from the schemas,** the user's values uncommented, about a second after the last change (a slider drag is one write), and on stop. piano-lab owns the file while it runs (read at start only). Unless the file is exactly what piano-lab last read or wrote and would write, it's copied to `settings.toml.bak` first.
- **A save writes `settings.toml.new`, waits until it's on disk, then overwrites `settings.toml` in place** and deletes the copy; the copy ends with a fixed line so a whole one is recognised. At start, a whole `.new` the file doesn't match finishes the save (keeping the old file as `.bak`); a broken one is dropped. A failing save is logged once and retried every 5 s; closing the console window saves first.
- **Round trips are exact:** whatever a file sets writes out and reads back the same (fuzzed); -0.0 reads as 0; whole numbers past 2⁶³ are written as floats.
- **Sections are the parts' own names** (`[server]`, `[audio]`, `[midi]`, `[render]`, `[tuning]`, `[string]`, `[hammer]`, `[touch]`, `[soundboard]`), so a message names exactly what's in the file. `render.sampleRate` isn't in the file (`--sample-rate` and the device decide it).
- **In the web API, settings are generic and schema-driven:** `GET /api/v0/settings/schema`, `GET` and `POST /api/v0/settings` (partial updates), `GET /api/v0/settings/presets`; on the WebSocket one `settings.set` command and one `settings` event to every client. Actions (notes, pedal, devices, recording, stop) stay specific messages; device choices are settings. The layer checks every change against its schema before the owning part sees it.
- **Start-up-only settings are marked in their schema** (`[server] port`); the layer says so when one is changed while running. A change naming network mode and other settings is all or nothing. `server.*` changes come only from this computer.
- **Curves:** a setting that varies along the keyboard is a curve of 1 to 88 `[key, value]` points (MIDI note numbers, in order), interpolated between points as a monotone cubic through the values' logarithms (Fritsch and Carlson, as SciPy's `PchipInterpolator`): never past the points either side, equal steps equal ratios, level beyond the ends. Engine and web UI interpolate alike. A curve may require whole numbers (each key takes the nearest). A bad curve is refused with a message naming the point, on both sides of the pipe. `[]` is a curve with no points (JSON can't tell it from an empty list), and a curve setting says it needs a point.
- **Presets** are declared by the audio service with its settings (one per piano: strings and board together); choosing one sends its values as an ordinary change. The touch is never in a preset ([hammer.md](hammer.md)).

## Why and sources
- **One reader** means one parser for a file anyone can put in place, in memory-safe code, and one home for the file's rules. Considered (0.9 prelude, 2026-11-28): the audio service keeping the file and the web server asking for `[server]` (it would own settings it never uses, and C++ would keep parsing an untrusted file); each program reading its own sections (two readers, two rule sets, racing saves). The parser is toml-eslint-parser, because it gives the line of every key and value; smol-toml returns plain values, and toml++ (used in 0.5) put the parsing in C++.
- **TOML** is friendly to edit by hand, with comments; regenerating the whole file sidesteps TOML libraries dropping comments.
- **The install folder:** the program keeps everything it writes beside itself; an install under Program Files would need admin rights to write, which piano-lab never takes.
- **Writing in place, not renaming:** Windows refuses a rename over a file another program has open (an editor, a virus scan, a polling script); under a reader polling every 2 ms, 1,998 of 2,000 renames failed, while writing in place never did (0.9 prelude). The -0.0 and 2⁶³ cases were found by fuzzing ([docs/security.md](../../docs/security.md), T18).
- **Owning the file while running:** reloading hand edits live with a field-by-field merge was more machinery than one user needs; a private working copy would be two sources of truth (0.6).
- **Generic settings:** a message per control (`setVolume`, ...) was typed end to end but needed five edits per new setting (0.6).
- **Curves** replaced low/high pairs spread on a log scale, which can't draw a bend, a step or a region; the string scale needs a step where the winding starts (4.2, 2026-12-02, the owner's call over formula sliders or a per-key table). The limit rose from 32 to 88 points so a published scale can be written key by key (4.3). Source: Fritsch and Carlson, SIAM J. Numer. Anal., 1980.
- **`[server] port` is start-up only:** changing it moves the address, breaking open pages, the installed app and paired phones' cookies (another port is another site).
- Settled in steps 0.5, 0.6, the 0.9 prelude, 0.9, 4.2, 4.3 and 5.2; moved from the plan on 2026-12-15 (#38).
