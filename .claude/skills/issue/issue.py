"""Reads and sets an issue's status, issue fields, parent and blockers, and creates issues, through `gh api graphql`.

    uv run python .claude/skills/issue/issue.py list [--status Todo] [--parent N | --workstream W] [--ready]
    uv run python .claude/skills/issue/issue.py tree [--workstream W]
    uv run python .claude/skills/issue/issue.py show <n>
    uv run python .claude/skills/issue/issue.py status <n> "<Status>" [--of <m>]
    uv run python .claude/skills/issue/issue.py set <n> [--priority P] [--component A,B] [--workstream W]
        [--start D] [--target D] [--type T]
    uv run python .claude/skills/issue/issue.py start <n>
    uv run python .claude/skills/issue/issue.py sync [<n>]
    uv run python .claude/skills/issue/issue.py sub <parent> (--add a,b [--move] | --remove c)
    uv run python .claude/skills/issue/issue.py create --title T --body-file F (--parent N | --workstream W)
        [--type Task] [--status Backlog] [--priority P] [--component A,B] [--start D] [--target D]
    uv run python .claude/skills/issue/issue.py block <n> --by <m>[,<k>]     (and `unblock`, the same way)
    uv run python .claude/skills/issue/issue.py report <parent> --body-file F

The work is organised as workstreams (.claude/rules/workstreams.md): chains of nodes linked by
blocked-by. A node is an open issue with a Workstream; it's a parent if it has
sub-issues (whatever its type), and a sub-issue takes its parent's Workstream and waits while its parent is blocked.

`block` records that issue n can't be built until m is (a native blocked-by link); `unblock` removes
the link. `sub` adds or removes sub-issues. `sync` derives each parent's status from its sub-issues,
closing the finished ones. `tree` prints each workstream's chain and flags what breaks the
conventions. `report` puts the file's text into the parent issue's body as its "Batch run" block,
between markers, replacing the block an earlier run left there and keeping the rest.

Statuses: Draft, Backlog, Todo, In progress, In review, Done, Not planned, Duplicate (with --of, the
issue it duplicates). Dates are YYYY-MM-DD or `today`; `none` clears a field. `start` sets the issue
In progress and its Start date to today if it has none, and its parent In progress. Names match
case-insensitively.

Everything works on the issue itself (native statuses, issue fields, sub-issues and blocked-by links);
issues alone track the work. The repository is the one `gh` sees from here.
"""

import argparse
import datetime
import io
import json
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

# Runs one GraphQL query with its variables and returns the response's `data`.
Runner = Callable[[str, dict[str, Any]], dict[str, Any]]

DATE_FIELDS = {"start": "Start date", "target": "Target date"}
# GitHub's limits: sub-issues per parent (docs), and blocked-by or blocking links per issue in each
# direction (the changelog's 50; the stricter of the figures met, see the workstreams rule).
SUB_ISSUE_CAP = 100
BLOCK_CAP = 50
# The repository's issue statuses, in their order: the docstring's list, for readers that show them all.
STATUSES = ("Draft", "Backlog", "Todo", "In progress", "In review", "Done", "Not planned", "Duplicate")
STARTED = ("in progress", "in review")
NO_DATE = datetime.date(2000, 1, 1)  # field_inputs reads its date only for `today`; clearing a field never does


class Failed(Exception):
    """An expected failure, shown without a traceback."""


@dataclass(frozen=True)
class Field:
    id: str
    name: str
    kind: str  # "single", "multi" or "date"
    options: dict[str, str]  # option name (lower case) -> id


@dataclass(frozen=True)
class Repo:
    id: str
    owner: str
    name: str
    statuses: dict[str, tuple[str, str]]  # status name (lower case) -> (id, name)
    fields: dict[str, Field]  # field name (lower case) -> field
    types: dict[str, str]  # issue type name (lower case) -> id


def gh_runner(query: str, variables: dict[str, Any]) -> dict[str, Any]:
    """Runs a GraphQL query through `gh api graphql`, its variables passed as JSON on stdin."""
    payload = json.dumps({"query": query, "variables": variables})
    done = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if done.returncode != 0:
        raise Failed(f"gh api graphql failed: {done.stderr.strip() or done.stdout.strip()}")
    response: dict[str, Any] = json.loads(done.stdout)
    if response.get("errors"):
        raise Failed("GitHub said: " + "; ".join(e.get("message", str(e)) for e in response["errors"]))
    data: dict[str, Any] = response["data"]
    return data


def current_repo() -> tuple[str, str]:
    """The owner and name of the repository `gh` sees from the current folder."""
    done = subprocess.run(
        ["gh", "repo", "view", "--json", "owner,name"], capture_output=True, text=True, encoding="utf-8", check=False
    )
    if done.returncode != 0:
        raise Failed(f"gh repo view failed: {done.stderr.strip()}")
    repo = json.loads(done.stdout)
    return repo["owner"]["login"], repo["name"]


