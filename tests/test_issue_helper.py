"""The issue helper (.claude/skills/issue/issue.py), against a fake GitHub that holds the issues,
applies the helper's mutations to them and records them (tests/issue_fake.py)."""

import datetime
from pathlib import Path

import pytest
from issue_fake import FakeGitHub, issue

from issue import Failed, Repo, derived_status, load_repo, run_command, to_issue, with_report

TODAY = datetime.date(2026, 12, 15)


def run(gh: FakeGitHub, *argv: str) -> str:
    repo: Repo = load_repo(gh, "o", "r")
    return run_command(list(argv), gh, repo, TODAY)


def spec(tmp_path: Path, text: str = "## Goal\nX\n") -> str:
    body = tmp_path / "spec.md"
    body.write_text(text, encoding="utf-8")
    return str(body)


# --- reading and setting, as before --------------------------------------------------------------


def test_load_repo_skips_field_kinds_it_doesnt_set() -> None:
    repo = load_repo(FakeGitHub([]), "o", "r")
    assert sorted(repo.fields) == ["component", "priority", "start date", "target date", "workstream"]
    assert "feature" in repo.types


def test_show_prints_status_fields_type_parent_and_subs() -> None:
    gh = FakeGitHub([issue(36, "Todo", priority="High", start="2026-12-14", workstream="Repo")])
    out = run(gh, "show", "36")
    assert "Status: Todo" in out
    assert "Priority: High" in out
    assert "Start date: 2026-12-14" in out
    assert "Component: (none)" in out
    assert "Type: Task" in out
    assert "Workstream: Repo\n" in out
    assert "Parent: (none)" in out
    assert "Sub-issues: (none)" in out
    assert "Milestone" not in out


def test_show_gives_a_sub_issues_workstream_from_its_parent() -> None:
    gh = FakeGitHub(
        [issue(10, workstream="CAD parts", kind="Feature"), issue(11, parent=10), issue(12, "Done", parent=10)]
    )
    sub = run(gh, "show", "11")
    assert "Workstream: CAD parts (from #10)" in sub
    assert "Parent: #10" in sub
    parent = run(gh, "show", "10")
    assert "Sub-issues: 1/2 open: #11, #12 (closed)" in parent
    assert "Type: Feature" in parent


def test_status_is_matched_case_insensitively() -> None:
    gh = FakeGitHub([issue(36, "Todo")])
    run(gh, "status", "36", "in review")
    assert gh.mutations == [("setIssueStatus", {"issue": "I-36", "status": "S-In review", "duplicate": None})]


def test_duplicate_needs_of() -> None:
    gh = FakeGitHub([issue(40, "Todo"), issue(39, "Todo")])
    with pytest.raises(Failed, match="--of"):
        run(gh, "status", "40", "Duplicate")
    run(gh, "status", "40", "Duplicate", "--of", "39")
    assert gh.mutations == [("setIssueStatus", {"issue": "I-40", "status": "S-Duplicate", "duplicate": "I-39"})]


def test_an_unknown_name_lists_the_known_ones() -> None:
    with pytest.raises(Failed, match="There are: backlog, done"):
        run(FakeGitHub([issue(36, "Todo")]), "status", "36", "Blocked")
    with pytest.raises(Failed, match="No Component called 'Strings'"):
        run(FakeGitHub([issue(36, "Todo")]), "set", "36", "--component", "Model,Strings")


def test_set_builds_each_kind_of_field() -> None:
    gh = FakeGitHub([issue(36, "Todo")])
    run(
        gh, "set", "36", "--priority", "low", "--component", "Model, Repo", "--workstream", "cad PARTS",
        "--start", "today", "--target", "none",
    )  # fmt: skip
    assert gh.mutations == [
        (
            "setIssueFieldValue",
            {
                "issue": "I-36",
                "fields": [
                    {"fieldId": "F-pri", "singleSelectOptionId": "P-Low"},
                    {"fieldId": "F-comp", "multiSelectOptionIds": ["C-Model", "C-Repo"]},
                    {"fieldId": "F-ws", "singleSelectOptionId": "W-CAD parts"},
                    {"fieldId": "F-start", "dateValue": "2026-12-15"},
                    {"fieldId": "F-target", "delete": True},
                ],
            },
        )
    ]


