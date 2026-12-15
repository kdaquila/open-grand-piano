# The cabinet: notes for AI agents

The cabinet of open-grand-piano, the last link of its chain: a home for the instrument. It was its own repository, piano-lab-cabinet, until 2026-12-13 and lives in `cabinet/` now; run every command below from `cabinet/`. Cabinet designs for a digital piano, built as 3D models by Python scripts that Blender runs. The scripts are written by AI agents; the owner makes the decisions, reviews PRs and looks at the models in Blender.

## Read first
- [README.md](README.md): the concepts, the decisions so far, and how the models are built, opened and checked
- [docs/plan/](docs/plan/README.md): the cabinet's roadmap until it moves to issues and topic rules (#37); new work goes in [the issues](https://github.com/kdaquila/open-grand-piano/issues)

## The quality gate
`uv run cabinet check` checks formatting, lints with ruff and type-checks with mypy (strict, against stubs of Blender's API). It must pass before work is handed over. It doesn't need Blender.

## Seeing the models
Agents can't look at Blender's window, so render instead: `uv run cabinet grand --render out.png --view player` (with `--state` and `--set`), and `--report` for the derived dimensions and the checks. The options are listed in [models/main.py](models/main.py).

## Where agent instructions live
- This file stays a short index. The cabinet's topic rules live in `cabinet/.claude/rules/`, one topic per file; Claude Code loads them when files under `cabinet/` are touched, and their `paths:` are relative to `cabinet/`.
- **Give every rule a `paths:` frontmatter.** Rules for every session (`constitution.md`, `workflow.md`, `sources.md`) live in the repository's root `.claude/rules/`.
- **Rules and skills are the documentation**, once: decisions in topic rules here, how to use the models in the `/cabinet-guide` skill (in the root `.claude/skills/`). No guide repeats them. How to write both: [the root's instructions rule](../.claude/rules/instructions.md).
- Personal, uncommitted notes go in `CLAUDE.local.md` (git-ignored).
