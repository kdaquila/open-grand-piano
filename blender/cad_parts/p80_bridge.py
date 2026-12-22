"""Part 80, the bridge's body: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Vertically
laminated hard maple (Steinway & Sons UK, bridges): its laminations' glue lines run along the bridge, upright,
stacked through its width, so a wave texture along the model's x (Blender's y) draws them on its top, base and
ends; the bass and treble ends show end grain, a little darker. UV seams on every feature's edge, then unwrapped."""

import bpy

import cad_dress

NUMBER = "80"
MAPLE = (0.67, 0.43, 0.20)  # linear RGB: maple_lam's colour, for looks only
END_GRAIN = (0.52, 0.31, 0.13)
LAMINATIONS = 4.0  # mm: each lamination's thickness, for looks only (a design)


def laminated(name: str, color: tuple[float, float, float]) -> bpy.types.Material:
    """Maple, its laminations' glue lines a darker stripe every LAMINATIONS mm through the bridge's width."""
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.55  # type: ignore[attr-defined]
    coords = tree.nodes.new("ShaderNodeTexCoord")
    wave = tree.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"  # type: ignore[attr-defined]
    wave.bands_direction = "Y"  # type: ignore[attr-defined]
    wave.inputs["Scale"].default_value = 1000.0 / LAMINATIONS / 2  # type: ignore[attr-defined]
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements  # type: ignore[attr-defined]
    elements[0].position, elements[1].position = 0.05, 0.12
    elements[0].color = (color[0] * 0.6, color[1] * 0.6, color[2] * 0.6, 1.0)
    elements[1].color = (*color, 1.0)
    tree.links.new(coords.outputs["Object"], wave.inputs["Vector"])
    tree.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the bridge (one solid); returns what it did, for the report."""
    (obj,) = objs
    cad_dress.join(obj)
    names = cad_dress.feature_names(obj)
    mesh = obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    seams = cad_dress.mark_seams(obj)
    cad_dress.unwrap(obj)
    mesh.materials.clear()
    mesh.materials.append(laminated("laminated maple", MAPLE))
    mesh.materials.append(laminated("laminated maple, end grain", END_GRAIN))
    for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
        poly.material_index = 1 if name in ("bass end", "treble end") else 0
    return {"features": len(set(names)), "faces": len(names), "seams": seams, "polygons": len(mesh.polygons)}
