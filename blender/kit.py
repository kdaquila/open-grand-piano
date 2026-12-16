"""The toolbox for drawing the reference piano in Blender: parameters, materials, solids, cameras
and the Piano tab.

A drawing (section.py) is a module with its parameters (SCHEMA), its cameras (CAMERAS), and its
build and measurements (build, measure). This file turns those into a Blender scene, and main.py
runs it, either in the Blender window or headless.

Deliberately plain Blender: every part is a mesh whose vertices are written out here. No Geometry
Nodes of our own (Blender's Smooth by Angle only, where a recipe names it), constraints or drivers, and
modifiers only as a mesh's recipe says (bake.py), so the script alone says what each object is.

Axes: Blender's own, in metres: x across the keyboard (towards the treble), y away from the player
(towards the tail), z up. A point of the model (x mm towards the tail, y mm up, z mm across the
keyboard from middle C's plane) is at Blender (z / 1000, x / 1000, y / 1000). The section views look
at the solids from the bass side (along +x), with the keyboard on the right as in Igrec's drawing,
cut at middle C's plane (make_cameras).
"""

import json
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypedDict, cast

import bmesh
import bpy
from bpy.app.handlers import persistent
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import bake
from model.bake import surface
from model.materials import MATERIALS
from model.shapes import Mesh, Solid, mesh_cut, nested, plan_cut, rod_cut, rod_rings, side_cut

bake.install()  # the model's applied meshes, made here by Blender itself

Vec3 = tuple[float, float, float]
Colour = tuple[float, float, float, float]
# What an operator's execute() returns, as Blender declares it.
OperatorResult = set[Literal["RUNNING_MODAL", "CANCELLED", "FINISHED", "PASS_THROUGH", "INTERFACE"]]

# A schema entry: [folder, key, label, default, min, max, step, unit]; unit "mm" is a length
# (stored in metres, shown in the scene's unit, millimetres), "deg" an angle in degrees (stored as
# it's shown), "pose" one of a few numbered poses (whole numbers, stored as shown).
SchemaEntry = list[Any]


@dataclass(frozen=True)
class Section:
    """A section view: an orthographic camera framing a width (mm) of middle C's slice about a centre
    (x, y mm, the section's axes), looking from the bass side in flat colours. Its numbers are in the
    drawing's coordinates, and it hangs from an anchor (a key of model.section's anchor_offsets, or
    "floor"): make_cameras moves it up by that anchor's offset, as the parts hanging from it move."""

    x: float
    y: float
    width: float
    anchor: str


@dataclass(frozen=True)
class Look:
    """A 3D view: a perspective camera at eye looking at target, both (x, y, z) in mm (the section's
    axes, and z across the keyboard towards the treble), through a lens of this focal length (mm). Like
    a Section, it's in the drawing's coordinates and hangs from an anchor, eye and target moving together."""

    eye: tuple[float, float, float]
    target: tuple[float, float, float]
    lens: float
    anchor: str


# The cameras: name -> a section view or a 3D one, in the Piano tab's order.
Cameras = dict[str, Section | Look]
# A view that shows only some parts: camera name -> the part numbers it shows (the other views show all).
ViewParts = dict[str, set[str]]


class Report(TypedDict):
    """What a build measured: [label, value, unit] rows, and how many parts are cited (sourced)
    and designed."""

    derived: list[list[Any]]
    sourced: int
    designed: int
    parts: int


class Params:
    """The parameters in model units (millimetres), by name: P.keyBed, P.strings ..."""

    def __init__(self, values: dict[str, float]) -> None:
        self._values = values

    def __getattr__(self, name: str) -> float:
        try:
            return self.__dict__["_values"][name]  # type: ignore[no-any-return]
        except KeyError:
            raise AttributeError(name) from None

    def as_dict(self) -> dict[str, float]:
        return dict(self.__dict__["_values"])


class Drawing(Protocol):
    """What a drawing module (section.py) provides."""

    NAME: str
    TITLE: str
    SCHEMA: list[SchemaEntry]
    CAMERAS: Cameras
    VIEW_PARTS: ViewParts
    POSE_KEYS: set[str]  # the sliders that only pose the drawing: they call pose(), with no rebuild
    SHELL: set[str]  # the systems (by label) that "Hide the case, lid, legs and floor" hides
    # The pose's memory: what the order the Pose sliders moved in leaves (key, label), shown under them
    # as yes or no; remember() works it out, and nothing else sets it.
    STATE: list[tuple[str, str]]

    def build(self, P: Params, root: bpy.types.Collection) -> None: ...

    def pose(self, values: dict[str, float]) -> None: ...

    def remember(self, before: dict[str, float] | None, now: dict[str, float]) -> dict[str, float]: ...

    def measure(self, P: Params) -> Report: ...


# ---------- Coordinates ----------

MM = 0.001  # metres in a millimetre


