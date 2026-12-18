"""The one-off migration from milestones to workstreams (#315 plans it, #317 applies it and deletes this file).

    uv run python .claude/skills/issue/migrate.py plan [--out F]       # writes migration-plan.json, prints Markdown
    uv run python .claude/skills/issue/migrate.py describe F           # the Markdown of a (hand-edited) plan
    uv run python .claude/skills/issue/migrate.py snapshot --out F     # every open issue and milestone, as JSON
    uv run python .claude/skills/issue/migrate.py apply F [--dry-run] [--interval S]

`plan` reads the open issues and milestones and proposes the workstreams: each one's nodes in chain
order (an issue number, or an Epic parent to create with its sub-issues), the cross-workstream links,
the text-only blockers to remove and the milestones to close. It writes nothing to GitHub.

The plan's JSON is what the owner reviews and edits: move a node within or between workstreams, unwrap
a parent, add a cross-workstream link. Each node is blocked by the one before it in its workstream; the
links aren't listed, so moving a node re-chains it.

`apply` writes what the plan says, step by step, skipping what's already there, so a rerun after a
failure finishes the job; `--dry-run` prints the writes and their count per step and writes nothing.
It paces its writes under GitHub's secondary rate limits (500 content-creating requests an hour), and
on a rate-limit refusal waits a minute, then two, then four, then stops, saying to rerun later.
"""

import argparse
import datetime
import io
import json
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from issue import (
    ADD_SUB,
    BLOCK,
    BLOCK_CAP,
    CREATE,
    ISSUE_SELECTION,
    NO_DATE,
    PARENT_TYPE,
    PRIORITY_ORDER,
    SET_BODY,
    SET_FIELDS,
    SET_STATUS,
    SUB_ISSUE_CAP,
    Failed,
    Issue,
    Repo,
    Runner,
    Sub,
    current_repo,
    derived_status,
    field_inputs,
    gh_runner,
    load_repo,
    pick,
    to_issue,
)

# Sends one REST request (method, path, JSON fields): a milestone's state, an issue's milestone.
RestRunner = Callable[[str, str, dict[str, Any]], None]

PLAN_FILE = Path(__file__).with_name("migration-plan.json")
MARKER = "<!-- migration-parent: {key} -->"
# The marker on a line of its own: an issue that only quotes it (#317's spec does) isn't a parent.
MARKER_RE = re.compile(r"^<!-- migration-parent: (.+?) -->$", re.M)
# The text-only blocker the remesh issues carry: GitHub's link cap was why it's text.
TEXT_BLOCKER_RE = re.compile(r"^\*\*Blocked by:\*\*[^\n]*Stated here rather than as GitHub links[^\n]*\n?", re.M)
ISSUE_RE = re.compile(r"#(\d+)")

# --- The default proposal (the owner settled the workstreams on 2026-12-18, #315) ------------------

# The workstream each milestone's issues go to, by the milestone title's prefix.
MILESTONE_STREAMS = [
    ("Model M3.", "CAD parts"),
    ("Model M9", "CAD parts"),
    ("Model M6", "Geometry"),
    ("Model M8", "Geometry"),
    ("Model M7", "Motion"),
    ("Cabinet M1", "Cabinet look"),
    ("Cabinet M2", "Cabinet look"),
    ("Cabinet M3", "Cabinet look"),
    ("Cabinet M4", "Cabinet build"),
    ("Cabinet M5", "Cabinet build"),
    ("FEM M", "String physics"),
    ("Engine M1", "Engine sound"),
    ("Engine M2", "Engine platforms"),
]
# Each workstream, in the field's order, with the milestones (title prefixes) in its chain's order.
STREAMS: dict[str, list[str]] = {
    "Repo": [],
    "CAD parts": ["Model M9", "Model M3."],
    "Geometry": ["Model M6", "Model M8"],
    "Motion": ["Model M7", "Model M9"],
    "Cabinet look": ["Cabinet M1", "Cabinet M2", "Cabinet M3"],
    "Cabinet build": ["Cabinet M4", "Cabinet M5"],
    "Hearing": ["FEM M2"],
    "String physics": ["FEM M1", "FEM M2"],
    "Engine sound": ["Engine M1", "Engine M2"],
    "Engine platforms": ["Engine M2"],
}
# Issues whose workstream isn't their milestone's (or that have no milestone).
ISSUE_STREAMS = {
    100: "Hearing",  # which model differences are audible: a hearing question on FEM results
    303: "Hearing",
    310: "Motion",  # the mechanism moving, though filed under the CAD pipeline
    311: "Motion",
    47: "Engine sound",  # Engine M2's three that make the engine a better instrument
    48: "Engine sound",
    49: "Engine sound",
    304: "Engine sound",
    108: "Cabinet look",
    316: "Repo",
    317: "Repo",
    319: "Repo",  # the patents and trademarks note: docs and a sources rule
    320: "Geometry",  # the grand's history and patents, checked part by part
}
# The milestones whose issues become an Epic parent's sub-issues (the rest become lone nodes).
PARENT_MILESTONES = re.compile(r"^Model M3\.(0[2-9]|1\d|2[01])\b")
# Issues put first in their workstream's chain, in this order.
FIRST = {"Repo": [317, 316]}
# Left out of the plan: the issue whose PR carries it, closed by the time it's applied.
LEFT_OUT = {315}


