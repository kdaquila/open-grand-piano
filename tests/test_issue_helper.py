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
    assert sorted(repo.fields) == ["priority", "start date", "target date", "workstream"]
    assert "feature" in repo.types
    assert "piano-geometry" in repo.components
    assert "bug" not in repo.components  # a label, but not a component


def test_show_prints_status_fields_type_parent_and_subs() -> None:
    gh = FakeGitHub([issue(36, "Todo", priority="High", start="2026-12-14", workstream="Repo")])
    out = run(gh, "show", "36")
    assert "Status: Todo" in out
    assert "Priority: High" in out
    assert "Start date: 2026-12-14" in out
    assert "Component: (none)" in out
    assert "Type: Task" in out
    assert "Workstream: Repo\n" in out  # a field the helper doesn't know is shown as it is
    assert "Under: (top level)" in out
    assert "Parent: (none)" in out
    assert "Sub-issues: (none)" in out
    assert "Milestone" not in out


def test_show_says_where_an_issue_sits() -> None:
    gh = FakeGitHub(
        [
            issue(1, kind="Feature"),
            issue(10, parent=1, kind="Feature"),
            issue(11, parent=10),
            issue(12, "Done", parent=10),
        ]
    )
    leaf = run(gh, "show", "11")
    assert "Under: #1 > #10" in leaf
    assert "Parent: #10" in leaf
    epic = run(gh, "show", "10")
    assert "Under: #1\n" in epic
    assert "Sub-issues: 1/2 open: #11, #12 (closed)" in epic
    assert "Type: Feature" in epic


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
    with pytest.raises(Failed, match="No component called 'strings'"):
        run(FakeGitHub([issue(36, "Todo")]), "set", "36", "--component", "piano-geometry,Strings")


def test_set_builds_each_kind_of_field() -> None:
    gh = FakeGitHub([issue(36, "Todo")])
    run(
        gh, "set", "36", "--priority", "low", "--start", "today", "--target", "none",
    )  # fmt: skip
    assert gh.mutations == [
        (
            "setIssueFieldValue",
            {
                "issue": "I-36",
                "fields": [
                    {"fieldId": "F-pri", "singleSelectOptionId": "P-Low"},
                    {"fieldId": "F-start", "dateValue": "2026-12-15"},
                    {"fieldId": "F-target", "delete": True},
                ],
            },
        )
    ]


def test_component_sets_and_clears_only_its_own_labels() -> None:
    gh = FakeGitHub([issue(36, "Todo", labels=("bug", "virtual-instrument", "hearing-test"))])
    out = run(gh, "set", "36", "--component", "Housekeeping, piano-geometry,hearing-test")
    assert gh.mutations == [
        ("addLabelsToLabelable", {"issue": "I-36", "labels": ["L-piano-geometry", "L-housekeeping"]}),
        ("removeLabelsFromLabelable", {"issue": "I-36", "labels": ["L-virtual-instrument"]}),
    ]
    assert "Component: piano-geometry, hearing-test, housekeeping\n" in out  # in the components' order, without bug
    assert "(High; piano-geometry" in run(FakeGitHub([issue(1, priority="High", labels=("piano-geometry",))]), "list")
    run(gh, "set", "36", "--component", "piano-geometry,hearing-test,housekeeping")
    assert len(gh.mutations) == 2  # already so: nothing written
    out = run(gh, "set", "36", "--component", "none")
    assert "Component: (none)" in out
    assert gh.issues[36].labels == ["bug"]


def test_component_refuses_an_old_name_another_label_or_nothing_before_writing() -> None:
    gh = FakeGitHub([issue(36, "Todo", labels=("bug",))])
    for name in ("Model", "bug", "piano-geometry,none"):
        with pytest.raises(Failed, match=r"No component called .* There are: acoustic-simulation"):
            run(gh, "set", "36", "--priority", "High", "--component", name)
    with pytest.raises(Failed, match="Give --component a name"):
        run(gh, "set", "36", "--component", " , ")
    with pytest.raises(Failed, match="No issue type"):
        run(gh, "set", "36", "--component", "housekeeping", "--type", "Epic")
    assert gh.mutations == []


@pytest.mark.parametrize(
    "argv",
    [
        ("set", "10", "--workstream", "Repo"),
        ("list", "--workstream", "Repo"),
        ("tree", "--workstream", "Repo"),
        ("create", "--title", "T", "--body-file", "x.md", "--workstream", "Repo"),
    ],
)
def test_the_workstream_options_are_gone(argv: tuple[str, ...]) -> None:
    with pytest.raises(SystemExit):
        run(FakeGitHub([issue(10)]), *argv)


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