def at3(x: float, y: float, z: float) -> Vec3:
    """A point in 3D (mm: the section's x and y, and z across the keyboard) in Blender's axes (metres)."""
    return (z * MM, x * MM, y * MM)


def at(x: float, y: float) -> Vec3:
    """A point in middle C's plane (mm) in Blender's axes (metres)."""
    return at3(x, y, 0.0)


# ---------- Parameters ----------


def to_stored(unit: str, v: float) -> float:
    """A value as the panel shows it (mm), as Blender stores it (metres)."""
    return v * MM if unit == "mm" else v


def to_shown(unit: str, v: float) -> float:
    """A stored value as the panel shows it."""
    return v / MM if unit == "mm" else v


def defaults(schema: list[SchemaEntry]) -> dict[str, float]:
    """Each parameter's default, as Blender stores it."""
    return {e[1]: to_stored(e[7], e[3]) for e in schema}


def prop_name(drawing: Drawing) -> str:
    """The Scene property holding the drawing's parameters."""
    return f"piano_{drawing.NAME}"


def read_params(drawing: Drawing, scene: bpy.types.Scene) -> Params:
    """The scene's parameters, in model units (mm).

    Blender keeps float properties in single precision, so values are rounded as they're read, to
    a thousandth of a millimetre: the panel and the build then see the same numbers.
    """
    group = getattr(scene, prop_name(drawing))
    return Params({e[1]: round(to_shown(e[7], getattr(group, e[1])), 3) for e in drawing.SCHEMA})


# ---------- Materials ----------
# One plain material per drawing material (model/materials.py), rebuilt on every build so the
# script stays their only source. The drawing is flat, so only the colour matters.


def srgb(hex_colour: int) -> Colour:
    """An sRGB hex colour as linear RGBA."""

    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (lin((hex_colour >> 16) & 255), lin((hex_colour >> 8) & 255), lin(hex_colour & 255), 1.0)


FLOOR_COLOUR = 0x8C8984
BACKGROUND = 0xF6F5F2


def material(name: str, hex_colour: int) -> bpy.types.Material:
    """A material of one flat colour (in the Solid view, Workbench renders and EEVEE alike)."""
    old = bpy.data.materials.get(name)
    if old is not None:
        bpy.data.materials.remove(old)
    m = bpy.data.materials.new(name)
    colour = srgb(hex_colour)
    cast(Any, m).diffuse_color = colour  # the Solid view's and Workbench's colour (an array in the stubs)
    m.roughness = 0.8
    m.use_nodes = True
    nt = m.node_tree
    assert nt is not None
    bsdf = nt.nodes.get("Principled BSDF")
    assert bsdf is not None
    cast(Any, bsdf.inputs["Base Color"]).default_value = colour
    cast(Any, bsdf.inputs["Roughness"]).default_value = 0.8
    return m


def make_materials() -> dict[str, bpy.types.Material]:
    """Every drawing material, by name, plus the floor."""
    mats = {name: material(name, colour) for name, (colour, _) in MATERIALS.items()}
    mats["floor"] = material("floor", FLOOR_COLOUR)
    return mats


# ---------- Parts ----------


def solid_object(
    name: str,
    solids: Sequence[Solid],
    mats: dict[str, bpy.types.Material],
    collection: bpy.types.Collection,
    cap: float | None = None,
) -> bpy.types.Object:
    """Writes out a part's solids (prisms, model/shapes.py) as one object, its origin in the middle of
    its bounding box, its faces facing out. With cap (z, mm), each solid that crosses that plane gets a
    face there too, inside it: the section views, clipped just beyond it, see it as the part's cut
    (sealed inside the solid, it never shows in 3D). A mesh with a recipe is a child object of its own
    (cage_child), its cage with its modifiers, as one object can't subdivide one solid alone; its cut,
    from its applied mesh, is the part's object's."""
    verts: list[Vec3] = []
    faces: list[list[int]] = []
    slots: list[str] = []
    indices: list[int] = []
    for sol in solids:
        block_verts, block_faces = solid_block(sol, cap)
        base = len(verts)
        verts.extend(block_verts)
        new = [[base + i for i in f] for f in block_faces]
        faces.extend(new)
        if sol.m not in slots:
            slots.append(sol.m)
        indices.extend([slots.index(sol.m)] * len(new))
    cages = [sol.mesh for sol in solids if sol.mesh is not None and sol.mesh.recipe]
    pts = verts or [at3(*v) for c in cages for v in c.verts]
    lo = Vector(tuple(min(v[k] for v in pts) for k in range(3)))
    hi = Vector(tuple(max(v[k] for v in pts) for k in range(3)))
    centre = (lo + hi) / 2
    me = bpy.data.meshes.new(name)
    me.from_pydata([(v[0] - centre.x, v[1] - centre.y, v[2] - centre.z) for v in verts], [], faces)
    for slot in slots:
        me.materials.append(mats[slot])
    # Before validate(), which may drop broken faces and so change which face is which.
    for poly, index in zip(me.polygons, indices, strict=True):
        poly.material_index = index
    if me.validate(clean_customdata=False):
        REPAIRED.append(name)
        print(f"Warning: the {name} mesh was broken (repeated or degenerate faces) and Blender repaired it")
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    obj.location = centre
    for k, cage in enumerate(cages):
        cage_child(obj, cage, f"{name} · cage {k + 1}", mats[cage.m], collection, (centre.x, centre.y, centre.z))
    return obj


