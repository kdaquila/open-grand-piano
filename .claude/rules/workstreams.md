---
paths:
  - ".claude/skills/issue/**"
  - ".claude/skills/coordinate/**"
  - ".claude/skills/plan-step/**"
  - ".claude/skills/wrap-up/**"
  - "tests/test_issue_helper.py"
  - "tests/issue_fake.py"
  - ".github/ISSUE_TEMPLATE/**"
---

# Workstreams: how the issues are grouped and ordered

The issues are organised in **three levels of sub-issues, ordered by blocked-by links.** There are no milestones, no project board and no Workstream field. The helper (`/issue`) reads and keeps all of it.

- **The levels, named by depth:** a **workstream** is a level-1 issue with sub-issues; an **epic** is a level-2 issue with sub-issues; an **issue** is a leaf at any level, built by one PR. A level-1 issue with no sub-issues is a lone issue. The type (Task, Feature or Bug, whichever fits; a parent is usually a Feature) never says which it is: the depth and the sub-issues do.
- **Three levels at most.** GitHub allows eight; we keep to three. `sub --add` refuses a child whose own height would take it past level 3 under its new parent, and a child that's the parent's ancestor; `create --parent` refuses a parent at level 3. Prefer the shallowest shape that's true: an epic only for a themed group of strongly related issues, like parallel parts.
- **Workstreams are goals,** not parts of the repository. Each is an issue, so a new one is `create` with no parent, and splitting one is moving sub-issues (`sub --add --move`). **Components** say which parts of the project an issue touches, as many as apply, whatever its workstream.
- **Components are six labels of this repository,** the only labels we use: `piano-geometry`, `acoustic-simulation`, `virtual-instrument`, `piano-furniture`, `hearing-test`, `housekeeping` (what each covers: `/issue`). The helper sets and clears these six and no others. A new or renamed one changes `COMPONENTS` in `issue.py` and the label on GitHub together.
- **Blocked-by links may run between any two issues,** at any level and across parents (a crossing link is allowed: it orders the two, nothing more), **except between an issue and its own ancestor or descendant,** which never clears (`block` refuses it, `tree` flags it). A link means "the order we'll do them in" as well as "needs the other's result"; the two look the same. Siblings are unordered (parallel) unless they have links of their own.
- **Link at the level that's true:** if a whole epic waits, link the epic; if one issue needs another's result, link that issue. Don't repeat a link that a parent's link already implies.
- **Waiting:** an issue waits while it, its parent or its grandparent has an open blocker. `list` marks it ("waiting: #p blocked by #m"), `list --ready` and `/plan-step`'s first Todo leave it out, and an upstream issue blocks the head of a chain, not each issue in it.
- **A parent is never built itself,** at either level: its leaves are, and no PR closes it. Its status is derived from its sub-issues', and `issue.py sync` stores it, deepest first, so an epic's new status counts toward its workstream's in the same run (run by `/plan-step` and `/coordinate`; `list`, `tree` and `show` derive it as they read):
  - all sub-issues closed: **Done** if any is Done, else **Not planned** (this closes the parent, a workstream included);
  - any started (In progress, In review) or already Done: **In progress** (a sub-issue closed as Not planned or Duplicate is no progress, so it doesn't count);
  - nothing started: **Draft** if any open one is Draft, else **Backlog**; a parent the owner set to **Todo** stays Todo until a sub-issue starts;
  - a closed parent that gains an open sub-issue is reopened with its derived status.
  - `start` on an issue sets every open ancestor In progress at once.
- **The caps:** at most **50** blocked-by and 50 blocking links per issue (`block` refuses past them) and **100** sub-issues per parent (`sub --add` and `create --parent` refuse).
- **`issue.py tree`** prints the open issues as an outline (workstreams, their epics, their issues), siblings in link order, ties in the order to take them, and flags what breaks these conventions: an issue past level 3, an open issue under a closed parent, a link between an issue and its own ancestor or descendant, a cycle. Keep it clean. `list --under <n>` lists everything beneath an issue; `show` says where an issue sits ("Under: #W > #E").
- **A batch run reports into its parent's body**, between `<!-- batch-run -->` markers (`issue.py report <parent>`).
- **The issue types are account-wide:** they're defined on the owner's GitHub account (Settings → Planning) and apply to all their repositories. The `gh` token can't read or change them there (only through the repository), so the owner edits them by hand.
- **Today's workstreams** are the ten level-1 issues #379–#388, one per option of the retired Workstream field (its values recorded in a comment on #364; the owner deleted the field on 2026-12-19). Each title states its goal as an outcome, and its body is a full spec (#399); the field's old option stays as a short name, for prose:
  - Repo, #379: the project's work is easy to follow: clear issues, rules and notices.
  - CAD parts, #380: every part is a build123d CAD solid, and the mesh path is retired.
  - Geometry, #381: the whole keyboard modelled note by note, every dimension checked.
  - Motion, #382: the mechanism moves true to life: touch, baked animation, live 3D piano.
  - Cabinet look, #383: the short grand renders convincingly in Blender, finishes and room too.
  - Cabinet build, #384: the short grand can be built: gear fitted, sound tested, cut list ready.
  - Hearing, #385: we know which model differences a listener can actually hear.
  - String physics, #386: an FEM ground truth for middle C, from one string to three on the board.
  - Engine sound, #387: the real-time engine is a finished instrument that sounds like a grand.
  - Engine platforms, #388: the engine installs and runs anywhere, and plugs into DAWs and AI tools.
- **A workstream's title states its goal,** an outcome sentence of about 70 characters at most so it reads on a card in a board or graph view, and its body is a step-template spec: Goal (the end state), Approach (its epics and issues, linked, in order), Acceptance checks (how we'll know it's done), Open questions, Out of scope (naming the workstreams it leaves to). When its sub-issues change its goal, update the spec.

## Why and sources
- **Only Done counts as progress** (#312, 2026-12-21, asked by the coordinating session): a parent whose only closed sub-issues were Not planned or Duplicate showed In progress (#321, #380 and #381), though nothing under it had been built; such a closing is a decision not to build, so the parent keeps the status its open sub-issues give it.
- **Three levels in place of the Workstream field** (the owner, 2026-12-19, #354): a workstream as an issue carries its own goal, status and links, and groups natively, where a field had to be copied onto each node and could drift; three levels hold today's shape (a goal, a themed group, an issue) with room for one more grouping. Blocked-by anywhere bar an issue's own line of descent, crossing links allowed, and workstreams closing as derived parents are #354's settled answers 9 and 10; the chain rule (one predecessor and successor per node in a workstream) is retired with it.
- **Milestones retired** (the owner, 2026-12-17): a milestone can't be linked to another and must be kept up by hand as the plan changes; parent issues and blocked-by links carry grouping and order natively, simply enough for a script to analyse (#316). A milestone's real value is a summary for readers outside the work, which nobody here needs; revisit if outside readers come.
- **Workstreams are goals** (the owner, 2026-12-18), replacing the first plan of mirroring the components: the Model component alone held three goals (the CAD parts, the geometry's checks, the mechanism in motion), and the engine and cabinet two each.
- **Components as labels, in place of the account-wide Component field** (the owner, 2026-12-27, #475): GitHub defines an issue field for the whole account, so Component was offered on every repository the owner has, though its options only meant something here; labels belong to one repository. The field's values are recorded in a comment on #475, and its options became Model → `piano-geometry`, FEM → `acoustic-simulation`, Engine → `virtual-instrument`, Cabinet → `piano-furniture`, Hearing → `hearing-test`, Repo → `housekeeping`. Priority and the dates mean the same everywhere, so they stay fields. Fields apply "across all repositories" (docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/managing-issue-fields-in-your-organization), and limiting one to a repository was only being tracked (github.com/orgs/community/discussions/189141), both read 2026-12-27.
- **Epic retired as a type** (the owner, 2026-12-18): parents were typed Epic, but the helper finds parents by their sub-issues, so the type was redundant state that could drift (#344). "Epic" now names a depth, never a type.
- **GitHub's limits, read 2026-12-17:**
  - Sub-issues: up to 100 per parent and eight levels, one parent each, within the same owner's repositories (docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/adding-sub-issues; docs.github.com/en/rest/issues/sub-issues).
  - Blocked-by links: "up to 50 issues for each relationship type" in GitHub's changelog for issue dependencies; the docs give no number, and this repository met a refusal near 100, so the helper holds to the stricter 50.
  - Issue types and issue fields on personal accounts, defined at the account level (up to 25 of each): github.blog/changelog/2026-11-11-issue-types-and-fields-are-available-for-personal-accounts; docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/managing-issue-fields.
  - Native statuses are in public preview: github.blog/changelog/2026-11-23-issue-statuses-and-repository-boards-are-in-public-preview. Each status carries its open or closed state (Done closes as completed), so `sync` closes a parent by setting its status; to reopen one it calls `reopenIssue` first, then sets the status, rather than rely on a status change alone to reopen.
- **Workstreams state their goals** (the owner, 2026-12-19, #399): the titles copied from the field read as labels for parts of the project; an outcome title and a full spec say what's being worked towards and when it's done. Titles stay near 70 characters to fit a card in a board or graph view.
- Settled on: 2026-12-17, 2026-12-18 and 2026-12-19, #315, #344 and #354 (built in #362; the live issues moved in #364).
