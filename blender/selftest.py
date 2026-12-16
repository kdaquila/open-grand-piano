"""The drawing's self-test, run by `uv run piano <drawing> --selftest` (see src/grandpiano/cli.py),
headless (`headless`): the scene's settings, every part of the model drawn once, in its system's
collection, with its facts and materials; every parameter at its minimum and maximum (each build
must finish, leave valid meshes, change the drawing, and put every part where the model puts it:
moved with its anchor, posed by its pivot, and the string path drawn from its parameters); the
Pose sliders posing live; the sample cages (model/cages.py) drawn with their recipes' modifiers, each
making the bake's applied mesh, with its cut; the case, lid, legs and floor hidden; the Piano tab's operators; every
panel drawn against a stand-in layout that checks each property, operator, icon and argument it's
given; and every view rendered as a thumbnail, none blank.

There's no test in a window: it would take a place on the owner's screen. To see a problem only the
window shows, write a throwaway script for that problem (Blender's --enable-event-simulate and
Window.event_simulate drive it), and delete it once the problem is understood.

Blender prints errors in callbacks and drawing without stopping, so the launcher also fails the run
on any traceback or error in Blender's output.
"""

import json
import math
import os
import shutil
import tempfile
import time
import traceback
from array import array
from collections.abc import Callable, Iterable, Sequence
from types import SimpleNamespace
from typing import Any, cast

import bpy

import bake
import kit
from model import action, cages, lid, mechanism, pedals, section, shift, sostenuto, string_path
from model import bake as model_bake
from model.section import PARTS, SYSTEMS, anchor_offsets
from model.shapes import Bevel, Modifier, SmoothByAngle, Solid, loop_area, mesh_cut, rod_rings


class Results:
    """Counts the checks; prints each failure as it happens."""

    def __init__(self) -> None:
        self.passed = 0
        self.failures: list[str] = []

    def check(self, ok: bool, what: str) -> bool:
        if ok:
            self.passed += 1
        else:
            self.failures.append(what)
            print(f"FAIL {what}", flush=True)
        return ok

    def crashed(self, what: str) -> None:
        traceback.print_exc()
        self.check(False, f"{what}: raised an exception (traceback above)")

    def summary(self, part: str) -> int:
        """Prints the totals; returns the exit code."""
        total = self.passed + len(self.failures)
        if self.failures:
            print(f"\nSelftest ({part}): {len(self.failures)} of {total} checks failed:", flush=True)
            for f in self.failures:
                print(f"  {f}", flush=True)
            return 1
        print(f"\nSelftest ({part}): all {total} checks pass", flush=True)
        return 0


# ---------- What every build must leave true ----------


def part_objects() -> dict[str, bpy.types.Object]:
    """The built parts' solids, by part number."""
    root = bpy.data.collections.get(kit.ROOT)
    objects: list[bpy.types.Object] = list(root.all_objects) if root else []
    return {str(o["part_id"]): o for o in objects if o.get("part_id") is not None}


