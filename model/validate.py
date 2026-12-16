"""Checks the model's data without Blender: `python -m model.validate` (part of `uv run piano check`).

Every part has a unique id and a name, belongs to a known system, hangs from a known anchor, has
shapes in known materials whose outlines are real (at least three points, some area), and says
where its dimensions come from, at the parameters' defaults and at each one's minimum and maximum;
the string path's parameters are well formed; at the defaults, the plate clears the soundboard by the
retrofit guide's 6.4 mm, its strut has its margin against buckling, the tuning pin stays in the
pinblock and the support dowel fits on the inner rim (frame.py), and the Plate anchor's default puts the
strings at STRING_PLANE; and the glossary's parts tables list exactly the
parts, with their names. Exits 1 and lists the problems if there are any.
"""

import math
import sys
from pathlib import Path

from model import action, bake, frame, lid, mesh_check, prop, string_path, topology
from model.joins import CONTACT_DEPTH
from model.materials import MATERIALS
from model.section import ANCHORS, PARTS, STRING_PLANE, SYSTEMS, anchor_offsets, parts, posed_rig
from model.section_types import Part
from model.shapes import Line, Mesh, NotBaked, Plan, Rod, Shape, Side, loop_area, mesh_cut, outlines

# The parts drawn wholly out of middle C's cut, each module saying why: in 3D only.
OFF_CUT = lid.OFF_CUT | prop.OFF_CUT

# The meshes whose baked checks were skipped (no applied mesh: the bake didn't run), by where they are,
# and those checked on their cages instead (no recipe, so the same surface).
SKIPPED: set[str] = set()
ON_CAGE: set[str] = set()


def problems() -> list[str]:
    found = part_problems(PARTS, "") + agraffe_problems(string_path.defaults(), "")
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
            found.extend(agraffe_problems(string_path.defaults() | {prm.key: v}, at))
    keys = [prm.key for prm in string_path.PARAMS]
    if len(set(keys)) != len(keys) or set(keys) & {a.key for a in ANCHORS}:
        found.append("the string path's parameters repeat a key")
    plate = {a.key: a for a in ANCHORS}["plate"]
    if abs(string_path.PLATE_Y - (plate.drawn + {a.key: a for a in ANCHORS}[plate.parent].drawn)) > 1e-9:
        found.append("string_path.PLATE_Y isn't the plate anchor's drawn height above the floor")
    found += string_plane_problems()
    return found + frame_problems() + anchor_problems()


def frame_problems() -> list[str]:
    """The frame's design checks, at the parameters' defaults (at their extremes the string path can
    put the hitch pin's plate down on the soundboard: .claude/rules/model.md)."""
    v = string_path.defaults()
    at = string_path.frame_at(v)
    found: list[str] = []
    if (c := frame.clearance(at)) < frame.MIN_CLEAR:
        found.append(f"the plate is {c:.1f} mm above the soundboard, closer than {frame.MIN_CLEAR:g} mm")
    if (m := frame.buckling(at).margin) < frame.BUCKLING_MARGIN:
        found.append(f"the plate strut's margin against buckling is {m:.2f}, under {frame.BUCKLING_MARGIN:g}")
    if (e := string_path.tuning_pin_end(v)) <= 0:
        found.append(f"the tuning pin comes {-e:.1f} mm out of the pinblock's bottom")
    wire = next(p for p in string_path.PARAMS if p.key == "wireDiameter")
    for d in (wire.lo, wire.value, wire.hi):
        clear, apart = string_path.pin_field(v | {"wireDiameter": d})
        if clear <= 0 or apart < string_path.PIN_APART:
            found.append(f"the pin field with a {d:g} mm wire: a string {clear:.2f} mm from another's coil, pins "
                         f"{apart:.1f} mm apart (at least {string_path.PIN_APART:g})")  # fmt: skip
    lo, hi = frame.dowel_range()
    if lo > hi:
        found.append(f"the plate support dowel doesn't fit on the inner rim ({lo - hi:.1f} mm short)")
    return found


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
        if not p.shapes:
            found.append(f"{where}: no shapes")
        elif p.id not in OFF_CUT and not any(in_cut(s) for s in p.shapes):
            found.append(f"{where}: nothing of it in middle C's cut (a plan shape must cross it, unless another does)")
        for i, s in enumerate(p.shapes):
            if s.m not in MATERIALS:
                found.append(f"{where}, shape {i + 1}: no material {s.m!r}")
            # A side or plan shape needn't cross the cut (the string between the bass string's bridge pins).
            if isinstance(s, Mesh):
                found.extend(
                    f"{where}, shape {i + 1} (a mesh): {e}" for e in mesh_problems(p.id, s, f"{where}, shape {i + 1}")
                )
                continue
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


