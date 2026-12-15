---
paths:
  - "scripts/**"
  - "package.json"
  - ".npmrc"
---

# Task scripts (npm + TypeScript)

- `package.json` is the list of tasks. Tasks for one part are `<task>:<part>` (`build:audio`, `:web` for the web server and web API, `:ui`, `:analysis`), each its own file in the part's folder (`node scripts/audio/build.ts`) that calls `runTask` once. The plain name runs every part with npm-run-all2 (`run-s build:*`), so a new part's tasks join without edits; plain names take no arguments, a part's task takes its preset after `--`. Shared plumbing goes in `scripts/lib/`.
- Node (24.15+, enforced by `engines` with `engine-strict`) runs the `.ts` files directly by stripping the types, with no build step. So use only erasable syntax (no `enum`, `namespace` or constructor parameter properties), use `import type` for types, and import other scripts by their `.ts` name. `tsconfig.json` enforces this, `npm run check` runs `tsc` on the scripts, and oxfmt checks their formatting.
- Start programs through `scripts/lib/run.ts` (`exec`, `run`, `capture`): never through a shell, never with a command line built as one string (the Visual Studio setup in `msvc.ts` is the one exception, since `vcvars64.bat` only runs in cmd).
- C++ tools get the environment from `msvcEnv()`, for the programs started only; never change the user's terminal (`npm run check` works from a plain PowerShell 5.1 and leaves it as it was).
- Report expected failures with `TaskError` (shown without a stack trace). A missing tool (uv, LLVM) stops the gate with how to install it.
- Dependencies are dev tools only, at exact versions (`.npmrc` has `save-exact`).
- **`npm run check` is the one gate,** the same for the owner and agents: the scripts' type check, then per part formatting (checked, never changed), build, tests and lints; for the C++ also AddressSanitizer, the voice-cost benchmark against its baseline, and a 10 s run of each fuzz target. `npm run acceptance` (needs a sound device) and `npm run fuzz` (5 minutes a target) stay outside it. `npm run audit` checks npm and the pinned C++ releases (OSV) for advisories, at the start of each issue's work.

## Why and sources
TypeScript task scripts run by Node are easier to read and maintain than PowerShell, just, Task or make, are cross-platform, and Node is there for the web UI anyway; npm-run-all2 keeps `package.json` the one list of tasks rather than a task runner of our own. They replaced `tools/dev-shell.ps1` and `tools/check.ps1` (step 0.6 prelude, 2026-11-27). Node 24.15 is npm-run-all2's minimum. Moved from the plan on 2026-12-15 (#38).