def test_start_sets_every_open_ancestor_in_progress() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Todo"),
            issue(10, "Todo", parent=1),
            issue(11, "Todo", parent=10, start="2026-12-01"),
        ]
    )
    run(gh, "start", "11")
    assert [gh.issues[n].status for n in (1, 10, 11)] == ["In progress"] * 3
    assert gh.mutations[1][1]["issue"] == "I-10"  # its parent first, then the grandparent
    run(gh, "start", "11")  # the ancestors are In progress already: left alone
    assert gh.names() == ["setIssueStatus"] * 4


def test_start_leaves_a_closed_ancestor_alone() -> None:
    gh = FakeGitHub([issue(1, "Done"), issue(10, "Todo", parent=1, start="2026-12-01")])
    run(gh, "start", "10")
    assert gh.issues[1].status == "Done"
    assert gh.names() == ["setIssueStatus"]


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
            issue(1, "Todo"),
            issue(2, "Todo", blocked_by=(1,)),
            issue(3, "Todo", parent=2),
            issue(4, "Done"),
            issue(5, "Todo", blocked_by=(4,)),
        ]
    )
    lines = {line.split()[0]: line for line in run(gh, "list").splitlines()}
    assert lines["#2"].endswith("waiting: #2 blocked by #1)")
    assert lines["#3"].endswith("waiting: #2 blocked by #1)")
    assert "waiting" not in lines["#5"]  # its blocker is closed
    assert "waiting" not in lines["#1"]
    ready = run(gh, "list", "--status", "Todo", "--ready").splitlines()
    assert [line.split()[0] for line in ready] == ["#1", "#5"]


def test_list_marks_issues_waiting_on_their_grandparents_blockers() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Todo"),
            issue(2, "Todo", blocked_by=(1,)),
            issue(3, "Todo", parent=2),
            issue(4, "Todo", parent=3, blocked_by=(5,)),
            issue(5, "Todo"),
        ]
    )
    lines = {line.split()[0]: line for line in run(gh, "list").splitlines()}
    assert lines["#4"].endswith("waiting: #4 blocked by #5; #2 blocked by #1)")
    assert lines["#3"].endswith("waiting: #2 blocked by #1)")
    assert [line.split()[0] for line in run(gh, "list", "--ready").splitlines()] == ["#1", "#5"]


def test_list_by_parent_and_under_an_ancestor() -> None:
    gh = FakeGitHub(
        [
            issue(1, kind="Feature"),
            issue(10, parent=1, kind="Feature"),
            issue(11, parent=10),
            issue(12, parent=10),
            issue(13, parent=1),
            issue(20),
            issue(21, parent=20),
        ]
    )
    assert [line.split()[0] for line in run(gh, "list", "--parent", "10").splitlines()] == ["#11", "#12"]
    assert [line.split()[0] for line in run(gh, "list", "--parent", "1").splitlines()] == ["#10", "#13"]
    under = [line.split()[0] for line in run(gh, "list", "--under", "1").splitlines()]
    assert under == ["#10", "#11", "#12", "#13"]
    assert run(gh, "list", "--under", "11") == "No open issues match."


def test_list_shows_and_filters_a_parents_derived_status() -> None:
    gh = FakeGitHub([issue(10, "Backlog"), issue(11, "In review", parent=10), issue(12, parent=10)])
    out = run(gh, "list", "--status", "In progress")
    assert out.startswith("#10 [In progress]")
    assert "1/2" not in out and "2/2 sub-issues open" in out


# --- derived status and sync ---------------------------------------------------------------------


def parent_with(*subs: tuple[str, bool], stored: str = "Backlog") -> FakeGitHub:
    """A parent #10 with sub-issues of the given (status, open) pairs, numbered from 11."""
    recs = [issue(10, stored, kind="Feature")]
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
        ((("Not planned", False), ("Backlog", True)), "Todo", "Todo"),
        ((("Not planned", False), ("Backlog", True)), "In progress", "Backlog"),
        ((("Duplicate", False), ("Draft", True)), "In progress", "Draft"),
        ((("Not planned", False), ("In progress", True)), "Backlog", "In progress"),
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
            issue(10, "Backlog", kind="Feature"),
            issue(11, "In progress", parent=10),
            issue(20, "In progress", kind="Feature"),
            issue(21, "Done", parent=20),
            issue(22, "Not planned", parent=20),
            issue(30, "Todo"),  # no sub-issues: left alone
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


