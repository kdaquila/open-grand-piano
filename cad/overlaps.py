"""The CAD parts' overlaps and joins, checked exactly on their solids, at rest and in every pose: `uv run piano
overlaps [--times]` (`--times` lists every pair's time). It's a tool, run when a build calls for it
(.claude/rules/overlaps-joins.md says when), not a stage of `piano check`; what it measures with, the `cad/` checks use
too.

Each CAD part is one or more named solids (`Part.bodies()`, each a `Piece` here), and every pair of solids is
taken, two of one part too.
A pair is measured where their bounding boxes, posed, come within MARGIN of each other:
`BRepExtrema_DistShapeShape` gives their distance first, face by face, nearest boxes first and no further than any
kind's reach needs (`distance`, FAR: fast, and robust where faces touch, where booleans are not), and only
where it's 0 (they touch or cross), or one lies
wholly inside the other, a boolean `common` measures the overlap's volume and depth (model/joins.py). Then:

- a pair that isn't a join fails if it overlaps by more than VOLUME;
- a join's pair fails if it overlaps deeper than its kind allows (joins.FIT), and a join fails if none of
  its solids' pairs meet within its kind's reach.

It takes the nominal piano (model/section.py's `defaults()`) through model/poses.py's poses: rest first, then the
key's stroke, the pedals', the sostenuto's orders, the soft pedal's and the lid's sticks.

Each part is lifted by its anchor, then posed by moving it, or a spring rebuilt between its seats
(cad/posing.py). In a pose only the pairs with a solid that has moved are measured again, and a pair is
measured once for each way its two solids stand to each other (two solids moved together stand as at rest).

Each pair's time is kept, and the check stops itself past BUDGET (the 2-minute stop rule,
.claude/rules/overlaps-joins.md): it fails, so the owner chooses how to make it fast enough.
"""

import functools
import itertools
import sys
import time
from collections.abc import Hashable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

import numpy as np
from build123d import Compound, Shape, Solid
from numpy.typing import NDArray
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt, gp_Trsf
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Shape

from cad import posing
from cad.posing import Seat, Spring, Vec3
from model import lid, poses, section
from model.joins import FIT, JOINS, Join, join_of

if TYPE_CHECKING:
    from cad import artifacts

MARGIN = max(gap for gap, _ in FIT.values())  # mm: boxes this close make a pair to measure, the widest reach
FAR = 1.1 * MARGIN  # mm: solids at least this far apart needn't be measured closer: beyond every kind's reach
CROSS = 1e-6  # mm: solids this close touch or cross, and a common is taken
VOLUME = 1e-6  # mm³: an overlap smaller than this is the boolean's rounding, solids that only touch
MANY = 30  # a face with more edges than this may lie round a solid, its box round the solid's (nearby)
LONG = 300.0  # mm: nor does the box of a face this long, corner to corner, say much of where its iron is (nearby)
MESH, SPARE = (
    1.0,
    5.0,
)  # mm: how closely such a face is meshed to look where it is, and the room left for what that misses
BUSY = 500  # faces: of a solid with more (the plate), only what's round a small one is measured (surroundings)
SMALL = 100.0  # mm: how long and wide in plan a small one is at most
BUDGET = 120.0  # s: the check stops past this (the 2-minute stop rule)


@dataclass(frozen=True)
class Piece:
    """One solid of a CAD part, at rest: its part's number (as the joins name it), its own name ("<number>
    <name>", or "<number> <name> [k]" for one of several), and for a spring posed by rebuild its seats."""

    part: str
    name: str
    solid: Solid
    spring: Spring | None = None


class Poser(Protocol):
    """A pose's transforms, from where the solids are built: posing.Frame, or a test's own."""

    def stand(self, number: str) -> gp_Trsf: ...
    def seat(self, s: Seat) -> Vec3: ...


@dataclass(frozen=True)
class Placed:
    """A solid as one pose stands it: its solid, its box, its transform (None if rebuilt) and what tells two
    of its stands apart (rounded)."""

    piece: Piece
    solid: Solid
    box: Bnd_Box
    trsf: gp_Trsf | None
    stand: Hashable


