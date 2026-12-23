"""Dressing a CAD part's mesh in Blender (the CAD pipeline, .claude/rules/cad.md): what every part's own script
(blender/cad_parts/) uses. Blender adds no geometry: it takes the glTF as cad/gltf.py wrote it, joins it into
one connected mesh per solid keeping its normals, tags each face with its B-rep face's feature, marks UV seams on the
features' boundaries and unwraps it.

The glTF carries the B-rep face of each vertex as the point attribute _FACE_ID (Blender 5.3's importer keeps
an underscored attribute as a mesh attribute) and the faces' feature names as the mesh's custom property
"faces" (from the glTF mesh's extras). A part of several solids is one glTF node, mesh and Blender object per
solid, each named `<number> <name> [k]`, and the part's script dresses them all."""

import importlib
import json
import math
import os
import struct
from collections import defaultdict
from collections.abc import Iterable
from typing import cast

import bmesh
import bpy
from mathutils import Vector

FACE_ATTRIBUTE = "cad_face"  # each polygon's B-rep face, an index into the mesh's "faces"
CLOSING = "cad_closing"  # 1 on each edge along a closed B-rep face's own seam
MERGE = 1e-7  # m: vertices this close are one (each B-rep face's tessellation shares its edges' points exactly)
# Golden buckskin, linear RGB, for looks only: the same kind of leather on the backcheck (22) and the knuckle (47B).
BUCKSKIN = (0.69, 0.37, 0.08)
BUCKSKIN_ROUGH = 0.9
HERE = os.path.dirname(os.path.abspath(__file__))


def part_script(number: str) -> object:
    """The part's own script in cad_parts/, by its number (its dress(objects) dresses its solids)."""
    folder = os.path.join(HERE, "cad_parts")
    names = [f[:-3] for f in os.listdir(folder) if f.startswith(f"p{number}_") and f.endswith(".py")]
    if len(names) != 1:
        raise SystemExit(f"part {number}: expected one script in blender/cad_parts, found {names}")
    return importlib.import_module(f"cad_parts.{names[0]}")


def node_names(path: str) -> list[str]:
    """The glTF's nodes' names, in order: the part's solids, bass first."""
    with open(path, "rb") as f:
        head = f.read(20)
        size = struct.unpack("<I", head[12:16])[0]
        doc = json.loads(f.read(size))
    return [str(n["name"]) for n in doc["nodes"]]


def import_part(path: str) -> list[bpy.types.Object]:
    """Imports a part's glTF, unmerged (so each B-rep face's vertices keep their own tag); returns its objects,
    one per solid, in the glTF's order (bass first). Fails unless each node came in as one mesh object of its
    name."""
    names = node_names(path)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path, merge_vertices=False)
    new = {o.name: o for o in bpy.data.objects if o not in before and o.type == "MESH"}
    if sorted(new) != sorted(names):
        raise RuntimeError(f"{path}: expected the mesh objects {names}, found {sorted(new)}")
    return [new[n] for n in names]


def feature_names(obj: bpy.types.Object) -> list[str]:
    """The B-rep faces' feature names, by their index (the glTF's extras)."""
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    return [str(n) for n in mesh["faces"]]


def face_features(obj: bpy.types.Object) -> list[str]:
    """Each polygon's feature name, once joined."""
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    names = feature_names(obj)
    tags = cast(bpy.types.IntAttribute, mesh.attributes[FACE_ATTRIBUTE])
    return [names[d.value] for d in tags.data]


def grid(co: Vector) -> tuple[int, int, int]:
    """A point, rounded to MERGE: points within it are one (but for one rounded either side of a step,
    which a tessellation's shared points, exactly equal, never are)."""
    return (round(co.x / MERGE), round(co.y / MERGE), round(co.z / MERGE))


