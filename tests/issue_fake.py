"""A fake GitHub for the issue helper's and the migration's tests: it answers their GraphQL queries
from a table of issues and milestones, applies their mutations to that table, and records them."""

from dataclasses import dataclass, field
from typing import Any

from issue import Failed

STATUSES = ("Draft", "Backlog", "Todo", "In progress", "In review", "Done", "Not planned", "Duplicate")
CLOSING = {"Done": "COMPLETED", "Not planned": "NOT_PLANNED", "Duplicate": "DUPLICATE"}
WORKSTREAMS = (
    "Repo", "CAD parts", "Geometry", "Motion", "Cabinet look", "Cabinet build", "Hearing", "String physics",
    "Engine sound", "Engine platforms",
)  # fmt: skip
COMPONENTS = ("Model", "FEM", "Engine", "Cabinet", "Hearing", "Repo")
FIELD_NAMES = {
    "F-pri": "Priority",
    "F-start": "Start date",
    "F-target": "Target date",
    "F-comp": "Component",
    "F-ws": "Workstream",
}


def options(prefix: str, names: tuple[str, ...]) -> list[dict[str, str]]:
    return [{"id": f"{prefix}-{n}", "name": n} for n in names]


REPO_DATA = {
    "repository": {
        "id": "R1",
        "planningStatuses": {"nodes": [{"id": f"S-{n}", "name": n} for n in STATUSES]},
        "issueFields": {
            "nodes": [
                {
                    "__typename": "IssueFieldSingleSelect",
                    "id": "F-pri",
                    "name": "Priority",
                    "options": options("P", ("High", "Medium", "Low")),
                },
                {"__typename": "IssueFieldDate", "id": "F-start", "name": "Start date"},
                {"__typename": "IssueFieldDate", "id": "F-target", "name": "Target date"},
                {
                    "__typename": "IssueFieldMultiSelect",
                    "id": "F-comp",
                    "name": "Component",
                    "options": options("C", COMPONENTS),
                },
                {
                    "__typename": "IssueFieldSingleSelect",
                    "id": "F-ws",
                    "name": "Workstream",
                    "options": options("W", WORKSTREAMS),
                },
                {"__typename": "IssueFieldText", "id": "F-text", "name": "Notes"},
            ]
        },
        "issueTypes": {"nodes": [{"id": f"T-{n}", "name": n} for n in ("Task", "Bug", "Feature", "Epic")]},
    }
}


@dataclass
class Rec:
    """An issue as the fake holds it."""

    number: int
    status: str | None = "Backlog"
    title: str = ""
    body: str = ""
    state: str = "OPEN"
    reason: str | None = None
    type: str = "Task"
    fields: dict[str, str] = field(default_factory=dict)
    parent: int | None = None
    blocked_by: list[int] = field(default_factory=list)
    milestone: int | None = None

    def __post_init__(self) -> None:
        self.title = self.title or f"Issue {self.number}"


def issue(
    number: int,
    status: str | None = "Backlog",
    *,
    priority: str | None = None,
    component: str | None = None,
    workstream: str | None = None,
    start: str | None = None,
    target: str | None = None,
    parent: int | None = None,
    blocked_by: tuple[int, ...] = (),
    milestone: int | None = None,
    title: str = "",
    body: str = "",
    kind: str = "Task",
) -> Rec:
    """An issue for the fake; one with a closing status (Done, Not planned, Duplicate) is closed."""
    named = (
        ("Priority", priority),
        ("Component", component),
        ("Workstream", workstream),
        ("Start date", start),
        ("Target date", target),
    )
    fields = {k: v for k, v in named if v is not None}
    closed = (status or "") in CLOSING
    return Rec(
        number,
        status,
        title,
        body,
        "CLOSED" if closed else "OPEN",
        CLOSING.get(status or ""),
        kind,
        fields,
        parent,
        list(blocked_by),
        milestone,
    )


