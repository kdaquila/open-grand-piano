"""Rounding a cast part's edges in groups, with OpenCascade's fillets (#447, the plate). A casting has no sharp inner
corner and no sharp outside edge, but one fillet that can't be built fails the whole body, so:

- each edge of the solid is read once (`folds`): where it is, which way it runs, and whether the faces fold in
  (concave, a root) or out (convex, an outside edge) there, and by how much;
- edges that run on smoothly into one another are rounded as one chain (`chains`), as OpenCascade does;
- a group of chains is rounded in one go (`staged`), but for a few that must go before or after it; only if that fails
  are the chains that stop it searched out, tried alone, then at smaller radii, and named (`Left`) if they stay sharp;
- nothing is taken on trust: each step's solid must be valid, still valid once written out and read back, and have
  gained or lost no more iron than its rounds could.

The order that works on a body of ribs, plates and pads: the upright inner corners, so every inner outline in plan is
smooth; the roots along the plates; the outside edges; the upright outer corners; and last the tops that lie level with
one another, where several outlines meet."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from io import BytesIO
from itertools import groupby

from build123d import Edge, Shape, Solid, Vertex, export_brep, import_brep
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face

XYZ = tuple[float, float, float]
FLAT = 12.0  # degrees: faces that turn less than this at an edge read as smooth, and are left as they are
SHRINK = (1.0, 0.75, 0.5, 0.3)  # the radii tried for a chain that fails, as shares of its own
JOINED = 0.97  # the cosine between two edges' ends that run on into one another
REACH = 3.0  # mm: chains this near a loose corner, past the nearest, may be the one that spoils it
ON_LINE = 0.05  # mm: how near its old line what is left of an edge lies (found_again)
LOOSE = 0.05  # mm: how far apart edges that should meet may be, at the most (loose)


@dataclass(frozen=True)
class Fold:
    """An edge and how the solid folds along it, at its middle."""

    edge: Edge
    at: XYZ
    along: XYZ
    turn: float  # degrees: positive where the solid folds out (convex), negative where it folds in (a root)
    ends: tuple[tuple[XYZ, XYZ], tuple[XYZ, XYZ]]  # each end's point and direction
    long: float

    @property
    def root(self) -> bool:
        return self.turn < 0

    @property
    def upright(self) -> bool:
        return all(abs(d[1]) > 0.999 for d in (self.along, *(d for _, d in self.ends)))


Chain = tuple[Fold, ...]


@dataclass(frozen=True)
class Left:
    """A chain left sharp."""

    group: str
    chain: Chain

    def __str__(self) -> str:
        lo, hi = (tuple(round(f(e.at[k] for e in self.chain)) for k in range(3)) for f in (min, max))
        return f"{self.group}: {len(self.chain)} edges, {sum(e.long for e in self.chain):.0f} mm, {lo} to {hi}"


def coords(v: gp_Vec | gp_Pnt) -> XYZ:
    return (v.X(), v.Y(), v.Z())


def direction(curve: BRepAdaptor_Curve, t: float) -> tuple[XYZ, XYZ]:
    p, d = gp_Pnt(), gp_Vec()
    curve.D1(t, p, d)
    return coords(p), coords(d.Normalized())


def normal(edge: TopoDS_Edge, face: TopoDS_Face, t: float) -> gp_Vec | None:
    """A face's outward normal at a parameter of one of its edges (none where its surface is degenerate)."""
    uv = BRep_Tool.CurveOnSurface_s(edge, face, 0.0, 0.0).Value(t)
    p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
    BRepAdaptor_Surface(face).D1(uv.X(), uv.Y(), p, du, dv)
    n = du.Crossed(dv)
    if n.Magnitude() < 1e-12:
        return None
    n.Normalize()
    return n.Reversed() if face.Orientation() == TopAbs_REVERSED else n


