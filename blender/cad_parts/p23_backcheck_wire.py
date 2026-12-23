"""Part 23, the backcheck's wire: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). One bright steel
over every face, its two cut ends a little duller. UV seams on every feature's edge and each round face's own seam,
then unwrapped."""

import bpy

import cad_dress

NUMBER = "23"
STEEL = (0.55, 0.56, 0.58)  # linear RGB, for looks only
CUT = (0.35, 0.36, 0.38)


def metal(name: str, color: tuple[float, float, float], rough: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = 1.0  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = rough  # type: ignore[attr-defined]
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the wire (one solid); returns what it did, for the report."""
    (obj,) = objs
    cad_dress.join(obj)
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    seams = cad_dress.mark_seams(obj)
    cad_dress.unwrap(obj)
    mesh.materials.clear()
    mesh.materials.append(metal("backcheck wire", STEEL, 0.22))
    mesh.materials.append(metal("backcheck wire, cut", CUT, 0.45))
    for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
        poly.material_index = 1 if name in ("end in the key", "end in the block") else 0
    return {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons)}