def cage_child(
    parent: bpy.types.Object,
    cage: Mesh,
    name: str,
    mat: bpy.types.Material,
    collection: bpy.types.Collection,
    origin: Vec3,
) -> bpy.types.Object:
    """A mesh's cage as an object with its recipe's modifiers (bake.py), live in the viewport, fixed to its
    part's object (whose origin is at origin, Blender's metres)."""

    def place(v: Vec3) -> Vec3:
        p = at3(*v)
        return (p[0] - origin[0], p[1] - origin[1], p[2] - origin[2])

    obj = bake.cage_object(cage, name, place, MM)
    me = obj.data
    assert isinstance(me, bpy.types.Mesh)
    me.materials.append(mat)
    collection.objects.link(obj)
    obj.parent = parent  # its vertices are about the parent's origin, so it sits where it's drawn
    return obj


def solid_block(sol: Solid, cap: float | None = None) -> tuple[list[Vec3], list[list[int]]]:
    """A solid's vertices (Blender's metres) and faces, its own indices from 0: a prism's or rod's two
    ends and sides; a mesh's vertices and faces as the model gives them, in order (none for a mesh with a
    recipe, drawn as an object of its own: cage_child). With cap (z, mm), its cut there too (cap_faces),
    after them."""
    verts: list[Vec3] = []
    if sol.mesh is not None:  # a mesh, as given, nothing added but its cut
        faces: list[list[int]] = []
        if not sol.mesh.recipe:
            verts.extend(at3(*v) for v in sol.mesh.verts)
            faces = [list(f) for f in sol.mesh.faces]
        if cap is not None:
            faces += cap_faces(sol, cap, verts)
        return verts, faces
    n = len(sol.loop)
    if sol.plane == "xy":  # an outline in the section, swept across the keyboard
        verts.extend(at3(x, y, sol.lo) for x, y in sol.loop)
        verts.extend(at3(x, y, sol.hi) for x, y in sol.loop)
    elif sol.plane == "zy":  # an outline drawn from the side, swept front to back
        verts.extend(at3(sol.lo, y, z) for z, y in sol.loop)
        verts.extend(at3(sol.hi, y, z) for z, y in sol.loop)
    elif sol.plane == "rod":  # a rod in 3D, its cross-section round each end
        ring_a, ring_b = rod_rings(sol)
        verts.extend(at3(x, y, z) for x, y, z in ring_a)
        verts.extend(at3(x, y, z) for x, y, z in ring_b)
    else:  # an outline in plan, swept up
        verts.extend(at3(x, sol.lo, z) for x, z in sol.loop)
        verts.extend(at3(x, sol.hi, z) for x, z in sol.loop)
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    if cap is not None:
        faces += cap_faces(sol, cap, verts)
    return verts, faces


def cap_faces(sol: Solid, z: float, verts: list[Vec3]) -> list[list[int]]:
    """A solid's cut by the plane at z (mm), as faces whose vertices are added to verts: none if the
    solid doesn't cross it."""
    out: list[list[int]] = []
    if sol.mesh is not None:
        # The applied mesh's cut, outlines perhaps with holes, as triangles (Blender's own tessellation), each
        # outline with its holes on its own: given loops side by side, the tessellation fills between them.
        # It also joins points in a line (the collar's seat either side of the agraffe's shank) with
        # triangles of no area; those are left out, by the mesh checks' measure (1e-6 mm²).
        applied = surface(sol.mesh)
        for group in nested(mesh_cut(applied, z)) if applied is not None else []:
            base = len(verts)
            pts = [p for loop in group for p in loop]
            verts.extend(at3(x, y, z) for x, y in pts)
            for a, b, c in tessellate_polygon([[at3(x, y, z) for x, y in loop] for loop in group]):
                (ax, ay), (bx, by), (cx, cy) = pts[a], pts[b], pts[c]
                if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2 >= 1e-6:  # mm²
                    out.append([base + a, base + b, base + c])
    elif sol.plane == "xy":
        if sol.lo < z < sol.hi:
            out.append(list(range(len(verts), len(verts) + len(sol.loop))))
            verts.extend(at3(x, y, z) for x, y in sol.loop)
    elif sol.plane == "rod":
        cut = rod_cut(sol, 2, z)
        if cut:
            out.append(list(range(len(verts), len(verts) + len(cut))))
            verts.extend(at3(x, y, z) for x, y in cut)
    elif sol.plane == "zy":
        for y0, y1 in side_cut(sol.loop, z):
            out.append(list(range(len(verts), len(verts) + 4)))
            verts.extend(at3(x, y, z) for x, y in ((sol.lo, y0), (sol.hi, y0), (sol.hi, y1), (sol.lo, y1)))
    else:
        for x0, x1 in plan_cut(sol.loop, z):
            out.append(list(range(len(verts), len(verts) + 4)))
            verts.extend(at3(x, y, z) for x, y in ((x0, sol.lo), (x1, sol.lo), (x1, sol.hi), (x0, sol.hi)))
    return out


