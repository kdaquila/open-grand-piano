---
name: issue
description: "Read or set a GitHub issue's status (Draft, Backlog, Todo, In progress, In review, Done, Not planned, Duplicate), its issue fields (Priority, Start date, Target date), its components (the parts of the project it touches, as labels), its parent and sub-issues (three levels: workstream, epic, issue), and its blocked-by links; list a parent's issues or everything under a workstream or epic, print the outline of workstreams, epics and issues (tree), derive parents' status (sync), or create an issue with its spec, type, parent, status, fields and components. Use whenever an issue's status, fields, components, parent or blockers change, or a new issue is filed."
argument-hint: "list [--status S] [--parent N | --under N] [--ready] | tree | show <n> | status <n> '<Status>' | set <n> ... | start <n> | sync | sub <p> --add a,b | block <n> --by <m> | create ..."
---

# The issue helper

Statuses, fields, parents and blockers live on the issue itself (native issue statuses, issue fields, sub-issues and blocked-by links); [the issues](https://github.com/kdaquila/open-grand-piano/issues) alone track the work, grouped in three levels of sub-issues (workstream, epic, issue) and ordered by blocked-by links ([workstreams.md](../../rules/workstreams.md)). Never reach for labels, milestones or a GitHub project instead, with one exception: an issue's **components** are labels, set through the helper (below). Run from anywhere in the repository:

```
uv run python .claude/skills/issue/issue.py list --status Todo --ready     # Todo issues not waiting, in the order to take them
uv run python .claude/skills/issue/issue.py list --parent 320              # a parent's open sub-issues
uv run python .claude/skills/issue/issue.py list --under 320               # every open issue beneath it, at any depth
uv run python .claude/skills/issue/issue.py tree                           # the outline, then what breaks the conventions
uv run python .claude/skills/issue/issue.py show 36                        # with where it sits: "Under: #W > #E"
uv run python .claude/skills/issue/issue.py start 36                       # In progress; Start date today if empty; open ancestors In progress
uv run python .claude/skills/issue/issue.py status 36 "In review"
uv run python .claude/skills/issue/issue.py status 40 Duplicate --of 39
uv run python .claude/skills/issue/issue.py set 36 --priority High --component piano-geometry,housekeeping --target 2026-12-20
uv run python .claude/skills/issue/issue.py set 36 --target none            # clears a field (`--component none` clears the components)
uv run python .claude/skills/issue/issue.py set 36 --type Feature          # the issue type: Task, Feature or Bug
uv run python .claude/skills/issue/issue.py sync                           # every parent's status from its sub-issues, deepest first
uv run python .claude/skills/issue/issue.py sub 320 --add 36,37            # sub-issues of 320 (--move takes them from another parent)
uv run python .claude/skills/issue/issue.py sub 320 --remove 37
uv run python .claude/skills/issue/issue.py block 62 --by 61                # 62 can't be built until 61 is
uv run python .claude/skills/issue/issue.py unblock 62 --by 61
uv run python .claude/skills/issue/issue.py report 320 --body-file report.md
uv run python .claude/skills/issue/issue.py create --title "..." --body-file spec.md --parent 320 \
    --status Backlog --priority Medium --component piano-geometry
uv run python .claude/skills/issue/issue.py create --title "..." --body-file spec.md --type Feature   # a new workstream (level 1)
```

- Every command prints the issue as it stands afterwards (`list`, `tree` and `sync` print their own); check it says what you meant.
- `create` takes `--parent` (the workstream or epic it goes under; the parent's type is left alone; refused under a level-3 issue), or none for a level-1 issue (a new workstream, or a lone issue), the type (Task, Feature or Bug; Task by default; a parent is any issue with sub-issues, usually a Feature), the status (Backlog by default; Draft if it's wanted but still hazy, its spec's open questions saying what's unknown) and fields. It checks every name first, then makes the issue, sets its status and fields, adds it to its parent, and prints it. Write the body in the template's sections (Goal, Approach, Acceptance checks, Open questions, Out of scope; `.github/ISSUE_TEMPLATE/step.yml`), and follow [sources.md](../../rules/sources.md): issues are public. Place it with care: *Placing a new issue*, below.
- `--component` takes one or more of six labels, comma-separated: give every part the issue touches. `set --component` replaces the ones it had, and the helper leaves every other label alone.
  - `piano-geometry`: the reference piano: its parts, dimensions, mechanism, CAD and renders.
  - `acoustic-simulation`: the slow, high-accuracy finite-element study of how the piano makes its sound.
  - `virtual-instrument`: the real-time, playable sound engine.
  - `piano-furniture`: furniture for a digital piano, PC and speakers.
  - `hearing-test`: the app that measures what a listener can hear.
  - `housekeeping`: workflow, tooling and general work not about the piano itself.
- Priority is High, Medium or Low. An issue's workstream is its level-1 ancestor, the goal it works toward.
- `list` marks an issue that waits (its own, its parent's or its grandparent's open blocker: "waiting: #p blocked by #m"); `--ready` leaves those out. A parent's status in `list`, `tree` and `show` is derived from its sub-issues; `sync` stores it, deepest first, closing a finished parent and reopening a closed one that has an open sub-issue; `sync <n>` does n and the parents beneath it.
- `sub --add` refuses anything that would pass three levels (the parent's level plus the child's own height), a child that's the parent's ancestor, a child with another parent unless `--move`, and more than 100 sub-issues. `block` refuses a link between an issue and its own ancestor or descendant, and past 50 links in either direction, and leaves links already there alone; a link means the issue needs the other's code or result, or comes after it. Links across workstreams and epics are fine.
- Closing as Done is the PR's job (`Closes #n`); a parent closes through `sync` when its last sub-issue closes. Set **Not planned** only for won't-do, with a comment saying why (work that's wanted but hazy or parked stays open as Draft) (`gh issue comment <n> --body ...`).
- `report` puts a file into a parent issue's body as its batch-run block (between `<!-- batch-run -->` markers), replacing the last run's and keeping the rest: `/coordinate`'s report.
- An assignee or title change is plain `gh issue edit`.

- There's no Workstream field: a workstream is a level-1 issue with sub-issues (today's ten are #379–#388), so an issue joins one with `sub --add` or `create --parent`. The retired field was deleted on 2026-12-19.

## Placing a new issue

A parent alone doesn't place an issue: with no links it reads as ready now, and shows as a first step in the issue graph. Take the time to work out where it belongs, before `create` or right after:

1. **Look at its neighbours,** open and closed: the issue it came from, the parent's other sub-issues (`show <p>` lists the closed ones too, `list --under <p>` the open ones with what they wait on), and a search by its subject across parents (`gh issue list --state all --search "..."`). See which are done, in progress or waiting. If one already covers it, add to that one instead.
2. **What does it need?** Each issue whose code, result or decision it builds on is a blocker: `block <new> --by <m>`. Link a finished one too when it's the step this one directly follows, such as the issue a follow-up came from: it holds nothing up and keeps the order readable.
3. **What needs it?** If a waiting issue should come after it, link that one: `block <that> --by <new>`. If one in progress would be changed by it, tell that session or the owner now, rather than link work that has already started.
4. **Is the parent still right?** An open sub-issue keeps its parent open, and with it everything that waits on the parent. If the parent's goal is met without this issue, put it under the workstream or epic whose goal it serves.
5. **Say where it sits** when reporting it: its parent, what it waits on, what waits on it, or "nothing, it can start now". Having no links is fine when it's a conclusion, not an omission.

Which links are allowed, and at which level: [workstreams.md](../../rules/workstreams.md).

The helper's tests are `tests/test_issue_helper.py`, run by `uv run piano check`.
