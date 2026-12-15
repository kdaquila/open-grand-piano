---
paths:
  - "cmake/Dependencies.cmake"
  - "cmake/CPM.cmake"
  - "package.json"
  - "**/package.json"
  - "package-lock.json"
  - ".npmrc"
  - "analysis/pyproject.toml"
  - "analysis/uv.lock"
---

# Dependencies

- **Pin every dependency to an exact version or commit, and upgrade deliberately:** C++ through CPM.cmake in `cmake/Dependencies.cmake`, each checked by SHA-256 (CPM itself vendored); npm at exact versions (`save-exact`), locked by `package-lock.json`, installed without install scripts (`ignore-scripts`); Python at exact versions in `pyproject.toml`, locked by `uv.lock`. Upgrading a C++ dependency changes its version and SHA-256 together.
- **Hide each third-party library behind our own small interface, in one place:** Glaze only in `audio-service/pipe`, toml-eslint-parser only in the settings layer's `reading.ts`, spdlog behind `Log`, SPSCQueue behind `rt::SpscQueue`, JUCE only in the audio service.
- **Header-only libraries are contained:** included from exactly one `.cpp`, as system includes, configured (`#define`s) in one place on their CMake target. Exception: small template libraries that include only standard headers (the SPSC queue) may be included wherever their wrapper is used.
- **The sound engine has no dependencies at all,** its finite-element solver included ([architecture.md](architecture.md), [soundboard.md](soundboard.md)).
- **The web server's dependencies are few and earn their place:** each is attack surface, so it's added only for real security or correctness work (Fastify's schema validation), and its advisories are watched (`npm run audit`, Dependabot).
- **Before adding or upgrading one, check its current version and licence against current sources;** a new way in also updates the threat model ([security.md](security.md)).

## Why and sources
- **What's pinned and why chosen** (versions as first pinned; the files hold the current ones): JUCE 9.0.6 (audio devices, MIDI, plugin formats; JUCE 9, July 2026, keeps the free Starter tier and needs only C++17), Catch2 v3.16.1, CPM.cmake v0.43.2 (a FetchContent wrapper with a shared cache; vcpkg if the list grows heavy), rigtorp/SPSCQueue v2.0.1 (MIT), spdlog 1.17.0 (MIT, levels and rotating files), Glaze (MIT; maps JSON onto our structs with exceptions off), toml-eslint-parser 1.0.3 (MIT; the line of every key), TypeBox 1.x (the `typebox` package) with `@fastify/type-provider-typebox` 6, Fastify 5.12 and `@fastify/websocket` 11.3 on `ws` 8 (checked 2026-11-27), `@fastify/static`, uqr 0.1.3 (MIT, no dependencies, for QR codes), npm-run-all2, oxlint, oxfmt, Vitest, React Testing Library, Playwright, fast-check, React, Vite, MUI, Zustand; numpy, scipy, matplotlib and pytest for the analysis; tools CMake 4.4, Ninja 1.13, LLVM 23.
- **Rejected:** nlohmann/json (with exceptions off, a missing key aborts the program), cpp-httplib (C++ on the network), toml++ (C++ parsing an untrusted file; removed in the 0.9 prelude), toml11, smol-toml (no line numbers), Express (no schema validation), tRPC (assumes TypeScript clients), tsx (Node strips types itself), Eigen with Spectra (MPL, and the engine's first dependency; [soundboard.md](soundboard.md)), SIMD libraries such as xsimd or Highway ([performance.md](performance.md)).
- **One place per library** keeps a swap contained; containing header-only libraries keeps compile times, Windows-header clashes and configuration mismatches from spreading.
- **No install scripts, few web server dependencies:** supply-chain attacks ([docs/security.md](../../docs/security.md), T20 to T22).
- Settled in steps 0.1 to 0.9 (2026-11-21 to 2026-11-29); moved from `engine/docs/vision.md` and the plan on 2026-12-15 (#38).