def test_set_workstream_none_clears_it_and_a_sub_issue_is_refused() -> None:
    gh = FakeGitHub([issue(10, workstream="Repo"), issue(11, parent=10)])
    run(gh, "set", "10", "--workstream", "none")
    assert gh.issues[10].fields == {}
    with pytest.raises(Failed, match="takes its Workstream from it"):
        run(gh, "set", "11", "--workstream", "Repo")


def test_set_with_nothing_or_a_bad_date_fails() -> None:
    gh = FakeGitHub([issue(36, "Todo")])
    with pytest.raises(Failed, match="Nothing to set"):
        run(gh, "set", "36")
    with pytest.raises(Failed, match="Not a date"):
        run(gh, "set", "36", "--target", "15/12/2026")
    assert gh.mutations == []


def test_set_type_alone_or_with_fields() -> None:
    gh = FakeGitHub([issue(36, "Todo")])
    run(gh, "set", "36", "--type", "feature")
    assert gh.issues[36].type == "Feature"
    assert gh.names() == ["updateIssueIssueType"]
    run(gh, "set", "36", "--type", "Feature")  # already that type: nothing written
    run(gh, "set", "36", "--type", "Bug", "--priority", "Low")
    assert gh.issues[36].type == "Bug"
    assert gh.names() == ["updateIssueIssueType", "setIssueFieldValue", "updateIssueIssueType"]
    with pytest.raises(Failed, match="No issue type"):
        run(gh, "set", "36", "--type", "Epic", "--priority", "High")
    assert len(gh.mutations) == 3  # the bad type is caught before the fields are written


def test_start_sets_the_start_date_only_if_empty() -> None:
    gh = FakeGitHub([issue(36, "Todo")])
    run(gh, "start", "36")
    assert gh.names() == ["setIssueStatus", "setIssueFieldValue"]
    assert gh.mutations[1][1]["fields"] == [{"fieldId": "F-start", "dateValue": "2026-12-15"}]
    gh = FakeGitHub([issue(36, "Todo", start="2026-12-01")])
    run(gh, "start", "36")
    assert gh.names() == ["setIssueStatus"]


def test_start_sets_the_parent_in_progress_too() -> None:
    gh = FakeGitHub([issue(10, "Todo", workstream="Repo"), issue(11, "Todo", parent=10, start="2026-12-01")])
    run(gh, "start", "11")
    assert (gh.issues[10].status, gh.issues[11].status) == ("In progress", "In progress")
    run(gh, "start", "11")  # the parent is In progress already: left alone
    assert gh.names() == ["setIssueStatus", "setIssueStatus", "setIssueStatus"]


# --- list ----------------------------------------------------------------------------------------


def test_list_orders_by_priority_then_target_then_number() -> None:
    gh = FakeGitHub(
        [
            issue(5, "Todo"),
            issue(4, "Todo", priority="Low"),
            issue(3, "Todo", priority="High", target="2026-12-20"),
            issue(2, "Todo", priority="High", target="2026-12-16"),
            issue(1, "Backlog", priority="High"),
        ]
    )
    out = run(gh, "list", "--status", "todo").splitlines()
    assert [line.split()[0] for line in out] == ["#2", "#3", "#4", "#5"]
    assert len(run(gh, "list").splitlines()) == 5


