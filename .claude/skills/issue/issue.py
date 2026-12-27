"""Reads and sets an issue's status, fields, components, parent and blockers, and creates issues, by `gh api graphql`.

    uv run python .claude/skills/issue/issue.py list [--status Todo] [--parent N | --under N] [--ready]
    uv run python .claude/skills/issue/issue.py tree
    uv run python .claude/skills/issue/issue.py show <n>
    uv run python .claude/skills/issue/issue.py status <n> "<Status>" [--of <m>]
    uv run python .claude/skills/issue/issue.py set <n> [--priority P] [--component A,B] [--start D] [--target D]
        [--type T]
    uv run python .claude/skills/issue/issue.py start <n>
    uv run python .claude/skills/issue/issue.py sync [<n>]
    uv run python .claude/skills/issue/issue.py sub <parent> (--add a,b [--move] | --remove c)
    uv run python .claude/skills/issue/issue.py create --title T --body-file F [--parent N]
        [--type Task] [--status Backlog] [--priority P] [--component A,B] [--start D] [--target D]
    uv run python .claude/skills/issue/issue.py block <n> --by <m>[,<k>]     (and `unblock`, the same way)
    uv run python .claude/skills/issue/issue.py report <parent> --body-file F

The work is organised in three levels of sub-issues (.claude/rules/workstreams.md): a workstream (a
level-1 issue with sub-issues), an epic (a level-2 one with sub-issues), and issues, linked by
blocked-by links that may run between any two issues bar an issue and its own ancestor. An issue
waits while it, its parent or its grandparent has an open blocker.

`block` records that issue n can't be built until m is (a native blocked-by link); `unblock` removes
the link. `sub` adds or removes sub-issues. `sync` derives each parent's status from its sub-issues,
deepest first, closing the finished ones and reopening a closed one with an open sub-issue. `tree`
prints the open issues as an outline and flags what breaks the conventions. `report` puts the
file's text into the parent issue's body as its "Batch run" block, between markers, replacing the
block an earlier run left there and keeping the rest.

Statuses: Draft, Backlog, Todo, In progress, In review, Done, Not planned, Duplicate (with --of, the
issue it duplicates). Dates are YYYY-MM-DD or `today`; `none` clears a field. `start` sets the issue
In progress and its Start date to today if it has none, and each open ancestor In progress. Names
match case-insensitively.

`--component` names the parts of the project an issue touches. Each is a label of the repository:
piano-geometry, acoustic-simulation, virtual-instrument, piano-furniture, hearing-test and
housekeeping. `set --component` makes the issue's components exactly those named (`none`: no
component), and never touches any other label.

Everything works on the issue itself (native statuses, issue fields, labels, sub-issues and blocked-by links);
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
from dataclasses import field as default
from typing import Any

# Runs one GraphQL query with its variables and returns the response's `data`.
Runner = Callable[[str, dict[str, Any]], dict[str, Any]]

DATE_FIELDS = {"start": "Start date", "target": "Target date"}
# GitHub's limits: sub-issues per parent (docs), and blocked-by or blocking links per issue in each
# direction (the changelog's 50; the stricter of the figures met, see the workstreams rule).
SUB_ISSUE_CAP = 100
BLOCK_CAP = 50
# The repository's convention: three levels of sub-issues (workstream, epic, issue); GitHub allows eight.
MAX_DEPTH = 3
# The repository's issue statuses, in their order: the docstring's list, for readers that show them all.
STATUSES = ("Draft", "Backlog", "Todo", "In progress", "In review", "Done", "Not planned", "Duplicate")
STARTED = ("in progress", "in review")
# The parts of the project, each a label; the only labels the helper sets or clears.
COMPONENTS = (
    "piano-geometry",
    "acoustic-simulation",
    "virtual-instrument",
    "piano-furniture",
    "hearing-test",
    "housekeeping",
)


class Failed(Exception):
    """An expected failure, shown without a traceback."""


@dataclass(frozen=True)
class Field:
    id: str
    name: str
    kind: str  # "single" or "date"
    options: dict[str, str]  # option name (lower case) -> id


@dataclass(frozen=True)
class Repo:
    id: str
    owner: str
    name: str
    statuses: dict[str, tuple[str, str]]  # status name (lower case) -> (id, name)
    fields: dict[str, Field]  # field name (lower case) -> field
    types: dict[str, str]  # issue type name (lower case) -> id
    components: dict[str, str]  # component label's name -> id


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
      ... on IssueFieldDate { id name } } }
    issueTypes(first: 25) { nodes { id name } }
    labels(first: 100) { nodes { id name } }
  }
}
"""

