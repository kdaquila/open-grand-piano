"""A CAD part's solids as a binary glTF (.glb): their faces tessellated by OpenCascade, every triangle tagged
with the B-rep face it came from; one named node and mesh per solid. Written here rather than by build123d's
export_gltf (OpenCascade's RWGltf writer), which can't carry a custom attribute.

Per solid one node, one mesh and one primitive: POSITION and NORMAL (the surface's own normals at each vertex,
so a round shades smooth however coarse its triangles), and _FACE_ID, glTF's form for an application's own attribute:
the index of the B-rep face each vertex belongs to. Each face's vertices are its own (OpenCascade tessellates
face by face), so the tag is constant over each triangle. Each mesh's extras hold "faces", each of its solid's
faces' feature name by its index. Axes: glTF's (metres, y up), turned from the model's so that Blender's importer
puts the part in its place, z up: glTF (x, y, z) = model (z, y, -x) / 1000, and Blender's
(x, y, z) = model (z, x, y) / 1000."""

import json
import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass

from build123d import Face, GeomType, Solid
from OCP.BRepAdaptor import BRepAdaptor_Surface

M = 0.001  # metres per mm
SWEPT = (0.01, math.radians(5.0), 0.5)  # a swept face's chord (mm), angle and least side (mm) in a big part


@dataclass(frozen=True)
class Tessellated:
    """A solid's triangles in the model's axes (mm)."""

    positions: list[tuple[float, float, float]]
    normals: list[tuple[float, float, float]]
    face_ids: list[int]
    triangles: list[tuple[int, int, int]]
    faces: list[str]  # each B-rep face's feature name, by its index


def upright(face: Face) -> bool:
    """Whether an extruded face stands straight up (y)."""
    return bool(abs(BRepAdaptor_Surface(face.wrapped).Direction().Y()) > 0.999)


def tessellate(body: Solid, names: Sequence[str], linear: float, angular: float, smallest: float = 0.0) -> Tessellated:
    """Tessellates the solid's faces to a linear deflection (mm) and an angular one (radians), one face at
    a time and in one thread, so the same solid always gives the same triangles. `names` are its faces'
    feature names in TopExp_Explorer's order (cad/solids.py's Body.faces), the order the faces come here in.
    A triangle with two corners in one place is left out: OpenCascade makes one at a sphere's pole (a rounded
    corner's, where three rounds meet), with no area; so is a fold (unfolded).
    `smallest` (mm), for a big part with thousands of small rounds: no triangle's side is made shorter for the two
    deflections' sake, and a surface is divided by its edges alone, without OpenCascade's own second look inside each
    B-spline, which makes most of a cast part's triangles. The normals stay the surfaces' own. But a face swept along a
    curve (a strut's landing) is meshed first, finely and with that second look: divided by its edges alone, its long
    triangles lie up to 27° off it, and a shiny finish shows them as crinkles (SWEPT). An upright wall that follows a
    curve in plan is well enough divided by its edges."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.IMeshTools import IMeshTools_Parameters
    from OCP.RWMesh import RWMesh_FaceIterator

    shape = body.wrapped
    if smallest:
        for face in body.faces():
            if face.geom_type == GeomType.EXTRUSION and not upright(face):
                fine = IMeshTools_Parameters()
                fine.Deflection = fine.DeflectionInterior = SWEPT[0]
                fine.Angle = fine.AngleInterior = SWEPT[1]
                fine.MinSize = SWEPT[2]
                BRepMesh_IncrementalMesh(face.wrapped, fine)
        how = IMeshTools_Parameters()
        how.Deflection = how.DeflectionInterior = linear
        how.Angle = how.AngleInterior = angular
        how.MinSize, how.ControlSurfaceDeflection = smallest, False
        BRepMesh_IncrementalMesh(shape, how)
    else:
        BRepMesh_IncrementalMesh(shape, linear, False, angular, False)
    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    face_ids: list[int] = []
    triangles: list[tuple[int, int, int]] = []
    faces: list[str] = []
    it = RWMesh_FaceIterator(shape)
    while it.More():
        if it.IsEmptyMesh():
            raise ValueError(f"face {len(faces)} has no triangles")
        fid, base = len(faces), len(positions)
        if fid >= len(names):
            raise ValueError(f"the solid has more faces than its {len(names)} names")
        faces.append(names[fid])
        lower = it.NodeLower()
        for n in range(lower, it.NodeUpper() + 1):
            p, d = it.NodeTransformed(n), it.NormalTransformed(n)
            positions.append((p.X(), p.Y(), p.Z()))
            normals.append((d.X(), d.Y(), d.Z()))
            face_ids.append(fid)
        for e in range(it.ElemLower(), it.ElemUpper() + 1):
            t = it.TriangleOriented(e)
            a, b, c = (t.Value(k) - lower + base for k in (1, 2, 3))
            if len({positions[a], positions[b], positions[c]}) == 3:
                triangles.append((a, b, c))
        it.Next()
    if len(faces) != len(names):
        raise ValueError(f"the solid has {len(faces)} faces, not the {len(names)} named")
    return Tessellated(positions, normals, face_ids, unfolded(triangles, positions), faces)


def unfolded(
    triangles: Sequence[tuple[int, int, int]], positions: Sequence[tuple[float, float, float]]
) -> list[tuple[int, int, int]]:
    """The triangles without the folds: two on the same three points, one each way up, which OpenCascade can make in a
    round's smallest corner patch. The pair holds nothing, and with both gone every side still has its two triangles."""
    waiting: dict[tuple[tuple[float, float, float], ...], list[int]] = {}
    gone: set[int] = set()
    for k, t in enumerate(triangles):
        a, b, c = (positions[n] for n in t)
        turned = min((a, b, c), (b, c, a), (c, a, b))  # the same whichever corner it starts from
        other = (turned[0], turned[2], turned[1])  # the same triangle, the other way up
        if waiting.get(other):
            gone |= {k, waiting[other].pop()}
        else:
            waiting.setdefault(turned, []).append(k)
    return [t for k, t in enumerate(triangles) if k not in gone]