REPO_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    id
    planningStatuses(first: 50) { nodes { id name } }
    issueFields(first: 50) { nodes { __typename
      ... on IssueFieldSingleSelect { id name options { id name } }
      ... on IssueFieldMultiSelect { id name options { id name } }
      ... on IssueFieldDate { id name } } }
    issueTypes(first: 25) { nodes { id name } }
  }
}
"""

KINDS = {"IssueFieldSingleSelect": "single", "IssueFieldMultiSelect": "multi", "IssueFieldDate": "date"}


def load_repo(run: Runner, owner: str, name: str) -> Repo:
    """The repository's ids: its statuses, issue fields and their options, and issue types."""
    data = run(REPO_QUERY, {"owner": owner, "name": name})["repository"]
    fields: dict[str, Field] = {}
    for node in data["issueFields"]["nodes"]:
        kind = KINDS.get(node["__typename"])
        if kind is None:
            continue
        options = {o["name"].lower(): o["id"] for o in node.get("options", [])}
        fields[node["name"].lower()] = Field(node["id"], node["name"], kind, options)
    return Repo(
        id=data["id"],
        owner=owner,
        name=name,
        statuses={s["name"].lower(): (s["id"], s["name"]) for s in data["planningStatuses"]["nodes"]},
        fields=fields,
        types={t["name"].lower(): t["id"] for t in data["issueTypes"]["nodes"]},
    )


def pick(table: dict[str, Any], key: str, what: str) -> Any:
    """Looks a name up case-insensitively, failing with the names there are."""
    try:
        return table[key.strip().lower()]
    except KeyError:
        raise Failed(f"No {what} called {key!r}. There are: {', '.join(sorted(table))}.") from None


def parse_date(value: str, today: datetime.date) -> str | None:
    """A date as GitHub takes it: YYYY-MM-DD, `today`, or None for `none` (clear the field)."""
    if value.lower() == "none":
        return None
    if value.lower() == "today":
        return today.isoformat()
    try:
        return datetime.date.fromisoformat(value).isoformat()
    except ValueError:
        raise Failed(f"Not a date: {value!r} (use YYYY-MM-DD, today or none).") from None


def single_select(repo: Repo, name: str, value: str) -> dict[str, Any]:
    """The issueFields input setting (or, for `none`, clearing) a single-select field."""
    field = pick(repo.fields, name, "issue field")
    if value.lower() == "none":
        return {"fieldId": field.id, "delete": True}
    return {"fieldId": field.id, "singleSelectOptionId": pick(field.options, value, field.name)}


def field_inputs(
    repo: Repo,
    *,
    priority: str | None = None,
    component: str | None = None,
    workstream: str | None = None,
    dates: dict[str, str] | None = None,
    today: datetime.date,
) -> list[dict[str, Any]]:
    """The issueFields input for setIssueFieldValue or createIssue, from names and dates."""
    inputs: list[dict[str, Any]] = []
    if priority is not None:
        inputs.append(single_select(repo, "Priority", priority))
    if component is not None:
        field = pick(repo.fields, "component", "issue field")
        if component.lower() == "none":
            inputs.append({"fieldId": field.id, "delete": True})
        else:
            ids = [pick(field.options, c, "Component") for c in component.split(",") if c.strip()]
            inputs.append({"fieldId": field.id, "multiSelectOptionIds": ids})
    if workstream is not None:
        inputs.append(single_select(repo, "Workstream", workstream))
    for key, value in (dates or {}).items():
        field = pick(repo.fields, DATE_FIELDS[key], "issue field")
        date = parse_date(value, today)
        inputs.append(
            {"fieldId": field.id, "delete": True} if date is None else {"fieldId": field.id, "dateValue": date}
        )
    return inputs


FIELD_VALUES = """
      issueFieldValues(first: 20) { nodes { __typename
        ... on IssueFieldSingleSelectValue { name field { ... on IssueFieldSingleSelect { name } } }
        ... on IssueFieldMultiSelectValue { options { name } field { ... on IssueFieldMultiSelect { name } } }
        ... on IssueFieldDateValue { value field { ... on IssueFieldDate { name } } } } }
"""
ISSUE_SELECTION = (
    """
      id number title state stateReason url
      status { name }
      issueType { name }
      blockedBy(first: 50) { totalCount nodes { number state } }
      blocking(first: 1) { totalCount }
      parent { number state blockedBy(first: 50) { nodes { number state } }"""
    + FIELD_VALUES
    + """ }
      subIssues(first: 100) { totalCount nodes { number state stateReason status { name } } }"""
    + FIELD_VALUES
)
ISSUE_QUERY = (
    "query($owner: String!, $name: String!, $number: Int!) {"
    " repository(owner: $owner, name: $name) { issue(number: $number) {" + ISSUE_SELECTION + "} } }"
)
OPEN_ISSUES_QUERY = (
    "query($owner: String!, $name: String!, $after: String) {"
    " repository(owner: $owner, name: $name) {"
    " issues(first: 50, after: $after, states: OPEN) { pageInfo { hasNextPage endCursor } nodes {"
    + ISSUE_SELECTION
    + "} } } }"
)
BODY_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { issue(number: $number) { id body } }
}
"""


@dataclass(frozen=True)
class Sub:
    """A sub-issue, as its parent sees it."""

    number: int
    open: bool
    status: str | None
    done: bool  # closed as completed


@dataclass(frozen=True)
class Parent:
    """An issue's parent, as the issue sees it."""

    number: int
    open: bool
    workstream: str | None
    blocked_by: tuple[tuple[int, bool], ...]  # (number, still open)


