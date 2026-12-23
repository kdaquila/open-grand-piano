"""Part 22, the backcheck: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Three solids: the red felt
cushion (blender/cad_felt.py's), the maple block, bare, its two sides' end grain a little darker, and the leather over
them, the same golden buckskin as the knuckle's (cad_dress.BUCKSKIN). UV seams on every feature's edge and the hole's
own seam, then unwrapped; each solid on its own."""

import bpy

import cad_dress
import cad_felt

NUMBER = "22"
# Linear RGB, for looks only.
MAPLE = (0.76, 0.52, 0.26)
END_GRAIN = (0.60, 0.39, 0.18)


def plain(name: str, color: tuple[float, float, float], rough: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = rough  # type: ignore[attr-defined]
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses the cushion, the block and the leather (front first, as cad/backcheck.py lists them); returns what it did
    per solid, for the report."""
    cushion, block, leather = objs
    paints = {
        cushion.name: [cad_felt.felt()],
        block.name: [plain("backcheck maple", MAPLE, 0.5), plain("backcheck maple, end grain", END_GRAIN, 0.6)],
        leather.name: [plain("backcheck leather", cad_dress.BUCKSKIN, cad_dress.BUCKSKIN_ROUGH)],
    }
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        for mat in paints[obj.name]:
            mesh.materials.append(mat)
        for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
            poly.material_index = 1 if obj is block and name in ("bass side", "treble side") else 0
        did[obj.name] = {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons)}
    return did
