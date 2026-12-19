---
paths:
  - ".claude/skills/issue-graph/**"
---

# The Issue Graph in this repository

The `issue-graph` skill opens the app in `issue-graph/` (its own rules in `issue-graph/.claude/rules/`) on this repository's issues, and carries out the changesets it exports. This rule holds what's this repository's own in that; the app's decisions are its own rules'. Its conventions are the workstreams' ([workstreams.md](workstreams.md)).

- **This repository's fetch options live in the skill,** never in the generic script: `--not-startable Draft --max-depth 3 --sort-field Priority --new-item-body` with the step template's headings ([new-item-body.md](../skills/issue-graph/new-item-body.md), kept in step with `.github/ISSUE_TEMPLATE/step.yml`).
- **A changeset is carried out through the issue helper,** not raw mutations, so its guards (three levels, the caps) hold; titles and bodies through `gh issue edit`, which the helper doesn't cover; `issue.py sync` after the last op. **An issue the app creates is a Draft:** it starts from the template's empty headings, so its spec is still to be written.
- **The server is reused only if it serves this checkout's file:** before starting `npm run serve`, the skill compares the `source.asOf` served at `127.0.0.1:5181/data/input.json` with the one just fetched, since every worktree has its own `.data/` (code review, #358: a bare 200 check would show another worktree's snapshot).
- **Questions in text are the app's report:** what's ready, the critical path and what a Draft holds up are answered from `issue-graph report` on a fresh fetch, quoted as it prints them; "what's blocking #n" from `issue.py show`.
- **No published page:** the graph is the local app only, never a claude.ai artifact.

## Why and sources
- **Named the Issue Graph** (the owner, 2026-12-18, #350): one name for the app, the skill, the rule and the data folder; it was the "dependency map".
- **The skill's choices** (the agent's calls, #358, 2026-12-19): Draft for a created issue, over the helper's default Backlog (the spec is empty); the helper over raw mutations (its guards).
- **The switch-over** (#354, section 11; #363, 2026-12-19): the lanes page, `issue_graph.py`, its template and tests retired; the app's analysis was held to parity with it first (`issue-graph/tests/parity.test.ts`). The owner decided no more HTML artifacts for the graph, so the claude.ai "Issue Graph" artifact retired with the page. Its other decisions (the tree cards, the state chips and colours, the combobox) carried into the app's rules where they still hold.