@dataclass(frozen=True)
class Issue:
    id: str
    number: int
    title: str
    state: str
    url: str
    status: str | None
    fields: dict[str, str]  # field name -> value as text
    blocked_by: tuple[tuple[int, bool], ...] = ()  # (number, still open) of each issue blocking it
    type: str | None = None
    parent: Parent | None = None
    subs: tuple[Sub, ...] = ()
    blocked_by_count: int = 0
    blocking_count: int = 0

    @property
    def is_open(self) -> bool:
        return self.state.startswith("OPEN")


def field_values(data: dict[str, Any]) -> dict[str, str]:
    """The issue fields' values, by field name, from FIELD_VALUES."""
    fields: dict[str, str] = {}
    for node in (data.get("issueFieldValues") or {}).get("nodes", []):
        field = (node.get("field") or {}).get("name")
        if not field:
            continue
        if node["__typename"] == "IssueFieldSingleSelectValue":
            fields[field] = node["name"]
        elif node["__typename"] == "IssueFieldMultiSelectValue":
            fields[field] = ", ".join(o["name"] for o in node["options"])
        elif node["__typename"] == "IssueFieldDateValue":
            fields[field] = node["value"]
    return fields


def links(data: dict[str, Any] | None) -> tuple[tuple[int, bool], ...]:
    """(number, still open) for each issue in a connection's nodes."""
    return tuple((b["number"], b["state"] == "OPEN") for b in (data or {}).get("nodes", []))


def to_issue(data: dict[str, Any]) -> Issue:
    """An issue from the fields ISSUE_SELECTION asks for."""
    state = data["state"] + (f" ({data['stateReason']})" if data.get("stateReason") else "")
    parent = None
    if data.get("parent"):
        p = data["parent"]
        parent = Parent(p["number"], p["state"] == "OPEN", field_values(p).get("Workstream"), links(p.get("blockedBy")))
    subs = tuple(
        Sub(s["number"], s["state"] == "OPEN", (s.get("status") or {}).get("name"), s.get("stateReason") == "COMPLETED")
        for s in (data.get("subIssues") or {}).get("nodes", [])
    )
    return Issue(
        id=data["id"],
        number=data["number"],
        title=data["title"],
        state=state,
        url=data["url"],
        status=(data.get("status") or {}).get("name"),
        fields=field_values(data),
        blocked_by=links(data.get("blockedBy")),
        type=(data.get("issueType") or {}).get("name"),
        parent=parent,
        subs=subs,
        blocked_by_count=(data.get("blockedBy") or {}).get("totalCount", 0),
        blocking_count=(data.get("blocking") or {}).get("totalCount", 0),
    )


def load_issue(run: Runner, repo: Repo, number: int) -> Issue:
    """An issue's status, fields, parent, sub-issues and blockers."""
    data = run(ISSUE_QUERY, {"owner": repo.owner, "name": repo.name, "number": number})["repository"]["issue"]
    if data is None:
        raise Failed(f"There's no issue #{number}.")
    return to_issue(data)


def all_open_issues(run: Runner, repo: Repo) -> list[Issue]:
    """Every open issue, unordered."""
    issues: list[Issue] = []
    after: str | None = None
    while True:
        page = run(OPEN_ISSUES_QUERY, {"owner": repo.owner, "name": repo.name, "after": after})
        found = page["repository"]["issues"]
        issues += [to_issue(node) for node in found["nodes"]]
        if not found["pageInfo"]["hasNextPage"]:
            return issues
        after = found["pageInfo"]["endCursor"]


# --- The conventions: nodes, parents, derived status, waiting ---------------------------------------


def workstream(issue: Issue) -> tuple[str | None, int | None]:
    """The issue's Workstream and, if it's inherited, the parent it comes from."""
    if issue.parent is not None:
        return issue.parent.workstream, issue.parent.number
    return issue.fields.get("Workstream"), None


def derived_status(issue: Issue) -> str | None:
    """A parent's status, from its sub-issues (the workstreams rule); None for an issue with none.
    All closed: Done if any is Done, else Not planned. Any started or already closed: In progress.
    Otherwise Draft if any open one is Draft, else Backlog; Todo stays Todo until one starts."""
    if not issue.subs:
        return None
    still_open = [s for s in issue.subs if s.open]
    if not still_open:
        return "Done" if any(s.done for s in issue.subs) else "Not planned"
    if len(still_open) < len(issue.subs) or any((s.status or "").lower() in STARTED for s in still_open):
        return "In progress"
    if (issue.status or "").lower() == "todo":
        return issue.status
    return "Draft" if any((s.status or "").lower() == "draft" for s in still_open) else "Backlog"


def effective_status(issue: Issue) -> str | None:
    """The status to show and filter on: a parent's derived one, anything else's stored one."""
    return derived_status(issue) or issue.status


def waiting_on(issue: Issue) -> list[tuple[int, int]]:
    """(who, blocker) for each open blocker the issue waits on: its own, then its parent's."""
    own = [(issue.number, n) for n, still_open in issue.blocked_by if still_open]
    inherited = (
        [(issue.parent.number, n) for n, still_open in issue.parent.blocked_by if still_open] if issue.parent else []
    )
    return own + inherited


def waiting_text(issue: Issue) -> str:
    """'waiting: #p blocked by #m, #k', or '' for an issue that isn't waiting."""
    by_who: dict[int, list[int]] = {}
    for who, blocker in waiting_on(issue):
        by_who.setdefault(who, []).append(blocker)
    parts = [f"#{who} blocked by " + ", ".join(f"#{n}" for n in found) for who, found in by_who.items()]
    return ("waiting: " + "; ".join(parts)) if parts else ""


PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def take_order(issue: Issue) -> tuple[int, str, int]:
    """The order to take issues in: Priority (High first, none last), the earliest Target date
    (none last), then number."""
    priority = PRIORITY_ORDER.get(issue.fields.get("Priority", "").lower(), len(PRIORITY_ORDER))
    return priority, issue.fields.get("Target date", "9999-12-31"), issue.number


def open_issues(
    run: Runner,
    repo: Repo,
    status: str | None = None,
    *,
    parent: int | None = None,
    stream: str | None = None,
    ready: bool = False,
) -> list[Issue]:
    """The open issues with the given (effective) status, under the given parent or in the given
    workstream, without the waiting ones if `ready`, in the order to take them."""
    wanted = pick(repo.statuses, status, "status")[1] if status else None
    if stream is not None:
        pick(pick(repo.fields, "workstream", "issue field").options, stream, "Workstream")
    issues = all_open_issues(run, repo)
    if wanted is not None:
        issues = [i for i in issues if effective_status(i) == wanted]
    if parent is not None:
        issues = [i for i in issues if i.parent is not None and i.parent.number == parent]
    if stream is not None:
        issues = [i for i in issues if (workstream(i)[0] or "").lower() == stream.strip().lower()]
    if ready:
        issues = [i for i in issues if not waiting_on(i)]
    return sorted(issues, key=take_order)


def one_line(issue: Issue) -> str:
    """An issue in one line, for lists."""
    f = issue.fields
    extras = [f.get("Priority", "no priority"), f.get("Component", "no component")]
    if "Target date" in f:
        extras.append(f"target {f['Target date']}")
    if issue.subs:
        extras.append(f"{sum(s.open for s in issue.subs)}/{len(issue.subs)} sub-issues open")
    waiting = waiting_text(issue)
    if waiting:
        extras.append(waiting)
    return f"#{issue.number} [{effective_status(issue) or 'no status'}] {issue.title} ({'; '.join(extras)})"


def describe(issue: Issue) -> str:
    """An issue's status, fields, parent, sub-issues and blockers, one per line."""
    lines = [f"#{issue.number} {issue.title}", f"  {issue.url}", f"  State: {issue.state}"]
    status = issue.status or "(none)"
    derived = derived_status(issue) if issue.is_open else None
    if derived and derived != issue.status:
        status += f" (derived from its sub-issues: {derived}; `sync` sets it)"
    lines.append(f"  Status: {status}")
    lines.append(f"  Type: {issue.type or '(none)'}")
    stream, source = workstream(issue)
    lines.append(f"  Workstream: {stream or '(none)'}" + (f" (from #{source})" if source else ""))
    known = ("Priority", "Component", "Workstream", "Start date", "Target date")
    lines += [f"  {name}: {issue.fields.get(name, '(none)')}" for name in known if name != "Workstream"]
    lines += [f"  {name}: {value}" for name, value in sorted(issue.fields.items()) if name not in known]
    lines.append(f"  Parent: #{issue.parent.number}" if issue.parent else "  Parent: (none)")
    if issue.subs:
        numbers = ", ".join(f"#{s.number}" + ("" if s.open else " (closed)") for s in issue.subs)
        lines.append(f"  Sub-issues: {sum(s.open for s in issue.subs)}/{len(issue.subs)} open: {numbers}")
    else:
        lines.append("  Sub-issues: (none)")
    blockers = [f"#{n}" + ("" if still_open else " (closed)") for n, still_open in issue.blocked_by]
    lines.append(f"  Blocked by: {', '.join(blockers) or '(none)'}")
    waiting = waiting_text(issue)
    if waiting:
        lines.append(f"  {waiting[0].upper()}{waiting[1:]}")
    return "\n".join(lines)


# --- tree: each workstream's chain, and what breaks the conventions ---------------------------------


def flags(issues: Iterable[Issue]) -> list[str]:
    """What breaks the conventions among the open issues: an issue neither a node nor a sub-issue,
    a parent with no Workstream, a sub-issue with a Workstream or sub-issues of its own, and cycles."""
    found: list[str] = []
    issues = list(issues)
    for i in sorted(issues, key=lambda i: i.number):
        has_stream = "Workstream" in i.fields
        if i.parent is not None:
            if has_stream:
                found.append(f"#{i.number} is a sub-issue (of #{i.parent.number}) with a Workstream of its own")
            if i.subs:
                found.append(f"#{i.number} is a sub-issue (of #{i.parent.number}) with sub-issues: one level only")
        elif not has_stream:
            what = (
                "a parent with no Workstream" if i.subs else "neither a node nor a sub-issue (no Workstream, no parent)"
            )
            found.append(f"#{i.number} is {what}")
    found += [f"cycle: {' -> '.join(f'#{n}' for n in cycle)}" for cycle in cycles(issues)]
    return found


