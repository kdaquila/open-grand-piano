---
name: issue
description: Read or set a GitHub issue's status (Draft, Backlog, Todo, In progress, In review, Done, Not planned, Duplicate), its issue fields (Priority, Component, Workstream, Start date, Target date), its parent and sub-issues, and its blocked-by links; list a parent's or a workstream's issues, print the workstreams' chains (tree), derive parents' status (sync), or create an issue with its spec, type, parent or workstream, status and fields. Use whenever an issue's status, fields, parent or blockers change, or a new issue is filed.
argument-hint: list [--status S] [--parent N | --workstream W] [--ready] | tree | show <n> | status <n> "<Status>" | set <n> ... | start <n> | sync | sub <p> --add a,b | block <n> --by <m> | create ...
---

# The issue helper

Statuses, fields, parents and blockers live on the issue itself (native issue statuses, issue fields, sub-issues and blocked-by links); [the issues](https://github.com/kdaquila/open-grand-piano/issues) alone track the work, grouped and ordered as workstreams ([workstreams.md](../../rules/workstreams.md)). Never reach for labels, milestones or a GitHub project instead. Run from anywhere in the repository:

```
uv run python .claude/skills/issue/issue.py list --status Todo --ready     # Todo issues not waiting, in the order to take them
uv run python .claude/skills/issue/issue.py list --parent 320              # a parent's open sub-issues
uv run python .claude/skills/issue/issue.py list --workstream "CAD parts"  # a workstream's nodes and their sub-issues
uv run python .claude/skills/issue/issue.py tree                           # every chain, then what breaks the conventions
uv run python .claude/skills/issue/issue.py show 36
uv run python .claude/skills/issue/issue.py start 36                       # In progress; Start date today if empty; its parent In progress
uv run python .claude/skills/issue/issue.py status 36 "In review"
uv run python .claude/skills/issue/issue.py status 40 Duplicate --of 39
uv run python .claude/skills/issue/issue.py set 36 --priority High --component Model,Repo --target 2026-12-20
uv run python .claude/skills/issue/issue.py set 36 --workstream Geometry   # a node's; refused on a sub-issue
uv run python .claude/skills/issue/issue.py set 36 --target none            # clears a field
uv run python .claude/skills/issue/issue.py sync                           # every parent's status from its sub-issues
uv run python .claude/skills/issue/issue.py sub 320 --add 36,37            # sub-issues of 320 (--move takes them from another parent)
uv run python .claude/skills/issue/issue.py sub 320 --remove 37
uv run python .claude/skills/issue/issue.py block 62 --by 61                # 62 can't be built until 61 is
uv run python .claude/skills/issue/issue.py unblock 62 --by 61
uv run python .claude/skills/issue/issue.py report 320 --body-file report.md
uv run python .claude/skills/issue/issue.py create --title "..." --body-file spec.md \
    --workstream Geometry --status Backlog --priority Medium --component Model
uv run python .claude/skills/issue/issue.py create --title "..." --body-file spec.md --parent 320 --component Model
```

- Every command prints the issue as it stands afterwards (`list`, `tree` and `sync` print their own); check it says what you meant.
- `create` takes exactly one of `--workstream` (a node) and `--parent` (a sub-issue, which takes the parent's Workstream; the parent becomes an Epic), the type (Task, Feature or Bug; Task by default; Epic for a node meant to be a parent), the status (Backlog by default; Draft if it's wanted but still hazy, its spec's open questions saying what's unknown) and fields. It checks every name first, then makes the issue, sets its status and fields, adds it to its parent, and prints it. Write the body in the template's sections (Goal, Approach, Acceptance checks, Open questions, Out of scope; `.github/ISSUE_TEMPLATE/step.yml`), and follow [sources.md](../../rules/sources.md): issues are public. A node that waits on another gets `block` right after.
- Component is multi-select: give every part the issue touches. Workstream is the goal its chain works toward. Priority is High, Medium or Low.
- `list` marks an issue that waits (its own or its parent's open blocker: "waiting: #p blocked by #m"); `--ready` leaves those out. A parent's status in `list`, `tree` and `show` is derived from its sub-issues; `sync` stores it, closing a finished parent.
- `sub --add` refuses a second level (a parent that's a sub-issue, a child with sub-issues), a child with another parent unless `--move`, and more than 100 sub-issues; it clears the child's Workstream. `block` refuses past 50 links in either direction, and leaves links already there alone; a link means the issue needs the other's code or result, or comes after it in its chain.
- Closing as Done is the PR's job (`Closes #n`); a parent closes through `sync` when its last sub-issue closes. Set **Not planned** only for won't-do, with a comment saying why (work that's wanted but hazy or parked stays open as Draft) (`gh issue comment <n> --body ...`).
- `report` puts a file into a parent issue's body as its batch-run block (between `<!-- batch-run -->` markers), replacing the last run's and keeping the rest: `/coordinate`'s report.
- An assignee or title change is plain `gh issue edit`.

Its tests are `tests/test_issue_helper.py`, run by `uv run piano check`.

**The one-off migration** from milestones (#315 plans it, #317 applies it and then deletes it): `migrate.py plan` writes `migration-plan.json` and prints it as Markdown; `describe <file>` reprints an edited plan; `snapshot --out <file>` saves the open issues and milestones; `apply <file> --dry-run` lists every write with a count per step, and `apply <file>` makes them, paced under GitHub's hourly limit (about two hours), skipping what's done, so a rerun after a failure finishes the job. Its tests are `tests/test_issue_migrate.py`.
