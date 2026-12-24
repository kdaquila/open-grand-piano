"""Exact 2D sections cut from the CAD solids (`uv run piano drawing`): a named cut (cuts.py) through every CAD
solid near it, drawn as the cut faces filled by material, the hidden-line view of what lies beyond the plane,
and the strings' centre lines. draw() gives the geometry, in the plane's own coordinates (mm), so a check can
measure it; svg() and png() picture it.

- The solids: every CAD part's (cad/artifacts.py's PARTS), at the defaults, each of a part's several solids on
  its own (labelled `<number> <name> [k]`). Bounding boxes come first, so only
  solids near the cut are cut or drawn: those the plane cuts, and those beyond it within `depth`, inside the
  frame's window. The boxes are read from artifacts/boxes.json (cad/boxes.py) where a part's are current, so only the
  parts with a solid drawn are built; a part without current boxes is built for them, and they're stored.
- The cut faces: build123d's section(), moved into the plane's frame.
- Beyond: each solid the plane cuts, split at the plane, keeps its far half; with the solids wholly beyond, one
  hidden-line view (drawing_view) seen square to the plane gives the visible and hidden edges.
- The strings (part 62) are CAD solids, cut like any other; over them each one's centre line (model/wire_path.py's
  straight runs and bends), so a 1 mm wire reads in a metre's drawing:
  drawn where it runs within BAND of the plane, and as a crossing (a circle the wire's size) where it passes through it.
- The plate's bank (part 73, not yet a CAD solid: #323 casts it): in a vertical plane along the strings (one with
  x along the model's x and its normal along z, as "middle C"), the plate's top from the pin field to the agraffe,
  cad/bank.py's exact curves, drawn as a line (the bank runs across every string, so any such plane meets it).
  The understring felt over it is a CAD solid (62A, cad/felts.py), cut like any other.
- The parts a cut outlines (Cut.outlined) that aren't CAD yet: their profiles at rest (model/), as lines, placed as
  the cut's anchor sees them."""

import math
from dataclasses import dataclass, field
from functools import cached_property
from itertools import pairwise

from build123d import Compound, Edge, Face, Keep, Plane, Solid, Vector, section
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from cad import artifacts, bank, boxes
from cad.drawing import svg as svgfix
from cad.drawing.cuts import Cut, cut
from cad.posing import moves_trsf
from cad.solids import transformed
from model import action, mechanism, shapes, string_path, wire_path
from model import section as model_section

DEPTH = 25.0  # mm: how far beyond the plane a solid not cut is still drawn (about a key's width)
BAND = string_path.AGRAFFE_SPACING / 2  # mm: a string within this of the plane, end to end, runs along it
BEND_STEPS = 8  # chords along each bend of a string's centre line, to find where it crosses the plane
MARGIN = 0.15  # the window's margin round its frame, a share of its larger side
MIN_MARGIN = 1.0  # mm
VIEW_PAST = 1.0  # mm past the window that the solids beyond the plane are kept


@dataclass(eq=False)
class Stock:
    """A CAD part's solids at the defaults, as built (in its anchor's drawn frame, at rest), all built together the
    first time one is asked for."""

    part: artifacts.Part
    boxed: bool = True  # its boxes were stored, and current

    @cached_property
    def solids(self) -> list[Solid]:
        return [body.solid for _, body in self.part.bodies()]

    @property
    def built(self) -> bool:
        return "solids" in self.__dict__


@dataclass(eq=False)
class Body:
    """One CAD solid, as it's drawn: its part's number, its own label (`<number> <name>`, or `<number> <name> [k]`
    for one of a part's several solids, bass first), its part's system and material, its part's stock and its place k
    in it, how it moves to where it's drawn (its body's move in the pose, then up), and its bounding box there."""

    number: str
    label: str
    system: str
    material: str
    stock: Stock
    k: int
    move: gp_Trsf | None
    up: float
    box: boxes.Box

    @cached_property
    def solid(self) -> Solid:
        """The solid in its place; its part is built if it isn't yet."""
        return lifted(moved(self.stock.solids[self.k], self.move), self.up)


