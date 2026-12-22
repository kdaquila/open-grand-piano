"""Part 77, the hitch pins: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Three plain steel
pins, one per string, each its own solid: one steel material over every face (the owner's call on #424: the held
side sits in the plate, and a polished band where the eye sits isn't sourced). The side stays split into "side,
free" and "side, held" in the solid, for the FEM study, not for the finish. UV seams on every feature's edge and
each round face's own seam, then unwrapped."""

import bpy

import cad_dress

NUMBER = "77"
STEEL = (0.30, 0.31, 0.33)  # linear RGB: steel (a design, for looks only)


def steel(name: str, color: tuple[float, float, float], roughness: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = 1.0  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = roughness  # type: ignore[attr-defined]
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints each pin; returns what it did per pin, for the report."""
    body = steel("hitch pin steel", STEEL, 0.4)
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        mesh.materials.append(body)
        for poly in mesh.polygons:
            poly.material_index = 0
        did[obj.name] = {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons),
                         "uv": mesh.uv_layers.active.name if mesh.uv_layers.active else None}  # fmt: skip
    return did
