---
paths:
  - ".claude/**"
  - "engine/.claude/**"
  - "cabinet/.claude/**"
  - "issue-graph/.claude/**"
  - "**/CLAUDE.md"
  - ".github/ISSUE_TEMPLATE/**"
---

# Writing rules and skills

Rules and skills are the repository's documentation: people work with it through Claude, so knowledge lives where Claude loads it, and only there. Nothing else repeats a rule's or a skill's content; a README or a `CLAUDE.md` points to them.

- **Rules are for building:** decisions and constraints, loaded when files matching their `paths:` are touched.
- **Skills are for using and doing:** how to open, view, render, run and read a part (one guide skill per part), and the workflow's steps (`/plan-step`, `/wrap-up`, `/issue`, `/coordinate`), loaded when a request matches their `description`.
- **Evidence stays a doc:** research notes (`docs/research/`), requirement matrices (`docs/fem-felt-requirements.md`) and other records of what was read or measured are cited by a rule like any source; they aren't restated in it.

## Where they go
- Rules live in the `.claude/rules/` of their part: the root's for the model, Blender, the FEM study and every session; `engine/.claude/rules/`, `cabinet/.claude/rules/` and `issue-graph/.claude/rules/` for those parts, with `paths:` relative to that part's folder.
- Skills live in the root `.claude/skills/<name>/SKILL.md`, all parts' together, with any reference files beside it.
- `uv run piano check` fails if a link in a rule, a skill or a `CLAUDE.md` doesn't resolve, if a `paths:` glob matches no file (each glob on its own), or if a rule other than `constitution.md`, `workflow.md` and `sources.md` has no `paths:`.

## A topic rule

One decision area per file, named for it (`string-path.md`, `felt.md`). Keep `paths:` narrow, to the code the topic governs, so a session loads only what it touches; split a rule that grows past about 150 lines.

```markdown
---
paths:
  - "model/string_path.py"
  - "blender/section.py"
---

# The string path

What an agent must do and never do here, short and imperative:
- **Constraint in bold.** One line saying what, and the number if there is one.
- ...

## Why and sources
The reasoning behind each constraint, and where each value comes from: a citation (author, title,
publisher, year, page; or the URL and the date it was read), "design" (with the reason), or
"estimate", following [sources.md](sources.md). Link evidence docs rather than copying them.
Settled on: the date, and the issue that settled it (#n).
```

## A guide skill

One per part (`model-guide`, `fem-guide`, `engine-guide`, `cabinet-guide`): how to use the part, for the owner's questions and for agents checking their work. Its `description` says what questions it answers, so it loads when they're asked.

```markdown
---
name: model-guide
description: How to open, view, render and read the reference piano in Blender: the Piano tab's views and sliders, the Measured report, the render and report options. Use when asked how to see, use or check the model.
---

# Using the reference piano

- **Open it:** the command, and what appears.
- **See it:** the views, what each shows, how to render one.
- **Read it:** the reports, what each figure means.
- Longer reference (every view, every option) goes in files beside SKILL.md, linked from here, read only when needed.
```