def cycles(issues: Iterable[Issue]) -> list[list[int]]:
    """Cycles among the open issues' open blocked-by links, each from its smallest number."""
    edges = {i.number: [n for n, still_open in i.blocked_by if still_open] for i in issues}
    found: list[list[int]] = []
    seen: set[tuple[int, ...]] = set()
    state: dict[int, int] = {}  # 1 on the path, 2 finished
    path: list[int] = []

    def visit(n: int) -> None:
        state[n] = 1
        path.append(n)
        for m in edges.get(n, []):
            if m not in edges:
                continue
            if state.get(m) == 1:
                cycle = path[path.index(m) :]
                start = cycle.index(min(cycle))
                key = tuple(cycle[start:] + cycle[:start])
                if key not in seen:
                    seen.add(key)
                    found.append([*key, key[0]])
            elif m not in state:
                visit(m)
        path.pop()
        state[n] = 2

    for n in sorted(edges):
        if n not in state:
            visit(n)
    return found


def chain(nodes: list[Issue]) -> list[Issue]:
    """A workstream's nodes in link order: each after the nodes of the same workstream that block it
    (a node in a cycle where it's first met), ties in the order to take them."""
    by_number = {n.number: n for n in nodes}
    placed: list[Issue] = []
    done: set[int] = set()
    remaining = sorted(nodes, key=take_order)
    while remaining:
        ready = [
            n for n in remaining if all(b in done or b not in by_number for b, still_open in n.blocked_by if still_open)
        ]
        nxt = ready[0] if ready else remaining[0]
        placed.append(nxt)
        done.add(nxt.number)
        remaining.remove(nxt)
    return placed


def tree(run: Runner, repo: Repo, stream: str | None = None) -> str:
    """Each workstream's chain, each node with its status and blockers, each parent's sub-issues
    beneath it; then the flags."""
    issues = all_open_issues(run, repo)
    field = repo.fields.get("workstream")
    order = list(field.options) if field else []
    if stream is not None:
        if field is None:
            raise Failed("There's no Workstream field.")
        pick(field.options, stream, "Workstream")
    by_number = {i.number: i for i in issues}
    nodes: dict[str, list[Issue]] = {}
    for i in issues:
        if i.parent is None and "Workstream" in i.fields:
            nodes.setdefault(i.fields["Workstream"], []).append(i)

    def status_of(i: Issue) -> str:
        return effective_status(i) or "no status"

    lines: list[str] = []
    for name in sorted(nodes, key=lambda n: (order.index(n.lower()) if n.lower() in order else len(order), n)):
        if stream is not None and name.lower() != stream.strip().lower():
            continue
        lines.append(f"{name}:")
        for node in chain(nodes[name]):
            extra = waiting_text(node)
            elsewhere = [
                f"#{b} ({by_number[b].fields.get('Workstream', '?')})"
                for b, still_open in node.blocked_by
                if still_open and b in by_number and by_number[b].fields.get("Workstream") != name
            ]
            if elsewhere:
                extra = (extra + "; " if extra else "") + "after " + ", ".join(elsewhere)
            lines.append(f"  #{node.number} [{status_of(node)}] {node.title}" + (f" ({extra})" if extra else ""))
            for s in sorted((by_number[s.number] for s in node.subs if s.number in by_number), key=take_order):
                own = [f"#{n}" for n, still_open in s.blocked_by if still_open]
                note = f" (blocked by {', '.join(own)})" if own else ""
                lines.append(f"      #{s.number} [{status_of(s)}] {s.title}{note}")
    if stream is None:
        found = flags(issues)
        lines.append("")
        lines += ["Flags:", *(f"  {f}" for f in found)] if found else ["No flags."]
    return "\n".join(lines) or "No nodes."


# --- Mutations -------------------------------------------------------------------------------------

SET_STATUS = """
mutation($issue: ID!, $status: ID!, $duplicate: ID) {
  setIssueStatus(input: {issueId: $issue, statusId: $status, duplicateIssueId: $duplicate}) { issue { number } }
}
"""
SET_FIELDS = """
mutation($issue: ID!, $fields: [IssueFieldCreateOrUpdateInput!]!) {
  setIssueFieldValue(input: {issueId: $issue, issueFields: $fields}) { issue { number } }
}
"""
BLOCK = """
mutation($issue: ID!, $blocking: ID!) {
  addBlockedBy(input: {issueId: $issue, blockingIssueId: $blocking}) { issue { number } }
}
"""
UNBLOCK = """
mutation($issue: ID!, $blocking: ID!) {
  removeBlockedBy(input: {issueId: $issue, blockingIssueId: $blocking}) { issue { number } }
}
"""
ADD_SUB = """
mutation($issue: ID!, $sub: ID!, $replace: Boolean) {
  addSubIssue(input: {issueId: $issue, subIssueId: $sub, replaceParent: $replace}) { issue { number } }
}
"""
REMOVE_SUB = """
mutation($issue: ID!, $sub: ID!) {
  removeSubIssue(input: {issueId: $issue, subIssueId: $sub}) { issue { number } }
}
"""
SET_TYPE = """
mutation($issue: ID!, $type: ID!) {
  updateIssueIssueType(input: {issueId: $issue, issueTypeId: $type}) { issue { number } }
}
"""
SET_BODY = """
mutation($issue: ID!, $body: String!) { updateIssue(input: {id: $issue, body: $body}) { issue { number } } }
"""
CREATE = """
mutation($input: CreateIssueInput!) { createIssue(input: $input) { issue { id number url } } }
"""


