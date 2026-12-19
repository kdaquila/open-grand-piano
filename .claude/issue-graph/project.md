# Issue Graph: this repository's note

The Issue Graph plugin's skill (`/issue-graph:issue-graph`, from [kdaquila/issue-graph](https://github.com/kdaquila/issue-graph)) reads this note before it fetches or applies anything; where this note speaks, it wins over the skill's defaults. The conventions behind it are the workstreams' (`.claude/rules/workstreams.md`), and the decisions are `.claude/rules/issue-graph.md`.

## Fetch options

```
--not-startable Draft --max-depth 3 --sort-field Priority --new-item-body .claude/issue-graph/new-item-body.md
```

`new-item-body.md`, beside this note, is the step template's headings (`.github/ISSUE_TEMPLATE/step.yml`), so an issue made in the app starts as a spec to fill in.

## Carrying out a changeset

Each op through the issue helper, whose guards keep the three levels and GitHub's caps, rather than raw mutations (`issue.py` is `uv run python .claude/skills/issue/issue.py`, from the repository's root):

| Op                      | Command                                                                                           |
| ----------------------- | ------------------------------------------------------------------------------------------------- |
| `create`                | `issue.py create --title T --body-file F --status Draft` (the item's spec is still to be written) |
| `setTitle`              | `gh issue edit <n> --title T`                                                                     |
| `setBody`               | `gh issue edit <n> --body-file F`                                                                 |
| `setParent` to a parent | `issue.py sub <parent> --add <n> --move`                                                          |
| `setParent` to null     | `issue.py sub <old parent> --remove <n>`                                                          |
| `addBlocker`            | `issue.py block <n> --by <blocker>`                                                               |
| `removeBlocker`         | `issue.py unblock <n> --by <blocker>`                                                             |

After the last op, `issue.py sync` (the parents' statuses follow their sub-issues), then fetch again.

## Questions in text

Answer from the skill's report on a fresh fetch, quoting its lines; "what's blocking #n" is `issue.py show <n>`.
