"""The issues' dependency graph: the workstreams' lanes, what's ready, the critical path, what a Draft
holds up and what breaks the conventions, as text, and as an interactive page.

    uv run python .claude/skills/issue/issue_graph.py [--only SECTION] [--save FILE | --from FILE] [--page [FILE]]

Sections: lanes, cross, cycles, ready, critical, stalled, checks (all of them by default).
`--save FILE` writes the snapshot fetched from GitHub as JSON; `--from FILE` reads one instead of
GitHub, so a report and a page can be made from the same data. `--page` also writes the page
(artifacts/issue-graph/index.html by default).

It reads what the issue helper (issue.py) reads, the same way: the nodes, parents, derived statuses,
effective blockers are the helper's (.claude/rules/workstreams.md). The graph
the analyses run on has the open issues as vertices, and an edge from what must finish first to what
waits: each open blocked-by link, each sub-issue to its parent, and each of a parent's open blockers
to each of its sub-issues. Ties are broken by issue number, so every output is the same each run.
"""

import argparse
import datetime
import heapq
import io
import json
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from issue import (
    BLOCK_CAP,
    ISSUE_SELECTION,
    REPO_QUERY,
    STATUSES,
    Failed,
    Issue,
    Runner,
    chain,
    current_repo,
    derived_status,
    effective_status,
    gh_runner,
    take_order,
    to_issue,
    waiting_on,
)
from issue import (
    cycles as link_cycles,
)

ALL_ISSUES_QUERY = (
    "query($owner: String!, $name: String!, $after: String) {"
    " repository(owner: $owner, name: $name) {"
    " issues(first: 50, after: $after, states: [OPEN, CLOSED]) { pageInfo { hasNextPage endCursor } nodes {"
    + ISSUE_SELECTION
    + "} } } }"
)
SECTIONS = {
    "lanes": "Lanes",
    "cross": "Cross-workstream links",
    "cycles": "Cycles",
    "ready": "Ready",
    "critical": "Critical path",
    "stalled": "Stalled at a Draft",
    "checks": "Convention checks",
}
READY = ("backlog", "todo")
IN_FLIGHT = ("in progress", "in review")
HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "issue_graph_page.html"
PLACEHOLDER = "/*DATA*/null"
DEFAULT_PAGE = Path("artifacts/issue-graph/index.html")


# --- The snapshot ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Snapshot:
    """Every issue, open and closed, as GitHub gave it, and the Workstream field's options in order."""

    taken: str  # when it was fetched, ISO 8601 in UTC
    repo: str  # owner/name
    workstreams: tuple[str, ...]
    issues: tuple[dict[str, Any], ...]  # raw nodes of issue.py's ISSUE_SELECTION

    def to_json(self) -> str:
        data = {"taken": self.taken, "repo": self.repo, "workstreams": self.workstreams, "issues": self.issues}
        return json.dumps(data, indent=1, ensure_ascii=False)

    @staticmethod
    def from_json(text: str, name: str = "the snapshot") -> "Snapshot":
        """The snapshot in `text`; fails, naming it `name`, if it isn't JSON or isn't a snapshot."""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise Failed(f"{name} isn't JSON ({e.msg}, line {e.lineno} column {e.colno}).") from None
        missing = [k for k in ("taken", "repo", "workstreams", "issues") if not isinstance(data, dict) or k not in data]
        if missing:
            raise Failed(f"{name} isn't a snapshot: no {', '.join(repr(k) for k in missing)}.")
        if not isinstance(data["workstreams"], list) or not isinstance(data["issues"], list):
            raise Failed(f"{name} isn't a snapshot: 'workstreams' and 'issues' must be lists.")
        for k, raw in enumerate(data["issues"]):
            try:
                to_issue(raw)
            except (KeyError, TypeError, AttributeError, ValueError) as e:
                which = raw.get("number", f"at index {k}") if isinstance(raw, dict) else f"at index {k}"
                raise Failed(
                    f"{name} isn't a snapshot: issue {which} can't be read ({type(e).__name__}: {e})."
                ) from None
        return Snapshot(data["taken"], data["repo"], tuple(data["workstreams"]), tuple(data["issues"]))


