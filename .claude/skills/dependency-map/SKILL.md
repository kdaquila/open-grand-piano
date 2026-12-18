---
name: dependency-map
description: Analyse the issues' dependency graph and show it as an interactive page, the owner's private claude.ai artifact "Workstreams and dependencies". Answers "what's the dependency order", "what can be built now", "what's blocking X", "what's the critical path", "what is a Draft holding up", "show the workstreams" or "the roadmap", and checks the workstream conventions. Use when asked any of these, or to publish or refresh the page.
argument-hint: [--only lanes|cross|cycles|ready|critical|stalled|checks]
---

# The dependency map

The issues' order and dependencies, not their dates: the workstreams' chains ([workstreams.md](../../rules/workstreams.md)), read from GitHub by `deps.py`, which sits beside the [issue helper](../issue/SKILL.md) and uses its nodes, derived parent statuses, waiting test and convention flags. It's read-only; change issues with `/issue`.

## Answer a question from the text

```
uv run python .claude/skills/issue/deps.py                    # every section
uv run python .claude/skills/issue/deps.py --only ready       # one: lanes, cross, cycles, ready, critical, stalled, checks
```

Each section is plain `#n [Status] title` lines under its heading ("None" when empty), so quote them:
- **Lanes:** each workstream's nodes in chain order, each with its column (depth in the graph), blockers, and for a parent (Epic) its open/total sub-issues; then the workstream's closed nodes.
- **Cross-workstream links:** `#a (A) blocks #b (B)`; a sub-issue counts in its parent's workstream.
- **Cycles:** issues that wait on each other; none expected.
- **Ready:** open lone nodes and sub-issues in Backlog or Todo that aren't waiting (neither they nor their parent has an open blocker), by workstream, in the order `issue.py list` takes them; then those in flight (In progress, In review).
- **Critical path:** the longest chain of waiting, in issues; a parent with open sub-issues counts 0 (its sub-issues count).
- **Stalled at a Draft:** each Draft with non-Draft work waiting downstream of it, most held up first; a Draft parent's Draft sub-issues that hold up the same are folded into its line.
- **Convention checks:** `issue.py tree`'s flags, then more: a node with two predecessors or successors in its own workstream, a parent that isn't an Epic or an Epic with no sub-issues, a parent's open/closed state against its sub-issues', a stored status that isn't the derived one (`issue.py sync` fixes it), the 50-link cap. Warnings only.

"What's blocking #n" is in `issue.py show <n>` (its blockers and what it waits on); the lanes and the critical path give the wider picture.

## Publish the page

The page is the owner's private artifact titled exactly **"Workstreams and dependencies"**; no slug is kept, so every worktree finds the same one. A script can't publish; the session does it with the claude-artifacts tools:

1. Take one snapshot and make the report and the page from it:
   ```
   uv run python .claude/skills/issue/deps.py --save artifacts/dependency-map/snapshot.json
   uv run python .claude/skills/issue/deps.py --from artifacts/dependency-map/snapshot.json --page
   ```
   The page is written to `artifacts/dependency-map/index.html` (git-ignored): one self-contained file, the data inlined.
2. Find the artifact: `list_artifacts` with `query` "Workstreams and dependencies", taking the one of the owner's ("mine") whose title is exactly that.
3. Found: `list_files` it, then `publish_files` the page `as` `index.html` with its slug and version as `base_version` (and `shared_live` if its read mode isn't `owner`). None: `publish_files` it as a new artifact, private, titled "Workstreams and dependencies", icon "map".
4. Give the owner the link. Without the artifacts tools, stop at the local file and say where it is.

## Read the page

- **Lanes:** one row per workstream, its nodes left to right by column, coloured by status; links in the chain as arrows, links across workstreams in the accent colour. A parent is a stacked card marked Epic with its open/total sub-issues; click it to show its sub-issues (closed ones only with "show closed"). Closed nodes are faded.
- **Highlights:** the ready set, the critical path, stalled Drafts and what they hold up; cycles always in red.
- **Filters:** Workstream, status and Component, and a search by number or title; remembered in the viewer's browser only.
- **Panel:** each analysis as the text report's lines, each linking to its node; a selected node's fields, blockers and what it blocks, with its GitHub link; when the snapshot was taken.

Its code: `.claude/skills/issue/deps.py` (fetch, analyses, report, page writer) and `deps_page.html` (the page's template, plain HTML, CSS and JavaScript). Its tests are `tests/test_deps.py`, run by `uv run piano check`; the gate never reaches GitHub.
