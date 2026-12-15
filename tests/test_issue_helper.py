"""The issue helper (.claude/skills/issue/issue.py), against a fake GitHub that records what it's sent."""

import datetime
from pathlib import Path
from typing import Any

import pytest

from issue import Failed, Repo, load_repo, run_command

TODAY = datetime.date(2026, 12, 15)

REPO_DATA = {
    "repository": {
        "id": "R1",
        "planningStatuses": {
            "nodes": [
                {"id": f"S-{n}", "name": n}
                for n in ("Draft", "Backlog", "Todo", "In progress", "In review", "Done", "Not planned", "Duplicate")
            ]
        },
        "issueFields": {
            "nodes": [
                {
                    "__typename": "IssueFieldSingleSelect",
                    "id": "F-pri",
                    "name": "Priority",
                    "options": [{"id": f"P-{n}", "name": n} for n in ("High", "Medium", "Low")],
                },
                {"__typename": "IssueFieldDate", "id": "F-start", "name": "Start date"},
                {"__typename": "IssueFieldDate", "id": "F-target", "name": "Target date"},
                {
                    "__typename": "IssueFieldMultiSelect",
                    "id": "F-comp",
                    "name": "Component",
                    "options": [{"id": f"C-{n}", "name": n} for n in ("Model", "FEM", "Engine", "Cabinet", "Repo")],
                },
                {"__typename": "IssueFieldText", "id": "F-text", "name": "Notes"},
            ]
        },
        "issueTypes": {"nodes": [{"id": "T-Task", "name": "Task"}, {"id": "T-Bug", "name": "Bug"}]},
        "milestones": {"nodes": [{"id": "M1", "number": 1, "title": "Repo M1: planning on GitHub"}]},
    }
}


def issue_node(number: int, status: str, priority: str | None = None, start: str | None = None, **extra: Any) -> Any:
    values: list[dict[str, Any]] = []
    if priority:
        values.append({"__typename": "IssueFieldSingleSelectValue", "name": priority, "field": {"name": "Priority"}})
    if start:
        values.append({"__typename": "IssueFieldDateValue", "value": start, "field": {"name": "Start date"}})
    for name, value in extra.items():
        values.append({"__typename": "IssueFieldDateValue", "value": value, "field": {"name": name}})
    return {
        "id": f"I-{number}",
        "number": number,
        "title": f"Issue {number}",
        "state": "OPEN",
        "stateReason": None,
        "url": f"https://github.com/o/r/issues/{number}",
        "status": {"name": status},
        "issueFieldValues": {"nodes": values},
    }


class FakeGitHub:
    """Answers the helper's queries from a table of issues and records its mutations."""

    def __init__(self, issues: list[Any]) -> None:
        self.issues = {i["number"]: i for i in issues}
        self.mutations: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "planningStatuses" in query:
            return REPO_DATA
        if "issues(first" in query:
            nodes = list(self.issues.values())
            return {"repository": {"issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": nodes}}}
        if "issue(number" in query:
            return {"repository": {"issue": self.issues.get(variables["number"])}}
        name = next(m for m in ("setIssueStatus", "setIssueFieldValue", "createIssue") if m in query)
        self.mutations.append((name, variables))
        if name == "createIssue":
            return {"createIssue": {"issue": {"id": "I-99", "number": 99, "url": "https://github.com/o/r/issues/99"}}}
        return {name: {"issue": {"number": 0}}}


def run(gh: FakeGitHub, *argv: str) -> str:
    repo: Repo = load_repo(gh, "o", "r")
    return run_command(list(argv), gh, repo, TODAY)


def test_load_repo_skips_field_kinds_it_doesnt_set() -> None:
    repo = load_repo(FakeGitHub([]), "o", "r")
    assert sorted(repo.fields) == ["component", "priority", "start date", "target date"]
    assert repo.milestones["1"] == repo.milestones["repo m1: planning on github"] == "M1"


def test_show_prints_status_and_fields() -> None:
    out = run(FakeGitHub([issue_node(36, "Todo", "High", "2026-12-14")]), "show", "36")
    assert "Status: Todo" in out
    assert "Priority: High" in out
    assert "Start date: 2026-12-14" in out
    assert "Component: (none)" in out


def test_status_is_matched_case_insensitively() -> None:
    gh = FakeGitHub([issue_node(36, "Todo")])
    run(gh, "status", "36", "in review")
    assert gh.mutations == [("setIssueStatus", {"issue": "I-36", "status": "S-In review", "duplicate": None})]


