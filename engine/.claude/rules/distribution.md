---
paths:
  - "LICENSE"
  - "README.md"
  - "CONTRIBUTING.md"
  - "SECURITY.md"
  - "web-server/package.json"
  - "web-server/bin/**"
---

# Distribution, platforms and openness

- **The goal:** a high-quality, physically modelled piano that's free, for a large audience, with low friction: anyone with a MIDI keyboard and an ordinary computer gets a great-sounding, deeply customisable piano without buying software or building a studio.
- **The MVP is the all-in-one Windows desktop:** a Windows laptop (ideally a touchscreen) running piano-lab, the web UI on the same machine and, with network mode on, on a paired phone. Later: a headless box controlled from a phone (possible now with network mode; appliance polish is #54), modest hardware such as a Raspberry Pi 5 (#59), DAW plugins (#58). The owner's own setup is a headless box in a piano-style cabinet (`cabinet/`), reached over the network.
- **Windows first;** Linux and macOS later, by porting and testing, never a rewrite (#57): keep the stack cross-platform.
- **Source-first:** the public source is the product; building it is one command, and an agent can do it. A fix reaches users as `git pull`, `npm install`, `npm run build`. piano-lab doesn't check for updates itself.
- **No fees and no signing services, ever:** no paid code-signing certificates, notarisation, app stores or cloud portals. Any later route (prebuilt binaries through npm, HTTPS) must cost nothing and need no cloud service of ours (#51).
- **MIT licence.** The audio service uses JUCE (AGPLv3 or the JUCE licence) and, with ASIO, Steinberg's ASIO SDK headers (the Steinberg ASIO licence or GPLv3): check a distributed binary against both before the first release; `PIANOLAB_ASIO` makes an ASIO-free build one switch.
- **Cited modelling choices:** the code names the papers, books and sources behind each modelling decision.
- **Everything piano-lab writes stays in its install folder** (settings, logs, recordings, paired devices); it never runs as admin.
- **A solo project:** outside pull requests aren't accepted; forks are welcome (`CONTRIBUTING.md`). Vulnerabilities are reported privately (`SECURITY.md`).
- **An open web API, no AI built in:** custom frontends, scripts and a user's own AI assistant (an MCP server, #55) all use the public API; piano-lab never ships an AI service.

## Why and sources
- **MIT** since 2026-11-21 (from Apache-2.0), for simplicity and familiarity; a JUCE-free engine stays cleanly MIT, with JUCE's terms touching only the audio service's binary.
- **Windows first:** where most users are, and the development machine.
- **No update checks** (step 0.8): there are no releases to compare, and it would contact the internet unasked; users hear of fixes through GitHub security advisories and release notifications. Revisited with the npm packages.
- **Cited choices** make it transparent where every idea comes from, serve researchers and document prior art; durable publication (e.g. Zenodo with a DOI) once there's a product.
- **The open API** opens the door to what we'd never build ourselves, and fulfils the original summary's optional LLM assistant with the user's own assistant.
- Moved from `engine/docs/vision.md` on 2026-12-15 (#38).