def test_list_marks_waiting_issues_by_their_own_or_their_parents_blockers() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Todo", workstream="Repo"),
            issue(2, "Todo", workstream="Repo", blocked_by=(1,)),
            issue(3, "Todo", parent=2),
            issue(4, "Done"),
            issue(5, "Todo", workstream="Repo", blocked_by=(4,)),
        ]
    )
    lines = {line.split()[0]: line for line in run(gh, "list").splitlines()}
    assert lines["#2"].endswith("waiting: #2 blocked by #1)")
    assert lines["#3"].endswith("waiting: #2 blocked by #1)")
    assert "waiting" not in lines["#5"]  # its blocker is closed
    assert "waiting" not in lines["#1"]
    ready = run(gh, "list", "--status", "Todo", "--ready").splitlines()
    assert [line.split()[0] for line in ready] == ["#1", "#5"]


def test_list_by_parent_and_by_workstream() -> None:
    gh = FakeGitHub(
        [
            issue(10, workstream="CAD parts", kind="Feature"),
            issue(11, parent=10),
            issue(12, parent=10),
            issue(20, workstream="Repo"),
            issue(21),
        ]
    )
    assert [line.split()[0] for line in run(gh, "list", "--parent", "10").splitlines()] == ["#11", "#12"]
    stream = [line.split()[0] for line in run(gh, "list", "--workstream", "cad parts").splitlines()]
    assert stream == ["#10", "#11", "#12"]
    with pytest.raises(Failed, match="No Workstream called 'Model'"):
        run(gh, "list", "--workstream", "Model")


def test_list_shows_and_filters_a_parents_derived_status() -> None:
    gh = FakeGitHub([issue(10, "Backlog", workstream="Repo"), issue(11, "In review", parent=10), issue(12, parent=10)])
    out = run(gh, "list", "--status", "In progress")
    assert out.startswith("#10 [In progress]")
    assert "1/2" not in out and "2/2 sub-issues open" in out


# --- derived status and sync ---------------------------------------------------------------------


def parent_with(*subs: tuple[str, bool], stored: str = "Backlog") -> FakeGitHub:
    """A parent #10 with sub-issues of the given (status, open) pairs, numbered from 11."""
    recs = [issue(10, stored, workstream="Repo", kind="Feature")]
    recs += [issue(11 + k, status, parent=10) for k, (status, _) in enumerate(subs)]
    return FakeGitHub(recs)


@pytest.mark.parametrize(
    ("subs", "stored", "derived"),
    [
        ((("Backlog", True), ("Backlog", True)), "Draft", "Backlog"),
        ((("Draft", True), ("Backlog", True)), "Backlog", "Draft"),
        ((("Draft", True), ("Backlog", True)), "Todo", "Todo"),
        ((("In review", True), ("Draft", True)), "Todo", "In progress"),
        ((("Done", False), ("Backlog", True)), "Backlog", "In progress"),
        ((("Not planned", False), ("Backlog", True)), "Todo", "In progress"),
        ((("Done", False), ("Not planned", False)), "In progress", "Done"),
        ((("Not planned", False), ("Duplicate", False)), "In progress", "Not planned"),
    ],
)
def test_derived_status(subs: tuple[tuple[str, bool], ...], stored: str, derived: str) -> None:
    gh = parent_with(*subs, stored=stored)
    assert derived_status(to_issue(gh.node(gh.issues[10]))) == derived


def test_an_issue_without_sub_issues_has_no_derived_status() -> None:
    gh = FakeGitHub([issue(10, "Todo")])
    assert derived_status(to_issue(gh.node(gh.issues[10]))) is None


def test_sync_sets_each_parents_status_and_closes_finished_ones() -> None:
    gh = FakeGitHub(
        [
            issue(10, "Backlog", workstream="Repo", kind="Feature"),
            issue(11, "In progress", parent=10),
            issue(20, "In progress", workstream="Repo", kind="Feature"),
            issue(21, "Done", parent=20),
            issue(22, "Not planned", parent=20),
            issue(30, "Todo", workstream="Repo"),  # no sub-issues: left alone
        ]
    )
    out = run(gh, "sync")
    assert out.splitlines() == [
        "#10 Issue 10: Backlog -> In progress",
        "#20 Issue 20: In progress -> Done",
    ]
    assert gh.issues[20].state == "CLOSED"
    assert run(gh, "sync") == "Every parent's status is as derived."
    assert run(gh, "sync", "10") == "Every parent's status is as derived."