@dataclass(frozen=True)
class Open:
    """An open issue as the migration reads it."""

    issue: Issue
    body: str
    milestone: int | None
    milestone_title: str | None


MIGRATE_QUERY = (
    "query($owner: String!, $name: String!, $after: String) {"
    " repository(owner: $owner, name: $name) {"
    " issues(first: 50, after: $after, states: OPEN) { pageInfo { hasNextPage endCursor } nodes {"
    + ISSUE_SELECTION
    + " body milestone { number title } } } } }"
)
MILESTONES_QUERY = """
query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    milestones(first: 100, after: $after, states: OPEN) { pageInfo { hasNextPage endCursor }
      nodes { number title description } }
  }
}
"""


def paged(run: Runner, repo: Repo, query: str, key: str) -> list[dict[str, Any]]:
    """Every node of a paged connection under the repository."""
    nodes: list[dict[str, Any]] = []
    after: str | None = None
    while True:
        found = run(query, {"owner": repo.owner, "name": repo.name, "after": after})["repository"][key]
        nodes += found["nodes"]
        if not found["pageInfo"]["hasNextPage"]:
            return nodes
        after = found["pageInfo"]["endCursor"]


def read_open(run: Runner, repo: Repo) -> dict[int, Open]:
    """Every open issue, with its body and milestone."""
    found: dict[int, Open] = {}
    for node in paged(run, repo, MIGRATE_QUERY, "issues"):
        m = node.get("milestone") or {}
        found[node["number"]] = Open(to_issue(node), node.get("body") or "", m.get("number"), m.get("title"))
    return found


def read_milestones(run: Runner, repo: Repo) -> dict[int, dict[str, Any]]:
    """Every open milestone, by number."""
    return {m["number"]: m for m in paged(run, repo, MILESTONES_QUERY, "milestones")}


def marker(o: Open) -> str | None:
    """The plan key of a parent the migration made: an Epic whose body carries the marker."""
    found = MARKER_RE.search(o.body)
    return found.group(1) if found and (o.issue.type or "").lower() == PARENT_TYPE.lower() else None


# --- plan ------------------------------------------------------------------------------------------


def milestone_key(title: str) -> str:
    """A milestone's short name: "Model M3.04" from "Model M3.04: plate and pinblock"."""
    return title.split(":", 1)[0].strip()


def milestone_name(title: str) -> str:
    """A milestone's name without its number: "plate and pinblock"."""
    return title.split(":", 1)[1].strip() if ":" in title else title


def natural(text: str) -> tuple[Any, ...]:
    """A key that sorts "M3.10" after "M3.9" and "M10" after "M9"."""
    return tuple(int(p) if p.isdigit() else p for p in re.split(r"(\d+)", text))


def stream_of(o: Open) -> str | None:
    """The workstream the default proposal puts an issue in."""
    if o.issue.number in ISSUE_STREAMS:
        return ISSUE_STREAMS[o.issue.number]
    title = o.milestone_title or ""
    return next((stream for prefix, stream in MILESTONE_STREAMS if title.startswith(prefix)), None)


