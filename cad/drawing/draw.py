"""Exact 2D sections cut from the CAD solids (`uv run piano drawing`): a named cut (cuts.py) through every CAD
solid near it, drawn as the cut faces filled by material, the hidden-line view of what lies beyond the plane,
and the strings' centre lines. draw() gives the geometry, in the plane's own coordinates (mm), so a check can
measure it; svg() and png() picture it.

- The solids: every CAD part's (cad/artifacts.py's PARTS), at the defaults, each of a part's several solids on
  its own (labelled `<number> <name> [k]`). Bounding boxes come first, so only
  solids near the cut are cut or drawn: those the plane cuts, and those beyond it within `depth`, inside the
  frame's window.
- The cut faces: build123d's section(), moved into the plane's frame.
- Beyond: each solid the plane cuts, split at the plane, keeps its far half; with the solids wholly beyond, one
  hidden-line view (drawing_view) seen square to the plane gives the visible and hidden edges.
- The strings (part 62, not yet a CAD solid): each string's centre line from model/string_path.py (from its coil
  to the front bridge pin, and its rear segment from the rear bridge pin to its hitch pin), drawn where it runs
  within BAND of the plane, and as a crossing (a circle the wire's size) where it passes through it.
- The plate's bank (part 73, not yet a CAD solid: #323 casts it) and the understring felt over it (62A, #410):
  in a vertical plane along the strings (one with x along the model's x and its normal along z, as "middle C"),
  the plate's top from the pin field to the agraffe and the felt's top, cad/bank.py's exact curves, drawn as
  lines (the bank runs across every string, so any such plane meets it)."""

import math
from dataclasses import dataclass, field
from itertools import pairwise

from build123d import Compound, Edge, Face, Keep, Plane, Solid, Vector, section

from cad import artifacts, bank
from cad.drawing import svg as svgfix
from cad.drawing.cuts import Cut, cut
from model import section as model_section
from model import string_path

DEPTH = 25.0  # mm: how far beyond the plane a solid not cut is still drawn (about a key's width)
BAND = string_path.AGRAFFE_SPACING / 2  # mm: a string within this of the plane, end to end, runs along it
MARGIN = 0.15  # the window's margin round its frame, a share of its larger side
MIN_MARGIN = 1.0  # mm


@dataclass(frozen=True)
class Body:
    """One CAD solid, as it's drawn: its part's number, its own label (`<number> <name>`, or `<number> <name> [k]`
    for one of a part's several solids, bass first), its part's system and material, and the solid in its place."""

    number: str
    label: str
    system: str
    material: str
    solid: Solid


def bodies(parts: list[artifacts.Part] | None = None) -> list[Body]:
    """Every solid of every CAD part (by default cad/artifacts.py's PARTS), at the defaults, each drawn and
    labelled on its own."""
    systems = {p.id: p.system for p in model_section.PARTS}
    return [Body(part.number, label, systems.get(part.number, ""), part.material, body.solid)
            for part in (artifacts.PARTS if parts is None else parts)
            for label, body in part.bodies()]  # fmt: skip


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
    felt: list[Edge] = field(default_factory=list)  # the understring felt's top over it
    beyond: list[str] = field(default_factory=list)  # the labels of what's drawn beyond the cut
    notes: list[str] = field(default_factory=list)  # the frame's parts not yet in CAD

    def faces(self, label: str) -> list[Face]:
        """A solid's cut faces, by its label."""
        return [f for s in self.sections if s.label == label for f in s.faces]


def local_box(plane: Plane, solid: Solid) -> tuple[Vector, Vector]:
    """A solid's bounding box in the plane's frame (a box round the turned box)."""
    bb = plane.to_local_coords(solid.bounding_box())
    return bb.min, bb.max


def framed(bodies: list[Body], frame: list[str] | None) -> tuple[list[Body], list[str]]:
    """The bodies a frame names, by part number, label or system (its key or name), and the frame's entries that
    name a part not yet in CAD (the strings, 62, are drawn as lines and so count as framed)."""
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
        elif token == "62":
            notes.append("62")
        elif token in known:
            notes.append(f"part {token} ({known[token]}) isn't a CAD part yet: not drawn")
        else:
            raise KeyError(f"--frame: {token!r} is no part number or system")
    return chosen, notes


def string_lines(plane: Plane, v: dict[str, float]) -> list[StringLine]:
    """The strings' centre lines where they run along the plane, and where they cross it."""
    out = []
    for k, (path, rear) in enumerate(zip(string_path.strings_3d(v), string_path.rear_3d(v), strict=True)):
        local = [[plane.to_local_coords(Vector(*p)) for p in run] for run in (path, rear)]
        edges: list[Edge] = []
        crossings: list[Vector] = []
        for a, b in (ab for pts in local for ab in pairwise(pts)):
            if abs(a.Z) <= BAND and abs(b.Z) <= BAND:
                edges.append(Edge.make_line(Vector(a.X, a.Y), Vector(b.X, b.Y)))
            elif a.Z * b.Z <= 0 and a.Z != b.Z:
                t = a.Z / (a.Z - b.Z)
                p = a + (b - a) * t
                if not any((p - q).length < 1e-9 for q in crossings):
                    crossings.append(Vector(p.X, p.Y))
        out.append(StringLine(k, edges, crossings))
    return out


