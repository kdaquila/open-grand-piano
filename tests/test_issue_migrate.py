"""The one-off migration (.claude/skills/issue/migrate.py): its plan and its apply, on a fake GitHub."""

import datetime
import json
from pathlib import Path
from typing import Any

import pytest
from issue_fake import FakeGitHub, Rec, issue

from issue import Failed, flags, load_repo, to_issue
from migrate import apply, make_plan, markdown, read_milestones, read_open, read_plan, run_command

TODAY = datetime.date(2026, 12, 18)
BLOCKER = (
    "**Blocked by:** #39 (the mesh pipeline) and #121 (the agraffe). "
    "Stated here rather than as GitHub links: one issue can block at most 100 others.\n"
)
MILESTONES = [
    {"number": 18, "title": "Model M3.02: the string's supports (FEM)", "description": "On hold: supports."},
    {"number": 27, "title": "Model M3.03: hammer and backcheck (FEM)", "description": "On hold: hammer."},
    {"number": 39, "title": "Model M9: the CAD pipeline", "description": "The pivot."},
    {"number": 5, "title": "Model M6: the whole keyboard", "description": ""},
    {"number": 16, "title": "Engine M2: after the MVP", "description": ""},
]


def world() -> list[Rec]:
    """A small copy of the repository: two remesh groups, the CAD pipeline, Geometry, Engine M2 (split
    between two workstreams), the issues with no milestone, and one nobody placed."""
    return [
        issue(123, "Draft", milestone=18, body="## Goal\nX\n\n" + BLOCKER + "\n## Rest\n", component="Model"),
        issue(124, "Draft", milestone=18, body=BLOCKER, priority="High", component="Model, FEM"),
        issue(234, "Draft", milestone=27, body=BLOCKER),
        issue(312, "Backlog", milestone=39),
        issue(310, "Backlog", milestone=39),  # Motion, by override
        issue(66, "Backlog", milestone=5, blocked_by=(67,)),
        issue(67, "Backlog", milestone=5),
        issue(50, "Backlog", milestone=16),
        issue(47, "Backlog", milestone=16),  # Engine sound, by override
        issue(315, "In progress"),  # left out: its PR carries the plan
        issue(317, "Draft", body="A parent carries `<!-- migration-parent: M3.04 -->`.\n"),
        issue(316, "Draft", blocked_by=(315,)),
        issue(400, "Backlog"),  # no milestone, no override: unplaced
        issue(39, "Done"),
    ]


def setup(recs: list[Rec] | None = None) -> tuple[FakeGitHub, dict[str, Any]]:
    gh = FakeGitHub(recs or world(), MILESTONES)
    repo = load_repo(gh, "o", "r")
    plan = make_plan(read_open(gh, repo), read_milestones(gh, repo), TODAY)
    return gh, plan


def go(gh: FakeGitHub, plan: dict[str, Any], dry_run: bool = False) -> tuple[int, list[str], list[float]]:
    said: list[str] = []
    slept: list[float] = []
    repo = load_repo(gh, "o", "r")
    n = apply(gh, gh.send, repo, plan, dry_run=dry_run, interval=0, say=said.append, sleep=slept.append)
    return n, said, slept


def placed(plan: dict[str, Any]) -> dict[str, list[Any]]:
    """Each workstream's nodes: numbers, and parents by key."""
    return {
        w["name"]: [n["parent"]["key"] if isinstance(n, dict) else n for n in w["nodes"]] for w in plan["workstreams"]
    }


def without_unplaced(recs: list[Rec]) -> list[Rec]:
    return [r for r in recs if r.number != 400]


# --- plan ----------------------------------------------------------------------------------------


