# piano-lab, the real-time engine

> This is the real-time engine of [open-grand-piano](../README.md), in `engine/` since 2026-12-12 (it was the [piano-lab](https://github.com/kdaquila/piano-lab) repository, whose links to its pull requests still work). It's on hold while the model and the FEM study pin down the geometry and the frequency structure it will be tuned to. Every command below runs from `engine/`.

A physically modelled grand piano. Strings, hammers, bridge and soundboard are simulated in real time rather than played back from samples, and its physical settings are fitted to real pianos' recordings, which are measured, never played, then voiced by ear through A/B and ABX listening tests.

The goal is a physically modelled piano that's free, for a large audience, with low friction: anyone with a MIDI keyboard and an ordinary computer should get a great-sounding, deeply customisable piano without buying software or building a studio. It's a local instrument you can play, tweak and hack on, from the sound to the code to its open web API. A local program runs the physics, audio and MIDI, and serves a touch-first web UI on the same computer or, with network mode on, to a paired phone on the local network. It's a hobby project.

## Status
On hold, partway through closing the gaps against real pianos' recordings. It resumes once the model and the FEM study give it targets. The work, parked work included, is in [the issues](https://github.com/kdaquila/open-grand-piano/issues?q=is%3Aissue%20%22Engine%3A%22).

## Using it
Everything runs through npm from `engine/` on Windows: `npm install`, then `npm start` to play, `npm run render -- <file>` to render a MIDI or MusicXML file to WAV, and `npm run check` for the quality gate. How to set it up, build, play, render and measure it, its web API and the player's manual are in the [engine guide](../.claude/skills/engine-guide/SKILL.md) (`/engine-guide` in Claude Code). The decisions behind it are the engine's topic rules, in [.claude/rules/](.claude/rules/).

## Layout

| Folder | What's in it |
|---|---|
| `sound-engine/` | **The sound engine:** the piano's physics and real-time plumbing, in standard C++ only. Never depends on JUCE, networking or UI code (enforced by the build). |
| `sound-engine/engine-core` | Key models, the 88-key keyboard, note events and performances (what's played), offline rendering, tuning |
| `sound-engine/models` | Physical models: strings, hammers, bridge, soundboard |
| `sound-engine/fem` | Finite elements: banded matrices, the lowest eigenpairs (shift-invert Lanczos), and plates' modes, for the soundboard |
| `sound-engine/calibration` | Fitting model parameters to measurements and listening tests |
| `sound-engine/rt` | Real-time plumbing shared with the audio service, such as lock-free queues |
| `audio-service/` | **The audio service:** the C++ program that runs the engine. Audio devices, MIDI and music files through [JUCE](https://juce.com), settings and recording. It never touches the network: from step 0.6 the TypeScript web server (`web-server/`) drives it. |
| `audio-service/app` | `piano-lab-audio`, the audio service's program. Its subcommands are its roles: `run` (started by the web server) and `render` |
| `audio-service/live` | The live piano: the audio core (lock-free queues, the per-block audio work, recording), JUCE's audio and MIDI devices, and answering the web server's commands |
| `audio-service/render` | Rendering a music file to WAV with no audio device. A test and research tool, built for AI agents |
| `audio-service/music-io` | Reading MIDI and MusicXML files into the engine's music type, and writing WAV files |
| `audio-service/logging` | The audio service's log (console and file), with spdlog behind our own small interface |
| `audio-service/settings` | The audio service's settings, declared once in field tables: described for the settings layer (`piano-lab-audio schema`) and changed by name. It never reads `settings.toml` |
| `audio-service/pipe` | The service pipe's messages (JSON-RPC 2.0, one per line), read and written with Glaze |
| `web-server/` | **The web server:** TypeScript on Node. Serves the web UI and the web API on `http://localhost:4440`, keeps the settings (its settings layer is the only reader and writer of `settings.toml`), and runs the audio service, talking to it over the service pipe |
| `web-api/` | **The web API:** its TypeBox schemas, shared by the web server and the web UI |
| `web-ui/` | **The web UI:** a touch-first React app (Vite, MUI, Zustand), built to `web-ui/dist/` and served by the web server |
| `cmake/` | Build helpers: dependencies, warnings, tests, sanitizers |
| `analysis/` | **The sound analysis:** Python (numpy, scipy, matplotlib), run by uv. Measures renders note by note and draws spectrograms, for AI agents and for the sound-quality tests |
| `scripts/` | The developer tasks behind the npm commands (build, test, check, ...), in TypeScript |
| `docs/` | The [threat model](docs/security.md) |

## Security
piano-lab is built security-first: its threat model is [docs/security.md](docs/security.md). To report a vulnerability, see [SECURITY.md](SECURITY.md). piano-lab needs a current Node.js, and Node's own security fixes come with its updates, so keep it up to date.

## Contributing
This is a solo project: outside contributions and pull requests aren't accepted. Forks are very welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License
Licensed under the [MIT License](LICENSE). The audio service uses JUCE, which has its own licence terms (AGPLv3 or the JUCE licence), and its ASIO support uses Steinberg's ASIO SDK headers (the Steinberg ASIO licence or GPLv3); see the engine's [distribution and openness rule](.claude/rules/distribution.md).