def folds(solid: Solid) -> list[Fold]:
    """Every edge between two faces that turn FLAT or more at it."""
    faces: dict[int, list[tuple[TopoDS_Edge, TopoDS_Face]]] = {}
    outer = TopExp_Explorer(solid.wrapped, TopAbs_FACE)
    while outer.More():
        face = TopoDS.Face(outer.Current())
        inner = TopExp_Explorer(face, TopAbs_EDGE)
        while inner.More():
            edge = TopoDS.Edge(inner.Current())
            faces.setdefault(hash(edge), []).append((edge, face))  # OCP's hash: one for an edge, either way round
            inner.Next()
        outer.Next()
    out: list[Fold] = []
    for sides in faces.values():
        if len(sides) != 2 or BRep_Tool.Degenerated_s(sides[0][0]):
            continue
        edge, first = sides[0]
        curve = BRepAdaptor_Curve(edge)
        t0, t1 = curve.FirstParameter(), curve.LastParameter()
        mid = (t0 + t1) / 2
        n, m = normal(edge, first, mid), normal(*sides[1], mid)
        if n is None or m is None:
            continue
        at, along = direction(curve, mid)
        side = gp_Vec(*along).Reversed() if edge.Orientation() == TopAbs_REVERSED else gp_Vec(*along)
        turn = math.degrees(math.atan2(n.Crossed(m).Dot(side), n.Dot(m)))
        if FLAT < abs(turn) < 180 - FLAT:
            kept = Edge(edge)
            out.append(Fold(kept, at, along, turn, (direction(curve, t0), direction(curve, t1)), kept.length))
    return out


def chains(found: Iterable[Fold]) -> list[Chain]:
    """Edges that run smoothly on into one another, together."""
    edges = list(found)
    group = list(range(len(edges)))

    def of(i: int) -> int:
        while group[i] != i:
            i = group[i]
        return i

    ends = sorted(
        ((tuple(round(c, 2) for c in p), d, i) for i, e in enumerate(edges) for p, d in e.ends), key=lambda q: q[0]
    )
    for _, here in groupby(ends, key=lambda q: q[0]):
        met = list(here)
        for k, (_, d, i) in enumerate(met):
            for _, w, j in met[:k]:
                if abs(sum(a * b for a, b in zip(d, w, strict=True))) > JOINED:
                    group[of(i)] = of(j)
    out: dict[int, list[Fold]] = {}
    for i, e in enumerate(edges):
        out.setdefault(of(i), []).append(e)
    return [tuple(c) for c in out.values()]


def sound(shape: Shape) -> Solid | None:
    """The one valid solid a shape is, or none."""
    solids = shape.solids()
    return solids[0] if len(solids) == 1 and BRepCheck_Analyzer(solids[0].wrapped).IsValid() else None


def lasting(solid: Solid) -> Solid | None:
    """The solid written out and read back, if it's still valid (none if not): a fillet's surfaces can pass in memory,
    by what the kernel remembers of them, and fail in the file. Rounding goes on from the one read back, so it finds the
    same edges each time."""
    kept = BytesIO()
    export_brep(solid, kept)
    kept.seek(0)
    return sound(import_brep(kept))


def loose(solid: Solid) -> list[XYZ]:
    """Where the solid's edges don't meet as they should, by more than LOOSE. Each edge and corner carries its own
    tolerance, and OpenCascade closes a fillet that misses its neighbours by giving a corner one of several mm, then
    calls the solid valid. A mesher finds the hole."""
    corners = [(BRep_Tool.Tolerance_s(TopoDS.Vertex(v.wrapped)), v.center()) for v in solid.vertices()]
    edges = [(BRep_Tool.Tolerance_s(TopoDS.Edge(e.wrapped)), e.center()) for e in solid.edges()]
    return [(p.X, p.Y, p.Z) for size, p in (*corners, *edges) if size > LOOSE]


def attempt(solid: Solid, sized: Iterable[tuple[Chain, float]]) -> Solid | None:
    """The solid with these chains rounded in one go, or none if it can't be, or comes out broken: not one valid solid,
    or with more iron gained or lost than its rounds could (OpenCascade has dropped a whole rib and called the rest
    valid). Its corners may still be loose."""
    sized = list(sized)
    # On a copy: a fillet that fails leaves the corners it touched looser on the solid it was given, spoiling the next.
    copy = BRepBuilderAPI_Copy(solid.wrapped)
    make = BRepFilletAPI_MakeFillet(copy.Shape())
    try:
        for chain, r in sized:
            for e in chain:
                edge = TopoDS.Edge(copy.ModifiedShape(e.edge.wrapped))
                if make.Contour(edge) == 0:
                    make.Add(r, edge)
        make.Build()
        out = sound(Shape.cast(make.Shape())) if make.IsDone() else None
    except Exception:  # OCP's exceptions share no base class of their own
        return None
    if out is None or (out := lasting(out)) is None:
        return None
    # A round of radius r fills or takes r² (tan(turn / 2) - turn / 2) a mm of its edge, and more where it flares out
    # over the rounds at its ends. The volume itself is only good to about 1e-3, as OpenCascade adds it up over long
    # spline faces (outline.rim); a lost rib is far more.
    most = sum(r * r * e.long * (math.tan(a) - a) for c, r in sized for e in c for a in [math.radians(abs(e.turn)) / 2])
    return out if abs(out.volume - solid.volume) < 2 * most + 1e-3 * solid.volume else None


