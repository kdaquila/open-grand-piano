"""The issue helper (.claude/skills/issue/issue.py), against a fake GitHub that records what it's sent."""

import datetime
from pathlib import Path
from typing import Any

import pytest

from issue import Failed, Repo, load_repo, run_command, with_report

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
        "milestones": {
            "nodes": [
                {"id": "M1", "number": 1, "title": "Repo M1: planning on GitHub"},
                {"id": "M2", "number": 2, "title": "Model M3: into 3D"},
            ]
        },
    }
}


def issue_node(
    number: int,
    status: str,
    priority: str | None = None,
    start: str | None = None,
    milestone: str | None = None,
    blocked_by: tuple[tuple[int, str], ...] = (),
    dates: dict[str, str] | None = None,
) -> Any:
    values: list[dict[str, Any]] = []
    if priority:
        values.append({"__typename": "IssueFieldSingleSelectValue", "name": priority, "field": {"name": "Priority"}})
    if start:
        values.append({"__typename": "IssueFieldDateValue", "value": start, "field": {"name": "Start date"}})
    for name, value in (dates or {}).items():
        values.append({"__typename": "IssueFieldDateValue", "value": value, "field": {"name": name}})
    return {
        "id": f"I-{number}",
        "number": number,
        "title": f"Issue {number}",
        "state": "OPEN",
        "stateReason": None,
        "url": f"https://github.com/o/r/issues/{number}",
        "status": {"name": status},
        "milestone": {"number": 0, "title": milestone} if milestone else None,
        "blockedBy": {"nodes": [{"number": n, "state": state} for n, state in blocked_by]},
        "issueFieldValues": {"nodes": values},
    }


class FakeGitHub:
    """Answers the helper's queries from a table of issues and records its mutations."""

    def __init__(self, issues: list[Any], description: str = "") -> None:
        self.issues = {i["number"]: i for i in issues}
        self.mutations: list[tuple[str, dict[str, Any]]] = []
        self.description = description
        self.rest: list[tuple[str, str, dict[str, Any]]] = []

    def __call__(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        if "planningStatuses" in query:
            return REPO_DATA
        if "issues(first" in query:
            nodes = list(self.issues.values())
            return {"repository": {"issues": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": nodes}}}
        if "issue(number" in query:
            return {"repository": {"issue": self.issues.get(variables["number"])}}
        if "node(id" in query:
            return {"node": {"number": 2, "title": "Model M3: into 3D", "description": self.description}}
        mutations = ("setIssueStatus", "setIssueFieldValue", "createIssue", "addBlockedBy", "removeBlockedBy")
        name = next(m for m in mutations if m in query)
        self.mutations.append((name, variables))
        if name == "createIssue":
            return {"createIssue": {"issue": {"id": "I-99", "number": 99, "url": "https://github.com/o/r/issues/99"}}}
        return {name: {"issue": {"number": 0}}}

    def send(self, method: str, path: str, fields: dict[str, Any]) -> None:
        self.rest.append((method, path, fields))


def run(gh: FakeGitHub, *argv: str) -> str:
    repo: Repo = load_repo(gh, "o", "r")
    return run_command(list(argv), gh, repo, TODAY, gh.send)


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
            issue_node(3, "Todo", "High", dates={"Target date": "2026-12-20"}),
            issue_node(2, "Todo", "High", dates={"Target date": "2026-12-16"}),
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


def test_list_filters_by_milestone_and_shows_open_blockers() -> None:
    gh = FakeGitHub(
        [
            issue_node(7, "Todo", milestone="Model M3: into 3D", blocked_by=((6, "OPEN"), (2, "CLOSED"))),
            issue_node(6, "Backlog", milestone="Model M3: into 3D"),
            issue_node(5, "Todo", milestone="Repo M1: planning on GitHub"),
            issue_node(4, "Todo"),
        ]
    )
    out = run(gh, "list", "--milestone", "2").splitlines()
    assert [line.split()[0] for line in out] == ["#6", "#7"]
    assert out[1].endswith("blocked by #6)")
    assert len(run(gh, "list", "--milestone", "model m3: INTO 3d").splitlines()) == 2
    with pytest.raises(Failed, match="No open milestone"):
        run(gh, "list", "--milestone", "Model M9")


def test_show_prints_milestone_and_every_blocker() -> None:
    out = run(FakeGitHub([issue_node(7, "Todo", milestone="M", blocked_by=((6, "OPEN"), (2, "CLOSED")))]), "show", "7")
    assert "Milestone: M" in out
    assert "Blocked by: #6, #2 (closed)" in out


def test_block_adds_only_the_missing_links() -> None:
    gh = FakeGitHub([issue_node(7, "Todo", blocked_by=((6, "OPEN"),)), issue_node(6, "Todo"), issue_node(5, "Todo")])
    run(gh, "block", "7", "--by", "#6, 5, 5")
    assert gh.mutations == [("addBlockedBy", {"issue": "I-7", "blocking": "I-5"})]


def test_unblock_removes_only_the_links_there() -> None:
    gh = FakeGitHub([issue_node(7, "Todo", blocked_by=((6, "OPEN"),)), issue_node(6, "Todo"), issue_node(5, "Todo")])
    run(gh, "unblock", "7", "--by", "6,5")
    assert gh.mutations == [("removeBlockedBy", {"issue": "I-7", "blocking": "I-6"})]


def test_block_refuses_itself_and_nonsense() -> None:
    gh = FakeGitHub([issue_node(7, "Todo")])
    with pytest.raises(Failed, match="can't block itself"):
        run(gh, "block", "7", "--by", "7")
    with pytest.raises(Failed, match="Not a list"):
        run(gh, "block", "7", "--by", "six")
    assert gh.mutations == []


def test_with_report_adds_then_replaces_the_block() -> None:
    first = with_report("Goal: the 3D model.", "Batch run, 2026-12-15\n- PR #1")
    assert first == "Goal: the 3D model.\n\n<!-- batch-run -->\nBatch run, 2026-12-15\n- PR #1\n<!-- /batch-run -->"
    second = with_report(first + "\nMore after.", "Batch run, 2026-12-16")
    assert (
        second == "Goal: the 3D model.\n\n<!-- batch-run -->\nBatch run, 2026-12-16\n<!-- /batch-run -->\nMore after."
    )
    assert with_report("", "R") == "<!-- batch-run -->\nR\n<!-- /batch-run -->"
    with pytest.raises(Failed, match="broken batch-run block"):
        with_report("x <!-- /batch-run --> y <!-- batch-run -->", "R")
    stray = "a <!-- /batch-run --> b <!-- batch-run -->\nold\n<!-- /batch-run -->"
    assert with_report(stray, "new") == "a <!-- /batch-run --> b <!-- batch-run -->\nnew\n<!-- /batch-run -->"
    with pytest.raises(Failed, match="can't contain"):
        with_report("", "quoting <!-- /batch-run -->")


def test_report_patches_the_milestones_description(tmp_path: Path) -> None:
    body = tmp_path / "report.md"
    body.write_text("Batch run, 2026-12-15\n", encoding="utf-8")
    gh = FakeGitHub([], description="Goal.")
    run(gh, "report", "Model M3: into 3D", "--body-file", str(body))
    assert gh.rest == [
        (
            "PATCH",
            "repos/o/r/milestones/2",
            {"description": "Goal.\n\n<!-- batch-run -->\nBatch run, 2026-12-15\n<!-- /batch-run -->"},
        )
    ]
    body.write_text("  \n", encoding="utf-8")
    with pytest.raises(Failed, match="empty"):
        run(gh, "report", "2", "--body-file", str(body))
