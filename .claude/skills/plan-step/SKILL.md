---
name: plan-step
description: "Start work on an issue, the first steps of the constitution's session life. Picks the issue (the one named, or the highest-priority Todo issue), sets it In progress, puts the work on its `<n>-slug` branch, and settles its open questions before anything is built: with the owner (interactive, the default), or by its own judgement in batch mode (a coordinator started the session). Use at the start of a session that builds a step."
argument-hint: "[issue number]"
---

# Plan a step

The constitution's *Find the task* and *Plan together*, for one issue. Don't build anything until step 5 is done. **Batch mode** (a coordinator started this session to run a parent's sub-issues unattended) asks the owner nothing: where a step below says to ask or tell the owner, it says so in the batch line.

1. **Find the issue.** First bring the parents' statuses up to date (`uv run python .claude/skills/issue/issue.py sync`). If one was named (`$ARGUMENTS`), use it. Otherwise take the first Todo issue that isn't waiting (its own, its parent's or its grandparent's blocker open), as the helper orders them (Priority, High first; then the earliest Target date; then the lowest number). A parent (a workstream or an epic, any issue with sub-issues) isn't built itself: take the first ready leaf beneath it, at any depth, instead (`issue.py list --under <p> --ready`, leaving out those with sub-issues).
   ```
   uv run python .claude/skills/issue/issue.py list --status Todo --ready
   ```
   Tell the owner which issue and why, in one line; if there's no Todo issue, ask which to take. *Batch:* the coordinator names the issue; if it's still Draft, tell the coordinator and stop.
2. **Read it whole:** `gh issue view <n> --comments`: the spec (Goal, Approach, Acceptance checks, Open questions, Out of scope), any *Settled while planning* sections (those decisions are final), where it sits, its epic and workstream (`issue.py show <n>`, "Under: #W > #E"), and what it depends on. Read the topic rules and guide skills for the code it touches, and any issue it links to.
3. **Mark it started:** `uv run python .claude/skills/issue/issue.py start <n>` (In progress; Start date today if empty). Set its components (labels) if they're missing or wrong (`set <n> --component ...`, the names in [`/issue`](../issue/SKILL.md)).
4. **Branch:** the work goes on `<n>-slug` (the number, then a few words of the title, lower case, hyphens), in a sibling worktree. If the worktree's branch has an app prefix or suffix, rename it before the first push: `git branch -m <n>-slug`.
5. **Settle the open questions with the owner,** one at a time, each with a recommendation and the alternatives, then any assumption found while reading the code. Raise a scope that won't fit one session now, and propose splitting it into issues. Don't decide design, physics or modelling questions yourself.
   *Batch:* settle each with your best judgement from the sources, the rules and the spec's goal instead, and keep a running list, one line each with the alternative not taken, for the PR's *Decisions made during the build*. If the spec is so far off there's no reasonable way forward, take `/wrap-up`'s punt path.
6. **Record what was settled** in the issue, so the PR's reviewer and a later session see it: append a `## Settled while planning (<date>)` section to the body (`gh issue view <n> --json body --jq .body > body.md`, edit, `gh issue edit <n> --body-file body.md`), one line per decision. Don't rewrite the rest of the spec, except to strike an open question that's now settled. *Batch:* skip this; the decisions go in the PR.
7. **Then work:** build, climbing the checks cheapest first. Finish with `/wrap-up`.