def test_sync_goes_deepest_first_so_each_level_sees_the_one_below() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Backlog", kind="Feature"),  # a workstream whose only epic finishes
            issue(10, "In progress", parent=1, kind="Feature"),
            issue(11, "Done", parent=10),
            issue(12, "Done", parent=10),
        ]
    )
    assert run(gh, "sync").splitlines() == [
        "#10 Issue 10: In progress -> Done",
        "#1 Issue 1: Backlog -> Done",
    ]
    assert gh.issues[1].state == gh.issues[10].state == "CLOSED"


def test_sync_reopens_a_closed_parent_that_gains_an_open_sub_issue() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Done", kind="Feature"),  # a closed workstream ...
            issue(10, "Done", parent=1, kind="Feature"),  # ... and epic ...
            issue(11, "Done", parent=10),
            issue(12, "Backlog", parent=10),  # ... gain an open issue
            issue(20, "Not planned"),
            issue(21, "Done", parent=20),  # a closed parent with closed sub-issues stays as it is
        ]
    )
    assert run(gh, "sync").splitlines() == [
        "#10 Issue 10: Done (closed) -> In progress",
        "#1 Issue 1: Done (closed) -> In progress",
    ]
    assert gh.names() == ["reopenIssue", "setIssueStatus", "reopenIssue", "setIssueStatus"]
    assert gh.issues[1].state == gh.issues[10].state == "OPEN"
    assert gh.issues[20].state == "CLOSED"
    assert run(gh, "sync") == "Every parent's status is as derived."


def test_sync_of_one_workstream_syncs_its_epics_first() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Backlog", kind="Feature"),
            issue(10, "In progress", parent=1, kind="Feature"),
            issue(11, "Done", parent=10),
            issue(2, "Backlog", kind="Feature"),  # another workstream: left alone
            issue(20, "Backlog", parent=2),
            issue(21, "In progress", parent=20),
        ]
    )
    assert run(gh, "sync", "1").splitlines() == ["#10 Issue 10: In progress -> Done", "#1 Issue 1: Backlog -> Done"]
    assert gh.issues[20].status == "Backlog"


def test_sync_of_one_closed_parent_reopens_it() -> None:
    gh = FakeGitHub([issue(10, "Done", kind="Feature"), issue(11, "Todo", parent=10)])
    assert run(gh, "sync", "10") == "#10 Issue 10: Done (closed) -> Backlog"


def test_show_says_when_the_stored_status_is_stale() -> None:
    gh = FakeGitHub([issue(10, "Backlog"), issue(11, "In progress", parent=10)])
    assert "Status: Backlog (derived from its sub-issues: In progress; `sync` sets it)" in run(gh, "show", "10")


# --- sub -----------------------------------------------------------------------------------------


def test_sub_add_links_leaving_the_childs_fields_and_the_parents_type() -> None:
    gh = FakeGitHub([issue(10, workstream="CAD parts"), issue(11, workstream="CAD parts"), issue(12)])
    run(gh, "sub", "10", "--add", "11,#12")
    assert gh.issues[11].parent == gh.issues[12].parent == 10
    assert gh.issues[11].fields == {"Workstream": "CAD parts"}  # the field is no longer kept
    assert gh.issues[10].type == "Task"
    assert gh.names() == ["addSubIssue", "addSubIssue"]
    run(gh, "sub", "10", "--add", "11")  # already there: nothing written
    assert len(gh.mutations) == 2


def test_sub_add_nests_three_levels_and_refuses_a_fourth() -> None:
    gh = FakeGitHub(
        [
            issue(1),  # a workstream
            issue(10, parent=1),  # an epic
            issue(11, parent=10),  # an issue at level 3
            issue(20),  # a lone issue
            issue(30),  # an epic-to-be, two levels high
            issue(31, parent=30),
            issue(40),  # three levels high
            issue(41, parent=40),
            issue(42, parent=41),
        ]
    )
    with pytest.raises(Failed, match="#20 spans 1 level\\(s\\) and #11 is at level 3"):
        run(gh, "sub", "11", "--add", "20")
    with pytest.raises(Failed, match="#30 spans 2 level\\(s\\) and #10 is at level 2"):
        run(gh, "sub", "10", "--add", "30")
    with pytest.raises(Failed, match="#40 spans 3 level\\(s\\) and #20 is at level 1"):
        run(gh, "sub", "20", "--add", "40")
    assert gh.mutations == []
    run(gh, "sub", "10", "--add", "20")  # a leaf under an epic: level 3
    run(gh, "sub", "1", "--add", "30")  # a two-level parent under a workstream
    assert gh.issues[20].parent == 10 and gh.issues[30].parent == 1