def rank(stream: str, o: Open) -> tuple[Any, ...]:
    """Where an issue goes in its workstream's chain, before its links are honoured: the issues named
    first, then by its milestone's place in the workstream (milestones not listed, and none, last),
    then Priority, then number."""
    first = FIRST.get(stream, [])
    if o.issue.number in first:
        return (0, first.index(o.issue.number))
    prefixes = STREAMS.get(stream, [])
    title = o.milestone_title or ""
    place = next((k for k, p in enumerate(prefixes) if title.startswith(p)), len(prefixes))
    priority = PRIORITY_ORDER.get(o.issue.fields.get("Priority", "").lower(), len(PRIORITY_ORDER))
    return (1, place, natural(milestone_key(title)) if title else (), priority, o.issue.number)


def honour_links(order: list[int], blocked_by: dict[int, list[int]]) -> list[int]:
    """The order, moved only as far as each item's existing blockers among the others need."""
    members = set(order)
    placed: list[int] = []
    done: set[int] = set()
    remaining = list(order)
    while remaining:
        nxt = next(
            (n for n in remaining if all(b in done or b not in members for b in blocked_by.get(n, []))), remaining[0]
        )
        placed.append(nxt)
        done.add(nxt)
        remaining.remove(nxt)
    return placed


def parent_body(milestone: dict[str, Any], key: str) -> str:
    """An Epic parent's body, in the template's sections, with the marker that finds it again."""
    goal = (milestone.get("description") or "").strip() or milestone_name(milestone["title"])
    return "\n\n".join(
        [
            "### Goal",
            goal,
            "### Approach",
            "Built as its sub-issues (the workstreams rule: `.claude/rules/workstreams.md`).",
            "### Acceptance checks",
            "- Every sub-issue closed.",
            "### Open questions",
            "None.",
            "### Out of scope",
            "Anything not in its sub-issues. Made from the milestone "
            f"\u201c{milestone['title']}\u201d by #315's migration.",
            MARKER.format(key=key),
        ]
    )


def make_plan(issues: dict[int, Open], milestones: dict[int, dict[str, Any]], today: datetime.date) -> dict[str, Any]:
    """The default proposal, as the plan's JSON."""
    by_stream: dict[str, list[Open]] = {name: [] for name in STREAMS}
    unplaced: list[int] = []
    for o in issues.values():
        if o.issue.number in LEFT_OUT or marker(o):
            continue
        stream = stream_of(o)
        if stream is None:
            unplaced.append(o.issue.number)
        else:
            by_stream[stream].append(o)

    parents: dict[str, dict[str, Any]] = {}
    workstreams: list[dict[str, Any]] = []
    for stream, members in by_stream.items():
        items: list[tuple[tuple[Any, ...], int | str]] = []
        for o in sorted(members, key=lambda o: rank(stream, o)):
            title = o.milestone_title or ""
            if PARENT_MILESTONES.match(title) and o.milestone is not None:
                key = milestone_key(title)
                if key not in parents:
                    m = milestones[o.milestone]
                    parents[key] = {
                        "key": key,
                        "title": f"{stream}: {milestone_name(title)}",
                        "body": parent_body(m, key),
                        "milestone": o.milestone,
                        "subs": [],
                    }
                    items.append((rank(stream, o), key))
                parents[key]["subs"].append(o.issue.number)
            else:
                items.append((rank(stream, o), o.issue.number))
        lone = [n for _, n in items if isinstance(n, int)]
        blocked = {n: [b for b, still_open in issues[n].issue.blocked_by if still_open] for n in lone}
        lone_order = iter(honour_links(lone, blocked))
        nodes: list[int | str] = [next(lone_order) if isinstance(n, int) else n for _, n in items]
        workstreams.append({"name": stream, "nodes": [node_json(n, parents) for n in nodes]})

    plan: dict[str, Any] = {
        "written": today.isoformat(),
        "workstreams": [w for w in workstreams if w["nodes"]],
        "cross_links": [],
        "text_blockers": sorted(n for n, o in issues.items() if n not in LEFT_OUT and TEXT_BLOCKER_RE.search(o.body)),
        "milestones_to_close": sorted(milestones),
        "unplaced": sorted(unplaced),
    }
    plan["questions"] = questions(plan, issues)
    return plan


