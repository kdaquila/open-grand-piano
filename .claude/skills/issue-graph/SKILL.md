---
name: issue-graph
description: Analyse the issues' dependency graph and show it as an interactive page, the owner's private claude.ai artifact "Issue Graph". Answers "what's the dependency order", "what can be built now", "what's blocking X", "what's the critical path", "what is a Draft holding up", "show the workstreams" or "the roadmap", and checks the workstream conventions. Use when asked any of these, or to publish or refresh the page.
argument-hint: [--only lanes|cross|cycles|ready|critical|stalled|checks]
---

# The Issue Graph

The issues' order and dependencies, not their dates: the workstreams' chains ([workstreams.md](../../rules/workstreams.md)), read from GitHub by `issue_graph.py`, which sits beside the [issue helper](../issue/SKILL.md) and uses its derived parent statuses and waiting test; the lanes still group by the old Workstream field, which the helper no longer reads, until the live issues move to three levels. It's read-only; change issues with `/issue`.

## Answer a question from the text

```
uv run python .claude/skills/issue/issue_graph.py                    # every section
uv run python .claude/skills/issue/issue_graph.py --only ready       # one: lanes, cross, cycles, ready, critical, stalled, checks
```

Each section is plain `#n [Status] title` lines under its heading ("None" when empty), so quote them:
- **Lanes:** each workstream's nodes in chain order, each with its column (depth in the graph), blockers, and for a parent its open/total sub-issues; then the workstream's closed nodes.
- **Cross-workstream links:** `#a (A) blocks #b (B)`; a sub-issue counts in its parent's workstream.
- **Cycles:** issues that wait on each other; none expected.
- **Ready:** open lone nodes and sub-issues in Backlog or Todo that aren't waiting (neither they nor their parent has an open blocker), by workstream, in the order `issue.py list` takes them; then those in flight (In progress, In review).
- **Critical path:** the longest chain of waiting, in issues; a parent with open sub-issues counts 0 (its sub-issues count).
- **Stalled at a Draft:** each Draft with non-Draft work waiting downstream of it, most held up first; a Draft parent's Draft sub-issues that hold up the same are folded into its line.
- **Convention checks:** the lanes' flags (an issue neither a node nor a sub-issue, a parent with no Workstream, a sub-issue with a Workstream or sub-issues, a cycle), then more: a node with two predecessors or successors in its own workstream, a parent's open/closed state against its sub-issues', a stored status that isn't the derived one (`issue.py sync` fixes it), the 50-link cap. Warnings only.

"What's blocking #n" is in `issue.py show <n>` (its blockers and what it waits on); the lanes and the critical path give the wider picture.

## Publish the page

The page is the owner's private artifact titled exactly **"Issue Graph"**; no slug is kept, so every worktree finds the same one. A script can't publish; the session does it with the claude-artifacts tools:

1. Take one snapshot and make the report and the page from it:
   ```
   uv run python .claude/skills/issue/issue_graph.py --save artifacts/issue-graph/snapshot.json
   uv run python .claude/skills/issue/issue_graph.py --from artifacts/issue-graph/snapshot.json --page
   ```
   The page is written to `artifacts/issue-graph/index.html` (git-ignored): one self-contained file, the data inlined. A snapshot that can't be read fails with one `issue_graph.py: ...` line saying why.
2. Find the artifact: `list_artifacts` with `query` "Issue Graph", taking the one of the owner's ("mine") whose title is exactly that.
3. Found: `list_files` it, then `publish_files` the page `as` `index.html` with its slug and version as `base_version` (and `shared_live` if its read mode isn't `owner`). None: `publish_files` it as a new artifact, private, titled "Issue Graph", icon "map".
4. Give the owner the link. Without the artifacts tools, stop at the local file and say where it is.

## Read the page

- **Lanes:** one row per workstream, its name pinned at the left (with its open and done counts); its closed nodes as faded chips first, then its cards left to right in dependency order, one column per card (its depth in the graph), with no step axis. Arrows run from what must finish first to what waits; links across workstreams are darker.
- **Cards:** a lone node shows its number, title and a state chip, with the GitHub status beside it where it differs ("Ready · Backlog"). A parent (any issue with sub-issues, tagged "Parent") is a stacked card with a row of squares, one per sub-issue, coloured by its state, and its open/total count; "Show sub-issues" opens it into a tree (its closed ones only when their status is picked in the Status field, or while one is selected), "Expand all" opens every one. A thick arrow from a card's header means the whole card; a thin one from a row just that sub-issue; a tick on a card's edge means the arrow goes to a sub-issue inside it, still closed.
- **States:** each a coloured chip with its name: Ready (the accent), In progress (slate blue), Waiting (ochre), Draft (stone grey), Done (ink); sub-issue rows show the colour as a square (hover for the word), the panel's `#n` chips are filled with it. There's no legend; the note under the filter bar explains the arrows and ticks. Outlines mean the trace (accent upstream, ink downstream) or a cycle (red).
- **Click a card** to trace it: what it waits on in the accent, what waits on it in ink, the rest faded; the panel shows its fields, blockers, what it blocks, its sub-issues, "Why can't this start?" (the unfinished issues upstream and which of them can be worked now) and its GitHub link. **Click a lane's name** for its handoffs: "Can't start until" and "Waiting on us". Escape clears both.
- **The bar:** the search by number or title, Expand all and Reset View (which resets the whole view), then four fields: **Highlight, Workstream, Status and Component.** In each, type to narrow the list, pick with a click or the arrow keys and Enter; Escape closes the list. Each option gives its count. A field stays one line: its first pick as a chip (× removes it), then "+n" for the rest; click the field or the badge to see every pick, listed first and ticked (click one to unpick it). Backspace in an empty field removes the last pick.
  - **Highlight** takes one pick, which replaces the last: Nothing, Ready, Longest chain or Stalled Drafts (and what they hold up). While a card or lane is selected, the selection's trace wins and the chip says "paused"; Escape brings the highlight back.
  - **Workstream, Status and Component** take several, or-ed within a field; the fields and the search are and-ed. A Workstream pick hides the other lanes; the others fade the cards that don't match.
  - **Status** offers every status, the closed ones (Done, Not planned, Duplicate) included. Empty, it shows open issues only, with each lane's closed nodes as faded chips at its start; picking a closed status also shows the closed sub-issues with that status in an opened tree.
- **Hover** an arrow for who waits on whom; hover a card or row to light its arrows (a closed card's include those of the sub-issues inside it).
- **Panel:** with nothing selected, the ready-now and in-flight issues, then each section of the text report, its heading counting what it lists, its issue numbers as chips that jump to the card; it collapses to its title. It floats at the bottom right on a window 900px wide or more; narrower, it starts as a title bar naming what's selected, and opening it puts it below the board. The header gives the counts and when the snapshot was taken. The view (filters, highlight, opened cards, selection) is remembered in the viewer's browser only.

Its code: `.claude/skills/issue/issue_graph.py` (fetch, analyses, report, page writer) and `issue_graph_page.html` (the page's template, plain HTML, CSS and JavaScript). Its tests are `tests/test_issue_graph.py`, run by `uv run piano check`; the gate never reaches GitHub.