def test_sub_add_refuses_an_ancestor_and_another_parent_without_move() -> None:
    gh = FakeGitHub(
        [
            issue(1),
            issue(10, parent=1),
            issue(11, parent=10),
            issue(20),
            issue(21, parent=20),
        ]
    )
    with pytest.raises(Failed, match="#1 is above #11 \\(under #1 > #10\\)"):
        run(gh, "sub", "11", "--add", "1")
    with pytest.raises(Failed, match="already a sub-issue of #20; give --move"):
        run(gh, "sub", "10", "--add", "21")
    with pytest.raises(Failed, match="can't be its own"):
        run(gh, "sub", "20", "--add", "20")
    assert gh.mutations == []
    run(gh, "sub", "10", "--add", "21", "--move")
    assert gh.issues[21].parent == 10
    assert gh.mutations[0] == ("addSubIssue", {"issue": "I-10", "sub": "I-21", "replace": True})


def test_sub_add_refuses_past_100_and_checks_before_writing() -> None:
    recs = [issue(1), *(issue(n, parent=1) for n in range(2, 101)), issue(200), issue(201)]
    gh = FakeGitHub(recs)
    with pytest.raises(Failed, match="more than 100 sub-issues"):
        run(gh, "sub", "1", "--add", "200,201")
    assert gh.mutations == []


def test_sub_remove_takes_children_off_and_refuses_strangers() -> None:
    gh = FakeGitHub([issue(10), issue(11, parent=10), issue(12)])
    with pytest.raises(Failed, match="#12 isn't a sub-issue of #10"):
        run(gh, "sub", "10", "--remove", "11,12")
    assert gh.mutations == []
    out = run(gh, "sub", "10", "--remove", "11")
    assert gh.issues[11].parent is None
    assert "#11: now at level 1" in out


# --- tree ----------------------------------------------------------------------------------------


def test_tree_prints_an_outline_with_siblings_in_link_order() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Todo", kind="Feature", priority="Low", title="Repo"),  # a workstream
            issue(2, "Backlog", priority="High", blocked_by=(1,), title="Lone"),  # a lone level-1 issue
            issue(3, "Backlog", priority="High", title="First"),
            issue(10, "Backlog", parent=1, kind="Feature", title="Epic"),
            issue(11, "In progress", parent=10, title="Eleven"),
            issue(12, "Backlog", parent=10, blocked_by=(11,), title="Twelve"),
            issue(13, "Backlog", parent=1, blocked_by=(3,), title="Crossing"),  # a link across parents
            issue(14, "Done", parent=10),  # closed: left out
        ]
    )
    assert run(gh, "tree").splitlines() == [
        "#3 [Backlog] First",
        "#1 [Todo] Repo",  # its epic's stored status is still Backlog: `sync` moves both
        "  #10 [In progress] Epic",
        "    #11 [In progress] Eleven",
        "    #12 [Backlog] Twelve (blocked by #11)",
        "  #13 [Backlog] Crossing (blocked by #3)",
        "#2 [Backlog] Lone (blocked by #1)",
        "",
        "No flags.",
    ]


def test_tree_reads_todays_one_level_nodes_as_level_1() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Todo", workstream="Repo"),
            issue(10, "Backlog", workstream="CAD parts", kind="Feature", blocked_by=(1,)),
            issue(11, "Backlog", parent=10),
        ]
    )
    assert run(gh, "tree").splitlines() == [
        "#1 [Todo] Issue 1",
        "#10 [Backlog] Issue 10 (blocked by #1)",
        "  #11 [Backlog] Issue 11",
        "",
        "No flags.",
    ]