def node_json(node: int | str, parents: dict[str, dict[str, Any]]) -> Any:
    return {"parent": parents[node]} if isinstance(node, str) else node


# --- reading a plan --------------------------------------------------------------------------------

Ref = int | str  # an issue's number, or a parent's key


@dataclass(frozen=True)
class Plan:
    raw: dict[str, Any]
    chains: dict[str, list[Ref]]  # workstream -> its nodes in order
    parents: dict[str, dict[str, Any]]  # key -> {"key", "title", "body", "subs", ...}
    cross_links: list[tuple[Ref, Ref]]  # (issue, blocked by)

    def issues(self) -> set[int]:
        """Every existing issue the plan names."""
        found = {n for chain in self.chains.values() for n in chain if isinstance(n, int)}
        return found | {n for p in self.parents.values() for n in p["subs"]}

    def stream_of(self, ref: Ref) -> str:
        return next(name for name, chain in self.chains.items() if ref in chain)

    def links(self) -> list[tuple[Ref, Ref]]:
        """Every node-to-node link: each node blocked by the one before it, then the cross links."""
        found = [(chain[k], chain[k - 1]) for chain in self.chains.values() for k in range(1, len(chain))]
        return found + self.cross_links


def read_plan(raw: dict[str, Any]) -> Plan:
    """The plan from its JSON, checked: each issue and parent once, sub-issues within the cap, links
    between nodes the plan has."""
    chains: dict[str, list[Ref]] = {}
    parents: dict[str, dict[str, Any]] = {}
    seen: set[Ref] = set()
    for w in raw["workstreams"]:
        chain: list[Ref] = []
        for node in w["nodes"]:
            if isinstance(node, dict):
                p = node["parent"]
                ref: Ref = p["key"]
                parents[p["key"]] = p
                if len(p["subs"]) > SUB_ISSUE_CAP:
                    raise Failed(f"The parent {ref!r} has more than {SUB_ISSUE_CAP} sub-issues.")
                for n in p["subs"]:
                    if n in seen:
                        raise Failed(f"#{n} is in the plan twice.")
                    seen.add(n)
            else:
                ref = int(node)
            if ref in seen:
                raise Failed(f"{show(ref)} is in the plan twice.")
            seen.add(ref)
            chain.append(ref)
        chains[w["name"]] = chain
    nodes = {n for chain in chains.values() for n in chain}
    cross: list[tuple[Ref, Ref]] = []
    for link in raw.get("cross_links", []):
        a, b = link["issue"], link["blocked_by"]
        for ref in (a, b):
            if ref not in nodes:
                raise Failed(f"The cross link {show(a)} <- {show(b)} names {show(ref)}, which isn't a node.")
        cross.append((a, b))
    return Plan(raw, chains, parents, cross)


def show(ref: Ref) -> str:
    return f"#{ref}" if isinstance(ref, int) else repr(ref)


def questions(plan: dict[str, Any], issues: dict[int, Open]) -> list[str]:
    """What the owner should decide in review."""
    p = read_plan(plan)
    found = [
        "Where the CAD pipeline's #312 (retire the mesh path) and #313 sit against the remesh parents: the remesh "
        "issues still describe the mesh path, and are on hold until the pilot shows how parts are built. Proposed: "
        "#313 and #312 first, then the remesh parents, which may be rewritten as CAD parts or closed.",
        "Whether the FEM-flavoured remesh parents (Model M3.02, the string's supports; Model M3.03, hammer and "
        "backcheck) should be a workstream of their own, apart from the rest of CAD parts.",
        "Geometry against CAD parts: no link is proposed between them. Should the dimension checks (Model M8) and "
        "the whole keyboard (Model M6) come before the CAD parts they size, or after?",
        "Motion after CAD parts: #310 (baked animation) and #311 (the interactive piano) need the parts built as "
        "CAD solids. Add a cross link from Motion's first CAD-dependent node to the last CAD parts node?",
        "Hearing: #100 (which model differences are audible) already waits on #99 and #92 (String physics) and "
        "#303, through existing links, so no cross link is proposed.",
    ]
    by_milestone: dict[str, list[int]] = {}
    for stream, chain in p.chains.items():
        for ref in chain:
            if isinstance(ref, int) and issues[ref].milestone_title:
                by_milestone.setdefault(f"{stream}: {issues[ref].milestone_title}", []).append(ref)
    for name, members in sorted(by_milestone.items()):
        if len(members) >= 5:
            found.append(
                f"Wrap as an Epic? {len(members)} lone nodes from \u201c{name}\u201d look strongly related: "
                + ", ".join(f"#{n}" for n in members)
                + "."
            )
    if plan["unplaced"]:
        found.append(
            "Unplaced (no workstream in the default proposal): " + ", ".join(f"#{n}" for n in plan["unplaced"])
        )
    return found