def fetch(run: Runner, owner: str, name: str, now: datetime.datetime) -> Snapshot:
    """Every issue, open and closed, 50 a page, and the Workstream field's options."""
    fields = run(REPO_QUERY, {"owner": owner, "name": name})["repository"]["issueFields"]["nodes"]
    streams: list[dict[str, str]] = next((f.get("options", []) for f in fields if f.get("name") == "Workstream"), [])
    nodes: list[dict[str, Any]] = []
    after: str | None = None
    while True:
        page = run(ALL_ISSUES_QUERY, {"owner": owner, "name": name, "after": after})["repository"]["issues"]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    nodes.sort(key=lambda n: int(n["number"]))
    taken = now.astimezone(datetime.UTC).replace(microsecond=0).isoformat()
    return Snapshot(taken, f"{owner}/{name}", tuple(o["name"] for o in streams), tuple(nodes))


# --- The graph -------------------------------------------------------------------------------------


@dataclass
class Graph:
    """The snapshot's issues and the graph of the open ones."""

    issues: dict[int, Issue]  # every issue, by number
    open: dict[int, Issue]  # the open ones
    succ: dict[int, set[int]]  # open issue -> the open issues that wait on it
    pred: dict[int, set[int]]  # open issue -> the open issues it waits on
    streams: tuple[str, ...]  # the workstreams in the field's order, then any others met
    scc: dict[int, int] = field(default_factory=dict)  # open issue -> its strongly connected component


def stream_of(issue: Issue) -> str | None:
    """The issue's Workstream, a sub-issue's from its parent. The lanes read the Workstream field,
    which the helper no longer does (#362); this page reads it until the switch-over retires it (#363)."""
    if issue.parent is not None:
        return issue.parent.fields.get("Workstream")
    return issue.fields.get("Workstream")


def lane_flags(issues: Iterable[Issue]) -> list[str]:
    """What breaks the lanes' conventions among the open issues: an issue neither a node nor a
    sub-issue, a parent with no Workstream, a sub-issue with a Workstream or sub-issues of its own,
    and cycles. (The helper's own `tree` flags the three levels' conventions instead.)"""
    found: list[str] = []
    issues = list(issues)
    for i in sorted(issues, key=lambda i: i.number):
        has_stream = "Workstream" in i.fields
        if i.parent is not None:
            if has_stream:
                found.append(f"#{i.number} is a sub-issue (of #{i.parent.number}) with a Workstream of its own")
            if i.subs:
                found.append(f"#{i.number} is a sub-issue (of #{i.parent.number}) with sub-issues: one level only")
        elif not has_stream:
            what = (
                "a parent with no Workstream" if i.subs else "neither a node nor a sub-issue (no Workstream, no parent)"
            )
            found.append(f"#{i.number} is {what}")
    found += [f"cycle: {' -> '.join(f'#{n}' for n in cycle)}" for cycle in link_cycles(issues)]
    return found


def is_node(issue: Issue) -> bool:
    return issue.parent is None and "Workstream" in issue.fields


def open_subs(issue: Issue) -> int:
    return sum(s.open for s in issue.subs)


def weight(issue: Issue) -> int:
    """What an issue counts on a path: a parent with open sub-issues 0 (they count), anything else 1."""
    return 0 if open_subs(issue) else 1


def build(snapshot: Snapshot) -> Graph:
    """The issues, and the edges among the open ones. Fails if an issue's blockers didn't all come back."""
    issues = {i.number: i for i in (to_issue(raw) for raw in snapshot.issues)}
    for i in issues.values():
        if i.blocked_by_count > len(i.blocked_by):
            raise Failed(
                f"#{i.number} is blocked by {i.blocked_by_count} issues, more than the {len(i.blocked_by)} fetched: "
                "the graph would be wrong."
            )
    opened = {n: i for n, i in issues.items() if i.is_open}
    succ: dict[int, set[int]] = {n: set() for n in opened}
    pred: dict[int, set[int]] = {n: set() for n in opened}

    def link(first: int, then: int) -> None:
        if first in opened and then in opened and first != then:
            succ[first].add(then)
            pred[then].add(first)

    for i in opened.values():
        for b, still_open in i.blocked_by:
            if still_open:
                link(b, i.number)
        if i.parent is not None:
            link(i.number, i.parent.number)
            for b, still_open in i.parent.blocked_by:
                if still_open:
                    link(b, i.number)
    extra = sorted({s for i in issues.values() if (s := stream_of(i)) and s not in snapshot.workstreams})
    graph = Graph(issues, opened, succ, pred, (*snapshot.workstreams, *extra))
    graph.scc = components(sorted(opened), succ)
    return graph