def fillet(solid: Solid, sized: Iterable[tuple[Chain, float]]) -> Solid | None:
    """The same, or none if any of its corners is loose."""
    out = attempt(solid, sized)
    return None if out is None or loose(out) else out


def found_again(solid: Solid, wanted: list[Chain]) -> list[Chain]:
    """Chains of an earlier solid as they are on this one, in the same order: shorter perhaps where another fillet has
    cut them, empty where nothing is left. What's left of an edge lies on its old line: another may run beside it, a
    wall's thickness off, and be the nearest once a round has taken the one that's sought."""
    here = folds(solid)
    out: list[Chain] = []
    for chain in wanted:
        kept: dict[int, Fold] = {}
        for e in chain:
            near = [f for f in here if f.root == e.root and math.dist(f.at, e.at) < max(1.0, 0.3 * e.long)
                    and abs(sum(a * b for a, b in zip(f.along, e.along, strict=True))) > 0.99
                    and e.edge.distance_to(Vertex(*f.at)) < ON_LINE]  # fmt: skip
            if near:
                best = min(near, key=lambda f: math.dist(f.at, e.at))
                kept[id(best)] = best
        out.append(tuple(kept.values()))
    return out


@dataclass(frozen=True)
class Task:
    """A chain to round, to what radius, and when: on its own before its group (below 0, the lowest first), with it (0),
    or on its own after it (1). Two that meet can fail together and work one after the other."""

    chain: Chain
    radius: float
    turn: int = 0


def staged(solid: Solid, group: str, tasks: Sequence[Task]) -> tuple[Solid, list[Left]]:
    """A group of chains rounded, each to its own radius, in their turns: those that go together in one go if they can
    (else without those that stop it), the others one by one."""
    left: list[Left] = []

    def together(s: Solid, todo: list[Task]) -> tuple[Solid, list[Task]]:
        """What rounds in one go, and the tasks taken out of it to be tried after. Where the whole comes out loose, the
        chain nearest the loose corner (the shortest of those that reach it); where it fails, the last of the shortest
        run of tasks that does. Rounds that meet hold one another's ends, so a part of the group may be loose where the
        whole isn't: only the whole is asked."""
        kept = [Task(c, t.radius) for c, t in zip(found_again(s, [t.chain for t in todo]), todo, strict=True) if c]
        out: list[Task] = []
        while kept:
            whole = attempt(s, [(t.chain, t.radius) for t in kept])
            if whole is not None:
                if not (spots := loose(whole)):
                    return whole, out
                spot = Vertex(*spots[0])
                away = [min(spot.distance_to(e.edge) for e in t.chain) for t in kept]
                near = [k for k, d in enumerate(away) if d < min(away) + REACH]
                out.append(kept.pop(min(near, key=lambda k: sum(e.long for e in kept[k].chain))))
                continue
            works, fails = 0, len(kept)
            while fails - works > 1:
                n = (works + fails) // 2
                if attempt(s, [(t.chain, t.radius) for t in kept[:n]]) is None:
                    fails = n
                else:
                    works = n
            out.append(kept.pop(fails - 1))
        return s, out

    def alone(s: Solid, task: Task) -> Solid:
        (chain,) = found_again(s, [task.chain])
        if not chain:
            return s  # an earlier round has taken it
        for share in SHRINK:
            out = fillet(s, [(chain, task.radius * share)])
            if out is not None:
                return out
        left.append(Left(group, chain))
        return s

    for t in sorted((t for t in tasks if t.turn < 0), key=lambda t: t.turn):
        solid = alone(solid, t)
    solid, after = together(solid, [t for t in tasks if t.turn == 0])
    for t in (*after, *(t for t in tasks if t.turn > 0)):
        solid = alone(solid, t)
    return solid, left