KINDS = {"IssueFieldSingleSelect": "single", "IssueFieldDate": "date"}


def load_repo(run: Runner, owner: str, name: str) -> Repo:
    """The repository's ids: its statuses, issue fields and their options, issue types and component labels."""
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
        components={n["name"].lower(): n["id"] for n in data["labels"]["nodes"] if n["name"].lower() in COMPONENTS},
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
    dates: dict[str, str] | None = None,
    today: datetime.date,
) -> list[dict[str, Any]]:
    """The issueFields input for setIssueFieldValue or createIssue, from names and dates."""
    inputs: list[dict[str, Any]] = []
    if priority is not None:
        inputs.append(single_select(repo, "Priority", priority))
    for key, value in (dates or {}).items():
        field = pick(repo.fields, DATE_FIELDS[key], "issue field")
        date = parse_date(value, today)
        inputs.append(
            {"fieldId": field.id, "delete": True} if date is None else {"fieldId": field.id, "dateValue": date}
        )
    return inputs


def chosen_components(repo: Repo, text: str) -> set[str]:
    """The component labels' names in `--component`, comma-separated; `none` is no component."""
    if text.strip().lower() == "none":
        return set()
    names = [part.strip() for part in text.split(",") if part.strip()]
    if not names:
        raise Failed("Give --component a name, or none to clear it.")
    for name in names:
        pick(repo.components, name, "component")
    return {name.lower() for name in names}


FIELD_VALUES = """
      issueFieldValues(first: 20) { nodes { __typename
        ... on IssueFieldSingleSelectValue { name field { ... on IssueFieldSingleSelect { name } } }
        ... on IssueFieldDateValue { value field { ... on IssueFieldDate { name } } } } }
"""
ANCESTOR = "number state blockedBy(first: 50) { nodes { number state } }"
SUB = "number state stateReason status { name }"
# An issue, its parent and grandparent with their blockers (an issue waits on theirs too), and the
# great-grandparent's number, which shows an issue past MAX_DEPTH; without its sub-issues.
ISSUE_BASE = (
    """
      id number title state stateReason url
      status { name }
      issueType { name }
      labels(first: 100) { nodes { name } }
      blockedBy(first: 50) { totalCount nodes { number state } }
      blocking(first: 1) { totalCount }
      parent { """
    + ANCESTOR
    + FIELD_VALUES
    + " parent { "
    + ANCESTOR
    + " parent { number state } } }"
    + FIELD_VALUES
)
# One issue also gets its sub-issues two deep, and how many each of those has: enough for its height.
ISSUE_QUERY = (
    "query($owner: String!, $name: String!, $number: Int!) {"
    " repository(owner: $owner, name: $name) { issue(number: $number) {"
    + ISSUE_BASE
    + " subIssues(first: 100) { totalCount nodes { "
    + SUB
    + " subIssues(first: 100) { totalCount nodes { "
    + SUB
    + " subIssues { totalCount } } } } } } } }"
)
# Lists of issues get each one's sub-issues one deep.
ISSUE_SELECTION = ISSUE_BASE + " subIssues(first: 100) { totalCount nodes { " + SUB + " } }"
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
    """A sub-issue, as its parent sees it; `subs` and `sub_count` are its own sub-issues, filled two
    deep by ISSUE_QUERY (the deepest give only their count)."""

    number: int
    open: bool
    status: str | None
    done: bool  # closed as completed
    subs: tuple["Sub", ...] = ()
    sub_count: int = 0


