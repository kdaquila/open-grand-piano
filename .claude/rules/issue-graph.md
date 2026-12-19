---
paths:
  - ".claude/skills/issue/issue_graph.py"
  - ".claude/skills/issue/issue_graph_page.html"
  - ".claude/skills/issue-graph/**"
  - "tests/test_issue_graph.py"
---

# The Issue Graph

`issue_graph.py` analyses the issues' dependency graph and writes the page; `/issue-graph` says how to use both. Its conventions are the workstreams' ([workstreams.md](workstreams.md)).

- **Reuse the helper, never copy it.** Fetch with `issue.py`'s own issue selection (open and closed issues) and parse with `to_issue`; take nodes, derived parent statuses, the waiting test, chain order and `tree`'s flags from `issue.py`. A convention check the report adds goes after `tree`'s flags, which it prints unchanged.
- **The graph is issue-level:** the open issues are vertices; edges run from what must finish first to what waits (each open blocked-by link, each sub-issue to its parent, each of a parent's open blockers to each of its sub-issues). Ties break by issue number, so every output is the same each run.
- **One column per card:** a card's column is its depth in the node graph (links lifted from sub-issues to their parents, links in a cycle left out). No step axis is drawn; the leaf-level layout of the owner's design notes (a card spanning its leaves' steps) is not used.
- **The page draws the owner's tree-card design:** workstreams as swimlanes; a parent as a tree card, its sub-issues one unordered level (each level carries `ordered`, false today, so ordered levels and a second level can come later); a thick arrow from a card's header for the whole card, a thin one from a row for one sub-issue, a tick on the edge of a closed card for an arrow to something inside it.
- **Five states,** computed in `issue_graph.py` (`state`), not in the page: done (closed), draft, in progress (In progress, In review), waiting (it or its parent has an open blocker), else ready (a parent: if one of its open sub-issues is). Drawn as: waiting plain, ready a solid accent border, in progress a dashed accent border, Draft dotted and muted, done filled with ink; a parent's sub-issue squares as solid fills by state.
- **Stalled Drafts fold:** a Draft sub-issue holding up exactly what its Draft parent does is listed with the parent, not on its own line.
- **The page is one file:** the data inlined as JSON (every `<` escaped), plain HTML, CSS and JavaScript with no build step; the only outside load is one Google Font (Schibsted Grotesk, with a system fallback). Values from the data are set as text, never markup. Read-only: changes go through `/issue`.
- **The panel floats only on wide windows:** from 900px wide it floats at the bottom right; narrower, it starts minimised, floating as a title bar that names the selection, and opened it docks in the page below the board (scrolled into view), so it never covers the board. Its section headings count what each lists (`section_counts` in `issue_graph.py`: workstreams and issues, links, cycles, issues, Drafts, checks), never the report's lines.
- **Hovering a card lights every arrow drawn to it,** its hidden sub-issues' (ticked) arrows as well as its own.
- **A bad snapshot fails in one line:** a `--from` file that can't be read, isn't JSON, lacks a snapshot's keys or holds an issue `to_issue` can't read raises `Failed` (`issue_graph.py: ...`, exit 1), never a traceback.
- **The gate stays offline:** `tests/test_issue_graph.py` runs on a fixture through the fake GitHub; nothing in `piano check` reaches GitHub.

## Why and sources
- **Named the Issue Graph** (the owner, 2026-12-18, #350): one name for the artifact, the page, the skill, the rule, the code, the tests and the output folder; it was the "dependency map", its page "Workstreams and dependencies".
- **Reuse over a lighter query** (the agent's call, 2026-12-18): the helper's functions read its nested issue shape, so reusing its query keeps the report's checks equal to `tree`'s by construction, with no refactor of `issue.py`.
- **The tree-card design, the five states and the hover tooltips** follow the owner's design notes and UI ideas ("Dependency graph of trees", 2026-12-18, the owner's own documents, not in the repository): a dependency graph whose nodes are small trees, shown as cards in workstream lanes with order but no dates.
- **One column per card** (the owner, 2026-12-18): each lane and each card's tree reads more easily without a step axis; the leaf-level layout was weighed and not taken.
- **Draft as a fifth state** (the owner, 2026-12-18): a Draft can't be built even with no blockers, and the stalled-Draft analysis depends on seeing it.
- **One Google Font** (the owner, 2026-12-18), relaxing #316's "nothing remote"; the artifact's content policy allows fonts.googleapis.com.
- **Folding stalled Drafts** (the agent's call, 2026-12-18): on the live issues the unfolded list ran to about 190 lines, each Draft remesh sub-issue repeating its parent's; folded, 26.
- **Docking the panel below 900px** (the agent's call, 2026-12-18, #343): at about 800px the floating panel covered half the board; docked, the board is never covered. Minimised, it still floats as a title bar so a selection's details stay in reach (code review: docked while minimised, a phone's selection showed nowhere in sight). Only starting minimised, or capping its size, were weighed: both still cover the board once it's opened.
- Settled on: 2026-12-18, #316; the panel, its counts, hovering and bad snapshots, #343.