def mesh_problems(pid: str, cage: Mesh, where: str) -> list[str]:
    """A mesh's problems: its cage's (closed, manifold and wound outwards, and the topology rules unless
    its part is an exception; with no recipe, its faces flat and convex too, so Blender's triangles and the
    cage's own fans make the same surface), then its applied mesh's (mesh_check, and its cut). Without an
    applied mesh, where the bake was skipped, the cage is checked in its place if it has no recipe (the
    same surface), and the applied checks are skipped if it has (noted in SKIPPED)."""
    found = mesh_check.edge_problems(cage)
    if found:
        return [f"its cage: {e}" for e in found]
    if (vol := mesh_check.volume(cage)) <= 0:
        return [f"its cage's volume is {vol:.4g} mm³: wound inwards"]
    found += [f"its cage: {e}" for e in bake.landmark_problems(cage)]
    found += [f"its cage: {e}" for e in topology.problems(cage)]
    applied = bake.applied(cage)
    if applied is None and not bake.skipped():
        return [*found, "no applied mesh: the bake missed it (run `uv run piano check` again?)"]
    if applied is None and cage.recipe:
        SKIPPED.add(where)
        return found
    if applied is None:
        ON_CAGE.add(where)
        applied = cage  # its face checks come with mesh_check's below
    elif not cage.recipe:
        found += [f"its cage: {e}" for e in mesh_check.face_problems(cage)]
    found += mesh_check.problems(applied)
    try:
        mesh_cut(applied)
    except ValueError as e:
        found.append(str(e))
    return found


def in_cut(s: Shape) -> bool:
    """Whether a shape shows in middle C's cut (a side shape always counts; a mesh not baked can't say,
    and counts)."""
    if isinstance(s, Side):
        return True
    try:
        return bool(outlines(s))
    except NotBaked:
        return True
    except ValueError:
        return False


AXIS_TOLERANCE = 0.05  # degrees: a hole's measured axis against its string's path
MIN_WALL = 1.0  # mm: the outer holes' walls, at the least (design)
TOUCH = 0.01  # mm: a wire this close to its hole's bearing line touches it
# A bearing edge's measured radius against its slider's, a share of it. Blender's Bevel starts the round its
# offset from the edge along the bore, to 32-bit floats, but ends it up to 1.5% beyond that up the
# countersink, whose facets aren't square to the cone's lines; on a sloped hole the profile through its top
# cuts them aslant too: the radius measures within 1% at the defaults and 2.2% at the parameters' ends
# (agraffe.round_radius), so a share of 3%.
ROUND_TOLERANCE = 0.03


def agraffe_problems(v: dict[str, float], at: str) -> list[str]:
    """The agraffe's head, measured on its applied mesh (agraffe.measure): its holes AGRAFFE_SPACING apart, each on its
    string's axis in the section and in plan, each wire touching its hole's bearing line (overlapping
    no more than a contact's CONTACT_DEPTH), each bearing edge rounded to its slider's radius, and its outer
    holes' walls at least MIN_WALL."""
    where = f"part 63 (Agraffe){at}"
    try:
        string_path.geometry(v)
        string_path.strings_3d(v)
    except ValueError:
        return []  # the string path itself fails there, and says so
    try:
        m = string_path.agraffe_measured(v)
    except ValueError as e:  # the applied mesh lacks what a measurement looks for
        return [f"{where}: can't be measured: {e or type(e).__name__}"]
    if m is None and not bake.skipped():
        return [f"{where}: no applied mesh to measure: the bake missed it (run `uv run piano check` again?)"]
    if m is None:
        SKIPPED.add(f"{where} (its measurements)")
        return []
    g, paths = string_path.geometry(v), string_path.strings_3d(v)
    found = [f"{where}: holes {d:.4f} mm apart, not {string_path.AGRAFFE_SPACING:g}"
             for d in m.spacing if abs(d - string_path.AGRAFFE_SPACING) > 1e-6]  # fmt: skip
    for k, path in enumerate(paths):
        want_plan = math.degrees(string_path.hole_in_plan(path)[1])
        if abs(m.slope[k] - math.degrees(g.hole_slope)) > AXIS_TOLERANCE or abs(m.plan[k] - want_plan) > AXIS_TOLERANCE:
            found.append(f"{where}: hole {k}'s axis is off its string's ({m.slope[k]:.3f}°, {m.plan[k]:.3f}° in plan)")
        if not -CONTACT_DEPTH <= m.bearing[k] <= TOUCH:
            found.append(f"{where}: wire {k} stands {m.bearing[k]:.3f} mm from its hole's bearing line")
    want = v["agraffeBearingRound"]
    found += [
        f"{where}: a bearing edge's radius measures {e:.4f} mm, not {want:g}"
        for e in m.edges
        if abs(e - want) > ROUND_TOLERANCE * want
    ]
    if min(m.walls) < MIN_WALL:
        found.append(f"{where}: an outer hole's wall is {min(m.walls):.2f} mm, under {MIN_WALL:g}")
    return found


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


def topology_report() -> list[str]:
    """Each mesh's cage topology at the defaults (model/topology.py), one line each."""
    out = []
    for p in PARTS:
        for i, s in enumerate(p.shapes):
            if isinstance(s, Mesh):
                out.append(f"  part {p.id} ({p.name}), shape {i + 1}: {topology.measure(s).summary()}")
    return out


def main() -> None:
    found = problems() + glossary_problems()
    for line in found:
        print(line)
    print("Mesh topology (the cages, at the defaults):")
    print("\n".join(topology_report()))
    if bake.skipped():
        print(f"WARNING: baked checks SKIPPED ({bake.state()['why']}): {len(SKIPPED)} meshes with modifiers not "
              f"checked, {len(ON_CAGE)} with none checked on their cages")  # fmt: skip
    print(f"Model data: {len(PARTS)} parts, " + (f"{len(found)} problems" if found else "no problems"))
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