def bodies(
    parts: list[artifacts.Part] | None = None, anchor: str = "plate", pose: action.Pose | None = None
) -> list[Body]:
    """Every solid of every CAD part (by default cad/artifacts.py's PARTS), at the defaults, each drawn and
    labelled on its own, where it stands in the anchor's frame as drawn: a part of another anchor is lifted by the
    difference (cad/artifacts.py's lift_of); a test part hangs from none, and stays. In a pose, each part moves with
    its body first.

    Each comes with its box, and isn't built until its solid is asked for, but where its box needs it: a part with no
    current box stored (its boxes are then stored), and one the pose moves (a turned solid's own box is smaller than its
    box at rest, turned)."""
    parts = artifacts.PARTS if parts is None else parts
    moves = body_transforms(pose)
    systems = {p.id: p.system for p in model_section.PARTS}
    lifts, base = model_section.lifts(model_section.defaults()), anchor_lift(anchor)
    code = artifacts.code_hash()
    stored = {test: boxes.entries(artifacts.artifacts_folder(test)) for test in {p.test for p in parts}}
    new: dict[bool, dict[str, tuple[str, list[boxes.Box]]]] = {test: {} for test in stored}
    out = []
    for part in parts:
        stock = Stock(part)
        inputs = artifacts.input_hash(part, code)
        at_rest = boxes.current(stored[part.test].get(part.number), inputs, part.solids)
        if at_rest is None:
            at_rest = [boxes.box_of(s) for s in stock.solids]
            stock.boxed = False
            new[part.test][part.number] = (inputs, at_rest)
        move = moves.get(mechanism.BODY.get(part.number, ""))
        up = 0.0 if part.test else lifts.get(part.number, 0.0) - base
        for k, (label, material) in enumerate(zip(part.labels(), part.solid_materials(), strict=True)):
            box = at_rest[k] if move is None else boxes.box_of(moved(stock.solids[k], move))
            out.append(Body(part.number, label, systems.get(part.number, ""), material, stock, k, move, up,
                            boxes.raised(box, up)))  # fmt: skip
    for test, found in new.items():
        if found:
            artifacts.store_boxes(found, test)
    return out


def body_transforms(pose: action.Pose | None) -> dict[str, gp_Trsf]:
    """Each of the mechanism's bodies' moves from rest to the pose at the defaults, in its parts' anchor's frame as
    drawn (none at rest)."""
    if pose is None:
        return {}
    rig = model_section.posed_rig(model_section.defaults())[0]
    return {b: moves_trsf(m) for b, m in mechanism.body_moves(rig, pose).items()}


def moved(solid: Solid, t: gp_Trsf | None) -> Solid:
    """The solid moved, in its geometry; itself if it doesn't move."""
    return solid if t is None else transformed(solid, t)


def anchor_lift(anchor: str) -> float:
    """How far an anchor stands above where it's drawn, at the defaults."""
    return model_section.anchor_offsets({a.key: a.value for a in model_section.ANCHORS})[anchor]


def lifted(solid: Solid, up: float) -> Solid:
    """The solid raised by up, in its geometry; itself if up is 0."""
    if not up:
        return solid
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(0, up, 0))
    return transformed(solid, t)


@dataclass(frozen=True)
class Section:
    """A solid's cut: its faces in the plane's frame (z = 0)."""

    label: str
    material: str
    faces: list[Face]


@dataclass(frozen=True)
class StringLine:
    """String k's centre line (bass first) where it runs along the plane, as edges in the plane's frame, and the
    points where it crosses the plane."""

    k: int
    edges: list[Edge]
    crossings: list[Vector]


@dataclass
class Drawing:
    cut: Cut
    window: tuple[float, float, float, float]  # x0, y0, x1, y1 in the plane's frame
    sections: list[Section]
    visible: list[Edge]
    hidden: list[Edge]
    strings: list[StringLine]
    wire: float  # the strings' wire's diameter
    plate: list[Edge] = field(default_factory=list)  # the plate's top over the bank, in the plane's frame
    beyond: list[str] = field(default_factory=list)  # the labels of what's drawn beyond the cut
    notes: list[str] = field(default_factory=list)  # the frame's parts not yet in CAD
    outlined: list[Edge] = field(default_factory=list)  # the outlines of the cut's parts not yet in CAD, likewise
    built: int = 0  # how many solids were built (a part builds all of its own)
    skipped: int = 0  # how many weren't, by their boxes
    unboxed: int = 0  # how many parts had no current box stored, and were built for it

    def faces(self, label: str) -> list[Face]:
        """A solid's cut faces, by its label."""
        return [f for s in self.sections if s.label == label for f in s.faces]


def local_box(plane: Plane, box: boxes.Box) -> tuple[Vector, Vector]:
    """A bounding box in the plane's frame (a box round the turned box)."""
    bb = plane.to_local_coords(boxes.bound_box(box))
    return bb.min, bb.max


