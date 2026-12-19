---
name: issue-graph
description: "Open the Issue Graph, the issues' dependency graph as a local web app (issue-graph/), and carry out a changeset exported from it. Fetches this repository's issues read-only with the user's gh, serves the app on localhost and gives the link. Also answers in text from the same fetch. Use when asked to 'open the issue graph', 'show the issues as a graph', 'show the workstreams' or 'the roadmap', refresh it, 'apply this changeset', or 'what's the dependency order', 'what can be built now', 'what's the critical path', 'what is a Draft holding up'."
argument-hint: "[open | apply <changeset>]"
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

To refresh, fetch again (step 2) and reload the page.

## Read the page

- **The graph** runs left to right, from what must finish first to what waits. It opens with the top-level issues as cards (a workstream, or a lone issue); a parent's ▸ opens it into a box of its sub-issues, ▾ closes it. Expand all, Collapse all and Reset View are in the bar; what's open is remembered in the browser, per repository.
- **Cards:** the issue's number, its state chip (Ready, In progress, Waiting, Done, or a Draft under its own name), its title and, on a parent, a bar of its leaves' states and how many sub-issues it holds.
- **Links:** an arrow is a blocked-by link, drawn between what's visible: a link to a sub-issue inside a closed box is drawn to the box, and several links between the same two cards merge into one with a count. A **dashed** arrow crosses parents (its two issues sit under different parents). Hover an arrow for who blocks whom.
- **Click a card** to trace it: what it waits on outlined in the accent, what waits on it in ink, the rest faded; waits it inherits through its parents count. The panel then shows its fields, "Under: #W › #E", blockers, what it blocks, the waits it inherits, its sub-issues and its GitHub link. Escape clears it.
- **Search** by number or title; picking a match opens its boxes and selects it. **Highlight** lights Ready, the Longest chain, or the Drafts holding work up. **Done** shows closed issues too.
- **Filters**, in the row under the bar, come from the input itself: Under (a parent's subtree), Type, Status (grouped open, active, closed), each single- and multi-select field (Priority, Component, …), labels and assignees. Picks are or-ed within a filter and and-ed across them; what they don't keep is hidden, a parent holding a match stays (quieter), and a closed box says "n match". They're remembered per repository; Clear filters or Reset View drops them.
- **The panel**, with nothing selected, lists what's ready, in flight, the longest chain, the Drafts holding work up, cycles and the checks, each issue a chip that jumps to it. It floats at the right on a wide window and sits below the graph under 900px.
- **The header** says when the snapshot was taken, warning past a day; Open file…, Paste… or a file dropped on the page loads another input. Producing an input from another tracker: [producing-input.md](../../../issue-graph/docs/producing-input.md).

## Edit and export

- **Select a card** and edit in the panel: the title (Edit, then Enter), the body (Markdown, with a Preview), the parent (Change parent, or Move to the top level) and the blockers (× to remove, the picker to add). Or **drag a link** on the graph: from the small dot on a card's right edge (it shows on hover) to the card it blocks; a link to itself, one already there or one that would make a cycle is refused, saying why. **New item…** in the bar makes a new issue (`new:1`, …) under the selection, its body from this repository's spec template. Status and fields aren't editable.
- **Edits are pending, not written:** the graph and the analysis show them at once ("Edited" and "New" chips, added links dotted blue with a +, removed ones faint; a closed box says "n edited" when issues under it carry edits). Undo and Redo (Ctrl+Z) step back; **Changes (n)** lists each, with its own undo, the errors that block export (a cycle, a link to an issue's own parent, past three levels, an empty title) and the warnings that don't. They're kept in the browser per repository and survive a reload.
- **Export:** Copy changeset (or Download) in the Changes tab, then paste it into a session here and ask to apply it (below). Once it's applied and the graph refetched, **Clear exported edits**; **Discard all…** drops everything.

## Apply a changeset

Follow [applying-changesets.md](../../../issue-graph/docs/applying-changesets.md): validate it, fetch each touched issue and flag what changed since, show the plan and diffs, and **write nothing before the owner's go-ahead**; then apply in its order, stop at the first failure, and refetch. In this repository, carry each op out with the [issue helper](../issue/SKILL.md), whose guards keep the three levels and GitHub's caps ([workstreams.md](../../rules/workstreams.md)), rather than raw mutations:

| Op                      | Command, from the repository's root (`issue.py` is `uv run python .claude/skills/issue/issue.py`) |
| ----------------------- | ------------------------------------------------------------------------------------------------- |
| `create`                | `issue.py create --title T --body-file F --status Draft` (the item's spec is still to be written) |
| `setTitle`              | `gh issue edit <n> --title T`                                                                     |
| `setBody`               | `gh issue edit <n> --body-file F`                                                                 |
| `setParent` to a parent | `issue.py sub <parent> --add <n> --move`                                                          |
| `setParent` to null     | `issue.py sub <old parent> --remove <n>`                                                          |
| `addBlocker`            | `issue.py block <n> --by <blocker>`                                                               |
| `removeBlocker`         | `issue.py unblock <n> --by <blocker>`                                                             |

A `new:n` names the issue its `create` made. After the last op, `issue.py sync` (the parents' statuses follow their sub-issues), then fetch again.

## Answer a question in text

Fetch (steps 1 to 3 of _Open the graph_), then, from `issue-graph/`:

```
npm run --silent issue-graph -- report .data/input.json                 # every section
npm run --silent issue-graph -- report --only ready .data/input.json    # one: states, ready, critical, stalled, cycles, checks
```

Each section is `#n [Status] title` lines under its heading, `(under #W › #E)` saying where an issue sits, so quote them: what's ready and in flight (by Priority), the critical path, the Drafts holding work up (most first), cycles and the checks. What each means: [analysis.md](../../../issue-graph/.claude/rules/analysis.md). "What's blocking #n" is `issue.py show <n>`.
