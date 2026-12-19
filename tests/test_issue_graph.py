"""The Issue Graph's report and page (.claude/skills/issue/issue_graph.py), from a fixture of issues served by the
issue helper's fake GitHub (tests/issue_fake.py), across two pages."""

import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from issue_fake import FakeGitHub, issue

from issue import STATUSES, Failed, to_issue
from issue_graph import (
    PLACEHOLDER,
    TEMPLATE,
    Snapshot,
    analyse,
    fetch,
    lane_flags,
    main,
    page,
    page_data,
    report,
    run_command,
)

NOW = datetime.datetime(2026, 12, 18, 9, 30, tzinfo=datetime.UTC)


def fixture() -> FakeGitHub:
    """Three workstreams and the cases the report must handle; see each line's note."""
    gh = FakeGitHub(
        [
            # CAD parts: a lone node, then a parent (stale: stored Backlog, derived In progress), then a node.
            issue(10, "Todo", workstream="CAD parts", title="Ten"),
            issue(11, "Backlog", workstream="CAD parts", blocked_by=(10,), kind="Feature", title="Eleven"),
            issue(12, "Backlog", parent=11, title="Twelve"),  # waits only through its parent's blocker
            issue(13, "Todo", parent=11, title="Thirteen"),
            issue(14, "Done", parent=11, title="Fourteen"),  # a closed sub-issue
            issue(15, "Backlog", workstream="CAD parts", blocked_by=(11,), title="Fifteen"),
            issue(16, "Done", workstream="CAD parts", title="Sixteen"),  # a closed node
            # Geometry: a Draft holding up the chain; a parent typed Task; two predecessors; a cycle.
            issue(20, "Draft", workstream="Geometry", title="Twenty"),
            issue(21, "Backlog", workstream="Geometry", blocked_by=(20,), title="Twenty-one"),
            issue(22, "Backlog", workstream="Geometry", blocked_by=(21,), title="Twenty-two"),
            issue(23, "Backlog", parent=22, blocked_by=(10,), title="Twenty-three"),  # its own link, across
            issue(25, "Backlog", parent=22, workstream="Geometry", title="Twenty-five"),  # a Workstream of its own
            issue(26, "Backlog", parent=22, title="Twenty-six"),  # a sub-issue with a sub-issue
            issue(27, "Backlog", parent=26, title="Twenty-seven"),
            issue(24, "Backlog", workstream="Geometry", blocked_by=(22, 21), title="Twenty-four"),
            issue(40, "Backlog", workstream="Geometry", blocked_by=(41,), title="Forty"),
            issue(41, "Backlog", workstream="Geometry", blocked_by=(40,), title="Forty-one"),
            # Hearing: one lone node.
            issue(30, "In progress", workstream="Hearing", title="Thirty"),
            # An orphan, and a parent with no Workstream.
            issue(50, "Backlog", title="Fifty"),
            issue(60, "Backlog", kind="Feature", title="Sixty"),
            issue(61, "Backlog", parent=60, title="Sixty-one"),
        ]
    )
    gh.page_size = 15
    return gh


def snapshot(gh: FakeGitHub | None = None) -> Snapshot:
    return fetch(gh or fixture(), "o", "r", NOW)


def section(text: str, heading: str) -> list[str]:
    """The lines of one section of the report, without its heading."""
    block = next(b for b in text.split("\n\n") if b.startswith(heading + ":"))
    return block.splitlines()[1:]