CAP_STEP = 0.0005  # mm between one part's cut and the next's (solid_object), all just past z = 0


def cap_at(i: int, count: int) -> float:
    """Where the i-th of count parts (in drawing order; -1 the floor, behind them all) is cut: each part's
    cut a little nearer than the one before it, so where two meet (a pin in its rail) the later one shows."""
    return (count - i) * CAP_STEP


# The parts of the last build whose meshes Blender had to repair: a bug in their shape.
REPAIRED: list[str] = []


# ---------- The scene: units, the floor, the background, cameras, the renderer ----------


def setup_scene(scene: bpy.types.Scene) -> None:
    """Millimetres in the UI, colours as given (no tone mapping), a light background, and
    Workbench's flat shading for renders."""
    scene.unit_settings.system = "METRIC"
    # Its choices depend on the unit system, so the stubs can't list them.
    cast(Any, scene.unit_settings).length_unit = "MILLIMETERS"
    scene.unit_settings.scale_length = 1.0
    # The choices are the colour management config's, known only at runtime (the stubs list only NONE).
    cast(Any, view_settings_of(scene)).view_transform = "Standard"
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    background = srgb(BACKGROUND)
    world.color = background[:3]  # Workbench's background
    world.use_nodes = True
    nt = world.node_tree
    assert nt is not None
    bg = nt.nodes.get("Background")
    if bg is not None:  # EEVEE's light: an even white all round, so colours read as given
        cast(Any, bg.inputs["Color"]).default_value = background
        cast(Any, bg.inputs["Strength"]).default_value = 1.0
    use_workbench(scene)


def use_workbench(scene: bpy.types.Scene, three_d: bool = False) -> None:
    """Renders with Workbench, in the materials' own colours: flat, or lit by the studio light for a
    3D view (three_d)."""
    # The engine enum lists what's registered at runtime; the stubs only know EEVEE.
    cast(Any, scene.render).engine = "BLENDER_WORKBENCH"
    shading = display_shading_of(scene)
    shading.light = "STUDIO" if three_d else "FLAT"
    shading.color_type = "MATERIAL"


def aim_render(drawing: "Drawing", scene: bpy.types.Scene, camera: bpy.types.Object) -> None:
    """Renders through a view's camera, showing only what that view shows (view_hides)."""
    scene.camera = camera
    hide_shell = bool(getattr(scene, SHELL_PROP))
    for obj in scene.objects:
        obj.hide_render = view_hides(drawing, camera.name, obj, hide_shell)


def view_settings_of(scene: bpy.types.Scene) -> bpy.types.ColorManagedViewSettings:
    """The scene's colour management (always there)."""
    settings = scene.view_settings
    assert settings is not None
    return settings


def display_shading_of(scene: bpy.types.Scene) -> bpy.types.View3DShading:
    """The shading Workbench renders with (always there)."""
    display = scene.display
    assert display is not None and display.shading is not None
    return display.shading


def look_from_bass_side(obj: bpy.types.Object, centre: Vec3, distance: float) -> None:
    """Puts a camera (or anything) on the bass side of a point, looking along +x at it."""
    obj.location = Vector(centre) - Vector((distance, 0.0, 0.0))
    obj.rotation_euler = Vector((1.0, 0.0, 0.0)).to_track_quat("-Z", "Y").to_euler()


SECTION_DISTANCE = 3.0  # m: a section camera's distance on the bass side of middle C's plane


def make_cameras(
    cameras: Cameras, collection: bpy.types.Collection, cut: tuple[float, float], moved: dict[str, float]
) -> None:
    """The named cameras: perspective ones at the solids, and orthographic ones for the section, each
    framing a width of it about a centre, looking from the bass side at the thin slab the cut gives
    (z from, z to, mm), everything either side clipped away: what's left is the parts' cuts at middle
    C's plane (solid_object's caps). Each moves up by its anchor's offset (moved, mm), so it frames
    its subject wherever the anchors put it."""
    for name, view in cameras.items():
        dy = moved[view.anchor]
        data = bpy.data.cameras.new(name)
        data.clip_start = 0.01
        data.clip_end = 20.0
        cam = bpy.data.objects.new(name, data)
        collection.objects.link(cam)
        cam.hide_viewport = True  # its frame would clutter the drawing; looking through it still works
        if isinstance(view, Look):
            data.type = "PERSP"
            data.lens = view.lens
            (ex, ey, ez), (tx, ty, tz) = view.eye, view.target
            cam.location = Vector(at3(ex, ey + dy, ez))
            direction = Vector(at3(tx, ty + dy, tz)) - cam.location
            cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()  # its view along -Z, its up Y
        else:
            data.type = "ORTHO"
            data.ortho_scale = view.width * MM
            data.clip_start = SECTION_DISTANCE + cut[0] * MM
            data.clip_end = SECTION_DISTANCE + cut[1] * MM
            look_from_bass_side(cam, at(view.x, view.y + dy), SECTION_DISTANCE)


