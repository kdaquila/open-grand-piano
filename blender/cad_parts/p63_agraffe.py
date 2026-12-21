"""Part 63, the agraffe: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Turned brass, polished
on its head and turned on its collar: one material, its roughness a little higher across the collar's side
and the floors than on the flats and holes, where a real agraffe is polished by the strings and the cleaning
cord. UV seams on every feature's edge and each round face's own seam, then unwrapped."""

from typing import cast

import bpy

import cad_dress

NUMBER = "63"
BRASS = (0.78, 0.50, 0.17)  # linear RGB: polished brass (a design, for looks only)
# The features a real agraffe has turned or milled, not polished: a little rougher.
ROUGHER = ("side", "floor front", "floor rear", "seat", "shank", "shank end", "top")


def brass() -> bpy.types.Material:
    """Brass: metallic, its roughness from the face's feature (the "cad_rough" face attribute)."""
    mat = bpy.data.materials.new("brass")
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*BRASS, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = 1.0  # type: ignore[attr-defined]
    rough = tree.nodes.new("ShaderNodeAttribute")
    rough.attribute_name = "cad_rough"  # type: ignore[attr-defined]
    ramp = tree.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value = 0.16  # type: ignore[attr-defined]
    ramp.inputs["To Max"].default_value = 0.34  # type: ignore[attr-defined]
    tree.links.new(rough.outputs["Fac"], ramp.inputs["Value"])
    tree.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the agraffe (one solid); returns what it did, for the report."""
    (obj,) = objs
    cad_dress.join(obj)
    names = cad_dress.feature_names(obj)
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    faces = cad_dress.face_features(obj)
    rough = cast(bpy.types.FloatAttribute, mesh.attributes.new("cad_rough", "FLOAT", "FACE"))
    for k, name in enumerate(faces):
        rough.data[k].value = 1.0 if name in ROUGHER else 0.0
    seams = cad_dress.mark_seams(obj)
    cad_dress.unwrap(obj)
    mesh.materials.clear()
    mesh.materials.append(brass())
    return {"features": len(set(names)), "faces": len(names), "seams": seams, "polygons": len(mesh.polygons),
            "uv": mesh.uv_layers.active.name if mesh.uv_layers.active else None}  # fmt: skip
