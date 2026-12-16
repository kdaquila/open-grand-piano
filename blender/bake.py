"""The bake's Blender side (model/bake.py): a cage (shapes.Mesh) as Blender's mesh with its edge data,
landmarks and modifiers, exactly as its recipe says, and the applied mesh read back from what Blender
evaluates. kit.py draws a cage with these; the gate's bake runs this file headless:

    blender --background --factory-startup --python bake.py -- <job.json> <cache folder>

which applies each cage in the job and writes its applied mesh to <cache folder>/<key>.json.

- Edge data: bevel weights as the edge attribute "bevel_weight_edge", creases as "crease_edge", the
  names Blender 5.3's Bevel (limited by weight) and Subdivision Surface read by default.
- Landmarks: each a point attribute of two floats, "landmark <name>", holding the k-th of its n vertices'
  place round a circle, (cos, sin) of 2 pi k / n, and (0, 0) elsewhere. Subdivision keeps a cage vertex's
  value as it is, and mixes its new vertices' values from the old: a mix of two or more vertices falls
  inside the circle, so the vertices still on it (within PURE) are the landmark's, k read back from their
  angle. Bevel mixes the vertices it makes from the faces round them, so a landmark's vertex on an edge it
  rounds is lost: the bake fails, naming it. (Checked in Blender 5.3.0 headless, 2026-12-16.)
- The applied mesh: Blender's own triangles (its loop triangles, as it draws them), in the model's mm.
  The cage is moved to its middle first, as Blender keeps positions in 32-bit floats.
"""

import json
import math
import os
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any

import bpy

if __name__ == "__main__":  # run by the gate's bake: the repository, for the model package
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from model import bake as model_bake
from model.shapes import Bevel, Mesh, SmoothByAngle, Subdivision, Vec3

# Blender's Smooth by Angle: the node group Shade Auto Smooth adds, appended from the essentials asset file
# that ships with Blender (checked in 5.3.0 headless, 2026-12-16), and its angle input's name.
SMOOTH_BY_ANGLE = "Smooth by Angle"
ESSENTIALS = ("assets", "nodes", "geometry_nodes_essentials.blend")
PURE = 2e-6  # how near the circle a landmark's vertex stays (its 32-bit floats' rounding, well inside a mix's)
Place = Callable[[Vec3], Vec3]


def mesh_data(mesh: Mesh, name: str, place: Place) -> bpy.types.Mesh:
    """The cage as Blender's mesh, each vertex moved by place: its faces, edge data and landmarks."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([place(v) for v in mesh.verts], [], [list(f) for f in mesh.faces])
    edges: dict[tuple[int, int], int] = {}
    for e in me.edges:
        ends: Any = e.vertices  # two ints; the stubs' bpy_prop_array declares no indexing or iteration
        a, b = int(ends[0]), int(ends[1])
        edges[(min(a, b), max(a, b))] = e.index
    for attr, weights in (("bevel_weight_edge", mesh.bevels), ("crease_edge", mesh.creases)):
        if not weights:
            continue
        # A float attribute (FloatAttribute), whose data the stubs' Attribute doesn't declare.
        layer: Any = me.attributes.new(attr, "FLOAT", "EDGE")
        values = [0.0] * len(me.edges)
        for a, b, w in weights:
            k = edges.get((min(a, b), max(a, b)))
            if k is None:
                raise ValueError(f"{name}: {attr} on {a}-{b}, which isn't an edge of the cage")
            values[k] = w
        layer.data.foreach_set("value", values)
    for lm, idx in mesh.landmarks:
        if len(set(idx)) != len(idx):
            raise ValueError(f"{name}: landmark {lm!r} repeats a vertex")
        marks: Any = me.attributes.new(model_bake.LANDMARK + lm, "FLOAT2", "POINT")  # a Float2Attribute
        flat = [0.0] * (2 * len(mesh.verts))
        for k, i in enumerate(idx):
            angle = 2 * math.pi * k / len(idx)
            flat[2 * i], flat[2 * i + 1] = math.cos(angle), math.sin(angle)
        marks.data.foreach_set("vector", flat)
    if mesh.smooth:
        me.shade_smooth()
    return me


def smooth_by_angle_group() -> bpy.types.NodeTree:
    """Blender's Smooth by Angle node group, appended once from its essentials asset file."""
    group = bpy.data.node_groups.get(SMOOTH_BY_ANGLE)
    if group is None:
        utils: Any = bpy.utils  # the stubs lack utils.system_resource (bpy 5.3 has it)
        path = os.path.join(utils.system_resource("DATAFILES"), *ESSENTIALS)
        libraries: Any = bpy.data.libraries  # the stubs type load() as returning None: it's a context manager
        with libraries.load(path, link=False) as (src, dst):
            if SMOOTH_BY_ANGLE not in src.node_groups:
                raise ValueError(f"no {SMOOTH_BY_ANGLE!r} node group in {path}")
            dst.node_groups = [SMOOTH_BY_ANGLE]
        group = bpy.data.node_groups[SMOOTH_BY_ANGLE]
    return group