def is_3d(drawing: Drawing, view: str) -> bool:
    """Whether a view looks at the solids (a Look) rather than the flat section."""
    return isinstance(drawing.CAMERAS.get(view), Look)


def view_hides(drawing: Drawing, view: str, obj: bpy.types.Object, hide_shell: bool = False) -> bool:
    """Whether a view hides an object: in a limited view (VIEW_PARTS) every part it doesn't list, the
    shell's parts (Drawing.SHELL) and the floor if hide_shell, and always the pivots the parts turn on.
    (A section view's camera cuts the parts at middle C's plane: those that don't reach it aren't seen.)"""
    if obj.get("pivot") is not None:
        return True
    if hide_shell and (obj.get("part_system") in drawing.SHELL or obj.get("floor")):
        return True
    pid = obj.get("part_id", obj.get("cage_of"))  # a mesh's cage (cage_child) goes with its part
    if pid is None:
        return False
    shown = drawing.VIEW_PARTS.get(view)
    return shown is not None and str(pid) not in shown


# ---------- Building and rebuilding ----------

ROOT = "Piano"


def clear() -> None:
    """Removes the drawing (everything under the Piano collection) and its data."""
    root = bpy.data.collections.get(ROOT)
    if root is None:
        return

    def walk(c: bpy.types.Collection) -> None:
        for child in list(c.children):
            walk(child)
            bpy.data.collections.remove(child)
        for o in list(c.objects):
            data = o.data
            bpy.data.objects.remove(o)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)

    walk(root)


def build(drawing: Drawing, scene: bpy.types.Scene) -> Report:
    """Builds the drawing from the scene's parameters, replacing what was there. Returns what it
    measured. The view (the scene's camera) is kept: the new camera of the same name takes its place."""
    view = scene.camera.name if scene.camera is not None else None
    clear()
    REPAIRED.clear()
    bake.forget()
    root = bpy.data.collections.get(ROOT)
    if root is None:
        root = bpy.data.collections.new(ROOT)
        scene.collection.children.link(root)
    P = read_params(drawing, scene)
    drawing.build(P, root)
    report = drawing.measure(P)
    scene["piano_report"] = json.dumps(report)
    # The parameters this build used: a saved file's parts match these, even if the panel's
    # values were changed afterwards without a rebuild.
    group = getattr(scene, prop_name(drawing))
    scene["piano_built_params"] = json.dumps({e[1]: getattr(group, e[1]) for e in drawing.SCHEMA})
    scene["piano_drawing"] = drawing.NAME
    scene.camera = bpy.data.objects.get(view if view in drawing.CAMERAS else next(iter(drawing.CAMERAS)))
    pose(drawing, scene)
    apply_view(drawing, scene)
    return report


POSED = "piano_posed"  # the values the drawing was last posed to, with its memory (JSON)


def pose(drawing: Drawing, scene: bpy.types.Scene) -> None:
    """Poses the built drawing to the Pose sliders, with the parameters it was built with (not any
    slider moved since, which the next rebuild takes up), and the memory the sliders' moves leave
    (drawing.remember, from the values it was last posed to): kept in the scene, so undo takes it back
    with the sliders."""
    raw = scene.get("piano_built_params")
    if not isinstance(raw, str):
        return  # not built yet
    built = json.loads(raw)
    units = {e[1]: e[7] for e in drawing.SCHEMA}
    values = {k: round(to_shown(units[k], v), 3) for k, v in built.items() if k in units}
    now = read_params(drawing, scene).as_dict()
    values |= {k: now[k] for k in drawing.POSE_KEYS}
    last = scene.get(POSED)
    values |= drawing.remember(json.loads(last) if isinstance(last, str) else None, values)
    scene[POSED] = json.dumps(values)
    drawing.pose(values)


def posed_values(scene: bpy.types.Scene) -> dict[str, float]:
    """The values the drawing was last posed to, with its memory."""
    raw = scene.get(POSED)
    return json.loads(raw) if isinstance(raw, str) else {}


