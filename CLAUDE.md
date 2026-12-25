# open-grand-piano: notes for AI agents

An open, cited, parametric model of a grand piano: a 2D section now, a 3D model later, with dimensions shared with the owner's FEM studies. The scripts are written by AI agents; the owner makes the decisions, reviews PRs and looks at the model in Blender.

## Read first
- [The issues](https://github.com/kdaquila/open-grand-piano/issues): the work, each a step with a spec; `/plan-step` picks one up, `/wrap-up` finishes it, `/issue` sets its status, fields and place in its workstream ([.claude/rules/workstreams.md](.claude/rules/workstreams.md)); `/coordinate` runs a parent's sub-issues in batch to open PRs
- [README.md](README.md): the purpose, how the repository is laid out, and how the model is built, opened and checked
- [.claude/rules/model.md](.claude/rules/model.md): the model's ground rules, linking each system's topic rule; how to use the model is the `/model-guide` skill
- [.claude/rules/cad.md](.claude/rules/cad.md): the CAD pipeline (`cad/` → `artifacts/`, local and git-ignored → Blender), parts as build123d solids; `uv run piano export` makes their files
- [docs/glossary.md](docs/glossary.md): the one name for each part and term
- [.claude/rules/fem-study.md](.claude/rules/fem-study.md): the FEM study (`fem-study/`), the owner's hands-on simulation lane, with its own environment and gate; its decisions are the `fem-*.md` rules, how to run it the `/fem-guide` skill
- [engine/CLAUDE.md](engine/CLAUDE.md): the real-time engine (`engine/`, on hold), with its own build, gate (`npm run check`, from `engine/`) and rules in `engine/.claude/rules/`
- [cabinet/CLAUDE.md](cabinet/CLAUDE.md): the cabinet (`cabinet/`), its own Blender models, command line and gate (`uv run cabinet check`, from `cabinet/`), and its rules in `cabinet/.claude/rules/`

## The quality gate
`uv run piano check` checks formatting, lints with ruff, type-checks with mypy (strict, against stubs of Blender's API), validates the model's data and checks the CAD parts' solids are as designed. It must pass before work is handed over. It doesn't need Blender. `uv run piano render --selftest` (the CAD parts' dressing and the assembly scene in Blender, headless) must pass too. `uv run piano overlaps`, the exact collision check, isn't in the gate: [.claude/rules/overlaps-joins.md](.claude/rules/overlaps-joins.md) says when to run it. `piano check` also lints `fem-study/` with ruff (under its own settings); for work there, run `uv run pytest` and `uv run pyrefly check` from `fem-study/` as well.

## Seeing the model
Agents can't look at Blender's window, so draw and render instead: `uv run piano drawing --cut "middle C"` for an exact 2D section cut from the CAD solids, as an SVG and a PNG (the cuts, `--frame` and how to read one are in `/model-guide`), `uv run piano plan` for the whole plate from above with every boss, `uv run piano render <part> --render out.png` for a CAD part's still (the options are listed in [blender/cad_render.py](blender/cad_render.py)), and `uv run piano report` (with `--set keyDepth=5` for a pose) for what the model measures. `uv run piano snapshot` dumps everything the model knows, to prove a refactor loses none.

## Where agent instructions live
- **Rules and skills are the documentation**, once: decisions and constraints in topic rules (`.claude/rules/`, one topic per file), how to use each part in guide skills (`.claude/skills/`). No guide or design doc repeats them; the README and this file point to them. How to write both: [.claude/rules/instructions.md](.claude/rules/instructions.md).
- This file stays a short index.
- **Give every rule a `paths:` frontmatter** so it loads only when matching files are touched. Leave it off only for rules that truly apply to every session (`constitution.md`, how the owner and the agents work together; `workflow.md`, the mechanics of a change; and `sources.md`). `piano check` enforces it.
- Personal, uncommitted notes go in `CLAUDE.local.md` (git-ignored).
