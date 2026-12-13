# Working agreements (every session)

- One plan step at a time, on its own branch with its own PR, in a sibling worktree (the owner's main checkout stays on `main`). Stop for the owner's review, and never merge without their go-ahead.
- Before handing over a PR that changes code, run `/code-review` on it, after the gate of every part it touches passes: `uv run piano check` and `uv run piano section --selftest` for the model and Blender; `uv run pytest` and `uv run pyrefly check`, run from `fem-study/`, for the FEM study; `npm run check`, run from `engine/`, for the real-time engine; and `uv run cabinet check`, run from `cabinet/`, for the cabinet. Fix what it finds that's real, rerun the gates, and say in the handover what it found and what changed. Docs-only PRs don't need it.
- Discuss assumptions and open decisions before implementing, **one question at a time**, each with a recommendation.
- When a step settles or changes a decision, update the README and `docs/plan/` in the same PR; for the engine, its own `engine/docs/plan/` (and `engine/docs/vision.md` if needed); for the cabinet, `cabinet/README.md`'s decisions and `cabinet/docs/plan/`.
- Check facts about pianos, Blender, its Python API, libraries and other tools against current sources before stating them.
- Commits use the repo's git config (GitHub noreply email). Never commit secrets.