def markdown(plan: dict[str, Any], issues: dict[int, Open] | None = None) -> str:
    """The plan as Markdown, for the PR body."""
    p = read_plan(plan)

    def title(n: int) -> str:
        return f"#{n} {issues[n].issue.title}" if issues and n in issues else f"#{n}"

    lines = [f"**The migration plan** (written {plan['written']})", ""]
    for stream, chain in p.chains.items():
        lines.append(f"**{stream}** ({len(chain)} nodes)")
        for k, ref in enumerate(chain, 1):
            if isinstance(ref, int):
                lines.append(f"{k}. {title(ref)}")
            else:
                parent = p.parents[ref]
                subs = ", ".join(f"#{n}" for n in parent["subs"])
                lines.append(f"{k}. **Epic** {parent['title']} ({len(parent['subs'])} sub-issues: {subs})")
        lines.append("")
    links = p.links()
    lines.append(f"**Links:** {len(links)} node-to-node (each node blocked by the one before it in its workstream).")
    if p.cross_links:
        lines.append("Cross-workstream: " + "; ".join(f"{show(a)} after {show(b)}" for a, b in p.cross_links) + ".")
    else:
        lines.append("Cross-workstream: none yet.")
    lines += [
        "",
        f"**Text blockers to remove:** {len(plan['text_blockers'])} issue bodies.",
        f"**Milestones to close:** {len(plan['milestones_to_close'])}.",
        "",
        "**For the owner to decide in review:**",
        *(f"- {q}" for q in plan.get("questions", [])),
    ]
    return "\n".join(lines)


# --- apply -----------------------------------------------------------------------------------------


@dataclass
class Write:
    """One write to GitHub: its step, what it does, and how. `act` gets the parents found or made so
    far (key -> (node id, number))."""

    step: str
    what: str
    act: Callable[[dict[str, tuple[str, int]]], None]


STEPS = (
    "1. create the Epic parents",
    "2. attach the sub-issues",
    "3. set Workstream on the nodes",
    "4. link the chains",
    "5. remove the text blockers",
    "6. derive the parents' status",
    "7. clear the milestones",
    "8. close the milestones",
)


def check_drift(plan: Plan, issues: dict[int, Open]) -> None:
    """Refuses a plan the open issues have moved away from: one it names is closed, or one is open
    that it doesn't name (its own parents aside)."""
    named = plan.issues()
    live = {n for n, o in issues.items() if not marker(o)}
    closed = sorted(named - live)
    new = sorted(live - named - LEFT_OUT)
    if closed or new:
        parts = []
        if closed:
            parts.append("closed since the plan was written: " + ", ".join(f"#{n}" for n in closed))
        if new:
            parts.append("open but not in the plan: " + ", ".join(f"#{n}" for n in new))
        raise Failed(
            "The issues have changed since the plan was written ("
            + "; ".join(parts)
            + "). Refresh the plan: place the new issues and take out the closed ones, then rerun."
        )


