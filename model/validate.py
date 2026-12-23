"""Checks the model's data without Blender: `python -m model.validate` (part of `uv run piano check`).

Every part has a unique id and a name, belongs to a known system, hangs from a known anchor, has
shapes in known materials whose outlines are real (at least three points, some area), and says
where its dimensions come from, at the parameters' defaults and at each one's minimum and maximum;
the string path's parameters are well formed; at the defaults, the plate clears the soundboard by the
retrofit guide's 6.4 mm, its struts, bosses and mass are as they must be (plate.problems), it clears what
stands near it (plate_clearance_problems), the beams stand apart with about Steinway's volume
(beam_problems), the tuning pins keep wood round them in the pinblock (at every parameter's ends too) and the
support dowel fits on the inner rim, and the Plate anchor's default puts the strings at STRING_PLANE; every posed
part is its rest shapes moved rigidly with its body, through every
pose (poses.py); and the glossary's parts tables list exactly the parts, with their names. A part built
wholly in cad/ (section.IN_CAD) has no shapes here. Exits 1 and lists the problems if there are any.
"""

import math
import sys
from pathlib import Path

from model import action, case, frame, lid, plate, poses, prop, string_path, wire_path
from model.materials import MATERIALS
from model.section import ANCHORS, IN_CAD, PARTS, STRING_PLANE, SYSTEMS, anchor_offsets, board_offset, parts, posed_rig
from model.section_types import Part
from model.shapes import Band, Line, Loop, Plan, Point, Rod, Shape, Side, loop_area, outlines

# The parts drawn wholly out of middle C's cut, each module saying why: in 3D only.
OFF_CUT = lid.OFF_CUT | prop.OFF_CUT | frame.OFF_CUT


def problems() -> list[str]:
    found = part_problems(PARTS, "")
    for prm in string_path.PARAMS:
        if not prm.lo <= prm.value <= prm.hi:
            found.append(f"parameter {prm.key}: its default {prm.value} is outside {prm.lo}-{prm.hi}")
        if not prm.src.strip() or not prm.label.strip():
            found.append(f"parameter {prm.key}: no label or source")
        for v in (prm.lo, prm.hi):
            at = f" (with {prm.key}={v:g})"
            try:
                ps = parts({prm.key: v})
            except ValueError as e:
                found.append(f"the string path{at}: {e}")
                continue
            found.extend(part_problems(ps, at))
            found.extend(f"{p}{at}" for p in wire_path.pinblock_problems(string_path.defaults() | {prm.key: v}))
    keys = [prm.key for prm in string_path.PARAMS]
    if len(set(keys)) != len(keys) or set(keys) & {a.key for a in ANCHORS}:
        found.append("the string path's parameters repeat a key")
    plate = {a.key: a for a in ANCHORS}["plate"]
    if abs(string_path.PLATE_Y - (plate.drawn + {a.key: a for a in ANCHORS}[plate.parent].drawn)) > 1e-9:
        found.append("string_path.PLATE_Y isn't the plate anchor's drawn height above the floor")
    found += string_plane_problems()
    return found + frame_problems() + anchor_problems() + poses.problems()


def frame_problems() -> list[str]:
    """The frame's design checks, at the parameters' defaults (at their extremes the string path can
    put the hitch pin's plate down on the soundboard: .claude/rules/model.md)."""
    v = string_path.defaults()
    at = string_path.frame_at(v)
    found: list[str] = []
    if (c := plate.clearance(at)) < frame.MIN_CLEAR:
        found.append(f"the plate is {c:.1f} mm above the soundboard, closer than {frame.MIN_CLEAR:g} mm")
    found += plate.problems(at)
    if (gap := string_path.bridge_to_plate(v)) < plate.CLEAR:
        found.append(f"the bridge stands {gap:.1f} mm from the hitch plate, closer than {plate.CLEAR:g} mm")
    found += plate_clearance_problems() + beam_problems()
    found += wire_path.pinblock_problems(v)
    wire = next(p for p in string_path.PARAMS if p.key == "wireDiameter")
    for d in (wire.lo, wire.value, wire.hi):
        clear, apart = string_path.pin_field(v | {"wireDiameter": d})
        if clear <= 0 or apart < string_path.PIN_APART:
            found.append(f"the pin field with a {d:g} mm wire: a string {clear:.2f} mm from another's coil, pins "
                         f"{apart:.1f} mm apart (at least {string_path.PIN_APART:g})")  # fmt: skip
    lo, hi = plate.dowel_range()
    if lo > hi:
        found.append(f"the plate support dowel doesn't fit on the inner rim ({lo - hi:.1f} mm short)")
    return found


# The music rack's frame and slide, the folded lid prop and what holds it, the lids.
ABOVE = ("106", "105", "108", "108A", "108B", "103", "103A", "103B", "102", "102C")
OVER = 5.0  # mm the plate keeps under them and round the damper, at the least (a design)