def test_show_says_when_the_stored_status_is_stale() -> None:
    gh = FakeGitHub([issue(10, "Backlog", workstream="Repo"), issue(11, "In progress", parent=10)])
    assert "Status: Backlog (derived from its sub-issues: In progress; `sync` sets it)" in run(gh, "show", "10")


# --- sub -----------------------------------------------------------------------------------------


def test_sub_add_links_and_clears_the_childs_workstream_leaving_the_parents_type() -> None:
    gh = FakeGitHub([issue(10, workstream="CAD parts"), issue(11, workstream="CAD parts"), issue(12)])
    run(gh, "sub", "10", "--add", "11,#12")
    assert gh.issues[11].parent == gh.issues[12].parent == 10
    assert "Workstream" not in gh.issues[11].fields
    assert gh.issues[10].type == "Task"
    assert gh.names() == ["addSubIssue", "setIssueFieldValue", "addSubIssue"]
    run(gh, "sub", "10", "--add", "11")  # already there: nothing written
    assert len(gh.mutations) == 3


def test_sub_add_refuses_two_levels_and_another_parent_without_move() -> None:
    gh = FakeGitHub(
        [
            issue(10, workstream="Repo"),
            issue(11, parent=10),
            issue(20, workstream="Repo"),
            issue(30, workstream="Repo"),
            issue(31, parent=30),
        ]
    )
    with pytest.raises(Failed, match="#11 is a sub-issue of #10: one level only"):
        run(gh, "sub", "11", "--add", "20")
    with pytest.raises(Failed, match="#30 has sub-issues of its own"):
        run(gh, "sub", "20", "--add", "30")
    with pytest.raises(Failed, match="already a sub-issue of #10; give --move"):
        run(gh, "sub", "20", "--add", "11")
    with pytest.raises(Failed, match="can't be its own"):
        run(gh, "sub", "20", "--add", "20")
    assert gh.mutations == []
    run(gh, "sub", "20", "--add", "11", "--move")
    assert gh.issues[11].parent == 20
    assert gh.mutations[0] == ("addSubIssue", {"issue": "I-20", "sub": "I-11", "replace": True})


def test_sub_add_refuses_past_100_and_checks_before_writing() -> None:
    recs = [issue(1, workstream="Repo"), *(issue(n, parent=1) for n in range(2, 101)), issue(200), issue(201)]
    gh = FakeGitHub(recs)
    with pytest.raises(Failed, match="more than 100 sub-issues"):
        run(gh, "sub", "1", "--add", "200,201")
    assert gh.mutations == []


def test_sub_remove_takes_children_off_and_refuses_strangers() -> None:
    gh = FakeGitHub([issue(10, workstream="Repo"), issue(11, parent=10), issue(12)])
    with pytest.raises(Failed, match="#12 isn't a sub-issue of #10"):
        run(gh, "sub", "10", "--remove", "11,12")
    assert gh.mutations == []
    out = run(gh, "sub", "10", "--remove", "11")
    assert gh.issues[11].parent is None
    assert "#11: now neither a node nor a sub-issue" in out


# --- tree ----------------------------------------------------------------------------------------