def framed(bodies: list[Body], frame: list[str] | None) -> tuple[list[Body], list[str]]:
    """The bodies a frame names, by part number, label or system (its key or name), and the frame's entries that
    name a part not yet in CAD."""
    if not frame:
        return [], []
    names = {key.lower(): key for key, _ in model_section.SYSTEMS} | {
        label.lower(): key for key, label in model_section.SYSTEMS
    }
    known = {p.id: p.name for p in model_section.PARTS}
    chosen: list[Body] = []
    notes: list[str] = []
    for token in (t.strip() for t in frame):
        hit = [b for b in bodies if token in (b.number, b.label) or names.get(token.lower()) == b.system]
        if hit:
            chosen += [b for b in hit if b not in chosen]
        elif token in known:
            notes.append(f"part {token} ({known[token]}) isn't a CAD part yet: not drawn")
        else:
            raise KeyError(f"--frame: {token!r} is no part number or system")
    return chosen, notes


def string_lines(plane: Plane, v: dict[str, float]) -> list[StringLine]:
    """The strings' centre lines where they run along the plane, and where they cross it: their straight runs and
    bends (their coils, eyes and twists show as the solids they are)."""
    out = []
    for k, path in enumerate(wire_path.wire_paths(v)):
        open_ = [s for s in path.segments if not isinstance(s, wire_path.Wind)]
        steps = [(0.0, 1.0) if isinstance(s, wire_path.Run) else [j / BEND_STEPS for j in range(BEND_STEPS + 1)]
                 for s in open_]  # fmt: skip
        local = [[plane.to_local_coords(Vector(*s.at(t))) for t in ts] for s, ts in zip(open_, steps, strict=True)]
        edges: list[Edge] = []
        crossings: list[Vector] = []
        for pts in (p for p in local if all(abs(q.Z) <= BAND for q in p)):  # it runs along the plane, end to end
            flat = [Vector(q.X, q.Y) for q in (pts[0], pts[len(pts) // 2], pts[-1])]
            straight = (flat[1] - flat[0]).cross(flat[2] - flat[0]).length < 1e-9  # a run, or a bend seen edge on
            edges.append(Edge.make_line(flat[0], flat[-1]) if straight else Edge.make_three_point_arc(*flat))
        for a, b in (ab for pts in local if any(abs(q.Z) > BAND for q in pts) for ab in pairwise(pts)):
            if a.Z * b.Z <= 0 and a.Z != b.Z:
                t = a.Z / (a.Z - b.Z)
                p = a + (b - a) * t
                if not any((p - q).length < 1e-9 for q in crossings):
                    crossings.append(Vector(p.X, p.Y))
        out.append(StringLine(k, edges, crossings))
    return out


def bank_lines(plane: Plane, v: dict[str, float]) -> list[Edge]:
    """The plate's top over its bank, from the pin field's front to the agraffe, in the plane's frame: in a
    vertical plane along x (else none), wherever across it stands, as the bank runs across every string."""
    if abs(abs(plane.z_dir.Z) - 1) > 1e-9 or abs(plane.x_dir.X - 1) > 1e-9:
        return []
    b = string_path.bank(v)
    front = string_path.AGRAFFE_X - string_path.pin_place(1, v["frontLength"]).front
    near = string_path.AGRAFFE_X - string_path.AGRAFFE_SPACING
    there = Vector(0, 0, plane.origin.Z)
    return [plane.to_local_coords(e.translate(there)) for e in bank.edges(b, front, near)]


def outlines(c: Cut, v: dict[str, float]) -> tuple[list[Edge], list[str]]:
    """The parts a cut outlines that aren't CAD yet, from their profiles in the cut's pose (the plane is one of
    the model's sections, x and y its own), in the cut's anchor's frame as drawn; and a note of each."""
    ids = [n for n in c.outlined if n not in {p.number for p in artifacts.PARTS}]
    if not ids:
        return [], []
    parts = {p.id: p for p in model_section.parts(v)}
    moves = body_transforms(c.pose)
    edges = []
    for n in ids:
        up = anchor_lift(parts[n].anchor) - anchor_lift(c.anchor)
        for loop in (lp for s in parts[n].shapes for lp in shapes.outlines(s)):
            at = [gp_Pnt(x, y, c.plane.origin.Z).Transformed(moves.get(mechanism.BODY.get(n, ""), gp_Trsf()))
                  for x, y in loop]  # fmt: skip
            pts = [c.plane.to_local_coords(Vector(p.X(), p.Y() + up, p.Z())) for p in at]
            edges += [Edge.make_line(p, q) for p, q in pairwise([*pts, pts[0]]) if (p - q).length > 1e-6]
    return edges, [f"part {n} ({parts[n].name}) outlined from its profile: not a CAD part yet" for n in ids]


def in_view(
    solid: Solid, plane: Plane, window: tuple[float, float, float, float], depth: float = math.inf
) -> list[Solid]:
    """A solid's pieces that fall in the window, cut off square VIEW_PAST beyond it (so the cuts' own edges are out of
    the picture), and no more than `depth` beyond the plane: the hidden-line view's time goes with what it's given,
    and a string is 1 m long."""
    lo, hi = local_box(plane, boxes.box_of(solid))
    x0, y0, x1, y1 = window[0] - VIEW_PAST, window[1] - VIEW_PAST, window[2] + VIEW_PAST, window[3] + VIEW_PAST
    z0 = max(lo.Z - 1.0, -depth)
    if all((x0 <= lo.X, y0 <= lo.Y, x1 >= hi.X, y1 >= hi.Y, z0 <= lo.Z)):
        return [solid]
    keep = Solid.make_box(x1 - x0, y1 - y0, hi.Z - z0 + 1.0, Plane(plane.from_local_coords(Vector(x0, y0, z0)),
                                                                   plane.x_dir, plane.z_dir))  # fmt: skip
    left = solid.intersect(keep)
    return [s for piece in left or [] for s in piece.solids()]


def draw(name: str, frame: list[str] | None = None, depth: float = DEPTH) -> Drawing:
    """The named cut through the CAD solids at the defaults (see the module's docstring). frame: the parts or
    systems to draw round (by default, the cut's own frame or box if it has one, else every solid the plane
    cuts); the window is their box, with a margin, and every solid that falls in it is drawn too."""
    v = string_path.defaults()
    c = cut(name, v)
    plane = c.plane
    if frame is None and c.frame:
        frame = list(c.frame)
    everything = bodies(anchor=c.anchor, pose=c.pose)
    local = {b.label: local_box(plane, b.box) for b in everything}
    fixed = plane.offset(0)  # the strings' and the plate's lines are in the plate's frame
    fixed.origin = plane.origin - Vector(0, anchor_lift("plate") - anchor_lift(c.anchor), 0)
    strings = string_lines(fixed, v)

    def is_cut(b: Body) -> bool:
        lo, hi = local[b.label]
        return lo.Z < 0 < hi.Z

    chosen, notes = framed(everything, frame)
    if frame is None or (not chosen and not notes):
        chosen = [b for b in everything if is_cut(b)]
    rects = [(local[b.label][0].X, local[b.label][0].Y, local[b.label][1].X, local[b.label][1].Y) for b in chosen]
    if frame is None and c.around is not None:
        rects = [c.around]  # the cut's own window: what it's about
    if not rects:
        raise ValueError(f"the cut {c.name!r} meets no CAD part, and its frame names none")
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
    m = max(MARGIN * max(x1 - x0, y1 - y0), MIN_MARGIN)
    window = (x0 - m, y0 - m, x1 + m, y1 + m)

    def in_window(b: Body) -> bool:
        lo, hi = local[b.label]
        return window[0] <= hi.X and window[2] >= lo.X and window[1] <= hi.Y and window[3] >= lo.Y

    sections, halves, beyond = [], [], []
    for b in everything:
        if not in_window(b):
            continue
        hi = local[b.label][1]
        if is_cut(b):
            # Its box straddles the plane, but its material may not reach it: a solid is cut only if the
            # section has faces, and only what split leaves beyond is drawn (one piece, or several).
            faces = [plane.to_local_coords(f) for f in section(b.solid, section_by=plane).faces()]
            if faces:
                sections.append(Section(b.label, b.material, faces))
            far = b.solid.split(plane, keep=Keep.BOTTOM)
            whole = [s for s in (far if isinstance(far, list) else [far]) if s is not None and not s.is_empty]
            reach = depth if b.number == "62" else math.inf  # a string runs on for a metre; the rest are drawn whole
            pieces = [q for s in whole for q in in_view(s, plane, window, reach)]
            halves += pieces
            if pieces:
                beyond.append(b.label)
        elif -depth <= hi.Z <= 0:
            halves += in_view(b.solid, plane, window)
            beyond.append(b.label)
    visible: list[Edge] = []
    hidden: list[Edge] = []
    if halves:
        with svgfix.analytic_guard():
            view = Compound(halves).drawing_view(plane.origin + plane.z_dir * 1000.0, plane.y_dir, plane.origin)
        visible, hidden = list(view.visible), list(view.hidden)
    wire = 2 * string_path.geometry(v).r
    plate = bank_lines(fixed, v)
    outlined, more = outlines(c, v)
    return Drawing(c, window, sections, visible, hidden, strings, wire, plate, beyond, notes + more, outlined,
                   built=sum(b.stock.built for b in everything),
                   skipped=sum(not b.stock.built for b in everything),
                   unboxed=len({b.number for b in everything if not b.stock.boxed}))  # fmt: skip


def scale_bar(span: float) -> float:
    """A round length about a fifth of the span: 1, 2 or 5 times a power of ten."""
    target = span / 5
    p = 10 ** math.floor(math.log10(target))
    return float(max((m * p for m in (1, 2, 5) if m * p <= target), default=p))