def test_fetch_pages_through_open_and_closed_issues() -> None:
    gh = fixture()
    calls: list[Any] = []

    def run(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        calls.append(variables.get("after"))
        return gh(query, variables)

    snap = fetch(run, "o", "r", NOW)
    assert calls == [None, None, "15"]  # the repository's fields, then two pages
    assert [n["number"] for n in snap.issues] == sorted(gh.issues)
    assert snap.workstreams[:3] == ("Repo", "CAD parts", "Geometry")
    assert snap.taken == "2026-12-18T09:30:00+00:00"


def test_lanes_in_chain_order_with_columns_and_closed_nodes() -> None:
    assert section(report(analyse(snapshot()), "lanes"), "Lanes") == [
        "  CAD parts:",
        "    #10 [Todo] Ten (column 0)",
        "    #11 [In progress] Eleven (parent, 2/3 sub-issues open; column 1; blocked by #10)",
        "    #15 [Backlog] Fifteen (column 2; blocked by #11)",
        "    closed: #16",
        "  Geometry:",
        "    #20 [Draft] Twenty (column 0)",
        "    #21 [Backlog] Twenty-one (column 1; blocked by #20)",
        "    #22 [Backlog] Twenty-two (parent, 3/3 sub-issues open; column 2; blocked by #21)",
        "    #24 [Backlog] Twenty-four (column 3; blocked by #22, #21)",
        "    #40 [Backlog] Forty (column 0; blocked by #41)",
        "    #41 [Backlog] Forty-one (column 0; blocked by #40)",
        "  Hearing:",
        "    #30 [In progress] Thirty (column 0)",
    ]


def test_cross_links_count_a_sub_issue_in_its_parents_workstream() -> None:
    assert section(report(analyse(snapshot()), "cross"), "Cross-workstream links") == [
        "  #10 (CAD parts) blocks #23 (Geometry)"
    ]


def test_cycles() -> None:
    a = analyse(snapshot())
    assert a.cycles == [[40, 41]]
    assert section(report(a, "cycles"), "Cycles") == ["  #40 [Backlog] Forty <-> #41 [Backlog] Forty-one"]


def test_ready_leaves_out_waiting_issues_and_lists_those_in_flight() -> None:
    a = analyse(snapshot())
    # 12 and 13 wait through their parent's blocker, 27 through its grandparent's, 40 and 41 on each other
    assert a.ready == [10, 61]
    assert a.in_flight == [30]
    assert section(report(a, "ready"), "Ready") == [
        "  CAD parts:",
        "    #10 [Todo] Ten",
        "  no workstream:",
        "    #61 [Backlog] Sixty-one (sub-issue of #60)",
        "  In flight:",
        "    Hearing:",
        "      #30 [In progress] Thirty",
    ]


def test_critical_path_counts_parents_with_open_sub_issues_as_nothing() -> None:
    a = analyse(snapshot())
    assert (a.critical, a.critical_length) == ([20, 21, 23, 22, 24], 4)
    assert section(report(a, "critical"), "Critical path") == [
        "  4 issues; links inside a cycle left out:",
        "    #20 [Draft] Twenty (Geometry)",
        "    #21 [Backlog] Twenty-one (Geometry)",
        "    #23 [Backlog] Twenty-three (Geometry; sub-issue of #22)",
        "    #22 [Backlog] Twenty-two (Geometry)",
        "    #24 [Backlog] Twenty-four (Geometry)",
    ]


def test_a_draft_holding_up_its_chain() -> None:
    assert section(report(analyse(snapshot()), "stalled"), "Stalled at a Draft") == [
        "  #20 [Draft] Twenty (Geometry): holds up 4 in Geometry"  # 21, 23, 24, 25; not the parents 22 and 26
    ]


def test_draft_sub_issues_fold_into_their_draft_parent() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Backlog", workstream="Repo", kind="Feature"),
            issue(2, "Draft", parent=1),
            issue(3, "Draft", parent=1),
            issue(4, "Backlog", workstream="Repo", blocked_by=(1,)),
        ]
    )
    a = analyse(snapshot(gh))
    assert [(s.number, s.holds, s.folded) for s in a.stalled] == [(1, 1, (2, 3))]
    assert section(report(a, "stalled"), "Stalled at a Draft") == [
        "  #1 [Draft] Issue 1 (Repo): holds up 1 in Repo; so do 2 of its Draft sub-issues"
    ]


def test_convention_checks_are_the_lane_flags_then_its_own() -> None:
    snap = snapshot()
    checks = section(report(analyse(snap), "checks"), "Convention checks")
    tree_flags = lane_flags(i for i in (to_issue(n) for n in snap.issues) if i.is_open)
    assert checks[: len(tree_flags)] == [f"  {f}" for f in tree_flags]
    assert checks == [
        "  #25 is a sub-issue (of #22) with a Workstream of its own",
        "  #26 is a sub-issue (of #22) with sub-issues: one level only",
        "  #50 is neither a node nor a sub-issue (no Workstream, no parent)",
        "  #60 is a parent with no Workstream",
        "  cycle: #40 -> #41 -> #40",
        "  #21 has 2 successors in Geometry (#22, #24): a chain has one",
        "  #24 has 2 predecessors in Geometry (#21, #22): a chain has one",
        "  #11's stored status is Backlog, derived In progress (run `issue.py sync`)",
    ]