def set_status(run: Runner, repo: Repo, issue: Issue, status: str, duplicate_of: int | None = None) -> None:
    """Sets an issue's status; Duplicate needs the issue it duplicates."""
    status_id, status_name = pick(repo.statuses, status, "status")
    if (status_name.lower() == "duplicate") != (duplicate_of is not None):
        raise Failed("Duplicate needs --of <issue>, and only Duplicate takes it.")
    duplicate = load_issue(run, repo, duplicate_of).id if duplicate_of is not None else None
    run(SET_STATUS, {"issue": issue.id, "status": status_id, "duplicate": duplicate})


def set_fields(run: Runner, issue: Issue, inputs: list[dict[str, Any]]) -> None:
    """Sets issue fields on an issue; nothing to set is an error, to catch a forgotten option."""
    if not inputs:
        raise Failed("Nothing to set: give --priority, --component, --workstream, --start, --target or --type.")
    run(SET_FIELDS, {"issue": issue.id, "fields": inputs})


def start(run: Runner, repo: Repo, issue: Issue, today: datetime.date) -> None:
    """Sets an issue In progress, its Start date to today if it has none, and its parent In progress."""
    set_status(run, repo, issue, "In progress")
    if "Start date" not in issue.fields:
        set_fields(run, issue, field_inputs(repo, dates={"start": "today"}, today=today))
    if issue.parent is not None and issue.parent.open:
        parent = load_issue(run, repo, issue.parent.number)
        if (parent.status or "").lower() != "in progress":
            set_status(run, repo, parent, "In progress")


def numbers(text: str, what: str) -> list[int]:
    """Issue numbers, comma-separated, with or without `#`, each once."""
    try:
        found = [int(part.strip().lstrip("#")) for part in text.split(",") if part.strip()]
    except ValueError:
        raise Failed(f"Not a list of issue numbers: {text!r}.") from None
    if not found:
        raise Failed(f"Give {what}.")
    return list(dict.fromkeys(found))


def blockers(text: str, number: int) -> list[int]:
    """The issue numbers in `--by`; an issue can't block itself."""
    found = numbers(text, "--by the issue or issues that block it")
    if number in found:
        raise Failed(f"#{number} can't block itself.")
    return found


def set_blocked_by(run: Runner, repo: Repo, issue: Issue, by: str, add: bool) -> list[int]:
    """Adds (or removes) a native blocked-by link from the issue to each issue in `by`; links already
    there (or already gone) are left alone. Adding refuses to take either issue past BLOCK_CAP links
    in a direction, checking every one before linking any. Returns the issues linked or unlinked."""
    linked = {n for n, _ in issue.blocked_by}
    todo = [n for n in blockers(by, issue.number) if (n in linked) != add]
    others = [load_issue(run, repo, n) for n in todo]
    if add:
        if issue.blocked_by_count + len(others) > BLOCK_CAP:
            raise Failed(f"#{issue.number} would be blocked by more than {BLOCK_CAP} issues (GitHub's cap).")
        for other in others:
            if other.blocking_count + 1 > BLOCK_CAP:
                raise Failed(f"#{other.number} would block more than {BLOCK_CAP} issues (GitHub's cap).")
    for other in others:
        run(BLOCK if add else UNBLOCK, {"issue": issue.id, "blocking": other.id})
    return todo


def set_type(run: Runner, repo: Repo, issue: Issue, name: str) -> None:
    """Sets an issue's type, if it isn't that already."""
    if (issue.type or "").lower() != name.lower():
        run(SET_TYPE, {"issue": issue.id, "type": pick(repo.types, name, "issue type")})


def add_subs(run: Runner, repo: Repo, parent: Issue, children: list[Issue], move: bool = False) -> list[int]:
    """Makes each child a sub-issue of the parent, clearing its Workstream; the parent's type is left
    alone. Every child is checked before anything is written. Returns the children added."""
    if parent.parent is not None:
        raise Failed(f"#{parent.number} is a sub-issue of #{parent.parent.number}: one level only.")
    current = {s.number for s in parent.subs}
    adding: list[Issue] = []
    for child in children:
        if child.number == parent.number:
            raise Failed(f"#{child.number} can't be its own sub-issue.")
        if child.number in current:
            continue
        if child.subs:
            raise Failed(f"#{child.number} has sub-issues of its own: one level only.")
        if child.parent is not None and not move:
            raise Failed(f"#{child.number} is already a sub-issue of #{child.parent.number}; give --move to move it.")
        adding.append(child)
    if len(current) + len(adding) > SUB_ISSUE_CAP:
        raise Failed(f"#{parent.number} would have more than {SUB_ISSUE_CAP} sub-issues (GitHub's cap).")
    for child in adding:
        run(ADD_SUB, {"issue": parent.id, "sub": child.id, "replace": child.parent is not None})
        if "Workstream" in child.fields:
            run(SET_FIELDS, {"issue": child.id, "fields": field_inputs(repo, workstream="none", today=NO_DATE)})
    return [c.number for c in adding]


def remove_subs(run: Runner, parent: Issue, children: list[Issue]) -> list[int]:
    """Takes each child off the parent's sub-issues; one that isn't its sub-issue is refused first."""
    for child in children:
        if child.parent is None or child.parent.number != parent.number:
            raise Failed(f"#{child.number} isn't a sub-issue of #{parent.number}.")
    for child in children:
        run(REMOVE_SUB, {"issue": parent.id, "sub": child.id})
    return [c.number for c in children]