@dataclass(frozen=True)
class Meeting:
    """How two solids meet: their distance (0 where they touch or cross), and the overlap's volume and depth."""

    distance: float
    volume: float = 0.0
    depth: float = 0.0


@dataclass
class Report:
    problems: list[str] = field(default_factory=list)
    poses: int = 0  # how many were checked
    pairs: set[tuple[str, str]] = field(default_factory=set)  # every pair measured
    times: dict[tuple[str, str], list[float]] = field(default_factory=dict)  # each pair's measuring times, s
    rebuilds: dict[str, list[float]] = field(default_factory=dict)  # each spring's rebuild times, s
    seconds: float = 0.0
    stopped: bool = False
    building: float = 0.0  # the part of seconds spent building the solids


def box(solid: Solid) -> Bnd_Box:
    b = Bnd_Box()
    BRepBndLib.Add_s(solid.wrapped, b, True)
    return b


# What a solid's measures ask of it again and again, kept while it stands where it does: the plate has 1,500 faces.
@functools.lru_cache(maxsize=128)
def corners(shape: TopoDS_Shape) -> list[gp_Pnt]:
    """The solid's vertices: points on its boundary."""
    found, out = TopExp_Explorer(shape, TopAbs_VERTEX), []
    while found.More():
        out.append(BRep_Tool.Pnt_s(TopoDS.Vertex(found.Current())))
        found.Next()
    return out


def inside(a: Solid, b: Solid) -> bool:
    """Whether a's boundary lies inside b (given they don't touch: then a lies wholly inside b, and any one of
    its points tells). Inside, every point of a is in b's box, so one vertex outside it needs no classifier (about
    60 ms, where the box takes none)."""
    points, around = corners(a.wrapped), whole_box(b.wrapped)
    if any(around.IsOut(p) for p in points):
        return False
    c = classifier(b.wrapped)
    c.Perform(points[0], 1e-7)
    return bool(c.State() == TopAbs_IN)


@functools.lru_cache(maxsize=128)
def whole_box(shape: TopoDS_Shape) -> Bnd_Box:
    """box(), kept: 20 ms on the plate, which every part near it in every pose is held against."""
    return box(Solid(shape))


@functools.lru_cache(maxsize=128)
def classifier(shape: TopoDS_Shape) -> BRepClass3d_SolidClassifier:
    return BRepClass3d_SolidClassifier(shape)


def faces(shape: TopoDS_Shape) -> list[TopoDS_Shape]:
    found, out = TopExp_Explorer(shape, TopAbs_FACE), []
    while found.More():
        out.append(found.Current())
        found.Next()
    return out


def area(shape: TopoDS_Shape) -> float:
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, g)
    return float(g.Mass())


def overlap(a: Solid, b: Solid) -> Meeting:
    """The common volume of two solids that touch or cross, and its depth (model/joins.py): its volume over
    the smaller of the two areas that bound it, the one on a's surface alone and the one on b's (the boolean's
    history says which face came from which; a face on both, where the two are flush, is neither). A solid
    wholly inside the other has nothing on the other's surface: it's as deep as can be."""
    common = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    common.Build()
    if not common.IsDone():  # not done on any error (BRepAlgoAPI_BooleanOperation::Build)
        raise RuntimeError("OpenCascade's common failed")
    v = GProp_GProps()
    BRepGProp.VolumeProperties_s(common.Shape(), v)
    volume = float(v.Mass())
    if volume <= VOLUME:
        return Meeting(0.0, volume)
    result = faces(common.Shape())

    def came_from(solid: Solid) -> list[bool]:
        """Which of the result's faces came from the solid's faces."""
        theirs: list[TopoDS_Shape] = []
        for f in faces(solid.wrapped):
            changed = list(common.Modified(f))
            theirs += changed or ([] if common.IsDeleted(f) else [f])
        return [any(r.IsSame(t) for t in theirs) for r in result]

    on_a, on_b = came_from(a), came_from(b)
    only_a = sum(area(r) for r, x, y in zip(result, on_a, on_b, strict=True) if x and not y)
    only_b = sum(area(r) for r, x, y in zip(result, on_a, on_b, strict=True) if y and not x)
    bound = min(only_a, only_b)
    return Meeting(0.0, volume, volume / bound if bound > 0 else float("inf"))


