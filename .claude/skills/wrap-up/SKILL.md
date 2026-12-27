---
name: wrap-up
description: "Finish an issue's work inside its PR, the constitution's wrap-up. Puts the step's decisions into topic rules and guide skills, runs the gates and code review, opens the PR with `Closes #n`, comments on the issue with what was done and what's open, files follow-ups as new issues, and reports. Use when a step's work is built and checked."
argument-hint: "[issue number]"
---

# Wrap up a step

The constitution's *Wrap up*, for the issue on this branch (`<n>-slug`; or `$ARGUMENTS`). Everything lands in the PR or on the issue; nothing waits in the chat.

1. **Decisions into rules and skills.** Every decision this step settled or changed goes into the topic rule that holds it (or a new one), following [instructions.md](../../rules/instructions.md): constraints first, then *Why and sources* with the date and `#n`; how-to-use changes go into the part's guide skill. Check the issue's *Settled while planning* sections and the build's own decisions made it in.
2. **Gates, cheapest first,** for every part touched (see [workflow.md](../../rules/workflow.md)): `uv run piano check` (which also checks every rule's and skill's links and `paths:`) and `uv run piano render --selftest`; the FEM study's, engine's and cabinet's own gates if touched. **Run `uv run piano overlaps` too** if the build adds or reshapes a part that moves or sits close to one that does, changes a shared dimension that shifts other parts, fits parts into each other, or hands geometry to an FEM study ([overlaps-joins.md](../../rules/overlaps-joins.md)); skip it otherwise. Then `/code-review` on the change if it changes code; fix what's real and rerun the gates.
3. **Commit and push** the `<n>-slug` branch; never push to `main`.
4. **Open the PR** against `main` (`gh pr create`). The body says `Closes #n`, then: what changed and why; a `## Decisions made during the build` section, one line per decision taken without the owner, each with the alternative not taken ("None" if none; in batch mode, every open question the session settled), so the owner's review is where they get overruled; the acceptance checks, each with how it was met; for a change to the model or its CAD parts, one line saying `piano overlaps` was run and what it found, or why it was skipped; what code review found and what changed; and *Also worth knowing*. Opening it moves the issue to In review: check with `uv run python .claude/skills/issue/issue.py show <n>`, and set it if it didn't (`status <n> "In review"`).
5. **Comment on the issue** (`gh issue comment <n> --body-file ...`): what was done (the PR), what's open, and the follow-ups filed. Short: the PR holds the detail.
6. **File follow-ups** as new issues, each with a full spec in the template's sections: `uv run python .claude/skills/issue/issue.py create --title ... --body-file ... --component ... --priority ...` (the components' names are in [`/issue`](../issue/SKILL.md)), in **Backlog** if the spec is complete or **Draft** if it's wanted but still hazy (its open questions say what's unknown), placed as [workstreams.md](../../rules/workstreams.md) says: `--parent <p>` under the workstream or epic it belongs to (an epic beside related issues), or no parent only for a new workstream or a lone level-1 issue; with its blockers, and what it blocks, worked out against the related issues done, in progress and waiting, starting with the issue being wrapped up (`/issue`'s *Placing a new issue*). Anything found wrong but out of scope goes here, not into this PR.
7. **Report** to the owner (in batch mode, the coordinator): the PR's link, what was settled and decided, the gates' results, code review's findings, the follow-ups filed, and an *Also worth knowing* section. Stop for the owner's review; never merge.

## Punt (batch mode): when there's no reasonable way forward

The last resort, for a spec so far off that building on it would mean guessing at what the owner wants, not choosing between reasonable options. (In interactive mode, ask the owner instead.) In place of steps 3–7:
1. **Open no PR.** Commit and push what's worth keeping on the `<n>-slug` branch, if anything, and say so.
2. **Comment on the issue:** what blocked it, what was tried, the questions that need answering (each with a recommendation), and the pushed branch's name, if any, so the session that rebuilds it reuses or deletes it.
3. **Move it back to Draft:** `uv run python .claude/skills/issue/issue.py status <n> Draft`.
4. **Tell the coordinator**, with the comment's link.