def test_more_checks_parents_and_the_cap() -> None:
    gh = FakeGitHub(
        [
            issue(1, "Backlog", workstream="Repo", kind="Feature"),  # no sub-issues: not a parent, and not flagged
            issue(2, "Backlog", workstream="Repo", kind="Feature"),  # open, its only sub-issue closed
            issue(3, "Done", parent=2),
            issue(4, "Done", workstream="Repo", kind="Feature"),  # closed, a sub-issue open
            issue(5, "Backlog", parent=4),
        ]
    )
    raw = snapshot(gh)
    nodes = [dict(n) for n in raw.issues]
    nodes[0] = {**nodes[0], "blocking": {"totalCount": 51}}
    checks = analyse(Snapshot(raw.taken, raw.repo, raw.workstreams, tuple(nodes))).checks
    assert not any(c.startswith("#1 ") and "sub-issues" in c for c in checks)
    assert "#1 blocks 51 issues, past the cap of 50" in checks
    assert "#2 is open but all its sub-issues are closed (run `issue.py sync`)" in checks
    assert "#4 is closed but has 1 open sub-issues" in checks


def test_more_blockers_than_fetched_fails() -> None:
    raw = snapshot()
    nodes = [dict(n) for n in raw.issues]
    nodes[1] = {**nodes[1], "blockedBy": {**nodes[1]["blockedBy"], "totalCount": 51}}
    with pytest.raises(Failed, match="#11 is blocked by 51 issues, more than the 1 fetched"):
        analyse(Snapshot(raw.taken, raw.repo, raw.workstreams, tuple(nodes)))


def test_save_then_from_round_trips(tmp_path: Path) -> None:
    saved = tmp_path / "snap.json"
    fetched = run_command(["--save", str(saved)], fixture(), ("o", "r"), NOW)

    def offline(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("--from must not reach GitHub")

    assert Snapshot.from_json(saved.read_text(encoding="utf-8")) == snapshot()
    assert run_command(["--from", str(saved)], offline, ("", ""), NOW) == fetched
    assert run_command(["--from", str(saved), "--only", "cycles"], offline, ("", ""), NOW).startswith("Cycles:")


def bad_snapshots(tmp_path: Path) -> dict[str, Path]:
    """One file per way a --from file can be wrong."""
    files = {
        "missing": tmp_path / "missing.json",
        "not JSON": tmp_path / "not.json",
        "not a snapshot": tmp_path / "keys.json",
        "a bad issue": tmp_path / "issue.json",
    }
    files["not JSON"].write_text("{", encoding="utf-8")
    files["not a snapshot"].write_text('{"taken": "x", "issues": []}', encoding="utf-8")
    good = json.loads(snapshot().to_json())
    good["issues"][0] = {"number": 10}
    files["a bad issue"].write_text(json.dumps(good), encoding="utf-8")
    return files


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("missing", r"Can't read the snapshot .*missing\.json: "),
        ("not JSON", r"not\.json isn't JSON \(Expecting property name enclosed in double quotes, line 1 column 2\)"),
        ("not a snapshot", r"keys\.json isn't a snapshot: no 'repo', 'workstreams'\."),
        ("a bad issue", r"issue\.json isn't a snapshot: issue 10 can't be read \(KeyError: "),
    ],
)
def test_a_bad_from_file_fails_saying_why(tmp_path: Path, case: str, message: str) -> None:
    path = bad_snapshots(tmp_path)[case]
    with pytest.raises(Failed, match=message):
        run_command(["--from", str(path)], fixture(), ("", ""), NOW)


def test_a_bad_from_file_prints_one_line_and_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for path in bad_snapshots(tmp_path).values():
        monkeypatch.setattr(sys, "argv", ["issue_graph.py", "--from", str(path)])
        with pytest.raises(SystemExit) as stop:
            main()
        assert stop.value.code == 1
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith("issue_graph.py: ") and err.count("\n") == 1, err


def test_report_has_every_section_and_says_none_when_empty() -> None:
    text = report(analyse(snapshot(FakeGitHub([issue(1, "Backlog", workstream="Repo")]))))
    headings = [b.splitlines()[0] for b in text.split("\n\n")]
    assert headings == [
        "Lanes:", "Cross-workstream links:", "Cycles:", "Ready:", "Critical path:", "Stalled at a Draft:",
        "Convention checks:",
    ]  # fmt: skip
    assert section(text, "Cycles") == ["  None"]
    assert section(text, "Convention checks") == ["  None"]


# --- The page --------------------------------------------------------------------------------------


def inlined(html: str) -> dict[str, Any]:
    """The data the page carries, parsed from its one data script."""
    found = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
    assert found, "the page has no data script"
    data: dict[str, Any] = json.loads(found.group(1))
    return data