@dataclass(frozen=True)
class Parent:
    """An ancestor, as the issue sees it: its parent, whose own `parent` is the grandparent, and so on
    to the great-grandparent (whose blockers and fields aren't read)."""

    number: int
    open: bool
    blocked_by: tuple[tuple[int, bool], ...] = ()  # (number, still open)
    fields: dict[str, str] = default(default_factory=dict)  # the parent's only
    parent: "Parent | None" = None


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
    components: tuple[str, ...] = ()  # its component labels, in COMPONENTS' order; its other labels aren't kept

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
        elif node["__typename"] == "IssueFieldDateValue":
            fields[field] = node["value"]
    return fields


def links(data: dict[str, Any] | None) -> tuple[tuple[int, bool], ...]:
    """(number, still open) for each issue in a connection's nodes."""
    return tuple((b["number"], b["state"] == "OPEN") for b in (data or {}).get("nodes", []))


def to_parent(data: dict[str, Any] | None) -> Parent | None:
    """An ancestor chain from ISSUE_SELECTION's nested `parent`s."""
    if not data:
        return None
    return Parent(
        data["number"],
        data["state"] == "OPEN",
        links(data.get("blockedBy")),
        field_values(data),
        to_parent(data.get("parent")),
    )


def to_subs(data: dict[str, Any] | None) -> tuple[Sub, ...]:
    """Sub-issues, as deep as the query asked for them."""
    return tuple(
        Sub(
            s["number"],
            s["state"] == "OPEN",
            (s.get("status") or {}).get("name"),
            s.get("stateReason") == "COMPLETED",
            to_subs(s.get("subIssues")),
            (s.get("subIssues") or {}).get("totalCount", 0),
        )
        for s in (data or {}).get("nodes", [])
    )


def to_issue(data: dict[str, Any]) -> Issue:
    """An issue from the fields ISSUE_SELECTION (or ISSUE_QUERY) asks for."""
    labels = {n["name"].lower() for n in (data.get("labels") or {}).get("nodes", [])}
    state = data["state"] + (f" ({data['stateReason']})" if data.get("stateReason") else "")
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
        parent=to_parent(data.get("parent")),
        subs=to_subs(data.get("subIssues")),
        blocked_by_count=(data.get("blockedBy") or {}).get("totalCount", 0),
        blocking_count=(data.get("blocking") or {}).get("totalCount", 0),
        components=tuple(c for c in COMPONENTS if c in labels),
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


# --- The conventions: levels, derived status, waiting -----------------------------------------------


def ancestors(issue: Issue) -> list[Parent]:
    """The issue's ancestors as far as the query reads them, its parent first."""
    found: list[Parent] = []
    up = issue.parent
    while up is not None:
        found.append(up)
        up = up.parent
    return found


def depth(issue: Issue) -> int:
    """The issue's level: 1 for an issue with no parent, 2 under a workstream, 3 under an epic."""
    return 1 + len(ancestors(issue))


def sub_height(sub: Sub) -> int:
    """How many levels a sub-issue spans with its own sub-issues, as deep as they were read (one whose
    sub-issues weren't read but has some counts as two)."""
    if sub.subs:
        return 1 + max(sub_height(s) for s in sub.subs)
    return 2 if sub.sub_count else 1


def height(issue: Issue) -> int:
    """How many levels the issue spans with its sub-issues: 1 for a leaf."""
    return 1 + max((sub_height(s) for s in issue.subs), default=0)


def under_text(issue: Issue) -> str:
    """'#W > #E': the issue's ancestors from the top, or '(top level)'."""
    chain_up = ancestors(issue)
    return " > ".join(f"#{a.number}" for a in reversed(chain_up)) or "(top level)"