def components(vertices: list[int], succ: dict[int, set[int]]) -> dict[int, int]:
    """Each vertex's strongly connected component (Tarjan's), named by its smallest vertex."""
    index: dict[int, int] = {}
    low: dict[int, int] = {}
    stack: list[int] = []
    on_stack: set[int] = set()
    comp: dict[int, int] = {}
    counter = 0

    def visit(v: int) -> None:
        nonlocal counter
        index[v] = low[v] = counter
        counter += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(succ.get(v, ())):
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            members: list[int] = []
            while True:
                w = stack.pop()
                on_stack.discard(w)
                members.append(w)
                if w == v:
                    break
            for w in members:
                comp[w] = min(members)

    for v in vertices:
        if v not in index:
            visit(v)
    return comp


def acyclic(graph: Graph) -> dict[int, list[int]]:
    """The open issues' edges without those inside a cycle."""
    return {u: sorted(v for v in vs if graph.scc[u] != graph.scc[v]) for u, vs in graph.succ.items()}


def topo(vertices: Iterable[int], succ: dict[int, list[int]]) -> list[int]:
    """The vertices in an order where each comes after those with an edge to it, smallest number first
    at ties (succ must be acyclic among them)."""
    vs = set(vertices)
    indegree = {v: 0 for v in vs}
    for u in vs:
        for w in succ.get(u, []):
            if w in vs:
                indegree[w] += 1
    ready = [v for v, d in indegree.items() if d == 0]
    heapq.heapify(ready)
    order: list[int] = []
    while ready:
        u = heapq.heappop(ready)
        order.append(u)
        for w in succ.get(u, []):
            if w in vs:
                indegree[w] -= 1
                if indegree[w] == 0:
                    heapq.heappush(ready, w)
    return order


def stream_rank(graph: Graph, name: str | None) -> int:
    return graph.streams.index(name) if name in graph.streams else len(graph.streams)


# --- The analyses ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Lane:
    """A workstream: its open nodes in chain order, each with its column, and its closed nodes."""

    name: str
    nodes: tuple[tuple[int, int], ...]  # (number, column)
    closed: tuple[int, ...]


def columns(graph: Graph) -> dict[int, int]:
    """Each open node's depth in the node graph: links lifted from sub-issues to their (open) parents,
    links across workstreams included, links inside a cycle left out."""

    def node_of(n: int) -> int:
        i = graph.open[n]
        return i.parent.number if i.parent is not None and i.parent.number in graph.open else n

    lifted: dict[int, set[int]] = {}
    for u, vs in graph.succ.items():
        for v in vs:
            a, b = node_of(u), node_of(v)
            if a != b:
                lifted.setdefault(a, set()).add(b)
    vertices = sorted({node_of(n) for n in graph.open})
    comp = components(vertices, lifted)
    dag = {u: sorted(v for v in vs if comp[u] != comp[v]) for u, vs in lifted.items()}
    depth = {v: 0 for v in vertices}
    for u in topo(vertices, dag):
        for v in dag.get(u, []):
            depth[v] = max(depth[v], depth[u] + 1)
    return {n: d for n, d in depth.items() if is_node(graph.open[n])}


def lanes(graph: Graph) -> list[Lane]:
    """Each workstream with a node, in the field's order."""
    cols = columns(graph)
    found: list[Lane] = []
    for name in graph.streams:
        nodes = [i for i in graph.open.values() if is_node(i) and i.fields["Workstream"] == name]
        closed = sorted(
            n for n, i in graph.issues.items() if not i.is_open and is_node(i) and i.fields["Workstream"] == name
        )
        if nodes or closed:
            found.append(Lane(name, tuple((i.number, cols[i.number]) for i in chain(nodes)), tuple(closed)))
    return found


