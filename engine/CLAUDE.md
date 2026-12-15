# The real-time engine (piano-lab): notes for AI agents

The real-time engine of open-grand-piano, still called piano-lab in its programs and docs: a physically modelled piano. It was its own repository until 2026-12-12 and lives in `engine/` now; run every command below from `engine/`. It's on hold until the model and the FEM study give it targets (see [the issues](https://github.com/kdaquila/open-grand-piano/issues)). The code is written by AI agents; the owner makes the decisions, reviews PRs and tests the UI.

## Read first
- [README.md](README.md): what the engine is, its status and its layout
- The topic rules in [.claude/rules/](.claude/rules/architecture.md) (architecture, modelling, the physics, the code): the engine's decisions, loaded when their files are touched
- [The issues](https://github.com/kdaquila/open-grand-piano/issues) (title prefix "Engine:"): its parked and future work

## Terms
Each part is named for what it does.
- **sound engine** (`sound-engine/`): the piano's physics and real-time plumbing. Standard C++ only, never JUCE. The build enforces this. (Its tests and benchmark may ask the CPU through `test-support/pianolab/testing/cpu.hpp`.)
- **audio service** (`audio-service/`): the C++ program that runs the sound engine: JUCE audio and MIDI, recording, rendering files. It declares its settings (`piano-lab-audio schema`) and is given their values; it never reads `settings.toml`. It never touches the network; it talks only to the web server, over the service pipe.
- **web server** (`web-server/`, from step 0.6): the TypeScript program on Node that serves the web UI and the web API, pairs devices, keeps the settings (`web-server/src/settings/`, the only reader and writer of `settings.toml`), and starts the audio service. All network input and `settings.toml` are parsed here.
- **web API** (`web-api/`, from step 0.6): the public API's TypeBox schemas, shared by the web server and the web UI; documented in the `/engine-guide` skill (`web-api.md`).
- **web UI** (`web-ui/`, from step 0.7): the React app.
- **sound analysis** (`analysis/`, from step 1.1): Python, run by uv, that measures renders, for agents and for the sound-quality tests. It never runs the instrument.
- **service pipe**: the private link between the web server and the audio service (the audio service's stdin and stdout).

## The quality gate
`npm run check` type-checks the task scripts, checks formatting, builds, tests, lints and runs AddressSanitizer. It must pass before work is handed over. The other commands (`npm run build`, `npm test`, `npm run format`, ...) are listed in the `/engine-guide` skill ([building.md](../.claude/skills/engine-guide/building.md)); they live in `scripts/`.

## Hearing the piano
Agents can't listen, so render instead: `npm run render -- <file>` (`piano-lab render`) turns a MIDI or MusicXML file into a WAV, deterministically. Then `npm run analyze -- <file.wav>` measures it note by note (pitches, partials, level, decay) and draws a spectrogram you can look at. See the `/engine-guide` skill ([rendering.md](../.claude/skills/engine-guide/rendering.md)).

## Where agent instructions live
- This file stays a short index. The engine's topic rules live in `engine/.claude/rules/`, one topic per file; Claude Code loads them when files under `engine/` are touched, and their `paths:` are relative to `engine/`.
- **Give every rule a `paths:` frontmatter.** Rules for every session (`constitution.md`, `workflow.md`, `sources.md`) live in the repository's root `.claude/rules/`, as does `.mcp.json` (the Playwright server for the web UI).
- **Rules and skills are the documentation**, once: decisions in topic rules here, how to use the engine in the `/engine-guide` skill (in the root `.claude/skills/`). No guide repeats them. How to write both: [the root's instructions rule](../.claude/rules/instructions.md).
- Personal, uncommitted notes go in `CLAUDE.local.md` (git-ignored).