def test_tree_prints_chains_in_link_order_with_subs_and_cross_links() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Todo", workstream="Repo", priority="Low"),
            issue(2, "Backlog", workstream="Repo", priority="High", blocked_by=(1,)),
            issue(3, "Backlog", workstream="Repo", priority="High"),
            issue(10, "Backlog", workstream="CAD parts", kind="Feature", blocked_by=(2,)),
            issue(11, "In progress", parent=10),
            issue(12, "Backlog", parent=10, blocked_by=(11,)),
        ]
    )
    assert run(gh, "tree").splitlines() == [
        "Repo:",
        "  #3 [Backlog] Issue 3",
        "  #1 [Todo] Issue 1",
        "  #2 [Backlog] Issue 2 (waiting: #2 blocked by #1)",
        "CAD parts:",
        "  #10 [In progress] Issue 10 (waiting: #10 blocked by #2; after #2 (Repo))",
        "      #11 [In progress] Issue 11",
        "      #12 [Backlog] Issue 12 (blocked by #11)",
        "",
        "No flags.",
    ]
    assert run(gh, "tree", "--workstream", "repo").splitlines()[0] == "Repo:"


def test_tree_flags_what_breaks_the_conventions() -> None:
    gh = FakeGitHub(
        [
            issue(1),  # neither a node nor a sub-issue
            issue(2, workstream="Repo"),
            issue(3, parent=2, workstream="Repo"),  # a sub-issue with a Workstream
            issue(4, parent=2),
            issue(5, parent=4),  # two levels
            issue(6, workstream="Repo", blocked_by=(7,)),
            issue(7, workstream="Repo", blocked_by=(6,)),  # a cycle
            issue(8),
            issue(9, parent=8),  # a parent with no Workstream
        ]
    )
    out = run(gh, "tree")
    flags = out.split("Flags:\n")[1].splitlines()
    assert flags == [
        "  #1 is neither a node nor a sub-issue (no Workstream, no parent)",
        "  #3 is a sub-issue (of #2) with a Workstream of its own",
        "  #4 is a sub-issue (of #2) with sub-issues: one level only",
        "  #8 is a parent with no Workstream",
        "  cycle: #6 -> #7 -> #6",
    ]


# --- block ---------------------------------------------------------------------------------------


def test_show_prints_every_blocker() -> None:
    gh = FakeGitHub([issue(7, "Todo", blocked_by=(6, 2)), issue(6), issue(2, "Done")])
    assert "Blocked by: #6, #2 (closed)" in run(gh, "show", "7")


def test_block_adds_only_the_missing_links() -> None:
    gh = FakeGitHub([issue(7, "Todo", blocked_by=(6,)), issue(6, "Todo"), issue(5, "Todo")])
    run(gh, "block", "7", "--by", "#6, 5, 5")
    assert gh.mutations == [("addBlockedBy", {"issue": "I-7", "blocking": "I-5"})]


def test_unblock_removes_only_the_links_there() -> None:
    gh = FakeGitHub([issue(7, "Todo", blocked_by=(6,)), issue(6, "Todo"), issue(5, "Todo")])
    run(gh, "unblock", "7", "--by", "6,5")
    assert gh.mutations == [("removeBlockedBy", {"issue": "I-7", "blocking": "I-6"})]


def test_block_refuses_itself_and_nonsense() -> None:
    gh = FakeGitHub([issue(7, "Todo")])
    with pytest.raises(Failed, match="can't block itself"):
        run(gh, "block", "7", "--by", "7")
    with pytest.raises(Failed, match="Not a list"):
        run(gh, "block", "7", "--by", "six")
    assert gh.mutations == []


def test_block_enforces_50_in_each_direction() -> None:
    many = tuple(range(100, 150))
    gh = FakeGitHub([issue(7, blocked_by=many), issue(8), *(issue(n) for n in many)])
    with pytest.raises(Failed, match="#7 would be blocked by more than 50"):
        run(gh, "block", "7", "--by", "8")
    gh = FakeGitHub([issue(1), issue(2), *(issue(n, blocked_by=(1,)) for n in range(100, 150))])
    with pytest.raises(Failed, match="#1 would block more than 50"):
        run(gh, "block", "2", "--by", "1")
    assert gh.mutations == []


# --- create --------------------------------------------------------------------------------------