def derived_status(issue: Issue, changed: dict[int, Sub] | None = None) -> str | None:
    """A parent's status, from its sub-issues (the workstreams rule); None for an issue with none.
    All closed: Done if any is Done, else Not planned. Any started or already Done: In progress (one
    closed as Not planned or Duplicate is no progress).
    Otherwise Draft if any open one is Draft, else Backlog; Todo stays Todo until one starts.
    `changed` holds sub-issues as `sync` has just set them, by number."""
    if not issue.subs:
        return None
    subs = [(changed or {}).get(s.number, s) for s in issue.subs]
    still_open = [s for s in subs if s.open]
    if not still_open:
        return "Done" if any(s.done for s in subs) else "Not planned"
    if any(s.done for s in subs) or any((s.status or "").lower() in STARTED for s in still_open):
        return "In progress"
    if (issue.status or "").lower() == "todo":
        return issue.status
    return "Draft" if any((s.status or "").lower() == "draft" for s in still_open) else "Backlog"


def effective_status(issue: Issue) -> str | None:
    """The status to show and filter on: a parent's derived one, anything else's stored one."""
    return derived_status(issue) or issue.status


def waiting_on(issue: Issue) -> list[tuple[int, int]]:
    """(who, blocker) for each open blocker the issue waits on: its own, then its parent's, then its
    grandparent's."""
    found = [(issue.number, n) for n, still_open in issue.blocked_by if still_open]
    for up in ancestors(issue):
        found += [(up.number, n) for n, still_open in up.blocked_by if still_open]
    return found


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
    under: int | None = None,
    ready: bool = False,
) -> list[Issue]:
    """The open issues with the given (effective) status, the given parent's sub-issues or every issue
    under the given ancestor, without the waiting ones if `ready`, in the order to take them."""
    wanted = pick(repo.statuses, status, "status")[1] if status else None
    issues = all_open_issues(run, repo)
    if wanted is not None:
        issues = [i for i in issues if effective_status(i) == wanted]
    if parent is not None:
        issues = [i for i in issues if i.parent is not None and i.parent.number == parent]
    if under is not None:
        issues = [i for i in issues if any(a.number == under for a in ancestors(i))]
    if ready:
        issues = [i for i in issues if not waiting_on(i)]
    return sorted(issues, key=take_order)


def one_line(issue: Issue) -> str:
    """An issue in one line, for lists."""
    f = issue.fields
    extras = [f.get("Priority", "no priority"), ", ".join(issue.components) or "no component"]
    if "Target date" in f:
        extras.append(f"target {f['Target date']}")
    if issue.subs:
        extras.append(f"{sum(s.open for s in issue.subs)}/{len(issue.subs)} sub-issues open")
    waiting = waiting_text(issue)
    if waiting:
        extras.append(waiting)
    return f"#{issue.number} [{effective_status(issue) or 'no status'}] {issue.title} ({'; '.join(extras)})"


def describe(issue: Issue) -> str:
    """An issue's status, fields, place, sub-issues and blockers, one per line."""
    lines = [f"#{issue.number} {issue.title}", f"  {issue.url}", f"  State: {issue.state}"]
    status = issue.status or "(none)"
    derived = derived_status(issue) if issue.is_open else None
    if derived and derived != issue.status:
        status += f" (derived from its sub-issues: {derived}; `sync` sets it)"
    lines.append(f"  Status: {status}")
    lines.append(f"  Type: {issue.type or '(none)'}")
    lines.append(f"  Component: {', '.join(issue.components) or '(none)'}")
    known = ("Priority", "Start date", "Target date")
    lines += [f"  {name}: {issue.fields.get(name, '(none)')}" for name in known]
    lines += [f"  {name}: {value}" for name, value in sorted(issue.fields.items()) if name not in known]
    lines.append(f"  Under: {under_text(issue)}")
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


# --- tree: the outline, and what breaks the conventions ---------------------------------------------


def related(a: Issue, b: Issue) -> bool:
    """Whether one of the two is the other's ancestor (as far as the query reads them)."""
    return any(p.number == b.number for p in ancestors(a)) or any(p.number == a.number for p in ancestors(b))