def test_duplicate_needs_of() -> None:
    gh = FakeGitHub([issue_node(40, "Todo"), issue_node(39, "Todo")])
    with pytest.raises(Failed, match="--of"):
        run(gh, "status", "40", "Duplicate")
    run(gh, "status", "40", "Duplicate", "--of", "39")
    assert gh.mutations == [("setIssueStatus", {"issue": "I-40", "status": "S-Duplicate", "duplicate": "I-39"})]


def test_an_unknown_name_lists_the_known_ones() -> None:
    with pytest.raises(Failed, match="There are: backlog, done"):
        run(FakeGitHub([issue_node(36, "Todo")]), "status", "36", "Blocked")
    with pytest.raises(Failed, match="No Component called 'Strings'"):
        run(FakeGitHub([issue_node(36, "Todo")]), "set", "36", "--component", "Model,Strings")


def test_set_builds_each_kind_of_field() -> None:
    gh = FakeGitHub([issue_node(36, "Todo")])
    run(gh, "set", "36", "--priority", "low", "--component", "Model, Repo", "--start", "today", "--target", "none")
    assert gh.mutations == [
        (
            "setIssueFieldValue",
            {
                "issue": "I-36",
                "fields": [
                    {"fieldId": "F-pri", "singleSelectOptionId": "P-Low"},
                    {"fieldId": "F-comp", "multiSelectOptionIds": ["C-Model", "C-Repo"]},
                    {"fieldId": "F-start", "dateValue": "2026-12-15"},
                    {"fieldId": "F-target", "delete": True},
                ],
            },
        )
    ]


def test_set_with_nothing_or_a_bad_date_fails() -> None:
    gh = FakeGitHub([issue_node(36, "Todo")])
    with pytest.raises(Failed, match="Nothing to set"):
        run(gh, "set", "36")
    with pytest.raises(Failed, match="Not a date"):
        run(gh, "set", "36", "--target", "15/12/2026")
    assert gh.mutations == []


def test_start_sets_the_start_date_only_if_empty() -> None:
    gh = FakeGitHub([issue_node(36, "Todo")])
    run(gh, "start", "36")
    assert [m[0] for m in gh.mutations] == ["setIssueStatus", "setIssueFieldValue"]
    assert gh.mutations[1][1]["fields"] == [{"fieldId": "F-start", "dateValue": "2026-12-15"}]
    gh = FakeGitHub([issue_node(36, "Todo", start="2026-12-01")])
    run(gh, "start", "36")
    assert [m[0] for m in gh.mutations] == ["setIssueStatus"]


def test_list_orders_by_priority_then_target_then_number() -> None:
    gh = FakeGitHub(
        [
            issue_node(5, "Todo"),
            issue_node(4, "Todo", "Low"),
            issue_node(3, "Todo", "High", **{"Target date": "2026-12-20"}),
            issue_node(2, "Todo", "High", **{"Target date": "2026-12-16"}),
            issue_node(1, "Backlog", "High"),
        ]
    )
    out = run(gh, "list", "--status", "todo").splitlines()
    assert [line.split()[0] for line in out] == ["#2", "#3", "#4", "#5"]
    assert len(run(gh, "list").splitlines()) == 5


def test_create_makes_the_issue_then_sets_status_and_fields(tmp_path: Path) -> None:
    body = tmp_path / "spec.md"
    body.write_text("## Goal\nX\n", encoding="utf-8")
    gh = FakeGitHub([issue_node(99, "Backlog", "Medium")])
    out = run(
        gh, "create", "--title", "T", "--body-file", str(body), "--milestone", "1", "--priority", "Medium",
        "--component", "FEM",
    )  # fmt: skip
    assert out.startswith("#99 Issue 99")
    assert gh.mutations == [
        (
            "createIssue",
            {
                "input": {
                    "repositoryId": "R1",
                    "title": "T",
                    "body": "## Goal\nX\n",
                    "issueTypeId": "T-Task",
                    "milestoneId": "M1",
                }
            },
        ),
        ("setIssueStatus", {"issue": "I-99", "status": "S-Backlog", "duplicate": None}),
        (
            "setIssueFieldValue",
            {
                "issue": "I-99",
                "fields": [
                    {"fieldId": "F-pri", "singleSelectOptionId": "P-Medium"},
                    {"fieldId": "F-comp", "multiSelectOptionIds": ["C-FEM"]},
                ],
            },
        ),
    ]


def test_create_checks_every_name_before_creating(tmp_path: Path) -> None:
    body = tmp_path / "spec.md"
    body.write_text("x", encoding="utf-8")
    gh = FakeGitHub([])
    with pytest.raises(Failed, match="No Component"):
        run(gh, "create", "--title", "T", "--body-file", str(body), "--component", "Strings")
    with pytest.raises(Failed, match="No status"):
        run(gh, "create", "--title", "T", "--body-file", str(body), "--status", "Doing")
    assert gh.mutations == []
