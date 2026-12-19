---
paths:
  - ".claude/issue-graph/**"
  - ".claude/settings.json"
---

# The Issue Graph in this repository

Issue Graph, the issues' graph as a local web app, lives in its own repository, [kdaquila/issue-graph](https://github.com/kdaquila/issue-graph), with its own rules and gate, and this repository uses it as a Claude Code plugin: its skill, `/issue-graph:issue-graph`, opens the app on this repository's issues and carries out the changesets it exports. This rule holds what's this repository's own in that; the app's decisions are that repository's rules.

- **Enabled and pinned in `.claude/settings.json`:** the `issue-graph` marketplace at `ref` `v0.1.0`, and `issue-graph@issue-graph` enabled. Moving to a new release is changing `ref`, in a PR of its own. Claude Code doesn't load a plugin a project enables until it's installed, so each person installs it once, at user scope (`claude plugin marketplace add "kdaquila/issue-graph#v0.1.0"` if the marketplace isn't known yet, then `claude plugin install issue-graph@issue-graph`): a project-scope install is recorded for one folder, so every worktree would need its own.
- **This repository's conventions are the plugin's project note,** `.claude/issue-graph/project.md`, which its skill reads first: the fetch options (`--not-startable Draft --max-depth 3 --sort-field Priority --new-item-body` with the step template's headings, [new-item-body.md](../issue-graph/new-item-body.md), kept in step with `.github/ISSUE_TEMPLATE/step.yml`), and how a changeset's ops map to the issue helper. Never in the plugin.
- **A changeset is carried out through the issue helper,** not raw mutations, so its guards (three levels, the caps, [workstreams.md](workstreams.md)) hold; titles and bodies through `gh issue edit`, which the helper doesn't cover; `issue.py sync` after the last op. **An issue the app creates is a Draft:** it starts from the template's empty headings, so its spec is still to be written.
- **The snapshot is `.issue-graph/input.json`** at the checkout's root, a folder that ignores itself; each worktree has its own, and the skill reuses a running server only if it serves this checkout's file.
- **No published page:** the graph is the local app only, never a claude.ai artifact.

## Why and sources
- **Named the Issue Graph** (the owner, 2026-12-18, #350): one name for the app, the skill, the rule and the data folder; it was the "dependency map".
- **Its own repository, public, MIT, used as a plugin pinned to a git tag** (the owner, 2026-12-19, #365), because the app is wanted beyond this repository: agents planning the steps inside one issue as a live graph (#397). The history moved with it (`git subtree split`). Claude Code's plugin docs, read 2026-12-19: project settings' `extraKnownMarketplaces` (a GitHub source pinned by `ref`) and `enabledPlugins` (code.claude.com/docs/en/settings-reference), a project-enabled plugin loading only once installed (code.claude.com/docs/en/plugins/loading).
- **A note over a local skill** (the agent's call in batch mode, #365, 2026-12-19): a second skill answering "open the issue graph" would compete with the plugin's; a note at a path the plugin's skill knows needs no discovery. A section of `/issue`'s skill was the other road: it would load for every issue question, and the plugin couldn't find it.
- **The skill's choices** (the agent's calls, #358, 2026-12-19): Draft for a created issue, over the helper's default Backlog (the spec is empty); the helper over raw mutations (its guards).
- **The switch-over** (#354, section 11; #363, 2026-12-19): the lanes page, `issue_graph.py`, its template and tests retired; the app's analysis was held to parity with it first (its `tests/parity.test.ts`). The owner decided no more HTML artifacts for the graph, so the claude.ai "Issue Graph" artifact retired with the page.