def cross_links(graph: Graph) -> list[tuple[int, int]]:
    """(a, b) for each open blocked-by link where a blocks b and they're in different workstreams (a
    sub-issue in its parent's); issues with no workstream are left to the convention checks."""
    found = []
    for b in graph.open.values():
        for a, still_open in b.blocked_by:
            if still_open and a in graph.open:
                sa, sb = stream_of(graph.open[a]), stream_of(b)
                if sa and sb and sa != sb:
                    found.append((a, b.number))
    return sorted(found)


def cycles(graph: Graph) -> list[list[int]]:
    """Each strongly connected component of more than one issue, smallest first."""
    groups: dict[int, list[int]] = {}
    for n, c in graph.scc.items():
        groups.setdefault(c, []).append(n)
    return [sorted(g) for _, g in sorted(groups.items()) if len(g) > 1]


def work_items(graph: Graph) -> list[Issue]:
    """The open lone nodes and sub-issues: what gets built."""
    return [i for i in graph.open.values() if not i.subs and (i.parent is not None or is_node(i))]


def by_stream(graph: Graph, issues: Iterable[Issue]) -> list[Issue]:
    """Issues grouped by workstream (the field's order), in the order to take them within each."""
    return sorted(issues, key=lambda i: (stream_rank(graph, stream_of(i)), *take_order(i)))


def ready(graph: Graph) -> tuple[list[int], list[int]]:
    """The work items in Backlog or Todo that aren't waiting, and those in flight (In progress or In
    review), each grouped by workstream in the order to take them."""
    items = work_items(graph)
    free = [i for i in items if (i.status or "").lower() in READY and not waiting_on(i)]
    flight = [i for i in items if (i.status or "").lower() in IN_FLIGHT]
    return [i.number for i in by_stream(graph, free)], [i.number for i in by_stream(graph, flight)]


def critical_path(graph: Graph) -> tuple[list[int], int]:
    """The longest path, counted in issues (a parent with open sub-issues counts 0), links inside a
    cycle left out; of equal ones, the one ending, then passing, at the smallest numbers."""
    dag = acyclic(graph)
    best: dict[int, int] = {}
    back: dict[int, int | None] = {}
    for v in topo(graph.open, dag):
        before = sorted(u for u in graph.pred[v] if graph.scc[u] != graph.scc[v])
        top = max(before, key=lambda u: (best[u], -u), default=None)
        back[v] = top
        best[v] = weight(graph.open[v]) + (best[top] if top is not None else 0)
    if not best:
        return [], 0
    end: int | None = max(best, key=lambda v: (best[v], -v))
    length = best[end] if end is not None else 0
    path: list[int] = []
    while end is not None:
        path.append(end)
        end = back[end]
    return path[::-1], length


@dataclass(frozen=True)
class Stall:
    number: int
    holds: int  # open non-Draft work items downstream
    streams: tuple[str, ...]
    folded: tuple[int, ...] = ()  # Draft sub-issues that hold up exactly what it does, listed with it


def stalled(graph: Graph) -> list[Stall]:
    """Each open Draft (a parent by its derived status) with an open non-Draft work item downstream,
    most held up first. A Draft sub-issue holding up just what its Draft parent does is folded into
    the parent's line, so a parent of Drafts reads once."""
    items = {i.number for i in work_items(graph)}
    held_by: dict[int, frozenset[int]] = {}
    for n in sorted(graph.open):
        if (effective_status(graph.open[n]) or "").lower() != "draft":
            continue
        seen: set[int] = set()
        todo = [n]
        while todo:
            for w in graph.succ[todo.pop()]:
                if w not in seen and w != n:
                    seen.add(w)
                    todo.append(w)
        held = frozenset(w for w in seen if w in items and (graph.open[w].status or "").lower() != "draft")
        if held:
            held_by[n] = held
    folded: dict[int, list[int]] = {}
    for n, held in held_by.items():
        parent = graph.open[n].parent
        if parent is not None and held_by.get(parent.number) == held:
            folded.setdefault(parent.number, []).append(n)
    gone = {n for subs in folded.values() for n in subs}
    found = []
    for n, held in held_by.items():
        if n in gone:
            continue
        names = {s for w in held if (s := stream_of(graph.open[w]))}
        streams = tuple(sorted(names, key=lambda s: stream_rank(graph, s)))
        found.append(Stall(n, len(held), streams, tuple(sorted(folded.get(n, [])))))
    return sorted(found, key=lambda s: (-s.holds, s.number))