def flags(issues: Iterable[Issue]) -> list[str]:
    """What breaks the conventions among the open issues: an issue past MAX_DEPTH, an open issue under
    a closed parent, a blocked-by link between an issue and its own ancestor or descendant, and cycles."""
    found: list[str] = []
    issues = list(issues)
    by_number = {i.number: i for i in issues}
    for i in sorted(issues, key=lambda i: i.number):
        if depth(i) > MAX_DEPTH:
            found.append(f"#{i.number} is under {under_text(i)}: past {MAX_DEPTH} levels")
        if i.parent is not None and not i.parent.open:
            found.append(f"#{i.number} is open under closed #{i.parent.number} (run `issue.py sync`)")
        for n, still_open in i.blocked_by:
            other = by_number.get(n)
            if still_open and other is not None and related(i, other):
                found.append(f"#{i.number} is blocked by #{n}, its own ancestor or descendant: it can never start")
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
    """Siblings in link order: each after the siblings that block it (one in a cycle where it's first
    met), ties in the order to take them."""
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


def tree(run: Runner, repo: Repo) -> str:
    """The open issues as an outline (workstreams, their epics and issues), siblings in link order, each
    with its status and its own open blockers; then the flags."""
    issues = all_open_issues(run, repo)
    by_number = {i.number: i for i in issues}
    children: dict[int | None, list[Issue]] = {}
    for i in issues:
        up = i.parent.number if i.parent is not None and i.parent.number in by_number else None
        children.setdefault(up, []).append(i)
    lines: list[str] = []

    def outline(parent: int | None, indent: int) -> None:
        for i in chain(children.get(parent, [])):
            own = [f"#{n}" for n, still_open in i.blocked_by if still_open]
            note = f" (blocked by {', '.join(own)})" if own else ""
            lines.append(f"{'  ' * indent}#{i.number} [{effective_status(i) or 'no status'}] {i.title}{note}")
            outline(i.number, indent + 1)

    outline(None, 0)
    found = flags(issues)
    lines.append("")
    lines += ["Flags:", *(f"  {f}" for f in found)] if found else ["No flags."]
    return "\n".join(lines)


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
ADD_LABELS = """
mutation($issue: ID!, $labels: [ID!]!) {
  addLabelsToLabelable(input: {labelableId: $issue, labelIds: $labels}) { clientMutationId }
}
"""
REMOVE_LABELS = """
mutation($issue: ID!, $labels: [ID!]!) {
  removeLabelsFromLabelable(input: {labelableId: $issue, labelIds: $labels}) { clientMutationId }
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
REOPEN = """
mutation($issue: ID!) { reopenIssue(input: {issueId: $issue}) { issue { number } } }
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
        raise Failed("Nothing to set: give --priority, --component, --start, --target or --type.")
    run(SET_FIELDS, {"issue": issue.id, "fields": inputs})


def set_components(run: Runner, repo: Repo, issue_id: str, now: Iterable[str], wanted: set[str]) -> None:
    """Makes the issue's component labels `wanted`, from the ones it has `now`: adds what's missing,
    then removes the rest, each by its own id, so no other label is touched."""
    has = set(now)
    for query, names in ((ADD_LABELS, wanted - has), (REMOVE_LABELS, has - wanted)):
        if names:
            run(query, {"issue": issue_id, "labels": [repo.components[n] for n in COMPONENTS if n in names]})


def start(run: Runner, repo: Repo, issue: Issue, today: datetime.date) -> None:
    """Sets an issue In progress, its Start date to today if it has none, and each open ancestor In
    progress, its parent first."""
    set_status(run, repo, issue, "In progress")
    if "Start date" not in issue.fields:
        set_fields(run, issue, field_inputs(repo, dates={"start": "today"}, today=today))
    for up in ancestors(issue):
        if up.open:
            above = load_issue(run, repo, up.number)
            if (above.status or "").lower() != "in progress":
                set_status(run, repo, above, "In progress")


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
        for other in others:
            if related(issue, other):
                raise Failed(
                    f"#{other.number} and #{issue.number} are on one line of descent: a link between an issue and"
                    " its own ancestor or descendant never clears."
                )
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