@functools.lru_cache(maxsize=1024)
def triangle_boxes(face: TopoDS_Shape) -> NDArray[np.float64]:
    """The boxes of a face's triangles, a row each (its least x, y, z, then its greatest), meshed on a copy."""
    copy = BRepBuilderAPI_Copy(face).Shape()
    BRepMesh_IncrementalMesh(copy, MESH, False, 0.5, False)
    there = TopLoc_Location()
    mesh = BRep_Tool.Triangulation_s(TopoDS.Face(copy), there)
    if mesh is None:
        raise RuntimeError("OpenCascade meshed none of a face")
    at = there.Transformation()
    nodes = [mesh.Node(k + 1).Transformed(at) for k in range(mesh.NbNodes())]
    points = np.array([(p.X(), p.Y(), p.Z()) for p in nodes])
    corners = points[[[n - 1 for n in mesh.Triangle(k + 1).Get()] for k in range(mesh.NbTriangles())]]
    return np.hstack([corners.min(axis=1), corners.max(axis=1)])


def clear_of(face: TopoDS_Shape, whole: Bnd_Box, enough: float) -> bool:
    """Whether a face is surely at least `enough` from everything in a box: every one of its triangles' boxes is, with
    SPARE more."""
    low, high = whole.CornerMin(), whole.CornerMax()
    least, most = np.array([low.X(), low.Y(), low.Z()]), np.array([high.X(), high.Y(), high.Z()])
    tri = triangle_boxes(face)
    gaps = np.maximum(0.0, np.maximum(tri[:, :3] - most, least - tri[:, 3:]))
    return bool(np.linalg.norm(gaps, axis=1).min() >= enough + SPARE)


@functools.lru_cache(maxsize=128)
def face_boxes(shape: TopoDS_Shape) -> list[tuple[TopoDS_Shape, Bnd_Box, bool, bool]]:
    """A shape's faces, each with its box, whether it has MANY edges, and whether it's LONG."""
    out = []
    for f in faces(shape):
        edges, n = TopExp_Explorer(f, TopAbs_EDGE), 0
        while edges.More() and n <= MANY:
            n += 1
            edges.Next()
        b = face_box(f)
        out.append((f, b, n > MANY, b.CornerMin().Distance(b.CornerMax()) > LONG))
    return out


@functools.lru_cache(maxsize=128)
def box_rows(shape: TopoDS_Shape) -> NDArray[np.float64]:
    """The same boxes, a row each: the least x, y, z, then the greatest."""
    ends = [(b.CornerMin(), b.CornerMax()) for _, b, _, _ in face_boxes(shape)]
    return np.array([(p.X(), p.Y(), p.Z(), q.X(), q.Y(), q.Z()) for p, q in ends])


def nearby(shape: TopoDS_Shape, other: TopoDS_Shape, enough: float) -> list[tuple[TopoDS_Shape, Bnd_Box]]:
    """The shape's faces that may be nearer than `enough` to the other shape, by the other's whole box. A big
    face's own box says little: the hitch plate's underside runs all round the bridge, its box over it and its iron
    280 mm away, and measuring it, or one of the rim's long curved walls, to each of the bridge's faces takes 20 s. So
    one with many edges, or a long one, is passed over where its triangles are all far off (clear_of), and one with
    many edges is then measured to the box."""
    rows, others = box_rows(shape), box_rows(other)
    least, most = others[:, :3].min(axis=0), others[:, 3:].max(axis=0)
    whole = Bnd_Box(gp_Pnt(*least), gp_Pnt(*most))
    gaps = np.linalg.norm(np.maximum(0.0, np.maximum(rows[:, :3] - most, least - rows[:, 3:])), axis=1)
    solid: TopoDS_Shape | None = None
    out = []
    boxed = face_boxes(shape)
    for k in np.flatnonzero(gaps < enough):
        f, b, many, long = boxed[k]
        if b.Distance(whole) >= enough:
            continue
        if (many or long) and enough < float("inf") and clear_of(f, whole, enough):
            continue
        if many and enough < float("inf"):
            solid = solid or BRepPrimAPI_MakeBox(whole.CornerMin(), whole.CornerMax()).Shape()
            d = BRepExtrema_DistShapeShape(f, solid)
            if d.IsDone() and d.Value() >= enough:
                continue
        out.append((f, b))
    return out