def positions() -> dict[str, tuple[float, float, float]]:
    """The middle of each part's bounding box in the section's axes and across the keyboard (mm: x, y,
    z), as drawn (posed by its pivot, if it has one), by part number."""
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    view_layer.update()  # matrix_world is stale until the scene is evaluated
    out: dict[str, tuple[float, float, float]] = {}
    for pid, o in part_objects().items():
        pts = []
        cages = [c for c in o.children if c.get("cage_of") is not None]  # not its child parts (fix_to)
        for part_obj in (o, *cages):  # its meshes with recipes are cage children (kit.cage_child)
            me = part_obj.data
            assert isinstance(me, bpy.types.Mesh)
            pts += [part_obj.matrix_world @ v.co for v in me.vertices]
        xs, ys, zs = [p.x / kit.MM for p in pts], [p.y / kit.MM for p in pts], [p.z / kit.MM for p in pts]
        out[pid] = ((min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2, (min(xs) + max(xs)) / 2)
    return out


def first_shape_key(drawing: kit.Drawing) -> str:
    """The first slider that changes the drawing's shapes (not a Pose one)."""
    return str(next(e[1] for e in drawing.SCHEMA if e[1] not in drawing.POSE_KEYS))


def rods_drawn(r: "Results", objects: dict[str, bpy.types.Object]) -> None:
    """Checks every rod (a string fanning in 3D) is drawn: each corner round its ends is a vertex of its
    part's mesh, where the model puts it."""
    moved = anchor_offsets({a.key: a.value for a in section.ANCHORS})
    for part in PARTS:
        rods = [s for s in section.part_solids(part, moved[part.anchor]) if s.plane == "rod"]
        o = objects.get(part.id)
        if not rods or o is None or not isinstance(o.data, bpy.types.Mesh):
            continue
        # matrix_basis, not matrix_world: the scene hasn't been updated in a headless build (no parents here).
        world = [o.matrix_basis @ v.co for v in o.data.vertices]
        drawn = [(w.x, w.y, w.z) for w in world]
        corners = [kit.at3(*p) for sol in rods for ring in rod_rings(sol) for p in ring]
        # Within 0.01 mm: Blender keeps a mesh's vertices in 32-bit floats.
        missing = [p for p in corners if min(math.dist(p, q) for q in drawn) > 1e-5]
        r.check(not missing, f"part {part.id}: {len(missing)} of its rods' {len(corners)} corners aren't drawn")


def blender_kind(mod: Modifier) -> str:
    """The Blender modifier type a recipe's modifier is drawn as (bake.add_modifiers)."""
    if isinstance(mod, Bevel):
        return "BEVEL"
    return "NODES" if isinstance(mod, SmoothByAngle) else "SUBSURF"


def meshes_drawn(r: "Results", objects: dict[str, bpy.types.Object]) -> None:
    """Checks every mesh (shapes.Mesh) is drawn as the model gives it: its part's object holds its
    vertices in order (within 1e-6 mm, and Blender's 32-bit rounding where it's far from the object's
    middle) and its faces as given, closed, with its cut where it crosses middle C's plane (the cut's
    area the model's). A mesh with a recipe is drawn as a cage child of its part's object (kit.cage_child):
    its cage's vertices and faces in number, its modifiers the recipe's kinds in order (samples_drawn checks
    the modifiers' settings and what Blender evaluates, on the sample cages)."""
    moved = anchor_offsets({a.key: a.value for a in section.ANCHORS})
    checked = 0
    for i, part in enumerate(PARTS):
        solids = section.part_solids(part, moved[part.anchor])
        o = objects.get(part.id)
        if not any(s.mesh is not None for s in solids) or o is None or not isinstance(o.data, bpy.types.Mesh):
            continue
        me = o.data
        loc = [float(o.location.x), float(o.location.y), float(o.location.z)]
        cap = kit.cap_at(i, len(PARTS))
        blocks = [kit.solid_block(s, cap) for s in solids]
        r.check(
            sum(len(v) for v, _ in blocks) == len(me.vertices) and sum(len(f) for _, f in blocks) == len(me.polygons),
            f"part {part.id}: {len(me.vertices)} vertices and {len(me.polygons)} faces, not the model's",
        )
        base_v = base_f = 0
        for sol, (verts, faces) in zip(solids, blocks, strict=True):
            if sol.mesh is not None and not sol.mesh.recipe:  # one with a recipe is its own object
                mesh_drawn(r, part.id, sol, me, loc, (base_v, base_f), len(faces) - len(sol.mesh.faces), cap)
                checked += 1
            elif sol.mesh is not None:
                cage = sol.mesh
                kids = [(c, c.data) for c in o.children if c.get("cage_of") is not None]
                found = [c for c, d in kids if isinstance(d, bpy.types.Mesh) and len(d.vertices) == len(cage.verts)
                         and len(d.polygons) == len(cage.faces)]  # fmt: skip
                kinds = [m.type for m in found[0].modifiers] if found else []
                want = [blender_kind(m) for m in cage.recipe]
                r.check(bool(found) and kinds == want, f"part {part.id}: its cage isn't drawn as a child with its "
                        f"recipe's modifiers ({kinds}, not {want})")  # fmt: skip
                checked += 1
            base_v, base_f = base_v + len(verts), base_f + len(faces)
    r.check(checked > 0, "no mesh was checked (part 63's head and collar are meshes)")


def mesh_drawn(
    r: "Results",
    pid: str,
    sol: Solid,
    me: bpy.types.Mesh,
    loc: list[float],
    base: tuple[int, int],
    n_caps: int,
    cap: float,
) -> None:
    """Checks one mesh solid of a part's object (at loc), its vertices and faces from base, then its
    n_caps faces of its cut at cap."""
    base_v, base_f = base
    mesh = sol.mesh
    assert mesh is not None
    if len(me.vertices) < base_v + len(mesh.verts) or len(me.polygons) < base_f + len(mesh.faces):
        r.check(False, f"part {pid}: its mesh isn't all drawn")
        return
    worst = 0.0
    for k, p in enumerate(mesh.verts):
        co = me.vertices[base_v + k].co
        local = [float(co.x), float(co.y), float(co.z)]
        want = kit.at3(*p)
        # Blender stores a vertex in 32-bit floats about the object's middle: rounding of 2**-24 of it.
        tol = 1e-9 + max(abs(c) for c in local) * 2**-23
        worst = max(worst, max(abs(local[c] + loc[c] - want[c]) for c in range(3)) - tol)
    r.check(worst <= 0, f"part {pid}: a mesh's vertex is {worst * 1000:.2g} mm off the model's")
    polys = [me.polygons[base_f + k] for k in range(len(mesh.faces))]
    drawn = [tuple(me.loops[p.loop_start + i].vertex_index - base_v for i in range(p.loop_total)) for p in polys]
    r.check(drawn == [tuple(f) for f in mesh.faces], f"part {pid}: a mesh's faces aren't the model's")
    edges: dict[tuple[int, int], int] = {}
    for f in drawn:
        for a, b in zip(f, (*f[1:], f[0]), strict=True):
            edges[(min(a, b), max(a, b))] = edges.get((min(a, b), max(a, b)), 0) + 1
    r.check(all(n == 2 for n in edges.values()), f"part {pid}: a mesh isn't closed in Blender")
    loops = mesh_cut(mesh, cap)
    first = base_f + len(mesh.faces)
    area = sum(me.polygons[first + k].area for k in range(n_caps))
    want_area = sum(abs(loop_area(lp)) for lp in loops) * 1e-6  # mm² to m²
    r.check(
        bool(loops) == bool(n_caps) and math.isclose(area, want_area, rel_tol=1e-3, abs_tol=1e-12),
        f"part {pid}: a mesh's cut is {area * 1e6:.4g} mm², not the model's {want_area * 1e6:.4g}",
    )


SAMPLE_CUT = 5.0  # mm: where the sample cages are cut (each crosses it)


def samples_drawn(r: "Results") -> None:
    """Checks each sample cage (model/cages.py) is drawn by kit.solid_object as its recipe says: an object
    for its part with its cut, and a child holding the cage, its modifiers in order with their settings,
    shaded as asked; what Blender evaluates there is the bake's applied mesh (the cache's, or made here
    if the bake was skipped), vertex for vertex within 0.001 mm; and the cut's area is the applied mesh's."""
    mats = kit.make_materials()
    room = bpy.data.collections.new("Sample cages")
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.children.link(room)
    try:
        for name, cage in cages.SAMPLES.items():
            obj = kit.solid_object(f"Sample {name}", [Solid("mesh", [], 0.0, 0.0, cage.m, mesh=cage)], mats, room,
                                   SAMPLE_CUT)  # fmt: skip
            children = list(obj.children)
            if not r.check(len(children) == 1, f"sample {name}: {len(children)} cage objects, not 1"):
                continue
            child = children[0]
            mods = [(m.type, getattr(m, "width", None), getattr(m, "segments", None), getattr(m, "levels", None))
                    for m in child.modifiers]  # fmt: skip
            want = [("BEVEL", m.width * kit.MM, m.segments, None) if isinstance(m, Bevel)
                    else ("NODES", None, None, None) if isinstance(m, SmoothByAngle)
                    else ("SUBSURF", None, None, m.levels) for m in cage.recipe]  # fmt: skip
            same = len(mods) == len(want) and all(
                a[0] == b[0]
                and a[2] == b[2]
                and a[3] == b[3]
                and (a[1] is None or math.isclose(a[1], b[1] or 0.0, rel_tol=1e-6))  # 32-bit
                for a, b in zip(mods, want, strict=True)
            )
            r.check(same, f"sample {name}: modifiers {mods}, not the recipe's {want}")
            me = child.data
            assert isinstance(me, bpy.types.Mesh)
            r.check(all(p.use_smooth for p in me.polygons) == cage.smooth, f"sample {name}: not shaded as asked")
            applied = model_bake.lookup(cage) if not model_bake.skipped() else bake.apply(cage)
            if not r.check(applied is not None, f"sample {name}: not in the bake's cache"):
                continue
            assert applied is not None
            view_layer = bpy.context.view_layer
            assert view_layer is not None
            view_layer.update()
            depsgraph = bpy.context.evaluated_depsgraph_get()
            ev = child.evaluated_get(depsgraph)
            got = ev.to_mesh()
            assert got is not None  # a mesh object always gives one
            world = [child.matrix_world @ v.co for v in got.vertices]
            ev.to_mesh_clear()
            drawn = [(w.y / kit.MM, w.z / kit.MM, w.x / kit.MM) for w in world]  # Blender's metres to the model's mm
            r.check(
                len(drawn) == len(applied.verts), f"sample {name}: {len(drawn)} vertices, the bake {len(applied.verts)}"
            )
            off = max((math.dist(p, q) for p, q in zip(drawn, applied.verts, strict=False)), default=math.inf)
            r.check(off < 1e-3, f"sample {name}: a vertex {off:.2g} mm off the bake's applied mesh")
            cap = obj.data
            assert isinstance(cap, bpy.types.Mesh)
            want_area = sum(abs(loop_area(lp)) for lp in mesh_cut(applied, SAMPLE_CUT)) * 1e-6  # mm² to m²
            area = sum(p.area for p in cap.polygons)
            got_cut, want_cut = f"{area * 1e6:.4g}", f"{want_area * 1e6:.4g}"
            r.check(want_area > 0 and math.isclose(area, want_area, rel_tol=1e-3),
                    f"sample {name}: its cut is {got_cut} mm², the applied mesh's {want_cut}")  # fmt: skip
    finally:
        for o in list(room.objects):
            data = o.data
            bpy.data.objects.remove(o)
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
        bpy.data.collections.remove(room)


def placed(r: "Results", values: dict[str, float], what: str) -> None:
    """Checks every part is drawn where the model puts it, for the values."""
    after, model = positions(), expected(values)
    wrong = [p for p in model if math.dist(after[p], model[p]) > 1e-3]
    r.check(not wrong, f"{what}: parts not where the model puts them: {wrong[:5]}")


def expected(values: dict[str, float]) -> dict[str, tuple[float, float, float]]:
    """Where the model puts each part: the middle of its solids' bounding box in the section's axes and
    across the keyboard, by part number. The model draws the lid and the prop closed: those that turn
    in 3D are carried by their bodies' turns (mechanism.turns), as Blender's pivots carry them."""
    moved = anchor_offsets(values)
    pose = section.posed_rig(values)[1]
    turning = mechanism.turns(pose)
    out: dict[str, tuple[float, float, float]] = {}
    for p in section.parts(values):
        pts: list[tuple[float, float, float]] = []
        for sol in section.part_solids(p, moved[p.anchor]):
            if sol.plane == "xy":  # swept across the keyboard from lo to hi
                pts += [(x, y, z) for x, y in sol.loop for z in (sol.lo, sol.hi)]
            elif sol.plane == "zy":  # drawn from the side, swept from lo back to hi
                pts += [(x, y, z) for z, y in sol.loop for x in (sol.lo, sol.hi)]
            elif sol.plane == "rod":  # a rod in 3D: its corners round both ends
                pts += [p for ring in rod_rings(sol) for p in ring]
            elif sol.mesh is not None:  # a mesh: its vertices
                pts += list(sol.mesh.verts)
            else:  # drawn in plan, swept from lo up to hi
                pts += [(x, y, z) for x, z in sol.loop for y in (sol.lo, sol.hi)]
        body = mechanism.BODY.get(p.id, "")
        if body in turning:
            pts = [mechanism.turned_point(body, pose, pt, moved) for pt in pts]
        mid = [(min(c) + max(c)) / 2 for c in zip(*pts, strict=True)]
        out[p.id] = (mid[0], mid[1], mid[2])
    return out


def turns_of(values: dict[str, float]) -> dict[str, lid.Turn]:
    """The 3D turns the values pose the lid and the prop to."""
    return mechanism.turns(section.posed_rig(values)[1])


def played(r: "Results", drawing: kit.Drawing, scene: bpy.types.Scene) -> None:
    """Plays the sostenuto in the orders that matter, slider by slider as the owner would, and checks
    the drawing remembers whether it holds the damper, and poses it so."""
    group = getattr(scene, kit.prop_name(drawing))
    key, sustain, sost = section.KEY_DEPTH, section.SUSTAIN_DEPTH, section.SOSTENUTO_DEPTH
    down = {key: action.DIP, sustain: pedals.travel(), sost: sostenuto.travel()}
    orders: list[tuple[str, list[tuple[str, float]], bool]] = [
        ("the key, then the sostenuto, then the key up", [(key, 1), (sost, 1), (key, 0)], True),
        ("the sostenuto, then the key, then the key up", [(sost, 1), (key, 1), (key, 0)], False),
        ("the sustain pedal, then the sostenuto, then the sustain up", [(sustain, 1), (sost, 1), (sustain, 0)], True),
    ]
    for what, steps, held in orders:
        for k in (key, sustain, sost):
            setattr(group, k, 0.0)
        for k, on in steps:
            setattr(group, k, kit.to_stored("mm", on * down[k]))  # its update poses the drawing
        r.check(kit.posed_values(scene).get(section.SOSTENUTO_HELD) == float(held), f"{what}: held isn't {held}")
        placed(r, kit.posed_values(scene), what)
        setattr(group, sost, 0.0)
        r.check(kit.posed_values(scene).get(section.SOSTENUTO_HELD) == 0.0, f"{what}, the sostenuto up: still held")
        placed(r, kit.posed_values(scene), f"{what}, the sostenuto up")


def soft(r: "Results", drawing: kit.Drawing, scene: bpy.types.Scene) -> None:
    """Holds the soft pedal down and plays the key: the hammer, the key and the key frame shift towards
    the treble by the shift, and the strings, the key bed and the case stay put."""
    group = getattr(scene, kit.prop_name(drawing))
    rest = positions()
    try:
        setattr(group, section.SOFT_DEPTH, shift.travel())
        for depth in (0.0, action.DIP):
            setattr(group, section.KEY_DEPTH, depth)
            what = f"the soft pedal down, the key at {depth:g} mm"
            placed(r, kit.posed_values(scene), what)
            if depth == 0.0:
                now = positions()
                for pid in ("46", "15", "2"):  # the hammer head, the key and the key frame
                    dz = now[pid][2] - rest[pid][2]
                    r.check(abs(dz - shift.SHIFT) < 1e-3, f"{what}: {pid} slid {dz:.4f} mm, not {shift.SHIFT:.4f}")
                for pid in ("62", "1", "68"):  # the string, the key bed and an end block
                    r.check(now[pid] == rest[pid], f"{what}: {pid} moved")
    finally:  # up again, so a crash here doesn't leave the rest of the test posed
        setattr(group, section.KEY_DEPTH, 0.0)
        setattr(group, section.SOFT_DEPTH, 0.0)
    placed(r, kit.posed_values(scene), "the soft pedal up")


def side_bearing(r: "Results", drawing: kit.Drawing, scene: bpy.types.Scene) -> None:
    """Sets the side bearing to its ends: the hitch pins and the rear felt move across the keyboard as
    far as the string behind the bridge does (string_path.side_bearing), and the speaking length stays put."""
    group = getattr(scene, kit.prop_name(drawing))
    key = "sideBearing"
    start = getattr(group, key)
    base = string_path.defaults()
    rest = positions()
    try:
        for angle in (0.0, 20.0):
            setattr(group, key, kit.to_stored("deg", angle))
            kit.build(drawing, scene)
            now = positions()
            shift_z = string_path.side_bearing(base | {key: angle}).after - string_path.side_bearing(base).after
            for pid in ("77", "62B"):  # the hitch pins and the rear felt
                dz = now[pid][2] - rest[pid][2]
                r.check(abs(dz - shift_z) < 1e-3, f"{key}={angle:g}: {pid} moved {dz:.4f} mm across, not {shift_z:.4f}")
            r.check(now["63"] == rest["63"], f"{key}={angle:g}: the agraffe moved")
    finally:
        setattr(group, key, start)
        kit.build(drawing, scene)


def mesh_errors() -> list[str]:
    """The parts whose meshes are broken: repaired by Blender as they were built (kit.REPAIRED),
    with coordinates that aren't finite, or with faces of no area (collapsed)."""
    root = bpy.data.collections.get(kit.ROOT)
    bad = [f"{name} (repaired)" for name in kit.REPAIRED]
    objects: list[bpy.types.Object] = list(root.all_objects) if root else []
    for o in objects:
        me = o.data
        if not isinstance(me, bpy.types.Mesh):
            continue
        if not all(math.isfinite(c) for v in me.vertices for c in v.co.to_tuple()):
            bad.append(f"{o.name} (not finite)")
        else:
            flat = sum(1 for p in me.polygons if p.area < 1e-12)
            if flat:
                bad.append(f"{o.name} ({flat} faces of no area)")
    return bad


THUMBNAIL = (80, 50)  # px: the size each view renders at for views_shown


def blank(pixels: Sequence[float]) -> bool:
    """Whether a render (RGBA floats, as Image.pixels) is one flat colour: every pixel within a few steps
    of 8-bit colour of the first, which is all background when a camera points at nothing."""
    first = pixels[:3]
    return all(abs(pixels[i + c] - first[c]) < 4.0 / 255 for i in range(0, len(pixels), 4) for c in range(3))


def views_shown(r: "Results", drawing: kit.Drawing, scene: bpy.types.Scene) -> None:
    """Renders every view as a small thumbnail, as --render would (Workbench, only the view's parts),
    and checks none is blank: a camera that has drifted off its subject (#112) shows only background.
    It reads the render's pixels, so it covers whatever is drawn, prisms, rods or meshes."""
    rd, shading = scene.render, kit.display_shading_of(scene)
    camera, size, percent = scene.camera, (rd.resolution_x, rd.resolution_y), rd.resolution_percentage
    file_format, light, dither = rd.image_settings.file_format, shading.light, rd.dither_intensity
    hidden = {o.name: o.hide_render for o in scene.objects}
    folder = tempfile.mkdtemp(prefix="piano-views-")
    path = os.path.join(folder, "view.png")
    try:
        rd.resolution_x, rd.resolution_y = THUMBNAIL
        rd.resolution_percentage = 100
        rd.image_settings.file_format = "PNG"
        rd.dither_intensity = 0.0  # no noise in the 8-bit file: the background is one colour
        for name in drawing.CAMERAS:
            kit.aim_render(drawing, scene, bpy.data.objects[name])
            kit.use_workbench(scene, three_d=kit.is_3d(drawing, name))
            bpy.ops.render.render()
            bpy.data.images["Render Result"].save_render(filepath=path, scene=scene)
            image = bpy.data.images.load(path)
            try:
                pixels = array("f", bytes(4 * 4 * THUMBNAIL[0] * THUMBNAIL[1]))  # RGBA, 32-bit floats
                image.pixels.foreach_get(pixels)
                r.check(not blank(pixels), f"View {name}: renders blank (its camera sees no part)")
            finally:
                bpy.data.images.remove(image)
    finally:
        scene.camera = camera
        rd.resolution_x, rd.resolution_y = size
        rd.resolution_percentage, rd.image_settings.file_format = percent, file_format
        shading.light, rd.dither_intensity = light, dither
        for o in scene.objects:
            o.hide_render = hidden.get(o.name, False)
        shutil.rmtree(folder, ignore_errors=True)


def piano_ops() -> Any:
    """The Piano tab's operators (bpy.ops.piano), registered at runtime, so unknown to the stubs."""
    return cast(Any, bpy.ops).piano


# ---------- A stand-in for a panel's layout ----------

# The stubs leave out bl_rna.functions.
LAYOUT_FUNCTIONS = cast(Any, bpy.types.UILayout.bl_rna).functions
LAYOUT_PROPERTIES = bpy.types.UILayout.bl_rna.properties


def operator_type(idname: str) -> Any:
    """The RNA type of an operator ("piano.rebuild"), or None if there's no such operator."""
    module, _, name = idname.partition(".")
    try:
        return getattr(getattr(bpy.ops, module), name).get_rna_type()
    except (AttributeError, KeyError):
        return None


class OperatorProps:
    """Stands in for the properties an operator button sets: only the operator's own."""

    _results: Results
    _where: str
    _rna: Any

    def __init__(self, results: Results, where: str, rna: Any) -> None:
        object.__setattr__(self, "_results", results)
        object.__setattr__(self, "_where", where)
        object.__setattr__(self, "_rna", rna)

    def __setattr__(self, name: str, value: Any) -> None:
        rna = self._rna
        self._results.check(
            rna is None or name in rna.properties, f"{self._where}: operator {rna.identifier} has no property {name!r}"
        )


class Layout:
    """Stands in for a panel's UILayout while its draw() runs headless. Checks each call against
    what UILayout declares: the function, its arguments' names and enum values (icons too), the
    properties given to prop() and the operators given to operator(). (Blender itself only prints
    a warning for most of these and draws the panel without the button.)"""

    _results: Results
    _where: str

    def __init__(self, results: Results, where: str) -> None:
        object.__setattr__(self, "_results", results)
        object.__setattr__(self, "_where", where)

    def __setattr__(self, name: str, value: Any) -> None:
        self._results.check(name in LAYOUT_PROPERTIES, f"{self._where}: UILayout has no attribute {name!r}")

    def __getattr__(self, name: str) -> Callable[..., Any]:
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *args, **kwargs: self._call(name, args, kwargs)

    def _call(self, name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
        r, where = self._results, self._where
        f = LAYOUT_FUNCTIONS.get(name)
        if not r.check(f is not None, f"{where}: UILayout has no function {name!r}"):
            return Layout(r, where)
        assert f is not None
        inputs = {p.identifier: p for p in f.parameters if not p.is_output}
        given = dict(zip(inputs, args, strict=False)) | kwargs
        r.check(len(args) <= len(inputs), f"{where}: {name}() given too many arguments")
        for key, v in given.items():
            p = inputs.get(key)
            if not r.check(p is not None, f"{where}: {name}() has no argument {key!r}"):
                continue
            assert p is not None
            if p.type == "ENUM" and isinstance(v, str) and not p.is_enum_flag:
                items = {i.identifier for i in cast(Any, p).enum_items}
                r.check(v in items, f"{where}: {name}({key}={v!r}) isn't one of its choices")
        missing = [k for k, p in inputs.items() if p.is_required and k not in given]
        r.check(not missing, f"{where}: {name}() missing {missing}")
        if name == "prop" and "data" in given and "property" in given:
            data, prop = given["data"], given["property"]
            r.check(
                prop in data.bl_rna.properties, f"{where}: prop(): {data.bl_rna.identifier} has no property {prop!r}"
            )
        if name == "operator" and "operator" in given:
            rna = operator_type(given["operator"])
            r.check(rna is not None, f"{where}: operator(): no operator {given['operator']!r}")
            return OperatorProps(r, where, rna)
        outputs = [p for p in f.parameters if p.is_output]
        if outputs and outputs[0].type == "POINTER":
            return Layout(r, where)
        return None


def draw_panels(results: Results, classes: Iterable[type]) -> None:
    """Draws each of the tab's panels (header and body) against the stand-in layout."""
    for cls in classes:
        if not issubclass(cls, bpy.types.Panel):
            continue
        for method in ("draw_header", "draw"):
            fn = cls.__dict__.get(method)
            if fn is None:
                continue
            where = f"{cls.__name__}.{method}"
            panel = SimpleNamespace(layout=Layout(results, where))
            try:
                fn(panel, bpy.context)
                results.check(True, where)
            except Exception:
                results.crashed(where)


# ---------- Headless ----------


def headless(drawing: kit.Drawing, scene: bpy.types.Scene, classes: list[type]) -> int:
    """The headless self-test, on a freshly built scene. Returns the exit code."""
    r = Results()
    group = getattr(scene, kit.prop_name(drawing))
    defaults = kit.defaults(drawing.SCHEMA)

    print("Selftest: the scene", flush=True)
    engine: str = scene.render.engine  # the stubs only know EEVEE; Workbench registers at runtime
    r.check(engine == "BLENDER_WORKBENCH", f"the scene renders with {engine}, not Workbench")
    shading = kit.display_shading_of(scene)
    r.check(shading.light == "FLAT" and shading.color_type == "MATERIAL", "renders aren't flat, in material colours")
    transform: str = cast(Any, kit.view_settings_of(scene)).view_transform
    r.check(transform == "Standard", f"colours are tone-mapped ({transform})")
    r.check(cast(Any, scene.unit_settings).length_unit == "MILLIMETERS", "lengths aren't shown in millimetres")

    print("Selftest: the parts", flush=True)
    objects = part_objects()
    r.check(len(objects) == len(PARTS), f"{len(objects)} part objects for {len(PARTS)} parts")
    labels = dict(SYSTEMS)
    for part in PARTS:
        o = objects.get(part.id)
        if not r.check(o is not None, f"part {part.id}: no object"):
            continue
        assert o is not None
        r.check(o.name == f"{part.id} {part.name}", f"part {part.id}: named {o.name!r}")
        r.check(
            [c.name for c in o.users_collection] == [labels[part.system]],
            f"part {part.id}: in {[c.name for c in o.users_collection]}, not {labels[part.system]}",
        )
        r.check(all(o.get(key) is not None for key, _ in kit.PART_FACTS), f"part {part.id}: facts missing")
        r.check(o["part_src"] == part.src, f"part {part.id}: the source isn't the model's")
        me = o.data
        used = {s.m for s in part.shapes}
        slots = {m.name for m in me.materials if m is not None} if isinstance(me, bpy.types.Mesh) else set()
        r.check(slots == used, f"part {part.id}: materials {sorted(slots)}, not {sorted(used)}")
    r.check(not mesh_errors(), f"broken meshes: {mesh_errors()[:5]}")
    rods_drawn(r, objects)
    meshes_drawn(r, objects)
    print("Selftest: the sample cages, with their modifiers", flush=True)
    samples_drawn(r)
    for name in drawing.CAMERAS:
        cam = bpy.data.objects.get(name)
        r.check(cam is not None and cam.type == "CAMERA", f"no camera {name!r}")
    report = kit.stored_report(scene)
    r.check(report is not None and report["parts"] == len(PARTS), "the build's report is missing")

    print("Selftest: the panels", flush=True)
    by_label = {getattr(c, "bl_label", ""): c for c in classes}
    r.check("Anchors" in by_label, "no Anchors panel")
    r.check(any(label.startswith("String path") for label in by_label), "no String path panel")
    measured = by_label.get("Measured (no sliders)")
    r.check(
        measured is not None and "DEFAULT_CLOSED" in getattr(measured, "bl_options", set()), "Measured isn't folded"
    )
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    for active in (None, next(iter(objects.values()), None)):
        view_layer.objects.active = active
        draw_panels(r, classes)
    raw = scene.pop("piano_report", None)  # as in a file saved before any build
    draw_panels(r, [c for c in classes if "main" in c.__name__ or "measured" in c.__name__])
    if raw is not None:
        scene["piano_report"] = raw

    print("Selftest: each parameter at its minimum and maximum", flush=True)
    start = time.perf_counter()
    kit.build(drawing, scene)
    before = positions()
    default_values = kit.read_params(drawing, scene).as_dict()
    default_parts = section.parts(default_values)
    for e in drawing.SCHEMA:
        key, lo, hi, unit = e[1], e[4], e[5], e[7]
        for v in (lo, hi):
            what = f"{key}={v:g} {unit}"
            try:
                setattr(group, key, kit.to_stored(unit, v))
                built = kit.build(drawing, scene)
                bad = mesh_errors() + [str(row[0]) for row in built["derived"] if not math.isfinite(row[1])]
                r.check(not bad, f"{what}: {bad[:5]}")
                values = kit.read_params(drawing, scene).as_dict()
                placed(r, values, what)
                moved = anchor_offsets(values)
                changed = (
                    any(abs(m) > 1 for m in moved.values())
                    or section.parts(values) != default_parts
                    or turns_of(values) != turns_of(default_values)
                )
                # (A slider whose end is its default, as the key's depth at rest, needn't change anything there.)
                r.check(changed or kit.to_stored(unit, v) == defaults[key], f"{what}: changed nothing")
            except Exception:
                r.crashed(what)
        setattr(group, key, defaults[key])
    kit.build(drawing, scene)
    r.check(positions() == before, "the defaults don't build the same drawing again")
    print(f"  ({2 * len(drawing.SCHEMA)} builds in {time.perf_counter() - start:.1f} s)", flush=True)

    print("Selftest: the Pose sliders, live", flush=True)
    try:
        kit.build(drawing, scene)
        made = {pid: o.as_pointer() for pid, o in part_objects().items()}
        for key in drawing.POSE_KEYS:
            unit = next(e[7] for e in drawing.SCHEMA if e[1] == key)
            for v in (0.37 * next(e[5] for e in drawing.SCHEMA if e[1] == key), 9.3, 0.0):
                setattr(group, key, kit.to_stored(unit, v))  # its update poses the drawing
                placed(r, kit.posed_values(scene), f"{key}={v:g} {unit}, posed live")
        r.check(made == {pid: o.as_pointer() for pid, o in part_objects().items()}, "posing rebuilt the parts")
    except Exception:
        r.crashed("the Pose sliders")

    print("Selftest: the sostenuto, played", flush=True)
    try:
        played(r, drawing, scene)
    except Exception:
        r.crashed("the sostenuto, played")

    print("Selftest: the soft pedal, played", flush=True)
    try:
        soft(r, drawing, scene)
    except Exception:
        r.crashed("the soft pedal, played")

    print("Selftest: the side bearing", flush=True)
    try:
        side_bearing(r, drawing, scene)
    except Exception:
        r.crashed("the side bearing")

    print("Selftest: Hide the case, lid, legs and floor", flush=True)
    try:
        piano_ops().camera(name=next(iter(drawing.CAMERAS)))
        for hide in (True, False):
            setattr(scene, kit.SHELL_PROP, hide)  # its update shows and hides the parts
            for o in part_objects().values():
                shell = o.get("part_system") in drawing.SHELL
                r.check(
                    o.hide_get() == (hide and shell),
                    f"hide the case, lid, legs and floor={hide}: {o.name} hidden={o.hide_get()}",
                )
            floors = [o for o in bpy.data.objects if o.get("floor")]
            r.check(len(floors) == 1, f"{len(floors)} floors, not 1")
            r.check(all(o.hide_get() == hide for o in floors), f"hide the case, lid, legs and floor={hide}: the floor")
        pivots = [o for o in bpy.data.objects if o.get("pivot") is not None]
        r.check(len(pivots) > 0 and all(o.hide_get() for o in pivots), "the pivots aren't there, or show")
    except Exception:
        r.crashed("Hide the case, lid, legs and floor")

    print("Selftest: the operators", flush=True)
    try:
        key = first_shape_key(drawing)
        setattr(group, key, defaults[key] * 1.01)
        r.check(piano_ops().rebuild() == {"FINISHED"}, "Rebuild: didn't finish")
        built_params = json.loads(scene["piano_built_params"])
        r.check(abs(built_params[key] - getattr(group, key)) < 1e-6, "Rebuild: didn't build from the parameters")
        r.check(piano_ops().reset_params() == {"FINISHED"}, "Reset: didn't finish")
        r.check(all(abs(getattr(group, k) - d) < 1e-6 for k, d in defaults.items()), "Reset: not all defaults")
        piano_ops().rebuild()
        for name in drawing.CAMERAS:
            r.check(piano_ops().camera(name=name) == {"FINISHED"}, f"View {name}: didn't finish")
            cam = scene.camera
            r.check(cam is not None and cam.name == name, f"View {name}: not the scene's camera")
            want = drawing.VIEW_PARTS.get(name, {p.id for p in PARTS})
            if not kit.is_3d(drawing, name):
                assert cam is not None and isinstance(cam.data, bpy.types.Camera)
                cut = (cam.data.clip_start - kit.SECTION_DISTANCE, cam.data.clip_end - kit.SECTION_DISTANCE)
                r.check(abs(cut[0]) < 1e-9 and 0 < cut[1] < 0.001, f"View {name}: not cut at middle C's plane ({cut})")
            shown = {pid for pid, o in part_objects().items() if not o.hide_get()}
            r.check(shown == want, f"View {name}: shows {sorted(shown ^ want)[:5]} wrongly")
        view_3d = next(n for n in drawing.CAMERAS if kit.is_3d(drawing, n))
        piano_ops().camera(name=view_3d)
        kit.build(drawing, scene)
        cam = scene.camera
        r.check(cam is not None and cam.name == view_3d, f"a rebuild in {view_3d!r} left the view")
        r.check(not any(o.hide_get() for o in part_objects().values()), f"a rebuild in {view_3d!r} hid parts")
        scene.camera = bpy.data.objects.get(next(iter(drawing.CAMERAS)))
        piano_ops().camera(name=next(iter(drawing.CAMERAS)))  # every part shown again
    except Exception:
        r.crashed("the operators")

    print("Selftest: no view renders blank, at the defaults", flush=True)
    start = time.perf_counter()
    try:
        views_shown(r, drawing, scene)
    except Exception:
        r.crashed("no view renders blank")
    print(f"  ({len(drawing.CAMERAS)} renders in {time.perf_counter() - start:.1f} s)", flush=True)
    return r.summary("headless")
