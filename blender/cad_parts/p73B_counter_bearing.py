"""Part 73B, the counter-bearing: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). A ridge of the
plate's cast iron, finished as the plate is: gold-painted iron on the crest and the slice's ends, the root (set in
the plate's casting, unseen in the piano) left as bare grey iron. UV seams on every feature's edge, then
unwrapped."""

import bpy

import cad_dress

NUMBER = "73B"
GOLD = (0.58, 0.37, 0.10)  # linear RGB: the plate's gold paint (a design, for looks only)
IRON = (0.30, 0.29, 0.28)  # bare cast iron
ROOT = ("root front", "root rear", "root bottom")


def paint(name: str, color: tuple[float, float, float], metallic: float, roughness: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = metallic  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = roughness  # type: ignore[attr-defined]
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the counter-bearing (one solid); returns what it did, for the report."""
    (obj,) = objs
    cad_dress.join(obj)
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    seams = cad_dress.mark_seams(obj)
    cad_dress.unwrap(obj)
    mesh.materials.clear()
    mesh.materials.append(paint("plate gold", GOLD, 0.6, 0.45))
    mesh.materials.append(paint("cast iron", IRON, 0.8, 0.7))
    for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
        poly.material_index = 1 if name in ROOT else 0
    names = cad_dress.feature_names(obj)
    return {"features": len(set(names)), "faces": len(names), "seams": seams, "polygons": len(mesh.polygons),
            "uv": mesh.uv_layers.active.name if mesh.uv_layers.active else None}  # fmt: skip