def shapes_apart(a: TopoDS_Shape, b: TopoDS_Shape, enough: float = float("inf")) -> float:
    """The least distance between two shapes' surfaces (solids or faces): the least over every pair of their faces,
    taken nearest boxes first and stopped at the first pair whose boxes stand further apart than the least found, so
    it's exact without measuring every pair (OpenCascade's own, over two whole solids, takes 12 s on a string and the
    bridge, this 0.01 s). It stops too where the solids touch or cross. Shapes at least `enough` apart may give any
    figure from `enough` up: for a caller who only asks whether they are."""
    first = nearby(a, b, enough)
    if not first:
        return enough
    boxed = [first, nearby(b, a, enough)]
    pairs = sorted(((p.Distance(q), i, j) for i, (_, p) in enumerate(boxed[0]) for j, (_, q) in enumerate(boxed[1])))
    least = enough
    for apart, i, j in pairs:
        if apart >= least or least <= CROSS:
            break
        d = BRepExtrema_DistShapeShape(boxed[0][i][0], boxed[1][j][0])
        if not d.IsDone():
            raise RuntimeError("OpenCascade's distance failed")
        least = min(least, d.Value())
    return least


def distance(a: Solid, b: Solid, enough: float = float("inf")) -> float:
    """The least distance between two solids' boundaries (0 where they cross; not where one lies inside the other);
    `enough` as shapes_apart's."""
    return shapes_apart(a.wrapped, b.wrapped, enough)


def face_box(face: TopoDS_Shape) -> Bnd_Box:
    """A box holding the whole face (Add_s's own is never smaller than the shape)."""
    b = Bnd_Box()
    BRepBndLib.Add_s(face, b, False)
    return b


def measure(a: Solid, b: Solid) -> Meeting:
    """How two solids meet: their distance (from FAR up, only that it's at least FAR), then (if they touch, cross or
    nest) their overlap."""
    d = distance(a, b, FAR)
    if d <= CROSS or inside(a, b) or inside(b, a):
        return overlap(a, b)
    return Meeting(d)


