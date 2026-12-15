"""Reads and sets an issue's status and issue fields, and creates issues, through `gh api graphql`.

    uv run python .claude/skills/issue/issue.py list [--status Todo] [--milestone M]
    uv run python .claude/skills/issue/issue.py show <n>
    uv run python .claude/skills/issue/issue.py status <n> "<Status>" [--of <m>]
    uv run python .claude/skills/issue/issue.py set <n> [--priority P] [--component A,B] [--start D] [--target D]
    uv run python .claude/skills/issue/issue.py start <n>
    uv run python .claude/skills/issue/issue.py create --title T --body-file F [--type Task] [--milestone M]
        [--status Backlog] [--priority P] [--component A,B] [--start D] [--target D]
    uv run python .claude/skills/issue/issue.py block <n> --by <m>[,<k>]     (and `unblock`, the same way)
    uv run python .claude/skills/issue/issue.py report <milestone> --body-file F

`block` records that issue n can't be built until m is (a native blocked-by link); `unblock` removes
the link. `report` puts the file's text into the milestone's description as its "Batch run" block,
between markers, replacing the block an earlier run left there and keeping the rest.

Statuses: Draft, Backlog, Todo, In progress, In review, Done, Not planned, Duplicate (with --of, the
issue it duplicates). Dates are YYYY-MM-DD or `today`; `none` clears a field. `start` sets the issue
In progress and its Start date to today if it has none. Names match case-insensitively.

Everything works on the issue itself (native statuses and issue fields); issues alone track the
work, so it needs no project scope and touches no project. The repository is the one `gh` sees from here.
"""

import argparse
import datetime
import io
import json
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

# Runs one GraphQL query with its variables and returns the response's `data`.
Runner = Callable[[str, dict[str, Any]], dict[str, Any]]
# Sends one REST request (method, path, JSON fields); for what GraphQL can't do, a milestone's description.
RestRunner = Callable[[str, str, dict[str, Any]], None]

DATE_FIELDS = {"start": "Start date", "target": "Target date"}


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
    milestones: dict[str, str]  # milestone title (lower case) and number -> id
    milestone_titles: dict[str, str]  # milestone title (lower case) and number -> its title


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


