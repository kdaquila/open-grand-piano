---
paths:
  - ".claude/**"
  - "engine/.claude/**"
  - "cabinet/.claude/**"
  - "**/CLAUDE.md"
  - ".github/ISSUE_TEMPLATE/**"
---

# Writing rules and skills

Rules and skills are the repository's documentation: people work with it through Claude, so knowledge lives where Claude loads it, and only there. Nothing else repeats a rule's or a skill's content; a README or a `CLAUDE.md` points to them.

- **Rules are for building:** decisions and constraints, loaded when files matching their `paths:` are touched.
- **Skills are for using and doing:** how to open, view, render, run and read a part (one guide skill per part), and the workflow's steps (`/plan-step`, `/wrap-up`, `/issue`, `/coordinate`), loaded when a request matches their `description`.
- **Evidence stays a doc:** research notes (`docs/research/`), requirement matrices (`docs/fem-felt-requirements.md`) and other records of what was read or measured are cited by a rule like any source; they aren't restated in it.

## Where they go
- Rules live in the `.claude/rules/` of their part: the root's for the model, Blender, the FEM study and every session; `engine/.claude/rules/` and `cabinet/.claude/rules/` for those parts, with `paths:` relative to that part's folder.
- Skills live in the root `.claude/skills/<name>/SKILL.md`, all parts' together, with any reference files beside it. A plugin's skill lives in its plugin; what this repository adds to it is the plugin's project note (Issue Graph's: `.claude/issue-graph/project.md`, [issue-graph.md](issue-graph.md)).
- **A skill's frontmatter is `name` (its folder's) and a double-quoted `description`** (and `argument-hint`, if any), each on one line: `description: "..."`, with any quote inside it single (`'like this'`). Unquoted, a ` #` starts a YAML comment and cuts the description there, and a `: ` breaks the YAML, which can leave the skill without its description.
- **Desktop worktree sessions take their skills from the main checkout,** not the worktree (their `CLAUDE.md` and rules do come from the worktree). A new or changed skill reaches new sessions only once it's merged and the owner's main checkout is pulled (`git pull --ff-only` there); a skill edited on a branch can't be tried by name in its own worktree.
- `uv run piano check` fails if a link in a rule, a skill or a `CLAUDE.md` doesn't resolve, if a `paths:` glob matches no file (each glob on its own), if a rule other than `constitution.md`, `workflow.md` and `sources.md` has no `paths:`, or if a skill's frontmatter breaks the rule above.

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
description: "How to open, view, render and read the reference piano in Blender: the Piano tab's views and sliders, the Measured report, the render and report options. Use when asked how to see, use or check the model."
---

# Using the reference piano

- **Open it:** the command, and what appears.
- **See it:** the views, what each shows, how to render one.
- **Read it:** the reports, what each figure means.
- Longer reference (every view, every option) goes in files beside SKILL.md, linked from here, read only when needed.
```

## Why and sources
- **Quoted frontmatter and the main checkout** (#391, 2026-12-19): `coordinate`'s and `wrap-up`'s descriptions were listed cut at " #", and `issue-graph` was missing from fresh sessions because the owner's main checkout was 68 commits behind `main`, from before the skill existed. Claude Code's docs say a desktop worktree session loads skills from the main checkout's root while `CLAUDE.md` and `.claude/rules/` load from the worktree (https://code.claude.com/docs/en/worktrees, read 2026-12-19), which is what this repository's sessions show. The skill listing cuts a description at 1,536 characters (https://code.claude.com/docs/en/skills, read 2026-12-19); `piano check` holds descriptions to it.
