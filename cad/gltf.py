"""A CAD solid as a binary glTF (.glb): its faces tessellated by OpenCascade, every triangle tagged with the
B-rep face it came from. Written here rather than by build123d's export_gltf (OpenCascade's RWGltf writer),
which can't carry a custom attribute.

One mesh, one primitive: POSITION and NORMAL (the surface's own normals at each vertex, so a round shades
smooth however coarse its triangles), and _FACE_ID, glTF's form for an application's own attribute: the
index of the B-rep face each vertex belongs to. Each face's vertices are its own (OpenCascade tessellates
face by face), so the tag is constant over each triangle. The mesh's extras hold "faces", each face's
feature name by its index. Axes: glTF's (metres, y up), turned from the model's so that Blender's importer
puts the part in its place, z up: glTF (x, y, z) = model (z, y, -x) / 1000, and Blender's
(x, y, z) = model (z, x, y) / 1000."""

import json
import struct
from collections.abc import Callable
from dataclasses import dataclass

from build123d import Face, Solid

M = 0.001  # metres per mm


@dataclass(frozen=True)
class Tessellated:
    """A solid's triangles in the model's axes (mm)."""

    positions: list[tuple[float, float, float]]
    normals: list[tuple[float, float, float]]
    face_ids: list[int]
    triangles: list[tuple[int, int, int]]
    faces: list[str]  # each B-rep face's feature name, by its index


def tessellate(body: Solid, name_of: Callable[[Face], str], linear: float, angular: float) -> Tessellated:
    """Tessellates the solid's faces to a linear deflection (mm) and an angular one (radians), one face at
    a time and in one thread, so the same solid always gives the same triangles."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.RWMesh import RWMesh_FaceIterator

    shape = body.wrapped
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
        faces.append(name_of(Face(it.Face())))
        lower = it.NodeLower()
        for n in range(lower, it.NodeUpper() + 1):
            p, d = it.NodeTransformed(n), it.NormalTransformed(n)
            positions.append((p.X(), p.Y(), p.Z()))
            normals.append((d.X(), d.Y(), d.Z()))
            face_ids.append(fid)
        for e in range(it.ElemLower(), it.ElemUpper() + 1):
            t = it.TriangleOriented(e)
            a, b, c = (t.Value(k) - lower + base for k in (1, 2, 3))
            triangles.append((a, b, c))
        it.Next()
    return Tessellated(positions, normals, face_ids, triangles, faces)


def to_gltf(p: tuple[float, float, float]) -> tuple[float, float, float]:
    """A model point or direction in glTF's axes, unscaled (see the module's docstring): a turn, so
    lengths and windings keep."""
    return (p[2], p[1], -p[0])


def glb(mesh: Tessellated, name: str, material: str, color: tuple[float, float, float, float]) -> bytes:
    """The tessellated solid as one glTF node, mesh and primitive, named name, bytes for bytes the same for the
    same triangles."""
    pos = [tuple(M * c for c in to_gltf(p)) for p in mesh.positions]
    nor = [to_gltf(n) for n in mesh.normals]
    count = len(pos)
    blobs = [
        b"".join(struct.pack("<3f", *p) for p in pos),
        b"".join(struct.pack("<3f", *n) for n in nor),
        b"".join(struct.pack("<f", float(i)) for i in mesh.face_ids),
        b"".join(struct.pack("<3I", *t) for t in mesh.triangles),
    ]
    views, offset = [], 0
    for blob, target in zip(blobs, (34962, 34962, 34962, 34963), strict=True):
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(blob), "target": target})
        offset += len(blob)  # every blob a multiple of 4 bytes long
    # The positions' bounds as float32, as glTF wants them.
    f32 = [struct.unpack("<3f", struct.pack("<3f", *p)) for p in pos]
    lo = [min(p[k] for p in f32) for k in range(3)]
    hi = [max(p[k] for p in f32) for k in range(3)]
    doc = {
        "asset": {"version": "2.0", "generator": "open-grand-piano cad/gltf.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [
            {
                "name": name,
                "primitives": [
                    {"attributes": {"POSITION": 0, "NORMAL": 1, "_FACE_ID": 2}, "indices": 3, "material": 0, "mode": 4}
                ],
                "extras": {"faces": mesh.faces},
            }
        ],
        "materials": [
            {
                "name": material,
                "pbrMetallicRoughness": {"baseColorFactor": list(color), "metallicFactor": 1.0, "roughnessFactor": 0.3},
            }
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": lo, "max": hi},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "SCALAR"},
            {"bufferView": 3, "componentType": 5125, "count": 3 * len(mesh.triangles), "type": "SCALAR"},
        ],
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