def add_smooth_by_angle(obj: bpy.types.Object, name: str, angle: float) -> None:
    """Smooth by Angle on obj, its angle (degrees) set through its input named Angle."""
    mod = obj.modifiers.new(name, "NODES")
    assert isinstance(mod, bpy.types.NodesModifier)
    group = smooth_by_angle_group()
    mod.node_group = group
    interface: Any = group.interface  # its items are sockets (identifier, name, in_out); the stubs type the base
    ids = [i.identifier for i in interface.items_tree if getattr(i, "in_out", "") == "INPUT" and i.name == "Angle"]
    if len(ids) != 1:
        raise ValueError(f"{SMOOTH_BY_ANGLE!r}: no one Angle input ({ids})")
    props: Any = mod.properties  # 5.3's inputs, by socket identifier: the stubs don't type them
    getattr(props.inputs, ids[0]).value = math.radians(angle)


def add_modifiers(obj: bpy.types.Object, mesh: Mesh, scale: float, shading: bool = True) -> None:
    """The cage's recipe as modifiers on obj, in order (scale: Blender's units in a millimetre); without
    shading, its SmoothByAngle left out (it moves no vertex: the bake's way)."""
    for k, mod in enumerate(mesh.recipe):
        if isinstance(mod, SmoothByAngle):
            if shading:
                add_smooth_by_angle(obj, f"{k + 1} Smooth by Angle", mod.angle)
            continue
        if isinstance(mod, Bevel):
            bevel = obj.modifiers.new(f"{k + 1} Bevel", "BEVEL")
            assert isinstance(bevel, bpy.types.BevelModifier)
            bevel.affect = "EDGES"
            bevel.limit_method = "WEIGHT"
            bevel.edge_weight = "bevel_weight_edge"
            bevel.offset_type = "OFFSET"
            bevel.width = mod.width * scale
            bevel.segments = mod.segments
            bevel.profile = mod.profile
        elif isinstance(mod, Subdivision):
            sub = obj.modifiers.new(f"{k + 1} Subdivision", "SUBSURF")
            assert isinstance(sub, bpy.types.SubsurfModifier)
            sub.levels = mod.levels
            sub.render_levels = mod.levels
            sub.use_creases = True
            sub.use_limit_surface = True


def cage_object(mesh: Mesh, name: str, place: Place, scale: float, shading: bool = True) -> bpy.types.Object:
    """The cage as an object (not linked to a collection) with its modifiers (shading: add_modifiers)."""
    obj = bpy.data.objects.new(name, mesh_data(mesh, name, place))
    add_modifiers(obj, mesh, scale, shading)
    return obj