def plan_writes(
    run: Runner, rest: RestRunner, repo: Repo, plan: Plan, issues: dict[int, Open], milestones: dict[int, Any]
) -> list[Write]:
    """Every write still needed to make the issues match the plan, in order."""
    writes: list[Write] = []
    found: dict[str, Issue] = {}
    for o in issues.values():
        key = marker(o)
        if key:
            found[key] = o.issue
    ws_field = pick(repo.fields, "workstream", "issue field")
    epic = pick(repo.types, PARENT_TYPE, "issue type")

    # 1. Parents: made, with their status, Workstream, Priority and Component; or found again by marker.
    for stream, chain in plan.chains.items():
        for ref in chain:
            if not isinstance(ref, str):
                continue
            p = plan.parents[ref]
            subs = [issues[n].issue for n in p["subs"]]
            component = ",".join(
                sorted({c.strip() for s in subs for c in s.fields.get("Component", "").split(",") if c.strip()})
            )
            priorities = [s.fields["Priority"] for s in subs if "Priority" in s.fields]
            priority = min(priorities, key=lambda v: PRIORITY_ORDER.get(v.lower(), 9)) if priorities else None
            fields = field_inputs(
                repo, workstream=stream, component=component or None, priority=priority, today=NO_DATE
            )
            status = derived_status(stand_in(subs)) or "Backlog"
            if ref not in found:
                writes.append(Write(STEPS[0], f"create {p['title']!r}", create_parent(run, repo, p, epic)))
                writes.append(
                    Write(STEPS[0], f"{p['title']!r}: status {status}", set_status_of(run, repo, ref, status))
                )
                writes.append(Write(STEPS[0], f"{p['title']!r}: fields", set_fields_of(run, ref, fields, issues)))
            else:
                parent = found[ref]
                if parent.status is None:
                    writes.append(
                        Write(STEPS[0], f"#{parent.number}: status {status}", set_status_of(run, repo, ref, status))
                    )
                if parent.fields.get("Workstream") != stream:
                    writes.append(Write(STEPS[0], f"#{parent.number}: fields", set_fields_of(run, ref, fields, issues)))

    made_numbers = {key: i.number for key, i in found.items()}
    # 2. Sub-issues, their Workstream cleared.
    for key, p in plan.parents.items():
        for n in p["subs"]:
            child = issues[n].issue
            parent_number = made_numbers.get(key)
            if child.parent is not None and parent_number is not None and child.parent.number == parent_number:
                continue
            if child.parent is not None:
                raise Failed(
                    f"#{n} is a sub-issue of #{child.parent.number}, not of {key!r}: the plan doesn't move it."
                )
            writes.append(Write(STEPS[1], f"#{n} under {key!r}", add_sub(run, key, child)))
            if "Workstream" in child.fields:
                clear = field_inputs(repo, workstream="none", today=NO_DATE)
                writes.append(Write(STEPS[1], f"#{n}: Workstream cleared", set_fields_of(run, n, clear, issues)))

    # 3. Workstream on every lone node (the parents had theirs at step 1).
    for stream, chain in plan.chains.items():
        option = pick(ws_field.options, stream, "Workstream")
        for ref in chain:
            if isinstance(ref, int) and issues[ref].issue.fields.get("Workstream") != stream:
                held = issues[ref].issue.parent
                if held is not None:
                    raise Failed(f"#{ref} is a node in the plan but a sub-issue of #{held.number}.")
                value = [{"fieldId": ws_field.id, "singleSelectOptionId": option}]
                writes.append(Write(STEPS[2], f"#{ref}: {stream}", set_fields_of(run, ref, value, issues)))

    # 4. The chains' links and the cross links; refused past the cap in either direction.
    def number(ref: Ref) -> int | None:
        return ref if isinstance(ref, int) else (found[ref].number if ref in found else None)

    existing = {(o.issue.number, b) for o in issues.values() for b, _ in o.issue.blocked_by}
    blocked_count = {n: o.issue.blocked_by_count for n, o in issues.items()}
    blocking_count = {n: o.issue.blocking_count for n, o in issues.items()}
    for a, b in plan.links():
        na, nb = number(a), number(b)
        if na is not None and nb is not None and (na, nb) in existing:
            continue
        for n, counts, what in ((na, blocked_count, "be blocked by"), (nb, blocking_count, "block")):
            if n is not None:
                counts[n] = counts.get(n, 0) + 1
                if counts[n] > BLOCK_CAP:
                    raise Failed(f"#{n} would {what} more than {BLOCK_CAP} issues: the plan is wrong.")
        writes.append(Write(STEPS[3], f"{show(a)} blocked by {show(b)}", link(run, a, b, issues)))

    # 5. The text-only blockers, the line alone.
    for n in plan.raw.get("text_blockers", []):
        if n in issues and TEXT_BLOCKER_RE.search(issues[n].body):
            body = TEXT_BLOCKER_RE.sub("", issues[n].body)
            writes.append(
                Write(STEPS[4], f"#{n}: text blocker removed", call(run, SET_BODY, issues[n].issue.id, body=body))
            )

    # 6. Each parent's stored status as derived (for those found; new ones were made with it), from the
    # plan's sub-issues: the live ones were read before step 2 attached the rest.
    for key, p in plan.parents.items():
        if key in found:
            parent = found[key]
            derived = derived_status(stand_in([issues[n].issue for n in p["subs"]], parent.status))
            if derived and derived != parent.status:
                writes.append(
                    Write(STEPS[5], f"#{parent.number}: status {derived}", set_status_of(run, repo, key, derived))
                )

    # 7. Every named issue's milestone cleared, then 8. the milestones closed.
    for n in sorted(plan.issues()):
        if issues[n].milestone is not None:
            path = f"repos/{repo.owner}/{repo.name}/issues/{n}"
            writes.append(Write(STEPS[6], f"#{n}: milestone cleared", patch(rest, path, {"milestone": None})))
    for m in plan.raw.get("milestones_to_close", []):
        if m in milestones:
            path = f"repos/{repo.owner}/{repo.name}/milestones/{m}"
            title = milestones[m]["title"]
            writes.append(Write(STEPS[7], f"{title!r} closed", patch(rest, path, {"state": "closed"})))
    return writes


