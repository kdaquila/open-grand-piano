---
name: coordinate
description: "Run a parent issue's sub-issues (or a given set of issues) unattended in batch mode, taking each buildable one to an open PR through child sessions, then report the PRs and their merge order. Use when asked to 'run the sub-issues of #n', 'build this parent (or epic) in batch', 'take these issues to PRs', 'work through #n', or to coordinate several issues at once. Merges nothing."
argument-hint: "<parent issue number> | <issue numbers>"
---

# Coordinate a parent's issues

The constitution's **batch mode**, from the coordinator's side: this session takes every buildable sub-issue of a parent (`$ARGUMENTS`; or the issues named) to an open PR, each built by a child session that asks the owner nothing, and ends with one report. It never builds an issue itself, never edits a spec and never merges. Merging, writing specs, interactive mode and cloud runners are out of scope. The helper is `/issue`'s (`uv run python .claude/skills/issue/issue.py`, *issue.py* below).

## 1. Pre-flight
- **Permission mode:** `get_session("self")` must report `auto`: a child can't start in a higher mode than its coordinator, and a child in `default` would stop at its first prompt. If it isn't, say so and stop.
- **Sync, then read the parent:** `issue.py sync`, then `issue.py list --under <p>` (every open issue beneath it, at any depth: a workstream's epics and their issues; with status, priority, and what each waits on), then each leaf whole: `gh issue view <n> --comments`. Only leaves are built; an epic among them is a parent, never a child session's issue. A parent that is itself waiting (its own or an ancestor's blocker open) is run only if the owner said so.
- **Buildable** = status Todo or Backlog, and every Open question is answered: by a *Settled while planning* line, or by its own recommendation (the child takes it, or says in its PR why not). Skip and list in the report: Draft issues, In progress or In review ones (someone has them), and issues with a question that has no recommendation. Never fix a spec to make it buildable; that's the owner's.

## 2. Order
- **Find what blocks what** from the specs: "Depends on #n", one issue needing another's code or result (a step building on a step), and an Out of scope line naming another issue's work.
- **Record it on the issues** as native links: `issue.py block <n> --by <m>` (`unblock` takes a wrong one off). A link means *needs the other's code or result*. Sharing files alone is an **overlap**, not a link: note it for the report and the merge order. Link at the level that's true ([workstreams.md](../../rules/workstreams.md)). Never between an issue and its own ancestor or descendant (`block` refuses it). No cycles; check with `issue.py tree` afterwards.
- **For each buildable issue, choose and say why:**
  - **Independent:** off `main`, started now.
  - **Stacked:** needs another issue's code (its **base**). Wait until the base's PR is open, then branch from the base's branch, with the PR based on it.
  - **Parallel:** needs only a decision its blocker's spec already settles. Off `main`, started now.
  - **Waiting:** its blocker is skipped or punted. Not started; listed in the report.

## 3. Launch
Each child is a Claude Desktop linked session on the owner's machine, which has Blender, the engine build and the FEM environment: `start_session` with `initiation: "user_asked"` (the owner asked for the run), `context: "fresh"`, `use_worktree: true`, `permission_mode: "auto"`, `wake_when_done: true`, `name: "issue-<n>"`, `title` the issue's, and the brief below as `prompt`. `source_branch` is `main` for independent and parallel children, the base's `<b>-slug` branch for a stacked one.
- **At most 3 children working at a time.** Start the next when one ends; highest Priority first, then the issue order.
- **Shared notes:** give the children a notes folder outside the repository, if the app gave this session one, for hand-overs between siblings.

### The child's brief
```
You were started by /coordinate, in BATCH mode (see the constitution's "Two modes"): ask the owner nothing. Build issue #<n>, "<title>".
1. `/plan-step <n>` (batch): settle its open questions with your best judgement and keep each one, with the alternative not taken, for the PR's *Decisions made during the build*.
2. Branch: rename your worktree's branch to exactly `<n>-<slug>` before the first push (`git branch -m <n>-<slug>`). <Off main: "First `git fetch`; if `origin/main` is ahead, `git merge --ff-only origin/main`." | Stacked: "You branch from #<b>'s `<b>-slug`; open your PR with `--base <b>-slug`. If #<b>'s branch moves, merge it in; never rebase or force-push.">
3. Build, cheapest check first; run your part's gates (workflow.md), then `/code-review`, fix what's real, rerun the gates.
4. `/wrap-up <n>`: PR against <main | <b>-slug>, body with `Closes #<n>` and `## Decisions made during the build`. Don't merge.
5. Punt only as the constitution says (no reasonable way forward): no PR, a comment on the issue, the issue back to Draft (wrap-up's punt path).
6. Report back in your last message: the PR's URL (or the punt comment's), the decisions, the gates' results, review findings, follow-ups filed.
Siblings building at the same time: <#m (`files`)...>. Stay off their files where you can; where you can't, say so in the PR.
```

## 4. Watch
When a child ends a turn (the app continues this session), check its result yourself; the child's report is a claim, not proof:
- **A PR:** `gh pr view <branch> --json number,url,baseRefName,headRefName,body,files`: the head is `<n>-slug`, the base is `main` (or the base's branch, for a stack), and the body says `Closes #<n>` and has *Decisions made during the build*. `issue.py show <n>` says In review (set it if not, and note it). Fix nothing in the child's PR; tell the child what's wrong.
- **A punt:** the issue is Draft with the punt comment. Its dependants become Waiting.
- **Neither** (stopped, failed, asked a question, stuck): **one nudge**, `SendMessage` to the child saying what's missing and that it must finish or punt. A second failure is a punt: the coordinator writes the comment (what the child did, its branch if pushed, the questions) and sets the issue to Draft.
- **Then:** `issue.py sync <p>`, and start what that unblocked (a stacked child once its base's PR is open), up to 3 working.
- **Overlaps:** compare the open PRs' changed files (`gh pr view <n> --json files`). Watch the shared files most: the root `README.md`, any `CLAUDE.md`, the constitution and the other always-loaded rules. Two PRs changing the same file aren't wrong; they set the merge order and go in the report.

## 5. Merging stacks (the rule the report states)
The repository deletes a branch when its PR merges, so GitHub retargets a stacked PR to `main` once its base merges. Merge a stack **base first, with a merge commit**: a squash would leave the child's branch holding the base's commits under other hashes, and it would need a rebase. Nobody merges until the owner says so. After merges, pull the owner's main checkout (`git pull --ff-only` there): new sessions take their skills from it ([instructions.md](../../rules/instructions.md)).

## 6. Report
When no child is working and none can start, run `issue.py sync <p>`, then report **in the chat** and in the parent issue's body, as its batch-run block (`issue.py report <p> --body-file report.md`, which replaces the last run's block and keeps the rest; for a list of issues with no parent, in the chat only):
```markdown
**Batch run, <YYYY-MM-DD>**
- PRs, in merge order: 1. #<pr> for #<n>, <title> (base main | stacked on #<pr>); 2. ...
- Overlaps: `<file>`: #<pr>, #<pr> (merge in the order above; the second resolves).
- Punted: #<n> (back to Draft): <link to the comment>.
- Waiting: #<n>, blocked by #<m> (punted | skipped).
- Skipped: #<n>: Draft | no recommendation for "<question>" | In progress elsewhere.
- Nothing merged. Stacks merge base first, with merge commits.
```
The body renders as Markdown, so keep each item a list line.
In the chat, add each PR's *Decisions made during the build* in one line each, nudges given, and an *Also worth knowing* section.