def checks(graph: Graph) -> list[str]:
    """The lanes' convention flags, then this script's own."""
    found = lane_flags(graph.open.values())
    nodes = {n: i for n, i in graph.open.items() if is_node(i)}
    for n, i in sorted(nodes.items()):
        name = i.fields["Workstream"]
        before = [b for b, o in i.blocked_by if o and b in nodes and nodes[b].fields["Workstream"] == name]
        after = [m for m, j in nodes.items() if j.fields["Workstream"] == name and (n, True) in j.blocked_by]
        for what, which in (("predecessor", before), ("successor", after)):
            if len(which) > 1:
                listed = ", ".join(f"#{m}" for m in sorted(which))
                found.append(f"#{n} has {len(which)} {what}s in {name} ({listed}): a chain has one")
    for n, i in sorted(graph.issues.items()):
        if not i.is_open and open_subs(i):
            found.append(f"#{n} is closed but has {open_subs(i)} open sub-issues")
        if i.is_open and i.subs and not open_subs(i):
            found.append(f"#{n} is open but all its sub-issues are closed (run `issue.py sync`)")
        derived = derived_status(i)
        if i.is_open and open_subs(i) and derived != i.status:
            found.append(f"#{n}'s stored status is {i.status or 'none'}, derived {derived} (run `issue.py sync`)")
        if i.blocked_by_count > BLOCK_CAP:
            found.append(f"#{n} is blocked by {i.blocked_by_count} issues, past the cap of {BLOCK_CAP}")
        if i.blocking_count > BLOCK_CAP:
            found.append(f"#{n} blocks {i.blocking_count} issues, past the cap of {BLOCK_CAP}")
    return found


@dataclass(frozen=True)
class Analysis:
    graph: Graph
    lanes: list[Lane]
    cross: list[tuple[int, int]]
    cycles: list[list[int]]
    ready: list[int]
    in_flight: list[int]
    critical: list[int]
    critical_length: int
    stalled: list[Stall]
    checks: list[str]


def analyse(snapshot: Snapshot) -> Analysis:
    graph = build(snapshot)
    free, flight = ready(graph)
    path, length = critical_path(graph)
    return Analysis(
        graph, lanes(graph), cross_links(graph), cycles(graph), free, flight, path, length, stalled(graph),
        checks(graph),
    )  # fmt: skip


# --- The text report -------------------------------------------------------------------------------


def line(graph: Graph, n: int) -> str:
    """`#n [Status] title`, a parent's status derived."""
    i = graph.issues[n]
    return f"#{n} [{effective_status(i) or 'no status'}] {i.title}"


def where(graph: Graph, n: int) -> str:
    """'(Workstream)' or '(Workstream; sub-issue of #p)'."""
    i = graph.issues[n]
    parts = [stream_of(i) or "no workstream"]
    if i.parent is not None:
        parts.append(f"sub-issue of #{i.parent.number}")
    return f"({'; '.join(parts)})"


def grouped(graph: Graph, numbers: list[int]) -> list[str]:
    """Issues under a heading per workstream."""
    out: list[str] = []
    last: str | None = None
    for n in numbers:
        name = stream_of(graph.issues[n]) or "no workstream"
        if name != last:
            out.append(f"  {name}:")
            last = name
        parent = graph.issues[n].parent
        out.append(f"    {line(graph, n)}" + (f" (sub-issue of #{parent.number})" if parent else ""))
    return out