def bank_lines(plane: Plane, v: dict[str, float]) -> tuple[list[Edge], list[Edge]]:
    """The plate's top over its bank, from the pin field's front to the agraffe, and the understring felt's top
    over its length, in the plane's frame: in a vertical plane along x (else none)."""
    if abs(abs(plane.z_dir.Z) - 1) > 1e-9 or abs(plane.x_dir.X - 1) > 1e-9:
        return [], []
    b = string_path.bank(v)
    front = string_path.AGRAFFE_X - string_path.lane(1, v["frontLength"]).front
    near = string_path.AGRAFFE_X - string_path.AGRAFFE_SPACING
    felt = (string_path.AGRAFFE_X - v["feltTo"], string_path.AGRAFFE_X - v["feltFrom"])

    def local(edges: list[Edge]) -> list[Edge]:
        return [plane.to_local_coords(e) for e in edges]

    top = local(bank.edges(b, front, near))
    on = [e for e in bank.edges(b, felt[0], max(felt[1], b.foot + string_path.FELT + 1), string_path.FELT)]
    trimmed = [t for e in on if (t := _between(e, *felt)) is not None]
    return top, local(trimmed)


def _between(e: Edge, x0: float, x1: float) -> Edge | None:
    """The edge's part with x from x0 to x1 (an edge along x, front to rear), or None if it has none."""
    a, b = e.start_point().X, e.end_point().X
    if b <= x0 or a >= x1:
        return None
    if a >= x0 and b <= x1:
        return e
    t0 = 0.0 if a >= x0 else _param_at_x(e, x0)
    t1 = 1.0 if b <= x1 else _param_at_x(e, x1)
    return e.trim(t0, t1)


def _param_at_x(e: Edge, x: float) -> float:
    """The edge's parameter (0 to 1) where its x is x (x rising along it)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if x > e.position_at(mid).X else (lo, mid)
    return (lo + hi) / 2


def draw(name: str, frame: list[str] | None = None, depth: float = DEPTH) -> Drawing:
    """The named cut through the CAD solids at the defaults (see the module's docstring). frame: the parts or
    systems to draw round (by default, the cut's own box if it has one, else every solid the plane cuts); the
    window is their box, with a margin,
    and every solid that falls in it is drawn too."""
    v = string_path.defaults()
    c = cut(name, v)
    plane = c.plane
    everything = bodies()
    boxes = {b.label: local_box(plane, b.solid) for b in everything}
    strings = string_lines(plane, v)

    def is_cut(b: Body) -> bool:
        lo, hi = boxes[b.label]
        return lo.Z < 0 < hi.Z

    chosen, notes = framed(everything, frame)
    if frame is None or (not chosen and not notes):
        chosen = [b for b in everything if is_cut(b)]
    rects = [(boxes[b.label][0].X, boxes[b.label][0].Y, boxes[b.label][1].X, boxes[b.label][1].Y) for b in chosen]
    if frame is None and c.around is not None:
        rects = [c.around]  # the cut's own window: what it's about
    if "62" in notes:
        rects += [(*_xy(e.bounding_box().min), *_xy(e.bounding_box().max)) for s in strings for e in s.edges]
    if not rects:
        raise ValueError(f"the cut {c.name!r} meets no CAD part, and its frame names none")
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
    m = max(MARGIN * max(x1 - x0, y1 - y0), MIN_MARGIN)
    window = (x0 - m, y0 - m, x1 + m, y1 + m)

    def in_window(b: Body) -> bool:
        lo, hi = boxes[b.label]
        return window[0] <= hi.X and window[2] >= lo.X and window[1] <= hi.Y and window[3] >= lo.Y

    sections, halves, beyond = [], [], []
    for b in everything:
        if not in_window(b):
            continue
        hi = boxes[b.label][1]
        if is_cut(b):
            # Its box straddles the plane, but its material may not reach it: a solid is cut only if the
            # section has faces, and only what split leaves beyond is drawn (one piece, or several).
            faces = [plane.to_local_coords(f) for f in section(b.solid, section_by=plane).faces()]
            if faces:
                sections.append(Section(b.label, b.material, faces))
            far = b.solid.split(plane, keep=Keep.BOTTOM)
            pieces = [s for s in (far if isinstance(far, list) else [far]) if s is not None and not s.is_empty]
            halves += pieces
            if pieces:
                beyond.append(b.label)
        elif -depth <= hi.Z <= 0:
            halves.append(b.solid)
            beyond.append(b.label)
    visible: list[Edge] = []
    hidden: list[Edge] = []
    if halves:
        with svgfix.analytic_guard():
            view = Compound(halves).drawing_view(plane.origin + plane.z_dir * 1000.0, plane.y_dir, plane.origin)
        visible, hidden = list(view.visible), list(view.hidden)
    wire = 2 * string_path.geometry(v).r
    plate, felt = bank_lines(plane, v)
    return Drawing(c, window, sections, visible, hidden, strings, wire, plate, felt, beyond,
                   [n for n in notes if n != "62"])  # fmt: skip


def _xy(p: Vector) -> tuple[float, float]:
    return p.X, p.Y


def scale_bar(span: float) -> float:
    """A round length about a fifth of the span: 1, 2 or 5 times a power of ten."""
    target = span / 5
    p = 10 ** math.floor(math.log10(target))
    return float(max((m * p for m in (1, 2, 5) if m * p <= target), default=p))