def sync(run: Runner, repo: Repo, number: int | None = None) -> str:
    """Sets each open parent's stored status (or one's) to the one derived from its sub-issues, which
    closes a finished one; returns what changed."""
    parents = [load_issue(run, repo, number)] if number is not None else all_open_issues(run, repo)
    changed: list[str] = []
    for p in sorted(parents, key=lambda i: i.number):
        if not p.is_open:
            continue
        derived = derived_status(p)
        if derived is None or derived == p.status:
            continue
        set_status(run, repo, p, derived)
        changed.append(f"#{p.number} {p.title}: {p.status or 'no status'} -> {derived}")
    return "\n".join(changed) or "Every parent's status is as derived."


BLOCK_START = "<!-- batch-run -->"
BLOCK_END = "<!-- /batch-run -->"


def with_report(text: str, report: str) -> str:
    """The parent's body with its batch-run block set to `report`: the old block (between the
    markers) is replaced, or, if there is none, the block is added at the end."""
    if BLOCK_START in report or BLOCK_END in report:
        raise Failed("The report can't contain the batch-run markers.")
    block = f"{BLOCK_START}\n{report.strip()}\n{BLOCK_END}"
    begin = text.find(BLOCK_START)
    end = text.find(BLOCK_END, begin) if begin != -1 else text.find(BLOCK_END)
    if begin != -1 and end > begin:
        return text[:begin] + block + text[end + len(BLOCK_END) :]
    if (begin == -1) != (end == -1) or begin > end:
        raise Failed("The body has a broken batch-run block: fix its markers by hand.")
    return (text.rstrip() + "\n\n" + block) if text.strip() else block


def issue_body(run: Runner, repo: Repo, number: int) -> tuple[str, str]:
    """An issue's id and body."""
    data = run(BODY_QUERY, {"owner": repo.owner, "name": repo.name, "number": number})["repository"]["issue"]
    if data is None:
        raise Failed(f"There's no issue #{number}.")
    return data["id"], data.get("body") or ""


def parent_report(run: Runner, repo: Repo, number: int, body_file: str) -> str:
    """Puts the report into the parent issue's body as its batch-run block; returns the new body."""
    with open(body_file, encoding="utf-8") as f:
        report = f.read()
    if not report.strip():
        raise Failed("The report is empty.")
    issue = load_issue(run, repo, number)
    if not issue.subs:
        raise Failed(f"#{number} has no sub-issues: a batch run's report goes on the parent it ran.")
    issue_id, body = issue_body(run, repo, number)
    new = with_report(body, report)
    run(SET_BODY, {"issue": issue_id, "body": new})
    return f"#{number} {issue.title}, its body now:\n\n{new}"


def create(run: Runner, repo: Repo, args: argparse.Namespace, today: datetime.date) -> str:
    """Creates an issue with its type, then sets its status and fields with the same mutations
    `status` and `set` use, and adds it to its parent; returns the issue as it stands. Every name
    is checked before anything is created."""
    if (args.parent is None) == (args.workstream is None):
        raise Failed("Give exactly one of --parent (a sub-issue) and --workstream (a node).")
    with open(args.body_file, encoding="utf-8") as f:
        body = f.read()
    type_id = pick(repo.types, args.type, "issue type")
    parent = None
    if args.parent is not None:
        parent = load_issue(run, repo, args.parent)
        if parent.parent is not None:
            raise Failed(f"#{parent.number} is a sub-issue of #{parent.parent.number}: one level only.")
        if len(parent.subs) + 1 > SUB_ISSUE_CAP:
            raise Failed(f"#{parent.number} has {SUB_ISSUE_CAP} sub-issues already (GitHub's cap).")
    status_id = pick(repo.statuses, args.status, "status")[0]
    inputs = field_inputs(
        repo,
        priority=args.priority,
        component=args.component,
        workstream=args.workstream,
        dates=chosen_dates(args),
        today=today,
    )
    if any(i.get("delete") for i in inputs):
        raise Failed("A new issue has nothing to clear: leave `none` out.")
    issue_input = {"repositoryId": repo.id, "title": args.title, "body": body, "issueTypeId": type_id}
    created = run(CREATE, {"input": issue_input})["createIssue"]["issue"]
    run(SET_STATUS, {"issue": created["id"], "status": status_id, "duplicate": None})
    if inputs:
        run(SET_FIELDS, {"issue": created["id"], "fields": inputs})
    if parent is not None:
        run(ADD_SUB, {"issue": parent.id, "sub": created["id"], "replace": False})
    return describe(load_issue(run, repo, created["number"]))