def test_plan_proposes_the_default_workstreams_and_parents() -> None:
    _, plan = setup()
    assert placed(plan) == {
        "Repo": [317, 316],
        "CAD parts": [312, "Model M3.02", "Model M3.03"],
        "Geometry": [67, 66],  # #66 waits on #67, so it follows it
        "Motion": [310],
        "Engine sound": [47],
        "Engine platforms": [50],
    }
    parent = plan["workstreams"][1]["nodes"][1]["parent"]
    assert parent["title"] == "CAD parts: the string's supports (FEM)"
    assert parent["subs"] == [124, 123]  # High priority first
    assert parent["body"].startswith("### Goal\n\nOn hold: supports.\n\n### Approach")
    assert parent["body"].endswith("<!-- migration-parent: Model M3.02 -->")
    assert plan["text_blockers"] == [123, 124, 234]
    assert plan["milestones_to_close"] == [5, 16, 18, 27, 39]
    assert plan["unplaced"] == [400]
    assert any("Unplaced" in q and "#400" in q for q in plan["questions"])


def test_plan_writes_its_json_and_prints_markdown(tmp_path: Path) -> None:
    gh = FakeGitHub(world(), MILESTONES)
    said: list[str] = []
    out = tmp_path / "plan.json"
    run_command(["plan", "--out", str(out)], gh, gh.send, load_repo(gh, "o", "r"), TODAY, said.append)
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["written"] == "2026-12-18"
    text = said[0]
    assert "**CAD parts** (3 nodes)" in text
    assert "2. **Epic** CAD parts: the string's supports (FEM) (2 sub-issues: #124, #123)" in text
    assert "**Links:** 4 node-to-node" in text
    assert gh.mutations == []


def test_read_plan_refuses_an_issue_twice_and_a_stray_cross_link() -> None:
    _, plan = setup()
    twice = json.loads(json.dumps(plan))
    twice["workstreams"][0]["nodes"].append(50)
    with pytest.raises(Failed, match="#50 is in the plan twice"):
        read_plan(twice)
    stray = json.loads(json.dumps(plan))
    stray["cross_links"] = [{"issue": 310, "blocked_by": 123}]  # a sub-issue, not a node
    with pytest.raises(Failed, match="names #123, which isn't a node"):
        read_plan(stray)
    plan["cross_links"] = [{"issue": 310, "blocked_by": "Model M3.03"}]
    assert read_plan(plan).links()[-1] == (310, "Model M3.03")
    assert "Cross-workstream: #310 after 'Model M3.03'." in markdown(plan)


# --- apply ---------------------------------------------------------------------------------------


def test_dry_run_counts_the_writes_and_writes_nothing() -> None:
    gh, plan = setup(without_unplaced(world()))
    n, said, _ = go(gh, plan, dry_run=True)
    assert gh.mutations == []
    assert said[:9] == [
        f"Dry run: {n} writes.",
        "  1. create the Epic parents: 6",
        "  2. attach the sub-issues: 3",
        "  3. set Workstream on the nodes: 8",
        "  4. link the chains: 3",
        "  5. remove the text blockers: 3",
        "  6. derive the parents' status: 0",
        "  7. clear the milestones: 9",
        "  8. close the milestones: 5",
    ]
    assert n == 37


def end_state(gh: FakeGitHub) -> Any:
    """What the migration leaves, by issue (new parents by title): enough to compare two runs."""
    return sorted(
        (
            r.title,
            r.state,
            r.status,
            r.type,
            sorted(r.fields.items()),
            r.parent,
            sorted(r.blocked_by),
            r.milestone,
            r.body,
        )
        for r in gh.issues.values()
    )