def stand_in(subs: list[Issue], status: str | None = None) -> Issue:
    """A parent with these sub-issues and this stored status, for its derived status."""
    return Issue(
        id="",
        number=0,
        title="",
        state="OPEN",
        url="",
        status=status,
        fields={},
        subs=tuple(Sub(s.number, s.is_open, s.status, False) for s in subs),
    )


def create_parent(run: Runner, repo: Repo, p: dict[str, Any], epic: str) -> "Act":
    def act(made: "Made") -> None:
        issue_input = {"repositoryId": repo.id, "title": p["title"], "body": p["body"], "issueTypeId": epic}
        created = run(CREATE, {"input": issue_input})["createIssue"]["issue"]
        made[p["key"]] = (created["id"], created["number"])

    return act


Made = dict[str, tuple[str, int]]  # parent key -> (node id, number), the parents found or made so far
Act = Callable[[Made], None]


def node_id(ref: Ref, issues: dict[int, Open], made: Made) -> str:
    """The node id of an issue the plan names, or of a parent found or made."""
    return issues[ref].issue.id if isinstance(ref, int) else made[ref][0]


def set_status_of(run: Runner, repo: Repo, key: str, status: str) -> Act:
    status_id = pick(repo.statuses, status, "status")[0]

    def act(made: Made) -> None:
        run(SET_STATUS, {"issue": made[key][0], "status": status_id, "duplicate": None})

    return act


def set_fields_of(run: Runner, ref: Ref, fields: list[dict[str, Any]], issues: dict[int, Open]) -> Act:
    def act(made: Made) -> None:
        run(SET_FIELDS, {"issue": node_id(ref, issues, made), "fields": fields})

    return act


def add_sub(run: Runner, key: str, child: Issue) -> Act:
    def act(made: Made) -> None:
        run(ADD_SUB, {"issue": made[key][0], "sub": child.id, "replace": False})

    return act


def link(run: Runner, a: Ref, b: Ref, issues: dict[int, Open]) -> Act:
    def act(made: Made) -> None:
        run(BLOCK, {"issue": node_id(a, issues, made), "blocking": node_id(b, issues, made)})

    return act


def call(run: Runner, mutation: str, issue_id: str, **variables: Any) -> Act:
    def act(_: Made) -> None:
        run(mutation, {"issue": issue_id, **variables})

    return act


def patch(rest: RestRunner, path: str, fields: dict[str, Any]) -> Act:
    def act(_: Made) -> None:
        rest("PATCH", path, fields)

    return act


def is_rate_limit(e: Failed) -> bool:
    text = str(e).lower()
    return "rate limit" in text or "abuse" in text or " 429" in text or "http 403" in text