def add_subs(run: Runner, parent: Issue, children: list[Issue], move: bool = False) -> list[int]:
    """Makes each child a sub-issue of the parent; the parent's type is left alone. Refuses a child
    that would end up past MAX_DEPTH (the parent's level plus the child's own height) or that's the
    parent's ancestor. Every child is checked before anything is written. Returns the children added."""
    current = {s.number for s in parent.subs}
    above = {a.number for a in ancestors(parent)}
    adding: list[Issue] = []
    for child in children:
        if child.number == parent.number:
            raise Failed(f"#{child.number} can't be its own sub-issue.")
        if child.number in current:
            continue
        if child.number in above:
            raise Failed(
                f"#{child.number} is above #{parent.number} (under {under_text(parent)}): it can't go under it."
            )
        if depth(parent) + height(child) > MAX_DEPTH:
            raise Failed(
                f"#{child.number} spans {height(child)} level(s) and #{parent.number} is at level {depth(parent)}:"
                f" under it, it would pass {MAX_DEPTH} levels."
            )
        if child.parent is not None and not move:
            raise Failed(f"#{child.number} is already a sub-issue of #{child.parent.number}; give --move to move it.")
        adding.append(child)
    if len(current) + len(adding) > SUB_ISSUE_CAP:
        raise Failed(f"#{parent.number} would have more than {SUB_ISSUE_CAP} sub-issues (GitHub's cap).")
    for child in adding:
        run(ADD_SUB, {"issue": parent.id, "sub": child.id, "replace": child.parent is not None})
    return [c.number for c in adding]


def remove_subs(run: Runner, parent: Issue, children: list[Issue]) -> list[int]:
    """Takes each child off the parent's sub-issues; one that isn't its sub-issue is refused first."""
    for child in children:
        if child.parent is None or child.parent.number != parent.number:
            raise Failed(f"#{child.number} isn't a sub-issue of #{parent.number}.")
    for child in children:
        run(REMOVE_SUB, {"issue": parent.id, "sub": child.id})
    return [c.number for c in children]


CLOSING = ("done", "not planned", "duplicate")


