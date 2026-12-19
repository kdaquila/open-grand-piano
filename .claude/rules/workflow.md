# Working agreements (every session)

The mechanics of a change. How the owner and the agents work together is in [constitution.md](constitution.md).

- **One issue → one branch → one PR.** The branch is `<n>-slug` (the issue's number, then a few words), in a sibling worktree (the owner's main checkout stays on `main`). The PR's body says `Closes #n`; opening it should move the issue to In review (`/wrap-up` checks, and sets it if not), and merging closes it as Done. Stop for the owner's review, and never merge without their go-ahead. `main` takes no direct or force pushes.
- **Status and fields through the helper:** `uv run python .claude/skills/issue/issue.py ...` (see [its skill](../skills/issue/SKILL.md)). It works on the issue itself, and issues alone track the work.
- Before handing over a PR that changes code, run `/code-review` on it, after the gate of every part it touches passes: `uv run piano check` and `uv run piano section --selftest` for the model and Blender; `uv run pytest` and `uv run pyrefly check`, run from `fem-study/`, for the FEM study; `npm run check`, run from `engine/`, for the real-time engine; and `uv run cabinet check`, run from `cabinet/`, for the cabinet. Issue Graph's own gate is in [its repository](https://github.com/kdaquila/issue-graph). Fix what it finds that's real, rerun the gates, and say in the handover what it found and what changed. Docs-only PRs don't need it.
- **Decisions land in the same PR:** when a step settles or changes a decision, update the topic rule that holds it (or write one), and the part's guide skill if how it's used changed. `uv run piano check` checks the links in every rule, skill and `CLAUDE.md`, and every rule's `paths:`.
- Check facts about pianos, Blender, its Python API, libraries and other tools against current sources before stating them.
- Commits use the repo's git config (GitHub noreply email). Never commit secrets.