def test_create_a_node_makes_the_issue_then_sets_status_and_fields(tmp_path: Path) -> None:
    gh = FakeGitHub([])
    out = run(
        gh, "create", "--title", "T", "--body-file", spec(tmp_path), "--workstream", "Repo", "--priority", "Medium",
        "--component", "FEM",
    )  # fmt: skip
    assert out.startswith("#99 T")
    assert gh.mutations == [
        (
            "createIssue",
            {"input": {"repositoryId": "R1", "title": "T", "body": "## Goal\nX\n", "issueTypeId": "T-Task"}},
        ),
        ("setIssueStatus", {"issue": "I-99", "status": "S-Backlog", "duplicate": None}),
        (
            "setIssueFieldValue",
            {
                "issue": "I-99",
                "fields": [
                    {"fieldId": "F-pri", "singleSelectOptionId": "P-Medium"},
                    {"fieldId": "F-comp", "multiSelectOptionIds": ["C-FEM"]},
                    {"fieldId": "F-ws", "singleSelectOptionId": "W-Repo"},
                ],
            },
        ),
    ]


def test_create_a_sub_issue_adds_it_to_its_parent(tmp_path: Path) -> None:
    gh = FakeGitHub([issue(10, workstream="CAD parts")])
    out = run(gh, "create", "--title", "T", "--body-file", spec(tmp_path), "--parent", "10")
    assert gh.issues[99].parent == 10
    assert gh.issues[10].type == "Task"  # the parent's type is left alone
    assert "Workstream: CAD parts (from #10)" in out


def test_create_needs_exactly_one_place_and_checks_names_first(tmp_path: Path) -> None:
    body = spec(tmp_path)
    gh = FakeGitHub([issue(10, workstream="Repo"), issue(11, parent=10)])
    with pytest.raises(Failed, match="exactly one of --parent"):
        run(gh, "create", "--title", "T", "--body-file", body)
    with pytest.raises(Failed, match="exactly one of --parent"):
        run(gh, "create", "--title", "T", "--body-file", body, "--parent", "10", "--workstream", "Repo")
    with pytest.raises(Failed, match="one level only"):
        run(gh, "create", "--title", "T", "--body-file", body, "--parent", "11")
    with pytest.raises(Failed, match="No issue type"):
        run(gh, "create", "--title", "T", "--body-file", body, "--workstream", "Repo", "--type", "Epic")
    with pytest.raises(Failed, match="No Component"):
        run(gh, "create", "--title", "T", "--body-file", body, "--workstream", "Repo", "--component", "Strings")
    with pytest.raises(Failed, match="No status"):
        run(gh, "create", "--title", "T", "--body-file", body, "--workstream", "Repo", "--status", "Doing")
    with pytest.raises(Failed, match="No Workstream"):
        run(gh, "create", "--title", "T", "--body-file", body, "--workstream", "Model")
    assert gh.mutations == []


def test_create_a_feature_node(tmp_path: Path) -> None:
    gh = FakeGitHub([])
    run(gh, "create", "--title", "T", "--body-file", spec(tmp_path), "--workstream", "Repo", "--type", "feature")
    assert gh.issues[99].type == "Feature"


# --- report --------------------------------------------------------------------------------------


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


def test_report_sets_the_parents_body(tmp_path: Path) -> None:
    body = tmp_path / "report.md"
    body.write_text("Batch run, 2026-12-15\n", encoding="utf-8")
    gh = FakeGitHub([issue(10, workstream="Repo", body="Goal."), issue(11, parent=10), issue(12)])
    run(gh, "report", "10", "--body-file", str(body))
    assert gh.issues[10].body == "Goal.\n\n<!-- batch-run -->\nBatch run, 2026-12-15\n<!-- /batch-run -->"
    with pytest.raises(Failed, match="no sub-issues"):
        run(gh, "report", "12", "--body-file", str(body))
    body.write_text("  \n", encoding="utf-8")
    with pytest.raises(Failed, match="empty"):
        run(gh, "report", "10", "--body-file", str(body))