def to_gltf(p: tuple[float, float, float]) -> tuple[float, float, float]:
    """A model point or direction in glTF's axes, unscaled (see the module's docstring): a turn, so
    lengths and windings keep."""
    return (p[2], p[1], -p[0])


def glb(meshes: Sequence[tuple[str, Tessellated]], material: str, color: tuple[float, float, float, float]) -> bytes:
    """The tessellated solids, each as its own glTF node, mesh and primitive, named as given (in order), sharing
    one material; bytes for bytes the same for the same triangles."""
    blobs: list[bytes] = []
    accessors: list[dict[str, object]] = []
    nodes: list[dict[str, object]] = []
    gl_meshes: list[dict[str, object]] = []
    for m, (name, mesh) in enumerate(meshes):
        pos = [tuple(M * c for c in to_gltf(p)) for p in mesh.positions]
        nor = [to_gltf(n) for n in mesh.normals]
        count, first = len(pos), len(accessors)
        blobs += [
            b"".join(struct.pack("<3f", *p) for p in pos),
            b"".join(struct.pack("<3f", *n) for n in nor),
            b"".join(struct.pack("<f", float(i)) for i in mesh.face_ids),
            b"".join(struct.pack("<3I", *t) for t in mesh.triangles),
        ]
        # The positions' bounds as float32, as glTF wants them.
        f32 = [struct.unpack("<3f", struct.pack("<3f", *p)) for p in pos]
        lo = [min(p[k] for p in f32) for k in range(3)]
        hi = [max(p[k] for p in f32) for k in range(3)]
        accessors += [
            {"bufferView": first, "componentType": 5126, "count": count, "type": "VEC3", "min": lo, "max": hi},
            {"bufferView": first + 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": first + 2, "componentType": 5126, "count": count, "type": "SCALAR"},
            {"bufferView": first + 3, "componentType": 5125, "count": 3 * len(mesh.triangles), "type": "SCALAR"},
        ]
        attributes = {"POSITION": first, "NORMAL": first + 1, "_FACE_ID": first + 2}
        nodes.append({"name": name, "mesh": m})
        gl_meshes.append(
            {
                "name": name,
                "primitives": [{"attributes": attributes, "indices": first + 3, "material": 0, "mode": 4}],
                "extras": {"faces": mesh.faces},
            }
        )
    views, offset = [], 0
    for k, blob in enumerate(blobs):
        target = 34963 if k % 4 == 3 else 34962
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(blob), "target": target})
        offset += len(blob)  # every blob a multiple of 4 bytes long
    doc = {
        "asset": {"version": "2.0", "generator": "open-grand-piano cad/gltf.py"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": gl_meshes,
        "materials": [
            {
                "name": material,
                "pbrMetallicRoughness": {"baseColorFactor": list(color), "metallicFactor": 1.0, "roughnessFactor": 0.3},
            }
        ],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": offset}],
    }
    text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    text += b" " * (-len(text) % 4)
    binary = b"".join(blobs)
    length = 12 + 8 + len(text) + 8 + len(binary)
    return b"".join(
        [
            struct.pack("<4sII", b"glTF", 2, length),
            struct.pack("<I4s", len(text), b"JSON"),
            text,
            struct.pack("<I4s", len(binary), b"BIN\x00"),
            binary,
        ]
    )