def surroundings(solid: Solid, others: Sequence[Solid]) -> list[Solid]:
    """What of a solid to measure against each of the others: if it's BUSY and the other SMALL in plan, only the part of
    it within the other's box, 2 * FAR further each way, else all of it. Whatever of it lies within FAR of the other is
    in there, and the sides the cut leaves are further off than that, so a distance under FAR, an overlap and its depth
    are the whole solid's. One boolean cuts them all, boxes that meet taken as one: about 7 s for the plate's 44
    fasteners, where the distance from one bolt to the rim flange's long faces took 18."""
    if len(faces(solid.wrapped)) <= BUSY:
        return [solid] * len(others)
    rooms: list[tuple[NDArray[np.float64], list[int]]] = []  # each its least x, y, z then its greatest, and whose it is
    for k, other in enumerate(others):
        b = box(other)
        low, high = b.CornerMin(), b.CornerMax()
        if max(high.X() - low.X(), high.Z() - low.Z()) > SMALL:
            continue
        room = np.array([low.X(), low.Y(), low.Z(), high.X(), high.Y(), high.Z()])
        room += 2 * FAR * np.array([-1, -1, -1, 1, 1, 1])
        whose = [k]
        while met := [q for q in rooms if (q[0][:3] <= room[3:]).all() and (room[:3] <= q[0][3:]).all()]:
            for q in met:
                room = np.concatenate([np.minimum(room[:3], q[0][:3]), np.maximum(room[3:], q[0][3:])])
                whose += q[1]
            rooms = [q for q in rooms if not any(q is m for m in met)]
        rooms.append((room, whose))
    out = [solid] * len(others)
    if not rooms:
        return out
    cutter = Compound([Solid(BRepPrimAPI_MakeBox(gp_Pnt(*r[:3]), gp_Pnt(*r[3:])).Solid()) for r, _ in rooms])
    common = BRepAlgoAPI_Common(solid.wrapped, cutter.wrapped)
    if not common.IsDone():
        raise RuntimeError("OpenCascade's common failed")
    cut = Shape.cast(common.Shape()).solids()
    middles = [np.array(tuple(s.bounding_box().center())) for s in cut]
    for r, whose in rooms:
        here = [s for s, m in zip(cut, middles, strict=True) if (r[:3] <= m).all() and (m <= r[3:]).all()]
        if here:  # else nothing of it is in the room, and the whole solid says how far off it is
            for k in whose:
                out[k] = here[0] if len(here) == 1 else Solid(Compound(here).wrapped)
    return out


def verdict(a: Piece, b: Piece, m: Meeting, join: Join | None) -> str | None:
    """What's wrong with how two solids meet, if anything."""
    if m.volume <= VOLUME:
        return None
    much = f"{m.volume:.3g} mm³, {m.depth:.3f} mm deep"
    if join is None:
        return f"{a.name} overlaps {b.name} ({much}), and they aren't a join"
    _, depth = FIT[join.kind]
    if m.depth > depth:
        return f"{a.name} overlaps {b.name} ({much}), deeper than {said(join)} allows ({depth:g} mm)"
    return None


def said(j: Join) -> str:
    return f"join {j.a}-{j.b} ({j.kind}, {j.how})"


def place(b: Piece, built: Bnd_Box, poser: Poser, report: Report) -> Placed:
    """A solid as the pose stands it (built: its box as built): moved by its part's transform, or a spring
    rebuilt between its seats."""
    if b.spring is not None:
        a, c = (poser.seat(s) for s in b.spring.seats)
        start = time.perf_counter()
        solid = b.spring.build(a, c)
        report.rebuilds.setdefault(b.name, []).append(time.perf_counter() - start)
        return Placed(b, solid, box(solid), None, ("seats", *(round(x, 9) for x in (*a, *c))))
    t = poser.stand(b.part)
    if posing.identity(t):
        return Placed(b, b.solid, built, t, posing.key(t))
    return Placed(b, posing.placed(b.solid, t), built.Transformed(t), t, posing.key(t))


def how_they_stand(p: Placed, q: Placed) -> Hashable:
    """What decides how two solids meet: how one stands to the other if both are moved (a common move
    changes nothing), else both stands."""
    if p.trsf is not None and q.trsf is not None:
        return ("relative", posing.key(p.trsf.Inverted().Multiplied(q.trsf)))
    return ("each", p.stand, q.stand)


def around_each(placed: Sequence[Placed]) -> dict[tuple[int, int], Solid]:
    """What to measure of a busy solid i against its neighbour j (surroundings), by (i, j)."""
    out = {}
    for i, p in enumerate(placed):
        if len(faces(p.solid.wrapped)) > BUSY:
            near = [j for j, q in enumerate(placed) if j != i and p.box.Distance(q.box) <= MARGIN]
            for j, part in zip(near, surroundings(p.solid, [placed[j].solid for j in near]), strict=True):
                out[i, j] = part
    return out