def plate_clearance_problems() -> list[str]:
    """What stands too near the plate's bar and struts: middle C's strings under the bar and the damper behind it, at
    the defaults; and what lies over the plate, with the Plate anchor at its default and its highest."""
    v = string_path.defaults()
    at = string_path.frame_at(v)
    found: list[str] = []
    bar, half = plate.bar_x(0.0), plate.BAR_WIDE / 2
    drawn = {p.id: p for p in PARTS}
    g = string_path.geometry(v)
    wire = max(g.A[1], g.F[1] + (g.A[1] - g.F[1]) * (g.F[0] - bar + half) / (g.F[0] - g.A[0])) + g.r
    if (gap := at.string_y + plate.BAR_OVER - wire) < OVER:
        found.append(f"the plate's bar is {gap:.1f} mm over middle C's strings, under {OVER:g}")
    front = min(x for s in (*drawn["60"].shapes, *drawn["61"].shapes) for loop in cut_of(s) for x, _ in loop)
    if (gap := front - bar - half) < OVER:
        found.append(f"the plate's bar is {gap:.1f} mm in front of the damper, under {OVER:g}")
    tops = plate.tops(at)
    anchor = {a.key: a for a in ANCHORS}["plate"]
    for value in (anchor.value, anchor.hi):
        lift = anchor_offsets({a.key: a.value for a in ANCHORS} | {"plate": value})
        for number in ABOVE:
            p = drawn[number]
            for box in filter(None, map(box_of, p.shapes)):
                (x0, x1), (y0, _), band = box
                under = y0 + lift[p.anchor] - lift["plate"]
                for x, z, y in tops:
                    if x0 <= x <= x1 and (band is None or band[0] <= z <= band[1]) and under - y < OVER:
                        found.append(f"the {p.name.lower()} is {under - y:.1f} mm over the plate, {x:.0f}, {z:.0f}, "
                                     f"with the Plate anchor at {value:g} mm, under {OVER:g}")  # fmt: skip
                        break
    return found


def crosses(a: Point, b: Point, c: Point, d: Point) -> bool:
    """Whether the segments a-b and c-d cross."""

    def turn(p: Point, q: Point, r: Point) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0


def beam_problems() -> list[str]:
    """What's wrong with the case's beams: two that run into each other, or a volume far from Steinway's. That each of
    the plate's nose bolts lands in one is the plate's check (plate.beam_problems)."""
    found: list[str] = []
    beams = case.outlines()
    sides = [list(zip(b, b[1:] + b[:1], strict=True)) for b in beams]
    for i, a in enumerate(beams):
        for j in range(i + 1, len(beams)):
            b = beams[j]
            if (
                any(crosses(*s, *t) for s in sides[i] for t in sides[j])
                or any(plate.inside(p, b) for p in a)
                or any(plate.inside(p, a) for p in b)
            ):
                found.append(f"beams {i + 1} and {j + 1}, counted from the bass, run into each other")
    share = case.volume(board_offset(anchor_offsets({a.key: a.value for a in ANCHORS}))) / case.BRACES_VOLUME
    if abs(share - 1) > case.VOLUME_WITHIN:
        found.append(f"the five beams have {share:.1%} of the volume of Steinway's")
    return found


def box_of(s: Shape) -> tuple[Band, Band, Band | None] | None:
    """A shape's x, y and z extents; z is None for an outline in the section, whose band is its part's."""
    if isinstance(s, Rod):
        return None
    if isinstance(s, Plan):
        xs, zs = [p[0] for p in s.pts], [p[1] for p in s.pts]
        return (min(xs), max(xs)), (s.y0, s.y1), (min(zs), max(zs))
    if isinstance(s, Side):
        zs, ys = [p[0] for p in s.pts], [p[1] for p in s.pts]
        return (s.x0, s.x1), (min(ys), max(ys)), (min(zs), max(zs))
    pts = [p for loop in cut_of(s) for p in loop]
    return (min(x for x, _ in pts), max(x for x, _ in pts)), (min(y for _, y in pts), max(y for _, y in pts)), None