def apply_view(drawing: Drawing, scene: bpy.types.Scene) -> None:
    """Shows and hides the parts for the scene's camera (its view) and the hide switch (SHELL_PROP)."""
    if scene.camera is None or scene.camera.name not in drawing.CAMERAS:
        return
    shell = bool(getattr(scene, SHELL_PROP, False))
    for obj in scene.objects:
        obj.hide_set(view_hides(drawing, scene.camera.name, obj, shell))


SHELL_PROP = "piano_hide_shell"  # the Scene's "Hide the case, lid, legs and floor" switch
GEOMETRY_WAIT = 0.25  # s: how often the timer looks for moved sliders, and how long they must rest


def geometry_moved(drawing: Drawing, scene: bpy.types.Scene) -> dict[str, float] | None:
    """The sliders that change the drawing's shapes (not the Pose ones), if any differ from the
    build's."""
    raw = scene.get("piano_built_params")
    group = getattr(scene, prop_name(drawing), None)
    if not isinstance(raw, str) or group is None or scene.get("piano_drawing") != drawing.NAME:
        return None
    built = json.loads(raw)
    now = {e[1]: getattr(group, e[1]) for e in drawing.SCHEMA if e[1] not in drawing.POSE_KEYS}
    return now if any(abs(v - built.get(k, v + 1.0)) > 1e-9 for k, v in now.items()) else None


# "undo" or "redo" when that's what last changed the scene, and a shape slider hasn't moved since.
STEPPED: list[str | None] = [None]


def in_window(op: Callable[[], object]) -> None:
    """Runs an operator from a timer, in the first window's context (undo needs one)."""
    wm = bpy.context.window_manager
    if wm is not None and wm.windows:
        with bpy.context.temp_override(window=wm.windows[0]):
            op()


def start_auto_rebuild(drawing: Drawing) -> None:
    """Rebuilds the drawing by itself when a shape slider has moved and come to rest for a moment
    (so a drag isn't held up by a rebuild at every step); Reset is taken up the same way.

    Each such rebuild is an undo step of its own, after the slider's: Blender's undo must know of every
    change to the scene. So Ctrl+Z from a rebuild lands on the slider's step, its new value with the
    old drawing; rather than rebuild there (losing the redo), it goes on back to where the sliders and
    the drawing agree. Redo likewise goes on forward, to the rebuild."""
    last: list[dict[str, float] | None] = [None]
    failed: list[dict[str, float] | None] = [None]  # values whose build failed: not tried again
    stepped = STEPPED

    @persistent  # type: ignore[untyped-decorator]  # (untyped in the stubs) kept through file loads
    def after_undo(*_: object) -> None:
        stepped[0] = "undo"

    @persistent  # type: ignore[untyped-decorator]
    def after_redo(*_: object) -> None:
        stepped[0] = "redo"

    def tick() -> float:
        scene = bpy.context.scene
        now = geometry_moved(drawing, scene) if scene is not None else None
        if scene is None or now is None:
            stepped[0] = last[0] = None
            return GEOMETRY_WAIT
        if stepped[0] in ("undo", "redo"):
            try:
                in_window(bpy.ops.ed.undo if stepped[0] == "undo" else bpy.ops.ed.redo)
                return GEOMETRY_WAIT
            except RuntimeError:  # the history's end: no consistent state that way, so rebuild here
                stepped[0] = None
        if now == last[0] and now != failed[0]:
            try:
                build(drawing, scene)
                in_window(lambda: bpy.ops.ed.undo_push(message="Rebuild (by itself)"))
                now = None
            except Exception:  # the timer must survive a failed build; the error is shown once
                traceback.print_exc()
                failed[0] = now
        last[0] = now
        return GEOMETRY_WAIT

    bpy.app.handlers.undo_post.append(after_undo)
    bpy.app.handlers.redo_post.append(after_redo)
    bpy.app.timers.register(tick, first_interval=GEOMETRY_WAIT, persistent=True)


def stored_report(scene: bpy.types.Scene) -> Report | None:
    """The report of the scene's last build, if there was one."""
    raw = scene.get("piano_report")
    return json.loads(raw) if isinstance(raw, str) else None


def report_text(report: Report) -> str:
    """The report as text, for the terminal."""
    lines = [
        f"Parts with a cited source: {report['sourced']} of {report['parts']}; designed: {report.get('designed', 0)}",
        "Measured:",
    ]
    for label, v, unit in report["derived"]:
        lines.append(f"  {label}: {v:.1f} {unit}")
    return "\n".join(lines)


# ---------- The Piano tab ----------


def scene_of(context: bpy.types.Context) -> bpy.types.Scene:
    """The context's scene (always there for the Piano tab's panels and operators)."""
    scene = context.scene
    assert scene is not None
    return scene


def layout_of(panel: bpy.types.Panel) -> bpy.types.UILayout:
    """A panel's layout (always there while it draws)."""
    layout = panel.layout
    assert layout is not None
    return layout