class FakeGitHub:
    """Answers the helper's queries from its issues and milestones, applies and records its mutations.
    `fail_at`: the write (counted from 1, REST included) that fails, `fail_times` times running, with
    `fail_message` (a rate limit by default)."""

    def __init__(self, issues: list[Rec], milestones: list[dict[str, Any]] | None = None) -> None:
        self.issues = {i.number: i for i in issues}
        self.milestones = {m["number"]: {"state": "OPEN", "description": "", **m} for m in milestones or []}
        self.mutations: list[tuple[str, dict[str, Any]]] = []
        self.fail_at: int | None = None
        self.fail_times = 1
        self.fail_message = "GitHub said: You have exceeded a secondary rate limit."
        self.next_number = max([98, *self.issues]) + 1

    # --- reading ---

    def values(self, rec: Rec) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        for name, value in rec.fields.items():
            if name in ("Priority", "Workstream"):
                nodes.append({"__typename": "IssueFieldSingleSelectValue", "name": value, "field": {"name": name}})
            elif name == "Component":
                opts = [{"name": v.strip()} for v in value.split(",")]
                nodes.append({"__typename": "IssueFieldMultiSelectValue", "options": opts, "field": {"name": name}})
            else:
                nodes.append({"__typename": "IssueFieldDateValue", "value": value, "field": {"name": name}})
        return {"nodes": nodes}

    def links(self, numbers: list[int]) -> dict[str, Any]:
        return {"totalCount": len(numbers), "nodes": [{"number": n, "state": self.issues[n].state} for n in numbers]}

    def node(self, rec: Rec) -> dict[str, Any]:
        subs = [r for r in self.issues.values() if r.parent == rec.number]
        parent = self.issues.get(rec.parent) if rec.parent else None
        blocking = [r.number for r in self.issues.values() if rec.number in r.blocked_by]
        milestone = self.milestones.get(rec.milestone) if rec.milestone else None
        return {
            "id": f"I-{rec.number}",
            "number": rec.number,
            "title": rec.title,
            "body": rec.body,
            "state": rec.state,
            "stateReason": rec.reason,
            "url": f"https://github.com/o/r/issues/{rec.number}",
            "status": {"name": rec.status} if rec.status else None,
            "issueType": {"name": rec.type},
            "blockedBy": self.links(rec.blocked_by),
            "blocking": {"totalCount": len(blocking)},
            "parent": (
                {
                    "number": parent.number,
                    "state": parent.state,
                    "blockedBy": self.links(parent.blocked_by),
                    "issueFieldValues": self.values(parent),
                }
                if parent
                else None
            ),
            "subIssues": {
                "totalCount": len(subs),
                "nodes": [
                    {"number": s.number, "state": s.state, "stateReason": s.reason, "status": {"name": s.status}}
                    for s in subs
                ],
            },
            "issueFieldValues": self.values(rec),
            "milestone": {"number": milestone["number"], "title": milestone["title"]} if milestone else None,
        }

    def by_id(self, node_id: str) -> Rec:
        return self.issues[int(node_id.removeprefix("I-"))]

    def __call__(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "planningStatuses" in query:
            return REPO_DATA
        if "milestones(" in query:
            nodes = [
                {"number": n, "title": m["title"], "description": m["description"]}
                for n, m in sorted(self.milestones.items())
                if m["state"] == "OPEN"
            ]
            page = {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": nodes}
            return {"repository": {"milestones": page}}
        if "issues(first" in query:
            nodes = [self.node(r) for r in self.issues.values() if r.state == "OPEN"]
            return {"repository": {"issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": nodes}}}
        if "issue(number" in query:
            rec = self.issues.get(variables["number"])
            return {"repository": {"issue": self.node(rec) if rec else None}}
        return self.mutate(query, variables)

    # --- writing ---

    def count(self, name: str, variables: dict[str, Any]) -> None:
        if self.fail_at is not None and len(self.mutations) + 1 == self.fail_at and self.fail_times > 0:
            self.fail_times -= 1
            raise Failed(self.fail_message)
        self.mutations.append((name, variables))

    def mutate(self, query: str, v: dict[str, Any]) -> dict[str, Any]:
        names = (
            "setIssueStatus", "setIssueFieldValue", "createIssue", "addBlockedBy", "removeBlockedBy", "addSubIssue",
            "removeSubIssue", "updateIssueIssueType", "updateIssue",
        )  # fmt: skip
        name = next(m for m in names if m + "(" in query)
        self.count(name, v)
        if name == "createIssue":
            i = v["input"]
            rec = Rec(self.next_number, None, i["title"], i["body"], type=kind_of(i["issueTypeId"]))
            self.issues[rec.number] = rec
            self.next_number += 1
            return {"createIssue": {"issue": {"id": f"I-{rec.number}", "number": rec.number, "url": ""}}}
        rec = self.by_id(v["issue"])
        if name == "setIssueStatus":
            rec.status = v["status"].removeprefix("S-")
            rec.state, rec.reason = ("CLOSED", CLOSING[rec.status]) if rec.status in CLOSING else ("OPEN", None)
        elif name == "setIssueFieldValue":
            for f in v["fields"]:
                fname = FIELD_NAMES[f["fieldId"]]
                if f.get("delete"):
                    rec.fields.pop(fname, None)
                elif "singleSelectOptionId" in f:
                    rec.fields[fname] = f["singleSelectOptionId"].split("-", 1)[1]
                elif "multiSelectOptionIds" in f:
                    rec.fields[fname] = ", ".join(o.split("-", 1)[1] for o in f["multiSelectOptionIds"])
                else:
                    rec.fields[fname] = f["dateValue"]
        elif name == "addBlockedBy":
            rec.blocked_by.append(self.by_id(v["blocking"]).number)
        elif name == "removeBlockedBy":
            rec.blocked_by.remove(self.by_id(v["blocking"]).number)
        elif name == "addSubIssue":
            child = self.by_id(v["sub"])
            if child.parent is not None and not v.get("replace"):
                raise Failed("GitHub said: the issue already has a parent")
            child.parent = rec.number
        elif name == "removeSubIssue":
            self.by_id(v["sub"]).parent = None
        elif name == "updateIssueIssueType":
            rec.type = kind_of(v["type"])
        elif name == "updateIssue":
            rec.body = v["body"]
        return {name: {"issue": {"number": rec.number}}}

    def send(self, method: str, path: str, fields: dict[str, Any]) -> None:
        """The REST runner: an issue's milestone, or a milestone's state."""
        self.count("rest", {"method": method, "path": path, **fields})
        number = int(path.rsplit("/", 1)[1])
        if "/issues/" in path:
            self.issues[number].milestone = fields["milestone"]
        else:
            self.milestones[number].update({"state": "OPEN" if fields["state"] == "open" else "CLOSED"})

    def names(self) -> list[str]:
        """The writes made, by name, in order."""
        return [m[0] for m in self.mutations]


def kind_of(type_id: str) -> str:
    return type_id.removeprefix("T-")
