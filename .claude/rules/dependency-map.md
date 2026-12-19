---
paths:
  - ".claude/skills/issue/deps.py"
  - ".claude/skills/issue/deps_page.html"
  - ".claude/skills/dependency-map/**"
  - "tests/test_deps.py"
---

# The dependency map

`deps.py` analyses the issues' dependency graph and writes the page; `/dependency-map` says how to use both. Its conventions are the workstreams' ([workstreams.md](workstreams.md)).

- **Reuse the helper, never copy it.** Fetch with `issue.py`'s own issue selection (open and closed issues) and parse with `to_issue`; take nodes, derived parent statuses, the waiting test, chain order and `tree`'s flags from `issue.py`. A convention check the report adds goes after `tree`'s flags, which it prints unchanged.
- **The graph is issue-level:** the open issues are vertices; edges run from what must finish first to what waits (each open blocked-by link, each sub-issue to its parent, each of a parent's open blockers to each of its sub-issues). Ties break by issue number, so every output is the same each run.
- **One column per card:** a card's column is its depth in the node graph (links lifted from sub-issues to their parents, links in a cycle left out). No step axis is drawn; the leaf-level layout of the owner's design notes (a card spanning its leaves' steps) is not used.
- **The page draws the owner's tree-card design:** workstreams as swimlanes; a parent as a tree card, its sub-issues one unordered level (each level carries `ordered`, false today, so ordered levels and a second level can come later); a thick arrow from a card's header for the whole card, a thin one from a row for one sub-issue, a tick on the edge of a closed card for an arrow to something inside it.
- **Five states,** computed in `deps.py` (`state`), not in the page: done (closed), draft, in progress (In progress, In review), waiting (it or its parent has an open blocker), else ready (a parent: if one of its open sub-issues is). Drawn as: waiting plain, ready a solid accent border, in progress a dashed accent border, Draft dotted and muted, done filled with ink; a parent's sub-issue squares as solid fills by state.
- **Stalled Drafts fold:** a Draft sub-issue holding up exactly what its Draft parent does is listed with the parent, not on its own line.
- **The page is one file:** the data inlined as JSON (every `<` escaped), plain HTML, CSS and JavaScript with no build step; the only outside load is one Google Font (Schibsted Grotesk, with a system fallback). Values from the data are set as text, never markup. Read-only: changes go through `/issue`.
- **The panel floats only on wide windows:** from 900px wide it floats at the bottom right; narrower, it starts minimised, floating as a title bar that names the selection, and opened it docks in the page below the board (scrolled into view), so it never covers the board. Its section headings count what each lists (`section_counts` in `deps.py`: workstreams and issues, links, cycles, issues, Drafts, checks), never the report's lines.
- **Hovering a card lights every arrow drawn to it,** its hidden sub-issues' (ticked) arrows as well as its own.
- **A bad snapshot fails in one line:** a `--from` file that can't be read, isn't JSON, lacks a snapshot's keys or holds an issue `to_issue` can't read raises `Failed` (`deps.py: ...`, exit 1), never a traceback.
- **The view's controls are always shown:** a row with the search, Expand all and Reset View (the whole view, the fields included), then four autocomplete fields in this order: Highlight, Workstream, Status and Component. One hand-written combobox function, `combo()`, used four times, no library. It follows the ARIA combobox pattern (an input with `role="combobox"`, a `role="listbox"` popup, `aria-activedescendant`); arrows, Enter, Escape (closing the list only, never the board's selection too) and Backspace in an empty field (removing the last pick); each option with its count. 16px inputs, 44px fields and options, the popup above the board and the panel. The saved view keeps `ws`, `st` and `co` as arrays of strings and `hl` as before, under `deps-view-1`.
- **Every field is one line, 44px high, at every width:** the label, the first pick as a chip (cut off with an ellipsis, never narrower than about 76px), a "+n" badge for the rest, and the input (at least 44px). The badge is a button named and titled "n more selected: …" that opens the list. The open list puts the picks first, ticked, a click unpicking one, in the order they had when it opened, so nothing moves while picking.
- **Highlight is single-select:** it offers Nothing, Ready, Longest chain and Stalled Drafts (round marks); a pick replaces the last, emptying it means Nothing (whose chip has no ×), and `V.hl` keeps its values. While a selected card or lane overrides it, its chip is drawn dashed and muted, "· paused", its tooltip saying why and how to bring it back.
- **No "Show closed": closed issues show by their status.** The Status field offers every status from `issue.py`'s `STATUSES` (passed in the page's data), so its list doesn't change with the data. Empty, it shows open issues only, closed nodes still as faded chips at the start of their lane. A closed sub-issue's row (and its chip in the panel's sub-issues) shows when its status is picked, or while it's selected, so a jump to it lands on it without changing the filters. A viewer's stored `V.closed` is dropped.
- **The gate stays offline:** `tests/test_deps.py` runs on a fixture through the fake GitHub; nothing in `piano check` reaches GitHub.

## Why and sources
- **Reuse over a lighter query** (the agent's call, 2026-12-18): the helper's functions read its nested issue shape, so reusing its query keeps the report's checks equal to `tree`'s by construction, with no refactor of `issue.py`.
- **The tree-card design, the five states and the hover tooltips** follow the owner's design notes and UI ideas ("Dependency graph of trees", 2026-12-18, the owner's own documents, not in the repository): a dependency graph whose nodes are small trees, shown as cards in workstream lanes with order but no dates.
- **One column per card** (the owner, 2026-12-18): each lane and each card's tree reads more easily without a step axis; the leaf-level layout was weighed and not taken.
- **Draft as a fifth state** (the owner, 2026-12-18): a Draft can't be built even with no blockers, and the stalled-Draft analysis depends on seeing it.
- **One Google Font** (the owner, 2026-12-18), relaxing #316's "nothing remote"; the artifact's content policy allows fonts.googleapis.com.
- **Folding stalled Drafts** (the agent's call, 2026-12-18): on the live issues the unfolded list ran to about 190 lines, each Draft remesh sub-issue repeating its parent's; folded, 26.
- **Docking the panel below 900px** (the agent's call, 2026-12-18, #343): at about 800px the floating panel covered half the board; docked, the board is never covered. Minimised, it still floats as a title bar so a selection's details stay in reach (code review: docked while minimised, a phone's selection showed nowhere in sight). Only starting minimised, or capping its size, were weighed: both still cover the board once it's opened.
- **Hand-written filters, no library** (the owner, 2026-12-18): the rows of toggle buttons behind a "Filters" disclosure were awkward (ten workstreams); MUI and Tom Select were weighed and not taken, to keep the page one file with no outside load but its font, in its own look.
- **Highlight as a field, Reset View, and statuses in place of "Show closed"** (the owner, 2026-12-18): one bar of the same fields; closed issues reached by their status rather than a separate switch.
- **One-line fields with a "+n" badge** (the owner, 2026-12-18): the fields never grow; the picks are all shown in the open list. Picks first in the order they had when the list opened (the agent's call): reordering on every pick would move options under the pointer.
- **A paused highlight shows on its chip** (the agent's call, 2026-12-18), rather than emptying the field while a selection overrides it, which would lose what comes back after Escape.
- **A jump to a closed sub-issue shows it while it's selected** (the agent's call, 2026-12-18), rather than adding its status to the Status field, which would fade every open card.
- Settled on: 2026-12-18, #316; the panel, its counts, hovering and bad snapshots, #343; the view's controls, #346.