def gh_rest(method: str, path: str, fields: dict[str, Any]) -> None:
    """Sends a REST request through `gh api`, its fields passed as JSON on stdin."""
    done = subprocess.run(
        ["gh", "api", "-X", method, path, "--input", "-"],
        input=json.dumps(fields),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if done.returncode != 0:
        raise Failed(f"gh api {method} {path} failed: {done.stderr.strip() or done.stdout.strip()}")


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
    issueTypes(first: 20) { nodes { id name } }
    milestones(first: 100, states: OPEN) { nodes { id number title } }
  }
}
"""

KINDS = {"IssueFieldSingleSelect": "single", "IssueFieldMultiSelect": "multi", "IssueFieldDate": "date"}


def load_repo(run: Runner, owner: str, name: str) -> Repo:
    """The repository's ids: its statuses, issue fields and their options, issue types and milestones."""
    data = run(REPO_QUERY, {"owner": owner, "name": name})["repository"]
    fields: dict[str, Field] = {}
    for node in data["issueFields"]["nodes"]:
        kind = KINDS.get(node["__typename"])
        if kind is None:
            continue
        options = {o["name"].lower(): o["id"] for o in node.get("options", [])}
        fields[node["name"].lower()] = Field(node["id"], node["name"], kind, options)
    milestones: dict[str, str] = {}
    titles: dict[str, str] = {}
    for m in data["milestones"]["nodes"]:
        for key in (m["title"].lower(), str(m["number"])):
            milestones[key] = m["id"]
            titles[key] = m["title"]
    return Repo(
        id=data["id"],
        owner=owner,
        name=name,
        statuses={s["name"].lower(): (s["id"], s["name"]) for s in data["planningStatuses"]["nodes"]},
        fields=fields,
        types={t["name"].lower(): t["id"] for t in data["issueTypes"]["nodes"]},
        milestones=milestones,
        milestone_titles=titles,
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


def field_inputs(
    repo: Repo,
    *,
    priority: str | None = None,
    component: str | None = None,
    dates: dict[str, str] | None = None,
    today: datetime.date,
) -> list[dict[str, Any]]:
    """The issueFields input for setIssueFieldValue or createIssue, from names and dates."""
    inputs: list[dict[str, Any]] = []
    if priority is not None:
        field = pick(repo.fields, "priority", "issue field")
        if priority.lower() == "none":
            inputs.append({"fieldId": field.id, "delete": True})
        else:
            inputs.append({"fieldId": field.id, "singleSelectOptionId": pick(field.options, priority, "Priority")})
    if component is not None:
        field = pick(repo.fields, "component", "issue field")
        if component.lower() == "none":
            inputs.append({"fieldId": field.id, "delete": True})
        else:
            ids = [pick(field.options, c, "Component") for c in component.split(",") if c.strip()]
            inputs.append({"fieldId": field.id, "multiSelectOptionIds": ids})
    for key, value in (dates or {}).items():
        field = pick(repo.fields, DATE_FIELDS[key], "issue field")
        date = parse_date(value, today)
        inputs.append(
            {"fieldId": field.id, "delete": True} if date is None else {"fieldId": field.id, "dateValue": date}
        )
    return inputs


ISSUE_SELECTION = """
      id number title state stateReason url
      status { name }
      milestone { number title }
      blockedBy(first: 50) { nodes { number state } }
      issueFieldValues(first: 20) { nodes { __typename
        ... on IssueFieldSingleSelectValue { name field { ... on IssueFieldSingleSelect { name } } }
        ... on IssueFieldMultiSelectValue { options { name } field { ... on IssueFieldMultiSelect { name } } }
        ... on IssueFieldDateValue { value field { ... on IssueFieldDate { name } } } } }
"""
ISSUE_QUERY = (
    "query($owner: String!, $name: String!, $number: Int!) {"
    " repository(owner: $owner, name: $name) { issue(number: $number) {" + ISSUE_SELECTION + "} } }"
)
OPEN_ISSUES_QUERY = (
    "query($owner: String!, $name: String!, $after: String) {"
    " repository(owner: $owner, name: $name) {"
    " issues(first: 100, after: $after, states: OPEN) { pageInfo { hasNextPage endCursor } nodes {"
    + ISSUE_SELECTION
    + "} } } }"
)


@dataclass(frozen=True)
class Issue:
    id: str
    number: int
    title: str
    state: str
    url: str
    status: str | None
    fields: dict[str, str]  # field name -> value as text
    milestone: str | None = None  # its title
    blocked_by: tuple[tuple[int, bool], ...] = ()  # (number, still open) of each issue blocking it


def load_issue(run: Runner, repo: Repo, number: int) -> Issue:
    """An issue's status and its issue fields' values."""
    data = run(ISSUE_QUERY, {"owner": repo.owner, "name": repo.name, "number": number})["repository"]["issue"]
    if data is None:
        raise Failed(f"There's no issue #{number}.")
    return to_issue(data)


def to_issue(data: dict[str, Any]) -> Issue:
    """An issue from the fields ISSUE_SELECTION asks for."""
    fields: dict[str, str] = {}
    for node in data["issueFieldValues"]["nodes"]:
        field = (node.get("field") or {}).get("name")
        if not field:
            continue
        if node["__typename"] == "IssueFieldSingleSelectValue":
            fields[field] = node["name"]
        elif node["__typename"] == "IssueFieldMultiSelectValue":
            fields[field] = ", ".join(o["name"] for o in node["options"])
        elif node["__typename"] == "IssueFieldDateValue":
            fields[field] = node["value"]
    state = data["state"] + (f" ({data['stateReason']})" if data.get("stateReason") else "")
    status = (data.get("status") or {}).get("name")
    milestone = (data.get("milestone") or {}).get("title")
    blocked_by = tuple((b["number"], b["state"] == "OPEN") for b in (data.get("blockedBy") or {}).get("nodes", []))
    return Issue(data["id"], data["number"], data["title"], state, data["url"], status, fields, milestone, blocked_by)


PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def open_issues(run: Runner, repo: Repo, status: str | None, milestone: str | None = None) -> list[Issue]:
    """The open issues, with the given status and in the given milestone if given, in the order to
    take them: by Priority (High first, none last), then the earliest Target date (none last), then number."""
    wanted = pick(repo.statuses, status, "status")[1] if status else None
    in_milestone = milestone_title(repo, milestone) if milestone else None
    issues: list[Issue] = []
    after: str | None = None
    while True:
        page = run(OPEN_ISSUES_QUERY, {"owner": repo.owner, "name": repo.name, "after": after})
        found = page["repository"]["issues"]
        issues += [to_issue(node) for node in found["nodes"]]
        if not found["pageInfo"]["hasNextPage"]:
            break
        after = found["pageInfo"]["endCursor"]
    if wanted is not None:
        issues = [i for i in issues if i.status == wanted]
    if in_milestone is not None:
        issues = [i for i in issues if i.milestone == in_milestone]

    def order(issue: Issue) -> tuple[int, str, int]:
        priority = PRIORITY_ORDER.get(issue.fields.get("Priority", "").lower(), len(PRIORITY_ORDER))
        return priority, issue.fields.get("Target date", "9999-12-31"), issue.number

    return sorted(issues, key=order)


def one_line(issue: Issue) -> str:
    """An issue in one line, for lists."""
    f = issue.fields
    extras = [f.get("Priority", "no priority"), f.get("Component", "no component")]
    if "Target date" in f:
        extras.append(f"target {f['Target date']}")
    blockers = [n for n, still_open in issue.blocked_by if still_open]
    if blockers:
        extras.append("blocked by " + ", ".join(f"#{n}" for n in blockers))
    return f"#{issue.number} [{issue.status or 'no status'}] {issue.title} ({'; '.join(extras)})"


def describe(issue: Issue) -> str:
    """An issue's status and fields, one per line."""
    lines = [f"#{issue.number} {issue.title}", f"  {issue.url}", f"  State: {issue.state}"]
    lines.append(f"  Status: {issue.status or '(none)'}")
    known = ("Priority", "Component", "Start date", "Target date")
    lines += [f"  {name}: {issue.fields.get(name, '(none)')}" for name in known]
    lines += [f"  {name}: {value}" for name, value in sorted(issue.fields.items()) if name not in known]
    lines.append(f"  Milestone: {issue.milestone or '(none)'}")
    blockers = [f"#{n}" + ("" if still_open else " (closed)") for n, still_open in issue.blocked_by]
    lines.append(f"  Blocked by: {', '.join(blockers) or '(none)'}")
    return "\n".join(lines)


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
        raise Failed("Nothing to set: give --priority, --component, --start or --target.")
    run(SET_FIELDS, {"issue": issue.id, "fields": inputs})


def start(run: Runner, repo: Repo, issue: Issue, today: datetime.date) -> None:
    """Sets an issue In progress, and its Start date to today if it has none."""
    set_status(run, repo, issue, "In progress")
    if "Start date" not in issue.fields:
        set_fields(run, issue, field_inputs(repo, dates={"start": "today"}, today=today))


def blockers(text: str, number: int) -> list[int]:
    """The issue numbers in `--by`, comma-separated, with or without `#`; an issue can't block itself."""
    try:
        found = [int(part.strip().lstrip("#")) for part in text.split(",") if part.strip()]
    except ValueError:
        raise Failed(f"Not a list of issue numbers: {text!r}.") from None
    if not found:
        raise Failed("Give --by the issue or issues that block it.")
    if number in found:
        raise Failed(f"#{number} can't block itself.")
    return list(dict.fromkeys(found))


def set_blocked_by(run: Runner, repo: Repo, issue: Issue, by: str, add: bool) -> None:
    """Adds (or removes) a native blocked-by link from the issue to each issue in `by`; links already
    there (or already gone) are left alone."""
    linked = {n for n, _ in issue.blocked_by}
    for number in blockers(by, issue.number):
        if (number in linked) == add:
            continue
        blocking = load_issue(run, repo, number)
        run(BLOCK if add else UNBLOCK, {"issue": issue.id, "blocking": blocking.id})


BLOCK_START = "<!-- batch-run -->"
BLOCK_END = "<!-- /batch-run -->"


def with_report(description: str, report: str) -> str:
    """The milestone's description with its batch-run block set to `report`: the old block (between
    the markers) is replaced, or, if there is none, the block is added at the end."""
    if BLOCK_START in report or BLOCK_END in report:
        raise Failed("The report can't contain the batch-run markers.")
    block = f"{BLOCK_START}\n{report.strip()}\n{BLOCK_END}"
    start = description.find(BLOCK_START)
    end = description.find(BLOCK_END, start) if start != -1 else description.find(BLOCK_END)
    if start != -1 and end > start:
        return description[:start] + block + description[end + len(BLOCK_END) :]
    if (start == -1) != (end == -1) or start > end:
        raise Failed("The milestone's description has a broken batch-run block: fix its markers by hand.")
    return (description.rstrip() + "\n\n" + block) if description.strip() else block


def milestone_title(repo: Repo, milestone: str) -> str:
    """An open milestone's exact title, from its title (any case) or number."""
    pick(repo.milestones, milestone, "open milestone")
    return repo.milestone_titles[milestone.strip().lower()]


MILESTONE_QUERY = """
query($id: ID!) { node(id: $id) { ... on Milestone { number title description } } }
"""


def milestone_report(run: Runner, rest: RestRunner, repo: Repo, milestone: str, body_file: str) -> str:
    """Puts the report into the milestone's description as its batch-run block; returns the new description."""
    with open(body_file, encoding="utf-8") as f:
        report = f.read()
    if not report.strip():
        raise Failed("The report is empty.")
    node = run(MILESTONE_QUERY, {"id": pick(repo.milestones, milestone, "open milestone")})["node"]
    description = with_report(node.get("description") or "", report)
    rest("PATCH", f"repos/{repo.owner}/{repo.name}/milestones/{node['number']}", {"description": description})
    return f"Milestone {node['title']!r}, its description now:\n\n{description}"


def create(run: Runner, repo: Repo, args: argparse.Namespace, today: datetime.date) -> str:
    """Creates an issue with its type and milestone, then sets its status and fields with the same
    mutations `status` and `set` use; returns the issue as it stands. Every name is checked before
    anything is created."""
    with open(args.body_file, encoding="utf-8") as f:
        body = f.read()
    issue_input: dict[str, Any] = {
        "repositoryId": repo.id,
        "title": args.title,
        "body": body,
        "issueTypeId": pick(repo.types, args.type, "issue type"),
    }
    if args.milestone:
        issue_input["milestoneId"] = pick(repo.milestones, args.milestone, "open milestone")
    status_id = pick(repo.statuses, args.status, "status")[0]
    inputs = field_inputs(repo, priority=args.priority, component=args.component, dates=chosen_dates(args), today=today)
    if any(i.get("delete") for i in inputs):
        raise Failed("A new issue has nothing to clear: leave `none` out.")
    created = run(CREATE, {"input": issue_input})["createIssue"]["issue"]
    run(SET_STATUS, {"issue": created["id"], "status": status_id, "duplicate": None})
    if inputs:
        run(SET_FIELDS, {"issue": created["id"], "fields": inputs})
    return describe(load_issue(run, repo, created["number"]))


def chosen_dates(args: argparse.Namespace) -> dict[str, str]:
    """The date options given, by key."""
    return {key: getattr(args, key) for key in DATE_FIELDS if getattr(args, key) is not None}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="issue.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    ls = sub.add_parser("list", help="open issues, in the order to take them")
    ls.add_argument("--status")
    ls.add_argument("--milestone", help="an open milestone's title or number")
    sub.add_parser("show", help="an issue's status and fields").add_argument("number", type=int)
    s = sub.add_parser("status", help="set an issue's status")
    s.add_argument("number", type=int)
    s.add_argument("status")
    s.add_argument("--of", type=int, help="the issue a Duplicate duplicates")
    sub.add_parser("start", help="In progress, and Start date today if empty").add_argument("number", type=int)
    for name, what in (("block", "add blocked-by links"), ("unblock", "remove blocked-by links")):
        b = sub.add_parser(name, help=what)
        b.add_argument("number", type=int)
        b.add_argument("--by", required=True, help="the blocking issues, comma-separated")
    r = sub.add_parser("report", help="set a milestone's batch-run block")
    r.add_argument("milestone", help="an open milestone's title or number")
    r.add_argument("--body-file", required=True, help="the report")

    def add_fields(q: argparse.ArgumentParser) -> None:
        q.add_argument("--priority", help="High, Medium or Low (none clears)")
        q.add_argument("--component", help="comma-separated: Model, FEM, Engine, Cabinet, Repo (none clears)")
        q.add_argument("--start", help="YYYY-MM-DD, today or none")
        q.add_argument("--target", help="YYYY-MM-DD, today or none")

    f = sub.add_parser("set", help="set an issue's fields")
    f.add_argument("number", type=int)
    add_fields(f)
    c = sub.add_parser("create", help="create an issue with its spec, status and fields")
    c.add_argument("--title", required=True)
    c.add_argument("--body-file", required=True, help="the spec, in the template's sections")
    c.add_argument("--type", default="Task", help="Task, Feature or Bug (default Task)")
    c.add_argument("--milestone", help="an open milestone's title or number")
    c.add_argument("--status", default="Backlog", help="default Backlog; Draft if the spec is incomplete")
    add_fields(c)
    return p


def run_command(argv: Sequence[str], run: Runner, repo: Repo, today: datetime.date, rest: RestRunner = gh_rest) -> str:
    """Runs one command and returns what to print: the issue as it is afterwards."""
    args = parser().parse_args(argv)
    if args.command == "create":
        return create(run, repo, args, today)
    if args.command == "report":
        return milestone_report(run, rest, repo, args.milestone, args.body_file)
    if args.command == "list":
        found = open_issues(run, repo, args.status, args.milestone)
        return "\n".join(one_line(i) for i in found) or "No open issues match."
    issue = load_issue(run, repo, args.number)
    if args.command == "status":
        set_status(run, repo, issue, args.status, args.of)
    elif args.command == "set":
        inputs = field_inputs(
            repo, priority=args.priority, component=args.component, dates=chosen_dates(args), today=today
        )
        set_fields(run, issue, inputs)
    elif args.command == "start":
        start(run, repo, issue, today)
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