def check(
    solids: Sequence[Piece], posers: Sequence[tuple[str, Poser]], joins: list[Join] | None = None,
    budget: float = BUDGET, began: float | None = None,
) -> Report:  # fmt: skip
    """Every pair of solids, through the poses (the first is rest): what overlaps, what's deeper than its join
    allows, and joins that don't meet. began: when the budget's clock started, if before this call."""
    joins = JOINS if joins is None else joins
    report = Report()
    start = time.perf_counter()
    numbers = {b.part for b in solids}
    ours = [j for j in joins if j.a in numbers and j.b in numbers]
    measured: dict[Hashable, Meeting] = {}  # how pairs met, by how the two stand
    rest: dict[tuple[int, int], Meeting] = {}
    at_rest_placed: list[Placed] = []
    built_boxes = [box(b.solid) for b in solids]

    for k, (at, poser) in enumerate(posers):
        if time.perf_counter() - (start if began is None else began) > budget:
            report.stopped = True
            report.problems.append(
                f"{at}: the check passed its {budget:g} s budget after {k} of {len(posers)} poses, and stopped: "
                "choose how to make it fast enough (.claude/rules/overlaps-joins.md)"
            )
            break
        placed = [place(b, r, poser, report) for b, r in zip(solids, built_boxes, strict=True)]
        moved = {i for i, p in enumerate(placed) if k and p.stand != at_rest_placed[i].stand}
        if k:  # one that hasn't moved is the solid it was at rest, so what's kept of it serves
            placed = [p if i in moved else at_rest_placed[i] for i, p in enumerate(placed)]
        moved_parts = {placed[i].piece.part for i in moved}
        meetings = {pair: m for pair, m in rest.items() if not set(pair) & moved}
        only = {} if k else around_each(placed)
        for i, j in itertools.combinations(range(len(placed)), 2):
            if k and i not in moved and j not in moved:
                continue
            p, q = placed[i], placed[j]
            if p.box.Distance(q.box) > MARGIN:
                continue
            names = (p.piece.name, q.piece.name)
            stand = (names, how_they_stand(p, q))
            if stand not in measured:
                t0 = time.perf_counter()
                try:
                    measured[stand] = measure(only.get((i, j), p.solid), only.get((j, i), q.solid))
                except RuntimeError as e:
                    raise RuntimeError(f"{at}: {e} on {names[0]} and {names[1]}") from e
                report.times.setdefault(names, []).append(time.perf_counter() - t0)
            report.pairs.add(names)
            meetings[i, j] = measured[stand]
            fault = verdict(p.piece, q.piece, measured[stand], join_of(p.piece.part, q.piece.part, joins))
            if fault:
                report.problems.append(f"{at}: {fault}")
        if not k:
            rest, at_rest_placed = dict(meetings), placed
        for jn in ours:
            if k and not {jn.a, jn.b} & moved_parts:
                continue  # as at rest
            gap, _ = FIT[jn.kind]
            near = {
                pair: m.distance for pair, m in meetings.items()
                if {placed[i].piece.part for i in pair} == {jn.a, jn.b}
            }  # fmt: skip
            if min(near.values(), default=float("inf")) > gap:
                # Named exactly, where measure stopped at FAR.
                exact = [d if d < FAR else distance(placed[i].solid, placed[j].solid) for (i, j), d in near.items()]
                far = f"{min(exact):.3f} mm apart" if near else f"more than {MARGIN:g} mm apart"
                report.problems.append(f"{at}: {said(jn)}: its parts don't meet ({far}, more than {gap:g} mm)")
        report.poses += 1
    report.seconds = time.perf_counter() - start
    return report


def label(values: dict[str, float]) -> str:
    """A pose, in words (poses.label, and the lid)."""
    stick = lid.stick(values.get(section.LID_POSE, 0.0))
    return poses.label(values) if not stick else f"the lid on its {('short', 'long')[stick - 1]} stick"


def pose_values() -> list[dict[str, float]]:
    """Rest, then every pose: the key's, the pedals' and the sostenuto's (poses.poses), and the lid's."""
    return [{}, *poses.poses(), *poses.lid_poses()]