def test_page_carries_the_same_analyses_as_the_report(tmp_path: Path) -> None:
    out = tmp_path / "page" / "index.html"
    text = run_command(["--page", str(out)], fixture(), ("o", "r"), NOW)
    data = inlined(out.read_text(encoding="utf-8"))
    a = analyse(snapshot())
    assert data["ready"] == a.ready
    assert data["critical"] == a.critical
    assert data["checks"] == a.checks
    for key, heading in (("ready", "Ready"), ("critical", "Critical path"), ("checks", "Convention checks")):
        assert data["text"][key][1:] == section(text, heading)
    assert data["taken"] == "2026-12-18T09:30:00+00:00"
    shown = {i["number"] for i in data["issues"]}
    assert {14, 16} <= shown  # the closed sub-issue and the closed node, to draw faded or hide
    assert data["lanes"][0] == {"name": "CAD parts", "nodes": [[10, 0], [11, 1], [15, 2]], "closed": [16]}


def test_page_counts_each_section_in_what_it_lists() -> None:
    """The panel's headings count issues, links, cycles or checks, never the report's lines (the Lanes
    section has a line per workstream as well as per issue)."""
    s = snapshot()
    assert page_data(s, analyse(s))["counts"] == {
        "lanes": "3 workstreams, 10 open, 1 done",
        "cross": "1 link",
        "cycles": "1 cycle",
        "ready": "2 ready, 1 in flight",
        "critical": "4 issues",
        "stalled": "1 Draft",
        "checks": "8 checks",
    }
    empty = FakeGitHub([issue(1, "Done", workstream="Repo")])
    e = snapshot(empty)
    assert page_data(e, analyse(e))["counts"]["ready"] == "0 ready"
    assert page_data(e, analyse(e))["counts"]["checks"] == "0 checks"


def test_page_escapes_markup_in_a_title() -> None:
    titles = ["</script><b>x", "<!--<script> y"]
    gh = FakeGitHub([issue(n + 1, "Backlog", workstream="Repo", title=t) for n, t in enumerate(titles)])
    snap = snapshot(gh)
    html = page(snap, analyse(snap), TEMPLATE.read_text(encoding="utf-8"))
    data = html[html.index('<script id="data"') :].split(">", 1)[1].split("</script>", 1)[0]
    assert "<" not in data  # nothing in the data can end the script or open a comment
    assert [i["title"] for i in inlined(html)["issues"]] == titles


def test_template_loads_only_its_font_from_outside_and_has_one_placeholder() -> None:
    template = TEMPLATE.read_text(encoding="utf-8")
    assert template.count(PLACEHOLDER) == 1
    outside = re.findall(r"""(?:src|href)\s*=\s*["']?((?:https?:)?//[^"'\s>]+)""", template)
    assert outside and all(re.match(r"https://fonts\.(googleapis|gstatic)\.com(/|$)", u) for u in outside), outside
    assert "<script src" not in template
    assert not re.search(r"@import|url\(\s*['\"]?(https?:)?//|fetch\(|XMLHttpRequest|WebSocket", template)


def test_page_data_lists_each_issues_blockers_and_what_it_blocks() -> None:
    snap = snapshot()
    by_number = {i["number"]: i for i in page_data(snap, analyse(snap))["issues"]}
    assert by_number[10]["blocks"] == [11, 23]
    assert by_number[12]["waiting"] == [{"who": 11, "by": 10}]
    assert by_number[23]["workstream"] == "Geometry"


def test_page_states_and_levels() -> None:
    snap = snapshot()
    by_number = {i["number"]: i for i in page_data(snap, analyse(snap))["issues"]}
    states = {n: by_number[n]["state"] for n in (10, 11, 12, 14, 16, 20, 21, 22, 26, 27, 30, 40)}
    assert states == {
        10: "ready",  # Todo, no blockers
        11: "inprogress",  # derived from its closed sub-issue
        12: "waiting",  # through its parent's blocker
        14: "done",
        16: "done",
        20: "draft",
        21: "waiting",
        22: "waiting",  # every open sub-issue waits through its blocker, #21
        26: "waiting",
        27: "waiting",  # through its grandparent's blocker, #21
        30: "inprogress",
        40: "waiting",
    }
    assert by_number[11]["levels"] == [{"ordered": False, "children": [12, 13, 14]}]
    assert by_number[10]["levels"] == []


def test_page_offers_every_status_and_the_bar_has_no_show_closed() -> None:
    snap = snapshot()
    assert page_data(snap, analyse(snap))["statuses"] == list(STATUSES)
    assert "Done" in STATUSES and "Not planned" in STATUSES and "Duplicate" in STATUSES
    template = TEMPLATE.read_text(encoding="utf-8")
    assert 'id="closed"' not in template and "V.closed" not in template.replace("delete V.closed", "")
