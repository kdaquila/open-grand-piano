---
paths:
  - ".claude/skills/issue/**"
  - ".claude/skills/coordinate/**"
  - ".claude/skills/plan-step/**"
  - ".claude/skills/wrap-up/**"
  - ".claude/skills/issue-graph/**"
  - "tests/test_issue_helper.py"
  - "tests/test_issue_graph.py"
  - "tests/issue_fake.py"
  - ".github/ISSUE_TEMPLATE/**"
---

# Workstreams: how the issues are grouped and ordered

The issues are organised as **workstreams: chains of nodes linked by blocked-by.** There are no milestones and no project board. The helper (`/issue`) reads and keeps all of it.

- **A node** is an open issue with a Workstream. It's a **parent** if it has sub-issues, else a **lone node**. Either is typed Task, Feature or Bug, whichever fits (a parent is usually a Feature); the type never says which it is. Lone nodes are preferred: wrap issues under a parent only when they're strongly related, like a themed group of parallel parts.
- **One level only.** A parent's sub-issues have none of their own, and a parent is never a sub-issue. GitHub allows eight levels; we keep to one.
- **A chain:** each node is normally blocked by the one before it in its workstream, and sometimes by a node in another (a cross-workstream link). Sub-issues are unordered (parallel) unless they have links of their own. A link means "the order we'll do them in" as well as "needs the other's result"; the two look the same.
- **Link at the level that's true:** if a whole node waits, link the node; if one sub-issue needs another issue's result, link that sub-issue. Existing issue-to-issue links stay.
- **Workstream is set on nodes only;** a sub-issue takes its parent's (`set --workstream` refuses a sub-issue, and `sub --add` clears the child's). **Component** stays multi-select: every part an issue touches, whatever its workstream.
- **The workstreams** (the field's options, in its order): Repo, CAD parts, Geometry, Motion, Cabinet look, Cabinet build, Hearing, String physics, Engine sound, Engine platforms. Each names a goal, not a part of the repository. Split one when its work diverges; add an option in Settings → Planning first.
- **Waiting:** an issue waits while it, or its parent, has an open blocker. `list` marks it ("waiting: #p blocked by #m"), `list --ready` and `/plan-step`'s first Todo leave it out, and an upstream issue blocks the head of a chain, not each issue in it.
- **A parent is never built itself;** its sub-issues are, and no PR closes it. Its status is derived from theirs, and `issue.py sync` stores it (run by `/plan-step` and `/coordinate`; `list`, `tree` and `show` derive it as they read):
  - all sub-issues closed: **Done** if any is Done, else **Not planned** (this closes the parent);
  - any started (In progress, In review) or already closed: **In progress**;
  - nothing started: **Draft** if any open one is Draft, else **Backlog**; a parent the owner set to **Todo** stays Todo until a sub-issue starts.
  - `start` on a sub-issue sets its parent In progress at once.
- **The caps:** at most **50** blocked-by and 50 blocking links per issue (`block` refuses past them) and **100** sub-issues per parent (`sub --add` and `create --parent` refuse). Chains keep real counts at one or two.
- **`issue.py tree`** prints each chain and flags what breaks these conventions: an open issue that's neither a node nor a sub-issue, a parent with no Workstream, a sub-issue with a Workstream or sub-issues, a cycle. Keep it clean. `/issue-graph` (`issue_graph.py`) adds the graph's analyses (ready, critical path, stalled Drafts), more checks and an interactive page, reusing the helper's functions rather than its own.
- **A batch run reports into its parent's body**, between `<!-- batch-run -->` markers (`issue.py report <parent>`).
- **The Workstream field and the issue types are account-wide:** they're defined on the owner's GitHub account (Settings → Planning) and apply to all their repositories. The `gh` token can't read or change them there (only through the repository), so the owner edits them by hand.

## Why and sources
- **Milestones retired** (the owner, 2026-12-17): a milestone can't be linked to another and must be kept up by hand as the plan changes; parent issues and blocked-by links carry grouping and order natively, simply enough for a script to analyse (#316). A milestone's real value is a summary for readers outside the work, which nobody here needs; revisit if outside readers come.
- **Workstreams are goals** (the owner, 2026-12-18), replacing the first plan of mirroring the components: the Model component alone held three goals (the CAD parts, the geometry's checks, the mechanism in motion), and the engine and cabinet two each.
- **Epic retired** (the owner, 2026-12-18): parents were typed Epic, but the helper finds parents by their sub-issues (and nodes by their Workstream), so the type was redundant state that could drift, with two of `issue_graph.py`'s checks there only to catch the drift. A parent keeps whatever type fits; the Epic-typed parents are retyped Feature (#344), and the owner deletes the type in Settings → Planning.
- **GitHub's limits, read 2026-12-17:**
  - Sub-issues: up to 100 per parent and eight levels, one parent each, within the same owner's repositories (docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/adding-sub-issues; docs.github.com/en/rest/issues/sub-issues).
  - Blocked-by links: "up to 50 issues for each relationship type" in GitHub's changelog for issue dependencies; the docs give no number, and this repository met a refusal near 100, so the helper holds to the stricter 50.
  - Issue types and issue fields on personal accounts, defined at the account level (up to 25 of each): github.blog/changelog/2026-11-11-issue-types-and-fields-are-available-for-personal-accounts; docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/managing-issue-fields.
  - Native statuses are in public preview: github.blog/changelog/2026-11-23-issue-statuses-and-repository-boards-are-in-public-preview. Each status carries its open or closed state (Done closes as completed), so `sync` closes a parent by setting its status.
- Settled on: 2026-12-17 and 2026-12-18, #315 and #344.