def test_tree_flags_what_breaks_the_conventions() -> None:
    gh = FakeGitHub(
        [
            issue(1),
            issue(2, parent=1),
            issue(3, parent=2),
            issue(4, parent=3),  # level 4
            issue(5, parent=1, blocked_by=(1,)),  # blocked by its parent
            issue(6, blocked_by=(7,)),
            issue(7, blocked_by=(6,)),  # a cycle
            issue(8, "Done"),
            issue(9, parent=8),  # open under a closed parent
            issue(20, blocked_by=(3,)),  # a link into another workstream's epic: fine
        ]
    )
    gh.issues[1].blocked_by.append(3)  # blocked by its own grandchild
    out = run(gh, "tree")
    flags = out.split("Flags:\n")[1].splitlines()
    assert flags == [
        "  #1 is blocked by #3, its own ancestor or descendant: it can never start",
        "  #4 is under #1 > #2 > #3: past 3 levels",
        "  #5 is blocked by #1, its own ancestor or descendant: it can never start",
        "  #9 is open under closed #8 (run `issue.py sync`)",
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


def test_block_refuses_a_link_to_an_ancestor_or_descendant() -> None:
    gh = FakeGitHub([issue(1), issue(10, parent=1), issue(11, parent=10), issue(20), issue(21, parent=20)])
    with pytest.raises(Failed, match="#1 and #11 are on one line of descent"):
        run(gh, "block", "11", "--by", "1")
    with pytest.raises(Failed, match="#11 and #1 are on one line of descent"):
        run(gh, "block", "1", "--by", "21,11")
    assert gh.mutations == []
    run(gh, "block", "11", "--by", "21")  # across workstreams: allowed
    run(gh, "unblock", "11", "--by", "21")
    assert gh.names() == ["addBlockedBy", "removeBlockedBy"]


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


def test_create_a_level_1_issue_makes_it_then_sets_status_and_fields(tmp_path: Path) -> None:
    gh = FakeGitHub([])
    out = run(
        gh, "create", "--title", "T", "--body-file", spec(tmp_path), "--priority", "Medium",
        "--component", "acoustic-simulation",
    )  # fmt: skip
    assert out.startswith("#99 T")
    assert "Under: (top level)" in out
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
                "fields": [{"fieldId": "F-pri", "singleSelectOptionId": "P-Medium"}],
            },
        ),
        ("addLabelsToLabelable", {"issue": "I-99", "labels": ["L-acoustic-simulation"]}),
    ]
    assert "Component: acoustic-simulation" in out


def test_create_a_sub_issue_adds_it_to_its_parent(tmp_path: Path) -> None:
    gh = FakeGitHub([issue(1), issue(10, parent=1)])
    out = run(gh, "create", "--title", "T", "--body-file", spec(tmp_path), "--parent", "10")
    assert gh.issues[99].parent == 10
    assert gh.issues[10].type == "Task"  # the parent's type is left alone
    assert "Under: #1 > #10" in out


def test_create_refuses_a_fourth_level_and_checks_names_first(tmp_path: Path) -> None:
    body = spec(tmp_path)
    gh = FakeGitHub([issue(1), issue(10, parent=1), issue(11, parent=10)])
    with pytest.raises(Failed, match="#11 is at level 3: a sub-issue would pass 3 levels"):
        run(gh, "create", "--title", "T", "--body-file", body, "--parent", "11")
    with pytest.raises(Failed, match="No issue type"):
        run(gh, "create", "--title", "T", "--body-file", body, "--type", "Epic")
    with pytest.raises(Failed, match="No component"):
        run(gh, "create", "--title", "T", "--body-file", body, "--component", "Strings")
    with pytest.raises(Failed, match="nothing to clear"):
        run(gh, "create", "--title", "T", "--body-file", body, "--component", "none")
    with pytest.raises(Failed, match="No status"):
        run(gh, "create", "--title", "T", "--body-file", body, "--status", "Doing")
    assert gh.mutations == []


def test_create_a_feature(tmp_path: Path) -> None:
    gh = FakeGitHub([])
    run(gh, "create", "--title", "T", "--body-file", spec(tmp_path), "--type", "feature")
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
    gh = FakeGitHub([issue(10, body="Goal."), issue(11, parent=10), issue(12)])
    run(gh, "report", "10", "--body-file", str(body))
    assert gh.issues[10].body == "Goal.\n\n<!-- batch-run -->\nBatch run, 2026-12-15\n<!-- /batch-run -->"
    with pytest.raises(Failed, match="no sub-issues"):
        run(gh, "report", "12", "--body-file", str(body))
    body.write_text("  \n", encoding="utf-8")
    with pytest.raises(Failed, match="empty"):
        run(gh, "report", "10", "--body-file", str(body))
