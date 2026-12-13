# open-grand-piano: notes for AI agents

An open, cited, parametric model of a grand piano: a 2D section now, a 3D model later, with dimensions shared with the owner's FEM studies. The scripts are written by AI agents; the owner makes the decisions, reviews PRs and looks at the model in Blender.

## Read first
- [README.md](README.md): the purpose, how the repository is laid out, and how the model is built, opened and checked
- [docs/plan/](docs/plan/README.md): the roadmap and the next steps
- [docs/glossary.md](docs/glossary.md): the one name for each part and term
- [docs/fem-study-plan.md](docs/fem-study-plan.md): the FEM study (`fem-study/`), the owner's hands-on simulation lane, with its own environment and gate
- [engine/CLAUDE.md](engine/CLAUDE.md): the real-time engine (`engine/`, on hold), with its own build, gate (`npm run check`, from `engine/`) and rules in `engine/.claude/rules/`
- [cabinet/CLAUDE.md](cabinet/CLAUDE.md): the cabinet (`cabinet/`), its own Blender models, command line and gate (`uv run cabinet check`, from `cabinet/`), and its rules in `cabinet/.claude/rules/`

## The quality gate
`uv run piano check` checks formatting, lints with ruff, type-checks with mypy (strict, against stubs of Blender's API) and validates the model's data. It must pass before work is handed over. It doesn't need Blender. `uv run piano section --selftest` must pass too. `piano check` also lints `fem-study/` with ruff (under its own settings); for work there, run `uv run pytest` and `uv run pyrefly check` from `fem-study/` as well.

## Seeing the model
Agents can't look at Blender's window, so render instead: `uv run piano section --render out.png --view "String path"` (with `--set`), and `--report` for what the build measured. The options are listed in [blender/main.py](blender/main.py).

## Where agent instructions live
- This file stays a short index. Topic rules live in `.claude/rules/`, one topic per file.
- **Give every rule a `paths:` frontmatter** so it loads only when matching files are touched. Leave it off only for rules that truly apply to every session (currently `workflow.md` and `sources.md`, and `fem-study-constitution.md`, which governs FEM work only but is left unscoped so it survives compaction).
- Detailed human-readable guides stay in the README and `docs/`; a rule points to them instead of copying them.
- Personal, uncommitted notes go in `CLAUDE.local.md` (git-ignored).
