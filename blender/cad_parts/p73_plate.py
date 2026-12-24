"""Part 73, the plate: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). One casting of grey iron under
gold lacquer, as a concert grand's is: a warm, softly shining gold with the faintest grain of the sand it was cast in,
which only the light shows (a bump in the shading, nothing in the mesh). Where a drill or a cutter has been, after the
lacquer, the iron is bare: the bores, their floors, and the seats of the bolts and the agraffe. UV seams on every
feature's edge and each round face's own seam, then unwrapped."""

import bpy

import cad_dress

NUMBER = "73"
GOLD = (0.62, 0.38, 0.115)  # linear RGB: a bronze gold, for looks only
IRON = (0.28, 0.27, 0.26)
GRAIN = 900.0  # the sand's grain, per metre


def metal(
    name: str, color: tuple[float, float, float], metallic: float, rough: float, grain: float
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = metallic  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = rough  # type: ignore[attr-defined]
    if grain:
        noise, bump = tree.nodes.new("ShaderNodeTexNoise"), tree.nodes.new("ShaderNodeBump")
        place = tree.nodes.new("ShaderNodeTexCoord")
        noise.inputs["Scale"].default_value = GRAIN  # type: ignore[attr-defined]
        bump.inputs["Strength"].default_value = grain  # type: ignore[attr-defined]
        bump.inputs["Distance"].default_value = 0.0002  # type: ignore[attr-defined]
        tree.links.new(noise.inputs["Vector"], place.outputs["Object"])
        tree.links.new(bump.inputs["Height"], noise.outputs[0])
        tree.links.new(bsdf.inputs["Normal"], bump.outputs["Normal"])
    return mat


def machined(name: str) -> bool:
    """Whether a feature is cut into the casting, not cast."""
    return (name.endswith((" bore", " seat", "spot face's side")) and name != "pinblock seat") or " hole" in name


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the plate (one solid); returns what it did, for the report."""
    (obj,) = objs
    cad_dress.join(obj)
    names = cad_dress.feature_names(obj)
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    seams = cad_dress.mark_seams(obj)
    cad_dress.unwrap(obj)
    mesh.materials.clear()
    for mat in (metal("gold lacquer", GOLD, 0.75, 0.34, 0.12), metal("bare iron", IRON, 1.0, 0.45, 0.0)):
        mesh.materials.append(mat)
    for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
        poly.material_index = int(machined(name))
    return {"features": len(set(names)), "faces": len(names), "seams": seams, "polygons": len(mesh.polygons)}