def section_lines(a: Analysis, key: str) -> list[str]:
    """One section's lines, under its heading ("None" if it's empty)."""
    g = a.graph
    body: list[str] = []
    if key == "lanes":
        for lane in a.lanes:
            body.append(f"  {lane.name}:")
            for n, col in lane.nodes:
                i = g.open[n]
                notes = [f"column {col}"]
                if i.subs:
                    notes.insert(0, f"parent, {open_subs(i)}/{len(i.subs)} sub-issues open")
                own = [b for b, o in i.blocked_by if o and b in g.open]
                if own:
                    shown = [
                        f"#{b}" + ("" if stream_of(g.open[b]) == lane.name else f" ({stream_of(g.open[b])})")
                        for b in own
                    ]
                    notes.append("blocked by " + ", ".join(shown))
                body.append(f"    {line(g, n)} ({'; '.join(notes)})")
            if lane.closed:
                body.append(f"    closed: {', '.join(f'#{n}' for n in lane.closed)}")
    elif key == "cross":
        body = [f"  #{x} ({stream_of(g.issues[x])}) blocks #{y} ({stream_of(g.issues[y])})" for x, y in a.cross]
    elif key == "cycles":
        body = ["  " + " <-> ".join(line(g, n) for n in c) for c in a.cycles]
    elif key == "ready":
        body = grouped(g, a.ready)
        if a.in_flight:
            body += ["  In flight:", *("  " + s for s in grouped(g, a.in_flight))]
    elif key == "critical":
        if a.critical:
            note = "; links inside a cycle left out" if a.cycles else ""
            body = [f"  {a.critical_length} issues{note}:"]
            body += [f"    {line(g, n)} {where(g, n)}" for n in a.critical]
    elif key == "stalled":
        for s in a.stalled:
            also = f"; so do {len(s.folded)} of its Draft sub-issues" if s.folded else ""
            body.append(
                f"  {line(g, s.number)} {where(g, s.number)}: holds up {s.holds} in {', '.join(s.streams)}{also}"
            )
    elif key == "checks":
        body = [f"  {c}" for c in a.checks]
    return [f"{SECTIONS[key]}:", *(body or ["  None"])]


def report(a: Analysis, only: str | None = None) -> str:
    keys = [only] if only else list(SECTIONS)
    return "\n\n".join("\n".join(section_lines(a, k)) for k in keys)


# --- The page --------------------------------------------------------------------------------------


STATES = ("waiting", "ready", "inprogress", "done", "draft")


def state(graph: Graph, issue: Issue) -> str:
    """How the page draws an issue (the owner's five states): done when closed; draft or in progress
    by its (derived) status; otherwise waiting while it, or its parent, has an open blocker (nothing
    inside a blocked parent can start); else a parent is ready if one of its open sub-issues is, and
    anything else is ready."""
    if not issue.is_open:
        return "done"
    status = (effective_status(issue) or "").lower()
    if status == "draft":
        return "draft"
    if status in IN_FLIGHT:
        return "inprogress"
    if waiting_on(issue):
        return "waiting"
    if issue.subs:
        subs = [graph.open[s.number] for s in issue.subs if s.number in graph.open]
        return "ready" if any(state(graph, s) == "ready" for s in subs) else "waiting"
    return "ready"


def counted(n: int, one: str, many: str | None = None) -> str:
    """'1 issue', '3 issues'."""
    return f"{n} {one if n == 1 else many or one + 's'}"


def section_counts(a: Analysis) -> dict[str, str]:
    """What each section of the report holds, counted in what it lists (not in its lines)."""
    nodes = sum(len(lane.nodes) for lane in a.lanes)
    done = sum(len(lane.closed) for lane in a.lanes)
    ready_text = f"{len(a.ready)} ready"
    if a.in_flight:
        ready_text += f", {len(a.in_flight)} in flight"
    return {
        "lanes": f"{counted(len(a.lanes), 'workstream')}, {nodes} open, {done} done",
        "cross": counted(len(a.cross), "link"),
        "cycles": counted(len(a.cycles), "cycle"),
        "ready": ready_text,
        "critical": counted(a.critical_length, "issue"),
        "stalled": counted(len(a.stalled), "Draft"),
        "checks": counted(len(a.checks), "check"),
    }