def read_applied(obj: bpy.types.Object, cage: Mesh, place: Place, unplace: Place) -> Mesh:
    """What obj's modifiers make of the cage (obj linked to the scene; place took the cage's vertices to
    obj's, unplace takes obj's back): its vertices, triangles and landmarks, in the cage's material."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    assert me is not None  # a mesh object always gives one
    try:
        n = len(me.vertices)
        co = [0.0] * (3 * n)
        me.vertices.foreach_get("co", co)
        verts = [unplace((co[3 * i], co[3 * i + 1], co[3 * i + 2])) for i in range(n)]
        me.calc_loop_triangles()
        flat = [0] * (3 * len(me.loop_triangles))
        me.loop_triangles.foreach_get("vertices", flat)
        tris = tuple((flat[3 * k], flat[3 * k + 1], flat[3 * k + 2]) for k in range(len(me.loop_triangles)))
        marks = []
        for lm, idx in cage.landmarks:
            marks.append((lm, landmark(me, lm, [place(cage.verts[i]) for i in idx], co)))
    finally:
        ev.to_mesh_clear()
    return Mesh(tuple(verts), tris, cage.m, tuple(marks), cage.fem, smooth=cage.smooth)


def landmark(me: bpy.types.Mesh, name: str, at: Sequence[Vec3], co: Sequence[float]) -> tuple[int, ...]:
    """A landmark's vertices in the evaluated mesh, in order: those on its attribute's circle, the k-th
    read from its angle; where a vertex was split (its copies alike), the copy nearest the cage's vertex
    (at, placed as the mesh is)."""
    layer: Any = me.attributes.get(model_bake.LANDMARK + name)  # a Float2Attribute, or None
    if layer is None:
        raise ValueError(f"landmark {name!r}: its attribute didn't survive the modifiers")
    n = len(at)
    vec = [0.0] * (2 * len(me.vertices))
    layer.data.foreach_get("vector", vec)
    found: dict[int, list[int]] = {}
    for i in range(len(me.vertices)):
        x, y = vec[2 * i], vec[2 * i + 1]
        if abs(math.hypot(x, y) - 1.0) < PURE:
            k = round(math.atan2(y, x) / (2 * math.pi / n)) % n
            found.setdefault(k, []).append(i)
    out = []
    for k in range(n):
        if k not in found:
            raise ValueError(f"landmark {name!r}: its vertex {k} is lost in the bake (on an edge a Bevel rounds?)")
        out.append(min(found[k], key=lambda i: math.dist(at[k], co[3 * i : 3 * i + 3])))
    return tuple(out)


def apply(mesh: Mesh) -> Mesh:
    """The cage's applied mesh, from a scratch object in the scene (removed after), in the model's mm."""
    lo = [min(v[k] for v in mesh.verts) for k in range(3)]
    hi = [max(v[k] for v in mesh.verts) for k in range(3)]
    mid = tuple((a + b) / 2 for a, b in zip(lo, hi, strict=True))

    def place(v: Vec3) -> Vec3:
        return (v[0] - mid[0], v[1] - mid[1], v[2] - mid[2])

    def unplace(v: Vec3) -> Vec3:
        return (v[0] + mid[0], v[1] + mid[1], v[2] + mid[2])

    obj = cage_object(mesh, "bake", place, 1.0, shading=False)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    try:
        return read_applied(obj, mesh, place, unplace)
    finally:
        data = obj.data
        bpy.data.objects.remove(obj)
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)


_APPLIED: dict[str, Mesh] = {}


def applier(mesh: Mesh) -> Mesh:
    """apply, remembered by the cage's key (model/bake.py's APPLIER, in Blender)."""
    k = model_bake.key(mesh)
    if k not in _APPLIED:
        _APPLIED[k] = apply(mesh)
    got = _APPLIED[k]
    return Mesh(got.verts, got.faces, mesh.m, got.landmarks, mesh.fem, smooth=mesh.smooth)


def forget() -> None:
    """Forgets the applied meshes made so far (kit.build, before each build: only that build's are kept)."""
    _APPLIED.clear()


def install() -> None:
    """Has the model's bake.applied ask Blender itself (for the drawing's cuts and its report)."""
    model_bake.APPLIER = applier


def as_data(mesh: Mesh) -> dict[str, Any]:
    return {
        "verts": [list(v) for v in mesh.verts],
        "tris": [list(f) for f in mesh.faces],
        "landmarks": [[n, list(idx)] for n, idx in mesh.landmarks],
        "blender": bpy.app.version_string,
    }


def main() -> None:
    job, out = sys.argv[sys.argv.index("--") + 1 :]
    with open(job, encoding="utf-8") as f:
        items = json.load(f)
    start = time.perf_counter()
    for n, item in enumerate(items):
        cage = model_bake.cage_of(item["cage"])
        try:
            got = apply(cage)
        except ValueError as e:
            raise SystemExit(f"Bake: cage {item['key']} ({len(cage.verts)} vertices): {e}") from None
        tmp = os.path.join(out, f"{item['key']}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(as_data(got), f)
        os.replace(tmp, os.path.join(out, f"{item['key']}.json"))
        if (n + 1) % 20 == 0 or n + 1 == len(items):
            print(f"Bake: {n + 1} of {len(items)} ({time.perf_counter() - start:.1f} s)", flush=True)


if __name__ == "__main__":
    main()