def apply(
    run: Runner,
    rest: RestRunner,
    repo: Repo,
    raw: dict[str, Any],
    *,
    dry_run: bool,
    interval: float,
    say: Callable[[str], None],
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Applies the plan (or, dry, lists its writes); returns how many writes it made (or would)."""
    plan = read_plan(raw)
    issues = read_open(run, repo)
    check_drift(plan, issues)
    writes = plan_writes(run, rest, repo, plan, issues, read_milestones(run, repo))
    counts = {step: sum(w.step == step for w in writes) for step in STEPS}
    say(f"{'Dry run: ' if dry_run else ''}{len(writes)} writes.")
    for step in STEPS:
        say(f"  {step}: {counts[step]}")
    made: dict[str, tuple[str, int]] = {}
    for o in issues.values():
        key = marker(o)
        if key:
            made[key] = (o.issue.id, o.issue.number)
    if dry_run:
        for w in writes:
            say(f"[{w.step}] {w.what}")
        return len(writes)
    for k, w in enumerate(writes, 1):
        waits = [60.0, 120.0, 240.0]
        while True:
            try:
                w.act(made)
                break
            except Failed as e:
                if not is_rate_limit(e):
                    say(f"Stopped at write {k} of {len(writes)} ({w.step}: {w.what}): {e}")
                    raise
                if not waits:
                    say(f"Rate limited at write {k} of {len(writes)} ({w.what}), three times: rerun `apply` later.")
                    raise Failed("GitHub's rate limit: rerun `apply` later; it skips what's done.") from e
                wait = waits.pop(0)
                say(f"Rate limited at write {k} ({w.what}): waiting {wait:.0f} s.")
                sleep(wait)
        say(f"[{k}/{len(writes)}] {w.step}: {w.what}")
        if interval:
            sleep(interval)
    return len(writes)


# --- snapshot, the command line --------------------------------------------------------------------


def snapshot(run: Runner, repo: Repo) -> dict[str, Any]:
    """Every open issue's milestone, status, fields, parent, blockers and body, and every open milestone."""
    issues = read_open(run, repo)
    return {
        "issues": {
            n: {
                "title": o.issue.title,
                "milestone": o.milestone,
                "status": o.issue.status,
                "fields": o.issue.fields,
                "parent": o.issue.parent.number if o.issue.parent else None,
                "blocked_by": [b for b, _ in o.issue.blocked_by],
                "body": o.body,
            }
            for n, o in sorted(issues.items())
        },
        "milestones": read_milestones(run, repo),
    }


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


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="migrate.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="propose the plan; writes nothing to GitHub").add_argument(
        "--out", default=str(PLAN_FILE), help="where to write the plan's JSON"
    )
    sub.add_parser("describe", help="a plan's Markdown").add_argument("file")
    sub.add_parser("snapshot", help="the open issues and milestones, as JSON").add_argument("--out", required=True)
    a = sub.add_parser("apply", help="write what the plan says")
    a.add_argument("file")
    a.add_argument("--dry-run", action="store_true", help="list the writes; make none")
    a.add_argument("--interval", type=float, default=7.5, help="seconds between writes (7.5: 480 an hour)")
    return p


def run_command(
    argv: Sequence[str],
    run: Runner,
    rest: RestRunner,
    repo: Repo,
    today: datetime.date,
    say: Callable[[str], None],
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    args = parser().parse_args(argv)
    if args.command == "plan":
        issues = read_open(run, repo)
        plan = make_plan(issues, read_milestones(run, repo), today)
        Path(args.out).write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        say(markdown(plan, issues))
    elif args.command == "describe":
        say(markdown(json.loads(Path(args.file).read_text(encoding="utf-8")), read_open(run, repo)))
    elif args.command == "snapshot":
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(snapshot(run, repo), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        say(f"Wrote {out}.")
    else:
        raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
        apply(run, rest, repo, raw, dry_run=args.dry_run, interval=args.interval, say=say, sleep=sleep)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        owner, name = current_repo()
        repo = load_repo(gh_runner, owner, name)
        run_command(sys.argv[1:], gh_runner, gh_rest, repo, datetime.date.today(), lambda s: print(s, flush=True))
    except Failed as e:
        print(f"migrate.py: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