def page_data(snapshot: Snapshot, a: Analysis) -> dict[str, Any]:
    """What the page draws, all of it computed here: the issues it may show, the lanes and the analyses,
    each analysis also as the text report's lines."""
    g = a.graph
    shown = {n for lane in a.lanes for n, _ in lane.nodes} | {n for lane in a.lanes for n in lane.closed}
    shown |= {s.number for n in list(shown) for s in g.issues[n].subs}
    shown |= set(g.open)
    blocks: dict[int, list[int]] = {}
    for i in g.issues.values():
        for b, _ in i.blocked_by:
            blocks.setdefault(b, []).append(i.number)
    issues = []
    for n in sorted(shown):
        i = g.issues[n]
        issues.append(
            {
                "number": n,
                "title": i.title,
                "url": i.url,
                "open": i.is_open,
                "status": effective_status(i),
                "stored": i.status,
                "type": i.type,
                "workstream": stream_of(i),
                "priority": i.fields.get("Priority"),
                "components": [c.strip() for c in i.fields.get("Component", "").split(",") if c.strip()],
                "parent": i.parent.number if i.parent else None,
                "subs": [s.number for s in i.subs],
                "levels": [{"ordered": False, "children": [s.number for s in i.subs]}] if i.subs else [],
                "state": state(g, i),
                "blockedBy": [{"number": b, "open": o} for b, o in i.blocked_by],
                "blocks": sorted(blocks.get(n, [])),
                "waiting": [{"who": w, "by": b} for w, b in waiting_on(i)] if i.is_open else [],
            }
        )
    edges = sorted((u, v) for u, vs in g.succ.items() for v in vs)
    return {
        "taken": snapshot.taken,
        "repo": snapshot.repo,
        "workstreams": list(g.streams),
        "statuses": list(STATUSES),
        "issues": issues,
        "edges": edges,
        "lanes": [
            {"name": lane.name, "nodes": [list(x) for x in lane.nodes], "closed": list(lane.closed)} for lane in a.lanes
        ],
        "cross": [list(x) for x in a.cross],
        "cycles": a.cycles,
        "ready": a.ready,
        "inFlight": a.in_flight,
        "critical": a.critical,
        "criticalLength": a.critical_length,
        "stalled": [
            {"number": s.number, "holds": s.holds, "streams": list(s.streams), "folded": list(s.folded)}
            for s in a.stalled
        ],
        "checks": a.checks,
        "text": {k: section_lines(a, k) for k in SECTIONS},
        "counts": section_counts(a),
    }


def page(snapshot: Snapshot, a: Analysis, template: str) -> str:
    """The page: the template with its placeholder replaced by the data as JSON, every `<` escaped, so no
    `</script>` or `<!--` in an issue's title can end or confuse the data script."""
    if template.count(PLACEHOLDER) != 1:
        raise Failed(f"The page's template must hold {PLACEHOLDER} exactly once.")
    data = json.dumps(page_data(snapshot, a), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(PLACEHOLDER, data)


# --- The command line ------------------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="issue_graph.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    p.add_argument("--only", choices=list(SECTIONS), help="print only this section")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--save", metavar="FILE", help="fetch from GitHub and save the snapshot here")
    source.add_argument("--from", dest="source", metavar="FILE", help="read a saved snapshot instead of GitHub")
    p.add_argument(
        "--page", nargs="?", const=str(DEFAULT_PAGE), metavar="FILE", help=f"write the page (default {DEFAULT_PAGE})"
    )
    return p


def run_command(argv: Sequence[str], run: Runner, repo: tuple[str, str], now: datetime.datetime) -> str:
    """Fetches (or reads) the snapshot, writes what was asked, and returns the report."""
    args = parser().parse_args(argv)
    if args.source:
        try:
            text = Path(args.source).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            why = e.strerror if isinstance(e, OSError) and e.strerror else str(e)
            raise Failed(f"Can't read the snapshot {args.source}: {why}.") from None
        snapshot = Snapshot.from_json(text, args.source)
    else:
        snapshot = fetch(run, *repo, now)
    if args.save:
        Path(args.save).parent.mkdir(parents=True, exist_ok=True)
        Path(args.save).write_text(snapshot.to_json(), encoding="utf-8")
    a = analyse(snapshot)
    out = report(a, args.only)
    if args.page:
        target = Path(args.page)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page(snapshot, a, TEMPLATE.read_text(encoding="utf-8")), encoding="utf-8")
        out += f"\n\nPage written: {target}"
    return out


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        argv = sys.argv[1:]
        offline = "--from" in argv or any(a.startswith("--from=") for a in argv)
        repo = ("", "") if offline else current_repo()
        print(run_command(argv, gh_runner, repo, datetime.datetime.now(datetime.UTC)))
    except Failed as e:
        print(f"issue_graph.py: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
