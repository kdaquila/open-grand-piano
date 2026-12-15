---
paths:
  - "CMakeLists.txt"
  - "sound-engine/CMakeLists.txt"
  - "cmake/EngineRules.cmake"
  - "audio-service/app/**"
  - "audio-service/pipe/**"
  - "web-server/src/audio-service.ts"
  - "web-server/src/pipe.ts"
  - "web-server/src/main.ts"
---

# The engine's parts and their boundaries

- **Five parts, each named for what it does:** the **sound engine** (`sound-engine/`, the physics and real-time plumbing), the **audio service** (`audio-service/`, the C++ program that runs it), the **web server** (`web-server/`), the **web API** (`web-api/`) and the **web UI** (`web-ui/`); plus the **service pipe** between web server and audio service, and the **sound analysis** (`analysis/`). In one sentence: the web UI calls the web API, served by the web server, which drives the audio service over the service pipe, and the audio service runs the sound engine on the audio and MIDI devices.
- **The sound engine is standard C++ with no dependencies:** nothing in it may use JUCE, networking, JSON, UI code or the audio service. The build refuses to configure otherwise (`pianolab_engine_rules()`; the `asan` preset builds the engine without JUCE). `engine-core` depends on nothing else in the project. Utilities we'd take from JUCE (FIFOs, smoothed values) are small standard-C++ components.
- **One place may ask the CPU:** `sound-engine/test-support/` (`cpu.hpp`), for the engine's own tests and benchmark. The engine libraries never use intrinsics; the program running the engine says which build of the inner loops runs (see [performance.md](performance.md)).
- **The audio service never touches the network.** It owns the audio and MIDI devices (JUCE), applies the settings it's given, records, renders files, and talks only to the web server, as its child process, over its stdin and stdout.
- **The audio service's core is free of JUCE and devices;** JUCE is a thin layer (device callbacks, the main loop), and anything JUCE forces to inherit lives in a thin adapter in `audio-service/`.
- **The web server is the only door to the outside.** It serves the web UI and the web API, pairs devices, keeps the settings (the only reader and writer of `settings.toml`; see [settings.md](settings.md)) and starts the audio service. All network input and `settings.toml` are parsed there, in TypeScript.
- **The web UI has no special access:** it uses the same public, versioned web API as any script or other frontend.
- **The service pipe is private:** JSON Lines on the audio service's stdin and stdout, carrying only what the web server built from validated input. Audio and MIDI never pass through the web server.
- **The sound analysis never runs the instrument and never faces the network.** It measures renders offline.
- **Three languages, each for its strengths:** C++ for everything that runs the instrument; TypeScript for everything you look at and everything that faces the network; Python for analysing sound offline. When a job could go either way, use the language with the better tools, unless it's on the real-time path, which stays C++.
- **Build only the real design.** Every user-facing surface (a command, an option, a mode, a file) is part of the final design. If a step seems to need something temporary, reorder the steps or expand the design instead; a capability waits until its real home exists. Internal test harnesses that bypass or mock parts of the stack are ordinary testing, not temporary entry points. So: no device options on the command line, no `--record` flag, no file-output mode in the live service (offline sound is `piano-lab render`'s).
- **The music never stops.** An error never interrupts someone playing, in any build: the engine recovers from every problem it can (a defined fallback for each), records it and keeps playing; the audio service and web server log everything; the web UI shows problems in a log panel. How, in C++: [cpp.md](cpp.md).
- **Carried over from the Rust prototype:** one fixed model per key (88), no voice pool or stealing (a re-strike excites the same model); sample-accurate note events within a block; `float` audio buffers, `double` model state where precision matters; no allocation while rendering, enforced by a test; headless metric tests as the agents' feedback loop.

## Why and sources
- **C++ off the network:** memory-safety bugs in C++ that parses untrusted input are the classic way into a program, and AI-assisted attackers are good at finding them; TypeScript parses it, memory-safe, with Fastify validating every route first. The threat model is [docs/security.md](../../docs/security.md). Considered for the web server: C++ with cpp-httplib and nlohmann/json (the original plan), Rust (memory-safe too, but a third language for a marginal gain). (2026-11-27.)
- **A child process over stdin/stdout:** the simplest local IPC, with no socket and no port.
- **A JUCE-free engine** keeps its tests fast (no JUCE build), the physics portable (renderer, plugin, other platforms, a future Python package) and cleanly MIT, with JUCE's terms touching only the audio service's binary.
- **Python for the analysis:** its numeric and plotting libraries do this far better than anything we'd build or bind in C++ (2026-11-29).
- **Build only the real design:** step 0.4 first planned command-line device options "until configuration arrives" and a `--record` flag; both would have been torn down, so device choice came with configuration (0.5) and the web API (0.6), and recording control with the web API.
- **Stack:** changed from Rust to C++ with JUCE and React on 2026-11-21. The Rust audio ecosystem kept showing gaps (e.g. cpal offered only shared-mode WASAPI), and the goals grew to cross-platform builds, DAW plugins and remote control, where JUCE is far more complete. The Rust code is in git history and the old repository's PR #1. The parts were renamed to what they do on 2026-11-27 (`engine/` → `sound-engine/`, `backend/` → `audio-service/`, its `server/` → `live/`, `ui/` → `web-ui/`); C++ include paths stayed `<pianolab/...>`.
- The original project summary's physics, guided calibration and "voiced by taste" sections still stand; the vision revised only its software (2026-11-21).
- Moved from `engine/docs/vision.md` and the plan's milestone 0 on 2026-12-15 (#38).