def join(obj: bpy.types.Object) -> None:
    """Tags each polygon with its B-rep face (FACE_ATTRIBUTE), then merges the faces' shared points into one
    connected mesh, keeping every corner's normal as it was (custom normals). A point where two vertices of
    the same B-rep face met (a closed face's seam, like a bore's) lies on its own seam: each edge along it,
    within that one face, is marked in the edge attribute CLOSING (1), so the seam can be cut."""
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    ids = [round(d.value) for d in cast(bpy.types.FloatAttribute, mesh.attributes["_FACE_ID"]).data]
    normals = [(c.vector.x, c.vector.y, c.vector.z) for c in mesh.corner_normals]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    tag = bm.faces.layers.int.new(FACE_ATTRIBUTE)
    for f in bm.faces:
        fid = {ids[v.index] for v in f.verts}
        if len(fid) != 1:
            raise RuntimeError(f"polygon {f.index} spans B-rep faces {sorted(fid)}")
        f[tag] = fid.pop()
    # Where two vertices of one B-rep face share a point, that face closes on itself there (its seam); a
    # point may lie on several faces' seams at once (a bore's meeting its round's).
    at: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for v in bm.verts:
        at[grid(v.co)].append(ids[v.index])
    closes = {k: {i for i in same if same.count(i) > 1} for k, same in at.items()}
    n_faces = len(bm.faces)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=MERGE)
    if len(bm.faces) != n_faces:
        raise RuntimeError("merging the B-rep faces' points collapsed a polygon")
    closing = bm.edges.layers.int.new(CLOSING)
    for e in bm.edges:
        faces = {f[tag] for f in e.link_faces}
        e[closing] = int(len(faces) == 1 and all(faces <= closes[grid(v.co)] for v in e.verts))
    bm.to_mesh(mesh)
    bm.free()
    mesh.normals_split_custom_set(normals)  # the corners are in their old order: no polygon was removed


def mark_seams(obj: bpy.types.Object, apart: Iterable[tuple[str, str]] | None = None) -> int:
    """Marks UV seams: on every edge between two features (apart, if given, only between those pairs of
    features, by name; the rest stay joined), and along each closed face's own seam. Returns how many."""
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    names = feature_names(obj)
    pairs = None if apart is None else {frozenset(p) for p in apart}
    bm = bmesh.new()
    bm.from_mesh(mesh)
    tag = bm.faces.layers.int[FACE_ATTRIBUTE]
    closing = bm.edges.layers.int[CLOSING]
    count = 0
    for e in bm.edges:
        faces = {f[tag] for f in e.link_faces}
        if len(faces) == 2:
            a, b = (names[i] for i in faces)
            cut = a != b and (pairs is None or frozenset((a, b)) in pairs)
        else:
            cut = bool(e[closing])
        e.seam = cut
        count += cut
    bm.to_mesh(mesh)
    bm.free()
    return count


def unwrap(obj: bpy.types.Object) -> None:
    """Unwraps the whole mesh along its seams (angle based), packed into one tile."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")


def problems(obj: bpy.types.Object) -> list[str]:
    """What's wrong with a dressed part: every polygon tagged with a known feature, the joined mesh closed
    (each edge in two polygons), some seams, and a UV map with every corner unwrapped."""
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    names = feature_names(obj)
    found = []
    if FACE_ATTRIBUTE not in mesh.attributes:
        return [f"{obj.name}: no {FACE_ATTRIBUTE} attribute"]
    tags = {d.value for d in cast(bpy.types.IntAttribute, mesh.attributes[FACE_ATTRIBUTE]).data}
    if not tags <= set(range(len(names))):
        found.append(f"{obj.name}: polygons tagged with faces {sorted(tags - set(range(len(names))))}, unnamed")
    if tags != set(range(len(names))):
        found.append(f"{obj.name}: B-rep faces with no polygons: {sorted(set(range(len(names))) - tags)}")
    bm = bmesh.new()
    bm.from_mesh(mesh)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.free()
    if open_edges:
        found.append(f"{obj.name}: {open_edges} edges not in two polygons once joined")
    if not any(e.use_seam for e in mesh.edges):
        found.append(f"{obj.name}: no seams")
    uv = mesh.uv_layers.active
    if uv is None:
        found.append(f"{obj.name}: no UV map")
    else:
        coords = [c for d in uv.data for c in (d.uv.x, d.uv.y)]
        if any(math.isnan(c) for c in coords) or max(coords) - min(coords) == 0:
            found.append(f"{obj.name}: its UV map isn't unwrapped")
    return found
