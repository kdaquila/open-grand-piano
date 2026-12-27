"""A fake GitHub for the issue helper's tests: it answers its GraphQL queries from a table of issues,
applies its mutations to that table, and records them."""

from dataclasses import dataclass, field
from typing import Any

from issue import Failed

STATUSES = ("Draft", "Backlog", "Todo", "In progress", "In review", "Done", "Not planned", "Duplicate")
CLOSING = {"Done": "COMPLETED", "Not planned": "NOT_PLANNED", "Duplicate": "DUPLICATE"}
WORKSTREAMS = (
    "Repo", "CAD parts", "Geometry", "Motion", "Cabinet look", "Cabinet build", "Hearing", "String physics",
    "Engine sound", "Engine platforms",
)  # fmt: skip
LABELS = (
    "bug", "piano-geometry", "acoustic-simulation", "virtual-instrument", "piano-furniture", "hearing-test",
    "housekeeping",
)  # fmt: skip
FIELD_NAMES = {
    "F-pri": "Priority",
    "F-start": "Start date",
    "F-target": "Target date",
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
                {"__typename": "IssueFieldMultiSelect"},  # a kind the query asks nothing more of
                {
                    "__typename": "IssueFieldSingleSelect",
                    "id": "F-ws",
                    "name": "Workstream",
                    "options": options("W", WORKSTREAMS),
                },
                {"__typename": "IssueFieldText", "id": "F-text", "name": "Notes"},
            ]
        },
        "issueTypes": {"nodes": [{"id": f"T-{n}", "name": n} for n in ("Task", "Bug", "Feature")]},
        "labels": {"nodes": options("L", LABELS)},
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
    labels: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.title = self.title or f"Issue {self.number}"


def issue(
    number: int,
    status: str | None = "Backlog",
    *,
    priority: str | None = None,
    labels: tuple[str, ...] = (),
    workstream: str | None = None,
    start: str | None = None,
    target: str | None = None,
    parent: int | None = None,
    blocked_by: tuple[int, ...] = (),
    title: str = "",
    body: str = "",
    kind: str = "Task",
) -> Rec:
    """An issue for the fake; one with a closing status (Done, Not planned, Duplicate) is closed."""
    named = (
        ("Priority", priority),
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
        list(labels),
    )


class FakeGitHub:
    """Answers the helper's queries from its issues, applies and records its mutations.
    `fail_at`: the write (counted from 1) that fails, `fail_times` times running, with
    `fail_message` (a rate limit by default). It lists closed issues too when the query asks for them,
    `page_size` a page."""

    def __init__(self, issues: list[Rec]) -> None:
        self.issues = {i.number: i for i in issues}
        self.mutations: list[tuple[str, dict[str, Any]]] = []
        self.fail_at: int | None = None
        self.fail_times = 1
        self.fail_message = "GitHub said: You have exceeded a secondary rate limit."
        self.next_number = max([98, *self.issues]) + 1
        self.page_size: int | None = None  # issues per page of a list query (None: all in one)

    # --- reading ---

    def values(self, rec: Rec) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        for name, value in rec.fields.items():
            if name in ("Priority", "Workstream"):
                nodes.append({"__typename": "IssueFieldSingleSelectValue", "name": value, "field": {"name": name}})
            else:
                nodes.append({"__typename": "IssueFieldDateValue", "value": value, "field": {"name": name}})
        return {"nodes": nodes}

    def links(self, numbers: list[int]) -> dict[str, Any]:
        return {"totalCount": len(numbers), "nodes": [{"number": n, "state": self.issues[n].state} for n in numbers]}

    def subs_of(self, number: int) -> list[Rec]:
        return [r for r in self.issues.values() if r.parent == number]

    def ancestor(self, number: int | None, level: int) -> dict[str, Any] | None:
        """The parent chain as ISSUE_SELECTION reads it: the parent with its blockers and fields, the
        grandparent with its blockers, the great-grandparent's number and state."""
        rec = self.issues.get(number) if number else None
        if rec is None:
            return None
        found: dict[str, Any] = {"number": rec.number, "state": rec.state}
        if level < 3:
            found["blockedBy"] = self.links(rec.blocked_by)
            found["parent"] = self.ancestor(rec.parent, level + 1)
        if level == 1:
            found["issueFieldValues"] = self.values(rec)
        return found

    def sub_nodes(self, number: int, levels: int) -> dict[str, Any]:
        """Sub-issues `levels` deep, the deepest with their count only."""
        subs = self.subs_of(number)
        if levels == 0:
            return {"totalCount": len(subs)}
        return {
            "totalCount": len(subs),
            "nodes": [
                {
                    "number": s.number,
                    "state": s.state,
                    "stateReason": s.reason,
                    "status": {"name": s.status},
                    **({"subIssues": self.sub_nodes(s.number, levels - 1)} if levels > 1 else {}),
                }
                for s in subs
            ],
        }

    def node(self, rec: Rec, deep: bool = False) -> dict[str, Any]:
        """An issue as ISSUE_SELECTION reads it, or, `deep`, as ISSUE_QUERY does (sub-issues two deep)."""
        blocking = [r.number for r in self.issues.values() if rec.number in r.blocked_by]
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
            "labels": {"nodes": [{"name": n} for n in rec.labels]},
            "blockedBy": self.links(rec.blocked_by),
            "blocking": {"totalCount": len(blocking)},
            "parent": self.ancestor(rec.parent, 1),
            "subIssues": self.sub_nodes(rec.number, 3 if deep else 1),
            "issueFieldValues": self.values(rec),
        }

    def by_id(self, node_id: str) -> Rec:
        return self.issues[int(node_id.removeprefix("I-"))]

    def __call__(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "mutation" not in query and "body }" not in query and "labels(first: 100)" not in query:
            raise AssertionError("the query doesn't ask for labels, so GitHub wouldn't give them")
        if "planningStatuses" in query:
            return REPO_DATA
        if "issues(first" in query:
            wanted = ("OPEN", "CLOSED") if "CLOSED" in query else ("OPEN",)
            found = [self.node(r) for r in self.issues.values() if r.state in wanted]
            start = int(variables.get("after") or 0)
            end = start + (self.page_size or len(found))
            more = end < len(found)
            info = {"hasNextPage": more, "endCursor": str(end) if more else None}
            return {"repository": {"issues": {"pageInfo": info, "nodes": found[start:end]}}}
        if "issue(number" in query:
            rec = self.issues.get(variables["number"])
            return {"repository": {"issue": self.node(rec, deep=True) if rec else None}}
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
            "removeSubIssue", "updateIssueIssueType", "updateIssue", "reopenIssue",
            "addLabelsToLabelable", "removeLabelsFromLabelable",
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
                else:
                    rec.fields[fname] = f["dateValue"]
        elif name.endswith("Labelable") and "labelableId: $issue, labelIds: $labels" not in query:
            raise AssertionError(f"{name} doesn't pass the issue and its labels")
        elif name == "addLabelsToLabelable":
            rec.labels += [n for n in label_names(v) if n not in rec.labels]
        elif name == "removeLabelsFromLabelable":
            rec.labels = [n for n in rec.labels if n not in label_names(v)]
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
        elif name == "reopenIssue":
            rec.state, rec.reason = "OPEN", None
        return {name: {"issue": {"number": rec.number}}}

    def names(self) -> list[str]:
        """The writes made, by name, in order."""
        return [m[0] for m in self.mutations]


def label_names(v: dict[str, Any]) -> list[str]:
    return [i.removeprefix("L-") for i in v["labels"]]


def kind_of(type_id: str) -> str:
    return type_id.removeprefix("T-")
