---
name: plan-step
description: Start work on an issue from the board, the first steps of the constitution's session life. Picks the issue (the one named, or the highest-priority Todo), sets it In progress, puts the work on its `<n>-slug` branch, and settles its open questions with the owner before anything is built. Use at the start of a session that builds a step.
argument-hint: "[issue number]"
---

# Plan a step

The constitution's *Find the task* and *Plan together*, for one issue. Don't build anything until step 5 is done.

1. **Find the issue.** If one was named (`$ARGUMENTS`), use it. Otherwise take the first Todo issue, as the helper orders them (Priority, High first; then the earliest Target date; then the lowest number):
   ```
   uv run python .claude/skills/issue/issue.py list --status Todo
   ```
   Tell the owner which issue and why, in one line; if there's no Todo issue, ask which to take.
2. **Read it whole:** `gh issue view <n> --comments`: the spec (Goal, Approach, Acceptance checks, Open questions, Out of scope), any *Settled while planning* sections (those decisions are final), its milestone, and what it depends on. Read the topic rules and guide skills for the code it touches, and any issue it links to.
3. **Mark it started:** `uv run python .claude/skills/issue/issue.py start <n>` (In progress; Start date today if empty). Set Component if it's missing or wrong (`set <n> --component ...`).
4. **Branch:** the work goes on `<n>-slug` (the number, then a few words of the title, lower case, hyphens), in a sibling worktree. If the worktree's branch has an app prefix or suffix, rename it before the first push: `git branch -m <n>-slug`.
5. **Settle the open questions with the owner,** one at a time, each with a recommendation and the alternatives, then any assumption found while reading the code. Raise a scope that won't fit one session now, and propose splitting it into issues. Don't decide design, physics or modelling questions yourself.
6. **Record what was settled** in the issue, so the PR's reviewer and a later session see it: append a `## Settled while planning (<date>)` section to the body (`gh issue view <n> --json body --jq .body > body.md`, edit, `gh issue edit <n> --body-file body.md`), one line per decision. Don't rewrite the rest of the spec, except to strike an open question that's now settled.
7. **Then work:** build, climbing the checks cheapest first. Finish with `/wrap-up`.
