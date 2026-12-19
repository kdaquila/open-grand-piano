---
name: issue-graph
description: Open the Issue Graph, the issues' dependency graph as a local web app (issue-graph/), and carry out a changeset exported from it. Fetches this repository's issues read-only with the user's gh, serves the app on localhost and gives the link. Use when asked to "open the issue graph", "show the issues as a graph", refresh it, or "apply this changeset". Until the switch-over (#363), also answers "what's the dependency order", "what can be built now", "what's blocking X", "what's the critical path", "what is a Draft holding up", "show the workstreams" or "the roadmap", and publishes the old lanes page, through lanes-page.md.
argument-hint: [open | apply <changeset>]
---

# The Issue Graph

A local web app in [issue-graph/](../../../issue-graph/CLAUDE.md) that reads the issues from a file and shows their graph; edits made in it come back as a changeset for you to carry out. The app knows nothing of GitHub: the fetch script (`issue-graph/recipes/github/`) reads the issues with the user's own `gh` login, read-only. Run everything below from `issue-graph/`.

## Open the graph

1. **Install, once** (if `issue-graph/node_modules` is missing): `npm ci`. It needs Node 24.15 or later.
2. **Fetch** this repository's issues into `.data/input.json` (git-ignored), with this repository's conventions:
    ```
    npm run --silent fetch:github -- --not-startable Draft --max-depth 3 --sort-field Priority --new-item-body ../.claude/skills/issue-graph/new-item-body.md
    ```
    About 15 s for 300 issues; progress goes to stderr. It prints counts only (issues open and closed, statuses, fields, people), never titles or bodies, and writes the file only if it's valid. Quote its summary. A failure is one line (`gh` not signed in, a status or field that doesn't exist); say it and stop.
3. **Validate:** `npm run --silent issue-graph -- validate .data/input.json` prints one line, the items and statuses counted.
4. **Serve:** a server already up is reused only if it serves _this_ checkout's file (each worktree has its own `.data/`, and a server reads the one it was started from). Compare the `asOf` it serves with the one just written:
    ```
    node -e "fetch('http://127.0.0.1:5181/data/input.json').then(r=>r.json()).then(d=>console.log(d.source.asOf===require('./.data/input.json').source.asOf?'same':'other')).catch(()=>console.log('none'))"
    ```
    `same`: reuse it, since the page reads the file on every load. `other` or `none`: start `npm run serve` in the background (it builds, then serves on 127.0.0.1:5181) and wait for its output's `Local:` line, which gives the port: if 5181 is taken, by another checkout's server or anything else, Vite moves to the next free one.
5. **Give the link:** `http://127.0.0.1:<port>/`, 5181 unless step 4 said otherwise. A reload after a new fetch shows the new snapshot. The server runs until it's stopped.

To refresh, fetch again (step 2) and reload the page. Producing an input from another tracker: [producing-input.md](../../../issue-graph/docs/producing-input.md).

## Apply a changeset

Follow [applying-changesets.md](../../../issue-graph/docs/applying-changesets.md): validate it, fetch each touched issue and flag what changed since, show the plan and diffs, and **write nothing before the owner's go-ahead**; then apply in its order, stop at the first failure, and refetch. In this repository, carry each op out with the [issue helper](../issue/SKILL.md), whose guards keep the three levels and GitHub's caps ([workstreams.md](../../rules/workstreams.md)), rather than raw mutations:

| Op                       | Command, from the repository's root (`issue.py` is `uv run python .claude/skills/issue/issue.py`) |
| ------------------------ | ------------------------------------------------------------------------------------------------- |
| `create`                 | `issue.py create --title T --body-file F --status Draft` (the item's spec is still to be written)  |
| `setTitle`               | `gh issue edit <n> --title T`                                                                     |
| `setBody`                | `gh issue edit <n> --body-file F`                                                                 |
| `setParent` to a parent  | `issue.py sub <parent> --add <n> --move`                                                          |
| `setParent` to null      | `issue.py sub <old parent> --remove <n>`                                                          |
| `addBlocker`             | `issue.py block <n> --by <blocker>`                                                               |
| `removeBlocker`          | `issue.py unblock <n> --by <blocker>`                                                             |

A `new:n` names the issue its `create` made. After the last op, `issue.py sync` (the parents' statuses follow their sub-issues), then fetch again.

## Until the switch-over (#363)

The lanes page and the text report (`issue_graph.py`) still answer the questions about order, readiness, the critical path and stalled Drafts, and publish the claude.ai "Issue Graph" artifact: [lanes-page.md](lanes-page.md). #363 retires them, and this section with them.