def sync(run: Runner, repo: Repo, number: int | None = None) -> str:
    """Sets each parent's stored status (or one's and those of the parents beneath it) to the one
    derived from its sub-issues, deepest
    first so each level derives from the one below as it now stands. That closes a finished parent,
    and reopens a closed one that has an open sub-issue; returns what changed."""
    if number is not None:
        root = load_issue(run, repo, number)

        def below(subs: tuple[Sub, ...]) -> list[int]:
            return [n for s in subs for n in ([s.number] if s.subs or s.sub_count else []) + below(s.subs)]

        parents = [root] + [load_issue(run, repo, n) for n in below(root.subs)]
    else:
        opened = all_open_issues(run, repo)
        closed_above = sorted({a.number for i in opened for a in ancestors(i) if not a.open})
        parents = [i for i in opened if i.subs] + [load_issue(run, repo, n) for n in closed_above]
    changed: dict[int, Sub] = {}
    report: list[str] = []
    for p in sorted(parents, key=lambda i: (-depth(i), i.number)):
        derived = derived_status(p, changed)
        if derived is None:
            continue
        stays_open = derived.lower() not in CLOSING
        if p.is_open and derived == p.status:
            continue
        if not p.is_open and not stays_open:
            continue  # a closed parent stays closed unless a sub-issue is open
        if not p.is_open:
            run(REOPEN, {"issue": p.id})
        set_status(run, repo, p, derived)
        changed[p.number] = Sub(p.number, stays_open, derived, derived.lower() == "done")
        was = p.status or "no status"
        report.append(f"#{p.number} {p.title}: {was}{'' if p.is_open else ' (closed)'} -> {derived}")
    return "\n".join(report) or "Every parent's status is as derived."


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
    """Creates an issue with its type, then sets its status, fields and components with the same mutations
    `status` and `set` use, and adds it to its parent (none: a level-1 issue); returns the issue as it
    stands. Every name, and the parent's level, is checked before anything is created."""
    with open(args.body_file, encoding="utf-8") as f:
        body = f.read()
    type_id = pick(repo.types, args.type, "issue type")
    parent = None
    if args.parent is not None:
        parent = load_issue(run, repo, args.parent)
        if depth(parent) >= MAX_DEPTH:
            raise Failed(f"#{parent.number} is at level {depth(parent)}: a sub-issue would pass {MAX_DEPTH} levels.")
        if len(parent.subs) + 1 > SUB_ISSUE_CAP:
            raise Failed(f"#{parent.number} has {SUB_ISSUE_CAP} sub-issues already (GitHub's cap).")
    status_id = pick(repo.statuses, args.status, "status")[0]
    inputs = field_inputs(
        repo,
        priority=args.priority,
        dates=chosen_dates(args),
        today=today,
    )
    components = chosen_components(repo, args.component) if args.component is not None else None
    if any(i.get("delete") for i in inputs) or components == set():
        raise Failed("A new issue has nothing to clear: leave `none` out.")
    issue_input = {"repositoryId": repo.id, "title": args.title, "body": body, "issueTypeId": type_id}
    created = run(CREATE, {"input": issue_input})["createIssue"]["issue"]
    run(SET_STATUS, {"issue": created["id"], "status": status_id, "duplicate": None})
    if inputs:
        run(SET_FIELDS, {"issue": created["id"], "fields": inputs})
    if components:
        set_components(run, repo, created["id"], (), components)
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
    where.add_argument("--under", type=int, help="every issue under this one, at any depth")
    ls.add_argument("--ready", action="store_true", help="leave out the waiting issues")
    sub.add_parser("tree", help="the open issues as an outline, and what breaks the conventions")
    sub.add_parser("show", help="an issue's status and fields").add_argument("number", type=int)
    s = sub.add_parser("status", help="set an issue's status")
    s.add_argument("number", type=int)
    s.add_argument("status")
    s.add_argument("--of", type=int, help="the issue a Duplicate duplicates")
    sub.add_parser("start", help="In progress, Start date today if empty, open ancestors In progress").add_argument(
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
        q.add_argument(
            "--component", help=f"comma-separated, every part it touches: {', '.join(COMPONENTS)} (none clears)"
        )
        q.add_argument("--start", help="YYYY-MM-DD, today or none")
        q.add_argument("--target", help="YYYY-MM-DD, today or none")

    f = sub.add_parser("set", help="set an issue's fields")
    f.add_argument("number", type=int)
    f.add_argument("--type", help="the issue type: Task, Feature or Bug")
    add_fields(f)
    c = sub.add_parser("create", help="create an issue with its spec, status and fields")
    c.add_argument("--title", required=True)
    c.add_argument("--body-file", required=True, help="the spec, in the template's sections")
    c.add_argument("--type", default="Task", help="Task, Feature or Bug (default Task)")
    c.add_argument("--parent", type=int, help="the parent it's a sub-issue of (none: a level-1 issue)")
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
        found = open_issues(run, repo, args.status, parent=args.parent, under=args.under, ready=args.ready)
        return "\n".join(one_line(i) for i in found) or "No open issues match."
    if args.command == "tree":
        return tree(run, repo)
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
        inputs = field_inputs(
            repo,
            priority=args.priority,
            dates=chosen_dates(args),
            today=today,
        )
        if args.type is not None:
            pick(repo.types, args.type, "issue type")  # checked before anything is written
        components = chosen_components(repo, args.component) if args.component is not None else None
        if inputs or (args.type is None and components is None):
            set_fields(run, issue, inputs)
        if components is not None:
            set_components(run, repo, issue.id, issue.components, components)
        if args.type is not None:
            set_type(run, repo, issue, args.type)
    elif args.command == "start":
        start(run, repo, issue, today)
    elif args.command == "sub":
        text = args.add if args.add is not None else args.remove
        children = [load_issue(run, repo, n) for n in numbers(text, "the issues")]
        if args.add is not None:
            add_subs(run, issue, children, args.move)
        else:
            if args.move:
                raise Failed("--move goes with --add.")
            removed = remove_subs(run, issue, children)
            note = ", ".join(f"#{n}" for n in removed)
            return describe(load_issue(run, repo, args.number)) + (
                f"\n{note}: now at level 1; give each a parent if it belongs under one."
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