# A part's facts, as custom properties on its object: (property, label).
PART_FACTS = [
    ("part_id", "Number"),
    ("part_name", "Name"),
    ("part_aka", "Also called"),
    ("part_system", "System"),
    ("part_anchor", "Hangs from"),
    ("part_src", "Source"),
    ("part_note", "Note"),
    ("part_desc", "What it does"),
]


def wrap(text: str, width: int) -> list[str]:
    """Text cut into lines of at most `width` characters, at spaces (a panel label doesn't wrap)."""
    lines: list[str] = []
    line = ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
    if line:
        lines.append(line)
    return lines


def make_classes(drawing: Drawing) -> list[type]:
    """The property group, operators and panels for one drawing."""
    schema = drawing.SCHEMA
    stored_defaults = defaults(schema)

    def posed(_self: Any, context: bpy.types.Context) -> None:
        pose(drawing, scene_of(context))

    def moved(_self: Any, _context: bpy.types.Context) -> None:
        STEPPED[0] = None  # a slider moved by hand: not a step of undo's for the timer to carry on

    def prop(entry: SchemaEntry) -> Any:
        _folder, key, label, _d, lo, hi, _step, unit = entry
        assert unit in ("mm", "deg", "pose"), f"{key}: no unit {unit!r}"
        update = posed if key in drawing.POSE_KEYS else moved
        if unit == "deg":
            # Kept in degrees, not as Blender's radians-backed angle, so the model reads it as it's shown.
            return bpy.props.FloatProperty(
                name=f"{label} (°)", default=stored_defaults[key], min=lo, max=hi, step=1, precision=2, update=update
            )
        if unit == "pose":
            # Whole steps (Blender's step is in hundredths), shown without decimals.
            return bpy.props.FloatProperty(
                name=label, default=stored_defaults[key], min=lo, max=hi, step=100, precision=0, update=update
            )
        # With units, precision counts significant digits: 4 shows 651.6 mm.
        return bpy.props.FloatProperty(
            name=label, default=stored_defaults[key], min=lo * MM, max=hi * MM, step=1, precision=4,
            subtype="DISTANCE", unit="LENGTH", update=update,
        )  # fmt: skip

    params_cls = type(
        f"PIANO_PG_{drawing.NAME}", (bpy.types.PropertyGroup,), {"__annotations__": {e[1]: prop(e) for e in schema}}
    )

    class PIANO_OT_rebuild(bpy.types.Operator):
        """Rebuild the drawing from the parameters (replaces any hand edits to its parts)"""

        bl_idname = "piano.rebuild"
        bl_label = "Rebuild"
        bl_options = {"REGISTER", "UNDO"}

        def execute(self, context: bpy.types.Context) -> OperatorResult:
            build(drawing, scene_of(context))
            return {"FINISHED"}

    class PIANO_OT_reset(bpy.types.Operator):
        """Set every parameter back to its default (then Rebuild to see it)"""

        bl_idname = "piano.reset_params"
        bl_label = "Reset parameters"
        bl_options = {"REGISTER", "UNDO"}

        def execute(self, context: bpy.types.Context) -> OperatorResult:
            group = getattr(scene_of(context), prop_name(drawing))
            for key, v in stored_defaults.items():
                setattr(group, key, v)
            return {"FINISHED"}

    def camera_execute(self: Any, context: bpy.types.Context) -> OperatorResult:
        cam = bpy.data.objects.get(self.name)
        if cam is None:
            return {"CANCELLED"}
        scene_of(context).camera = cam
        # A section view shows the flat parts, a 3D view the solids; a limited view only its parts.
        apply_view(drawing, scene_of(context))
        screen = context.screen
        for area in screen.areas if screen else []:
            space = area.spaces.active
            if isinstance(space, bpy.types.SpaceView3D) and space.region_3d is not None:
                space.region_3d.view_perspective = "CAMERA"
                space.shading.light = "STUDIO" if is_3d(drawing, self.name) else "FLAT"
        return {"FINISHED"}

    # Built with type(), like the property group: Blender reads properties from __annotations__.
    camera_cls = type(
        "PIANO_OT_camera",
        (bpy.types.Operator,),
        {
            "__doc__": "Look through one of the named views",
            "__annotations__": {"name": bpy.props.StringProperty()},
            "bl_idname": "piano.camera",
            "bl_label": "View",
            "execute": camera_execute,
        },
    )

    class PianoPanel(bpy.types.Panel):
        # A base for the tab's panels (not registered itself): the sidebar's Piano tab.
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Piano"

    class PIANO_PT_main(PianoPanel):
        bl_label = drawing.TITLE
        bl_idname = "PIANO_PT_main"

        def draw(self, context: bpy.types.Context) -> None:
            layout = layout_of(self)
            col = layout.column(align=True)
            col.scale_y = 1.3
            col.operator("piano.rebuild", icon="FILE_REFRESH")
            layout.operator("piano.reset_params", icon="LOOP_BACK")
            r = stored_report(scene_of(context))
            if r is not None:
                layout.label(text=f"Parts with a cited source: {r['sourced']} of {r['parts']}", icon="BOOKMARKS")
                layout.label(text=f"Parts designed: {r.get('designed', 0)}", icon="TOOL_SETTINGS")

    class PIANO_PT_part(PianoPanel):
        bl_label = "Selected part"
        bl_idname = "PIANO_PT_part"
        bl_parent_id = "PIANO_PT_main"

        def draw(self, context: bpy.types.Context) -> None:
            layout = layout_of(self)
            obj = context.active_object
            pid = None if obj is None else obj.get("part_id")
            if obj is None or pid is None:
                layout.label(text="Click a part to see what it is")
                return
            col = layout.column(align=True)
            for key, label in PART_FACTS:
                value = str(pid if key == "part_id" else obj.get(key, ""))
                if not value:
                    continue
                lines = wrap(value, 26)
                row = col.split(factor=0.32)
                row.label(text=label)
                row.label(text=lines[0])
                for more in lines[1:]:
                    row = col.split(factor=0.32)
                    row.label(text="")
                    row.label(text=more)

    class PIANO_PT_views(PianoPanel):
        bl_label = "Views"
        bl_idname = "PIANO_PT_views"
        bl_parent_id = "PIANO_PT_main"

        def draw(self, context: bpy.types.Context) -> None:
            layout = layout_of(self)
            layout.prop(scene_of(context), SHELL_PROP, icon="HIDE_ON")
            grid = layout.grid_flow(columns=2, align=True)
            for name in drawing.CAMERAS:
                op = grid.operator("piano.camera", text=name)
                cast(Any, op).name = name  # the operator's own property

    class PIANO_PT_measured(PianoPanel):
        bl_label = "Measured (no sliders)"
        bl_idname = "PIANO_PT_measured"
        bl_parent_id = "PIANO_PT_main"
        bl_options = {"DEFAULT_CLOSED"}

        def draw(self, context: bpy.types.Context) -> None:
            r = stored_report(scene_of(context))
            if not r:
                layout_of(self).label(text="Rebuild to measure")
                return
            col = layout_of(self).column(align=True)
            for label, v, unit in r["derived"]:
                row = col.split(factor=0.7)
                row.label(text=label)
                row.label(text=f"{v:.1f} {unit}")

    def folder_drawer(keys: list[str]) -> Callable[[Any, bpy.types.Context], None]:
        def draw(self: Any, context: bpy.types.Context) -> None:
            group = getattr(scene_of(context), prop_name(drawing))
            layout = layout_of(self)
            layout.use_property_split = True
            layout.use_property_decorate = False
            col = layout.column(align=True)
            for k in keys:
                if k in drawing.POSE_KEYS:
                    # A pose slider as a bar the panel's full width, its label inside: a drag maps
                    # across the bar, in small steps (a number field's drag runs a range this short
                    # from end to end in a few dozen pixels).
                    row = col.row()
                    row.use_property_split = False
                    row.prop(group, k, slider=True)
                else:
                    col.prop(group, k)
            if any(k in drawing.POSE_KEYS for k in keys):
                # The pose's memory, which only the sliders' moves set: read only.
                posed = posed_values(scene_of(context))
                for k, label in drawing.STATE:
                    col.label(text=f"{label}: {'yes' if posed.get(k, 0.0) >= 0.5 else 'no'}")

        return draw

    folders = list(dict.fromkeys(e[0] for e in schema))
    folder_panels = [
        type(
            f"PIANO_PT_params_{i}",
            (PianoPanel,),
            {
                "bl_label": folder,
                "bl_idname": f"PIANO_PT_params_{i}",
                "bl_parent_id": "PIANO_PT_main",
                "draw": folder_drawer([e[1] for e in schema if e[0] == folder]),
            },
        )
        for i, folder in enumerate(folders)
    ]
    return [
        params_cls, PIANO_OT_rebuild, PIANO_OT_reset, camera_cls,
        PIANO_PT_main, *folder_panels, PIANO_PT_part, PIANO_PT_views, PIANO_PT_measured,
    ]  # fmt: skip


def register(drawing: Drawing) -> list[type]:
    """Registers the drawing's Piano tab and its Scene property. Returns the registered classes."""
    classes = make_classes(drawing)
    for c in classes:
        bpy.utils.register_class(c)
    setattr(bpy.types.Scene, prop_name(drawing), bpy.props.PointerProperty(type=classes[0]))
    setattr(
        bpy.types.Scene,
        SHELL_PROP,
        bpy.props.BoolProperty(
            name="Hide the case, lid, legs and floor",
            description="Hide the case, the lid and the floor, in every view, to see the action and strings inside",
            update=lambda _self, context: apply_view(drawing, scene_of(context)),
        ),
    )
    start_auto_rebuild(drawing)
    return classes
