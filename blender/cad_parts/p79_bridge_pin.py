"""Part 79, middle C's six bridge pins: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md).
Steel, brass-plated (Igrec, Pianos Inside Out, p. 41): the plating on the side and the end, the top bright
steel where it was filed flat after driving. UV seams on every feature's edge and the side's own seam, then
unwrapped; each pin dressed on its own."""

import bpy

import cad_dress

NUMBER = "79"
PLATED = (0.72, 0.52, 0.22)  # linear RGB: brass plating (for looks only)
FILED = (0.62, 0.63, 0.65)  # linear RGB: steel, filed bright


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
    """Dresses every pin; returns what it did per pin, for the report."""
    plated, filed = metal("brass-plated steel", PLATED, 0.3), metal("filed steel", FILED, 0.25)
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        mesh.materials.append(plated)
        mesh.materials.append(filed)
        for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
            poly.material_index = 1 if name == "top" else 0
        did[obj.name] = {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons)}
    return did