def pieces(parts: Sequence["artifacts.Part"] | None = None) -> list[Piece]:
    """Every solid of the CAD parts (cad/artifacts.py's PARTS, unless parts are given), each part's bass first, named
    as `Part.bodies()` names them."""
    from cad import artifacts

    unknown = [p.label for p in artifacts.PARTS if p.number not in posing.ANCHOR] if parts is None else []
    if unknown:
        raise ValueError(f"no anchor for part {', '.join(unknown)}: add it to the model's parts (model/section.py)")
    out = []
    for part in artifacts.PARTS if parts is None else parts:
        if part.spring is not None and part.solids != 1:
            raise ValueError(f"part {part.label}: a spring rebuilt between its seats is one solid, not {part.solids}")
        spring = None if part.spring is None else part.spring(section.defaults())
        out += [Piece(part.number, name, body.solid, spring) for name, body in part.bodies()]
    return out


def play(
    parts: Sequence["artifacts.Part"] | None = None, joins: list[Join] | None = None, budget: float = BUDGET,
    posed: Sequence[dict[str, float]] | None = None,
) -> Report:  # fmt: skip
    """The check on the whole piano (or the parts given), built and taken through every pose (or those given, rest
    first) within the budget."""
    began = time.perf_counter()
    try:
        solids = pieces(parts)
    except ValueError as e:
        return Report([f"a part can't be built: {e}"], seconds=time.perf_counter() - began)
    building = time.perf_counter() - began
    posers = [(label(p), posing.Frame(section.defaults() | p)) for p in (pose_values() if posed is None else posed)]
    report = check(solids, posers, joins, budget, began)
    report.seconds, report.building = time.perf_counter() - began, building
    return report


def summary(r: Report, n: int, every: bool) -> list[str]:
    """What the check did, and its times: every pair's with every, else the slowest few."""
    near = (
        f"{len(r.pairs)} pairs within {MARGIN:g} mm, measured {sum(map(len, r.times.values()))} "
        f"times in {sum(map(sum, r.times.values())):.1f} s" if r.pairs
        else f"no pairs within {MARGIN:g} mm of each other"
    )  # fmt: skip
    lines = [
        f"Overlaps and joins: {n} CAD solid{'s' * (n != 1)}, {near}, through {r.poses} pose{'s' * (r.poses != 1)}, "
        f"in {r.seconds:.1f} s ({r.building:.1f} s building): "
        + (f"{len(r.problems)} problem{'s' * (len(r.problems) != 1)}" if r.problems else "no overlap, no open join")
    ]
    ranked = sorted(r.times.items(), key=lambda kv: -sum(kv[1]))
    for (a, b), ts in ranked if every else ranked[:5]:
        lines.append(f"  {a} and {b}: measured {len(ts)} times, {sum(ts):.3f} s ({max(ts) * 1000:.0f} ms at most)")
    for name, ts in r.rebuilds.items():
        lines.append(f"  {name}: rebuilt {len(ts)} times, {sum(ts):.3f} s ({max(ts) * 1000:.0f} ms at most)")
    return lines


def main() -> None:
    from cad import artifacts

    args = sys.argv[1:]
    if args not in ([], ["--times"]):
        print("uv run piano overlaps [--times]", file=sys.stderr)
        sys.exit(1)
    # What a part keeps between runs is made before the budget's clock starts: the plate's casting takes minutes, once
    # for each change to it, and isn't what the budget is there to hold.
    start = time.perf_counter()
    for part in artifacts.PARTS:
        if part.prepare:
            try:
                part.prepare(section.defaults())
            except ValueError as e:
                print(f"  part {part.label} can't be built: {e}")
                sys.exit(1)
    if (ready := time.perf_counter() - start) > 5:
        print(f"  the castings kept between runs made first, in {ready:.0f} s")
    report = play()
    for p in report.problems:
        print(f"  {p}")
    for line in summary(report, sum(p.solids for p in artifacts.PARTS), bool(args)):
        print(line)
    sys.exit(1 if report.problems else 0)


if __name__ == "__main__":
    main()
