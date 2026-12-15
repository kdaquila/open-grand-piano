---
name: issue
description: Read or set a GitHub issue's status (Draft, Backlog, Todo, In progress, In review, Done, Not planned, Duplicate), its issue fields (Priority, Component, Start date, Target date) and its blocked-by links, list a milestone's issues, or create an issue with its spec, type, milestone, status and fields. Use whenever an issue's status, fields or blockers change, or a new issue is filed.
argument-hint: list [--status S] [--milestone M] | show <n> | status <n> "<Status>" | set <n> --priority ... | start <n> | block <n> --by <m> | create ...
---

# The issue helper

Statuses and fields live on the issue itself (native issue statuses and issue fields); [the issues](https://github.com/kdaquila/open-grand-piano/issues) alone track the work. Never reach for labels or a GitHub project's fields instead. Run from anywhere in the repository:

```
uv run python .claude/skills/issue/issue.py list --status Todo             # open issues, in the order to take them
uv run python .claude/skills/issue/issue.py list --milestone "Model M4: fits and finish"   # a milestone's open issues
uv run python .claude/skills/issue/issue.py show 36
uv run python .claude/skills/issue/issue.py start 36                       # In progress; Start date today if empty
uv run python .claude/skills/issue/issue.py status 36 "In review"
uv run python .claude/skills/issue/issue.py status 40 Duplicate --of 39
uv run python .claude/skills/issue/issue.py set 36 --priority High --component Model,Repo --target 2026-12-20
uv run python .claude/skills/issue/issue.py set 36 --target none            # clears a field
uv run python .claude/skills/issue/issue.py block 62 --by 61                # 62 can't be built until 61 is
uv run python .claude/skills/issue/issue.py unblock 62 --by 61
uv run python .claude/skills/issue/issue.py report "Model M4: fits and finish" --body-file report.md
uv run python .claude/skills/issue/issue.py create --title "..." --body-file spec.md \
    --type Task --milestone "Model M2: ..." --status Backlog --priority Medium --component Model
```

- Every command prints the issue as it stands afterwards; check it says what you meant.
- `create` takes the issue's type (Task, Feature or Bug; Task by default), milestone (an open one, by title or number), status (Backlog by default; Draft if it's wanted but still hazy, its spec's open questions saying what's unknown) and fields. It checks every name first, then makes the issue and sets its status and fields, and prints the issue as made. Write the body in the template's sections (Goal, Approach, Acceptance checks, Open questions, Out of scope; `.github/ISSUE_TEMPLATE/step.yml`), and follow [sources.md](../../rules/sources.md): issues are public.
- Component is multi-select: give every part the issue touches. Priority is High, Medium or Low.
- Closing as Done is the PR's job (`Closes #n`); set **Not planned** only for won't-do, with a comment saying why (work that's wanted but hazy or parked stays open as Draft) (`gh issue comment <n> --body ...`).
- `show` and `list` give each issue's milestone and blockers (`list` shows only the open ones). `block` and `unblock` set native blocked-by links, leaving links already there alone; a link means the issue needs the other's code or result.
- `report` puts a file into a milestone's description as its batch-run block (between `<!-- batch-run -->` markers), replacing the last run's and keeping the rest: `/coordinate-milestone`'s report.
- A milestone, assignee or title change is plain `gh issue edit`.

Its tests are `tests/test_issue_helper.py`, run by `uv run piano check`.