def chosen_dates(args: argparse.Namespace) -> dict[str, str]:
    """The date options given, by key."""
    return {key: getattr(args, key) for key in DATE_FIELDS if getattr(args, key) is not None}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="issue.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    ls = sub.add_parser("list", help="open issues, in the order to take them")
    ls.add_argument("--status", help="the status, a parent's derived from its sub-issues")
    where = ls.add_mutually_exclusive_group()
    where.add_argument("--parent", type=int, help="only this parent's sub-issues")
    where.add_argument("--workstream", help="only this workstream's nodes and their sub-issues")
    ls.add_argument("--ready", action="store_true", help="leave out the waiting issues")
    t = sub.add_parser("tree", help="each workstream's chain, and what breaks the conventions")
    t.add_argument("--workstream", help="only this workstream (and no flags)")
    sub.add_parser("show", help="an issue's status and fields").add_argument("number", type=int)
    s = sub.add_parser("status", help="set an issue's status")
    s.add_argument("number", type=int)
    s.add_argument("status")
    s.add_argument("--of", type=int, help="the issue a Duplicate duplicates")
    sub.add_parser("start", help="In progress, Start date today if empty, parent In progress").add_argument(
        "number", type=int
    )
    sub.add_parser("sync", help="derive every parent's status (or one's)").add_argument("number", type=int, nargs="?")
    sb = sub.add_parser("sub", help="add or remove a parent's sub-issues")
    sb.add_argument("number", type=int, help="the parent")
    change = sb.add_mutually_exclusive_group(required=True)
    change.add_argument("--add", help="issues to make its sub-issues, comma-separated")
    change.add_argument("--remove", help="sub-issues to take off it, comma-separated")
    sb.add_argument("--move", action="store_true", help="with --add: move issues that have another parent")
    for name, what in (("block", "add blocked-by links"), ("unblock", "remove blocked-by links")):
        b = sub.add_parser(name, help=what)
        b.add_argument("number", type=int)
        b.add_argument("--by", required=True, help="the blocking issues, comma-separated")
    r = sub.add_parser("report", help="set a parent issue's batch-run block")
    r.add_argument("number", type=int, help="the parent issue")
    r.add_argument("--body-file", required=True, help="the report")

    def add_fields(q: argparse.ArgumentParser) -> None:
        q.add_argument("--priority", help="High, Medium or Low (none clears)")
        q.add_argument("--component", help="comma-separated, every part it touches (none clears)")
        q.add_argument("--start", help="YYYY-MM-DD, today or none")
        q.add_argument("--target", help="YYYY-MM-DD, today or none")

    f = sub.add_parser("set", help="set an issue's fields")
    f.add_argument("number", type=int)
    f.add_argument("--workstream", help="a node's workstream (none clears); not on a sub-issue")
    f.add_argument("--type", help="the issue type: Task, Feature or Bug")
    add_fields(f)
    c = sub.add_parser("create", help="create an issue with its spec, status and fields")
    c.add_argument("--title", required=True)
    c.add_argument("--body-file", required=True, help="the spec, in the template's sections")
    c.add_argument("--type", default="Task", help="Task, Feature or Bug (default Task)")
    c.add_argument("--parent", type=int, help="the parent it's a sub-issue of")
    c.add_argument("--workstream", help="the workstream it's a node of")
    c.add_argument("--status", default="Backlog", help="default Backlog; Draft if the spec is incomplete")
    add_fields(c)
    return p


def whole_repo_command(args: argparse.Namespace, run: Runner, repo: Repo, today: datetime.date) -> str | None:
    """Runs a command that isn't about one existing issue, returning what to print; None for the rest."""
    if args.command == "create":
        return create(run, repo, args, today)
    if args.command == "report":
        return parent_report(run, repo, args.number, args.body_file)
    if args.command == "list":
        found = open_issues(run, repo, args.status, parent=args.parent, stream=args.workstream, ready=args.ready)
        return "\n".join(one_line(i) for i in found) or "No open issues match."
    if args.command == "tree":
        return tree(run, repo, args.workstream)
    if args.command == "sync":
        return sync(run, repo, args.number)
    return None


def run_command(argv: Sequence[str], run: Runner, repo: Repo, today: datetime.date) -> str:
    """Runs one command and returns what to print: mostly the issue as it is afterwards."""
    args = parser().parse_args(argv)
    whole = whole_repo_command(args, run, repo, today)
    if whole is not None:
        return whole
    issue = load_issue(run, repo, args.number)
    if args.command == "status":
        set_status(run, repo, issue, args.status, args.of)
    elif args.command == "set":
        if args.workstream is not None and issue.parent is not None:
            raise Failed(f"#{issue.number} is a sub-issue of #{issue.parent.number}, and takes its Workstream from it.")
        inputs = field_inputs(
            repo,
            priority=args.priority,
            component=args.component,
            workstream=args.workstream,
            dates=chosen_dates(args),
            today=today,
        )
        if args.type is not None:
            pick(repo.types, args.type, "issue type")  # checked before anything is written
        if inputs or args.type is None:
            set_fields(run, issue, inputs)
        if args.type is not None:
            set_type(run, repo, issue, args.type)
    elif args.command == "start":
        start(run, repo, issue, today)
    elif args.command == "sub":
        text = args.add if args.add is not None else args.remove
        children = [load_issue(run, repo, n) for n in numbers(text, "the issues")]
        if args.add is not None:
            add_subs(run, repo, issue, children, args.move)
        else:
            if args.move:
                raise Failed("--move goes with --add.")
            removed = remove_subs(run, issue, children)
            note = ", ".join(f"#{n}" for n in removed)
            return describe(load_issue(run, repo, args.number)) + (
                f"\n{note}: now neither a node nor a sub-issue; give each a parent or a Workstream."
            )
    elif args.command in ("block", "unblock"):
        set_blocked_by(run, repo, issue, args.by, add=args.command == "block")
    if args.command != "show":
        issue = load_issue(run, repo, args.number)
    return describe(issue)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # titles like "¾" break Windows' default code page
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        owner, name = current_repo()
        repo = load_repo(gh_runner, owner, name)
        print(run_command(sys.argv[1:], gh_runner, repo, datetime.date.today()))
    except Failed as e:
        print(f"issue.py: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