def test_apply_makes_the_issues_match_the_plan_and_a_dry_run_then_finds_nothing() -> None:
    gh, plan = setup(without_unplaced(world()))
    plan["cross_links"] = [{"issue": 310, "blocked_by": "Model M3.03"}]
    go(gh, plan)
    parents = [r for r in gh.issues.values() if r.type == "Epic"]
    assert sorted(p.title for p in parents) == [
        "CAD parts: hammer and backcheck (FEM)",
        "CAD parts: the string's supports (FEM)",
    ]
    supports = next(p for p in parents if "supports" in p.title)
    hammer = next(p for p in parents if "hammer" in p.title)
    assert supports.status == "Draft"
    assert supports.fields == {"Workstream": "CAD parts", "Component": "FEM, Model", "Priority": "High"}
    assert gh.issues[123].parent == gh.issues[124].parent == supports.number
    assert gh.issues[123].body == "## Goal\nX\n\n\n## Rest\n"  # the line alone is gone
    assert gh.issues[312].fields["Workstream"] == "CAD parts"
    assert gh.issues[317].fields["Workstream"] == "Repo"
    assert supports.blocked_by == [312] and hammer.blocked_by == [supports.number]
    assert gh.issues[316].blocked_by == [315, 317]
    assert gh.issues[310].blocked_by == [hammer.number]  # the cross link
    assert all(r.milestone is None for r in gh.issues.values())
    assert all(m["state"] == "CLOSED" for m in gh.milestones.values())
    repo = load_repo(gh, "o", "r")
    still_open = [to_issue(gh.node(r)) for r in gh.issues.values() if r.state == "OPEN" and r.number != 315]
    assert flags(still_open) == []
    assert go(gh, plan, dry_run=True)[0] == 0
    assert read_open(gh, repo)[supports.number].body.endswith("-->")


def test_a_rerun_after_a_failure_finishes_the_job_without_a_second_parent() -> None:
    clean, plan = setup(without_unplaced(world()))
    go(clean, plan)
    for fail_at in (1, 2, 4, 9, 20, 30, 37):
        gh, plan = setup(without_unplaced(world()))
        gh.fail_at, gh.fail_message = fail_at, "GitHub said: Something went wrong."
        with pytest.raises(Failed, match="Something went wrong"):
            go(gh, plan)
        go(gh, plan)
        assert end_state(gh) == end_state(clean), fail_at
        assert sum(r.type == "Epic" for r in gh.issues.values()) == 2


def test_a_rate_limit_waits_and_retries_then_stops_after_three() -> None:
    gh, plan = setup(without_unplaced(world()))
    gh.fail_at, gh.fail_times = 5, 2
    n, said, slept = go(gh, plan)
    assert slept == [60.0, 120.0]
    assert n == len(gh.mutations) == 37
    assert any(line.startswith("Rate limited at write 5") for line in said)
    gh, plan = setup(without_unplaced(world()))
    gh.fail_at, gh.fail_times = 5, 4
    with pytest.raises(Failed, match="rerun `apply` later"):
        go(gh, plan)
    assert len(gh.mutations) == 4


def test_apply_refuses_a_plan_the_issues_have_moved_from() -> None:
    gh, plan = setup(without_unplaced(world()))
    gh.issues[401] = issue(401)
    gh.issues[50] = issue(50, "Done")
    with pytest.raises(Failed, match=r"closed since the plan was written: #50; open but not in the plan: #401"):
        go(gh, plan)
    assert gh.mutations == []


def test_apply_refuses_a_link_past_the_cap() -> None:
    recs = without_unplaced(world()) + [issue(n, blocked_by=(312,), milestone=39) for n in range(500, 550)]
    gh, plan = setup(recs)
    for w in plan["workstreams"]:  # put the 50 in Motion, out of the chain after #312
        if w["name"] == "CAD parts":
            w["nodes"] = [n for n in w["nodes"] if not (isinstance(n, int) and n >= 500)]
        if w["name"] == "Motion":
            w["nodes"] += list(range(500, 550))
    with pytest.raises(Failed, match="#312 would block more than 50 issues"):
        go(gh, plan, dry_run=True)


def test_a_rerun_derives_a_parents_status_from_all_its_planned_sub_issues() -> None:
    recs = without_unplaced(world())
    next(r for r in recs if r.number == 124).status = "Backlog"  # #124 is attached first, #123 (Draft) next
    gh, plan = setup(recs)
    gh.fail_at, gh.fail_message = 8, "GitHub said: Something went wrong."  # after #124 is attached, before #123
    with pytest.raises(Failed):
        go(gh, plan)
    supports = next(r for r in gh.issues.values() if r.type == "Epic" and "supports" in r.title)
    assert [r.number for r in gh.issues.values() if r.parent == supports.number] == [124]
    go(gh, plan)
    assert supports.status == "Draft"  # derived from #123 and #124, not from #124 alone
    assert go(gh, plan, dry_run=True)[0] == 0