def part_problems(ps: list[Part], at: str) -> list[str]:
    """What's wrong with a list of parts; at says which parameters drew them."""
    found: list[str] = []
    systems = {key for key, _ in SYSTEMS}
    anchors = {"floor"} | {a.key for a in ANCHORS}
    seen: set[str] = set()
    for p in ps:
        where = f"part {p.id} ({p.name}){at}"
        if p.id in seen:
            found.append(f"{where}: the id is used twice")
        if p.parent and p.parent not in seen:
            found.append(f"{where}: its parent {p.parent!r} isn't drawn before it")
        seen.add(p.id)
        if not p.name.strip() or not p.desc.strip():
            found.append(f"{where}: no name or description")
        if p.system not in systems:
            found.append(f"{where}: no system {p.system!r}")
        if p.anchor not in anchors:
            found.append(f"{where}: no anchor {p.anchor!r}")
        if not p.src.strip():
            found.append(f"{where}: no source (write 'estimate' if it has none)")
        if not p.shapes and p.id not in IN_CAD:
            found.append(f"{where}: no shapes")
        elif p.shapes and p.id not in OFF_CUT and not any(isinstance(s, Side | Rod) or cut_of(s) for s in p.shapes):
            found.append(f"{where}: nothing of it in middle C's cut (a plan shape must cross it, unless another does)")
        for i, s in enumerate(p.shapes):
            if s.m not in MATERIALS:
                found.append(f"{where}, shape {i + 1}: no material {s.m!r}")
            # A side or plan shape needn't cross the cut (the string between the bass string's bridge pins).
            if isinstance(s, Rod):
                if s.w <= 0 or math.dist(s.a, s.b) <= 0:
                    found.append(f"{where}, shape {i + 1}: a rod with no width or length")
                continue
            loops = [list(s.pts)] if isinstance(s, Side | Plan) else outlines(s)
            if isinstance(s, Side) and s.x1 <= s.x0:
                found.append(f"{where}, shape {i + 1}: a side shape with no depth")
            if isinstance(s, Plan) and s.y1 <= s.y0:
                found.append(f"{where}, shape {i + 1}: a plan shape with no height")
            if not loops:
                found.append(f"{where}, shape {i + 1}: no outline")
            for loop in loops:
                if len(loop) < 3 or abs(loop_area(loop)) < 1e-3:
                    found.append(f"{where}, shape {i + 1}: an outline with no area")
            if isinstance(s, Line) and s.w <= 0:
                found.append(f"{where}, shape {i + 1}: a line with no width")
    return found


def cut_of(s: Shape) -> list[Loop]:
    """A shape's outlines in the cut (none for a rod, which runs in 3D)."""
    try:
        return outlines(s)
    except ValueError:
        return []


def string_plane_problems() -> list[str]:
    """The Plate anchor's default must put middle C's strings STRING_PLANE above the key bed (to their
    underside at the strike point), as its note says, within the slider's 0.1 mm step."""
    rig = posed_rig({})[0]
    key_bed = next(a for a in ANCHORS if a.key == "keyBed").value
    keyboard = anchor_offsets({a.key: a.value for a in ANCHORS})["keyboard"]
    rows = {str(r[0]): float(str(r[1])) for r in action.stack_report(rig, key_bed - keyboard)}
    got = next(v for k, v in rows.items() if k.startswith("Strings' underside"))
    if abs(got - STRING_PLANE) > 0.1:
        return [f"the Plate anchor's default puts the strings {got:.2f} mm above the key bed, not {STRING_PLANE:.2f}"]
    return []


def anchor_problems() -> list[str]:
    found: list[str] = []
    anchors = {"floor"} | {a.key for a in ANCHORS}
    for a in ANCHORS:
        if a.parent not in anchors or a.parent == a.key:
            found.append(f"anchor {a.key}: no parent {a.parent!r}")
        if not a.lo <= a.drawn <= a.hi:
            found.append(f"anchor {a.key}: its drawn height {a.drawn} is outside its range {a.lo}-{a.hi}")
        if not a.lo <= a.value <= a.hi:
            found.append(f"anchor {a.key}: its default {a.value} is outside its range {a.lo}-{a.hi}")
    drawn = anchor_offsets({a.key: a.drawn for a in ANCHORS})
    if any(abs(v) > 1e-9 for v in drawn.values()):
        found.append(f"the anchors at their drawn heights move parts: {drawn}")
    return found


GLOSSARY = Path(__file__).resolve().parents[1] / "docs" / "glossary.md"


def glossary_problems() -> list[str]:
    """The differences between the glossary's parts tables and the parts: (id, name, also called)."""
    text = GLOSSARY.read_text(encoding="utf-8")
    _, _, parts_section = text.partition("\n## Parts\n")
    listed: set[tuple[str, str, str]] = set()
    for line in parts_section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("| ") and len(cells) == 3 and cells[0] not in ("No.", "---"):
            listed.add((cells[0], cells[1], cells[2]))
    data = {(p.id, p.name, p.aka) for p in PARTS}
    missing = [f"the glossary lacks part {i} ({n}, also called {a!r})" for i, n, a in sorted(data - listed)]
    extra = [
        f"the glossary lists part {i} ({n}, also called {a!r}), not in the data" for i, n, a in sorted(listed - data)
    ]
    return missing + extra


def main() -> None:
    found = problems() + glossary_problems()
    for line in found:
        print(line)
    print(f"Model data: {len(PARTS)} parts, " + (f"{len(found)} problems" if found else "no problems"))
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
