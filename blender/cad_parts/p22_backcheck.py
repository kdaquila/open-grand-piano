"""Part 22, the backcheck: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Two solids: the covering,
a soft tan leather, and the maple block it's glued to, bare, its two sides' end grain a little darker.
UV seams on every feature's edge and the hole's own seam, then unwrapped; each solid on its own."""

import bpy

import cad_dress

NUMBER = "22"
# Linear RGB, for looks only.
LEATHER = (0.17, 0.075, 0.028)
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
    """Dresses the covering, then the block (front first); returns what it did per solid, for the report."""
    cover, _ = objs
    leather = plain("backcheck leather", LEATHER, 0.95)
    maple = plain("backcheck maple", MAPLE, 0.5)
    ends = plain("backcheck maple, end grain", END_GRAIN, 0.6)
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        for mat in [leather] if obj is cover else [maple, ends]:
            mesh.materials.append(mat)
        for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
            poly.material_index = 1 if obj is not cover and name in ("bass side", "treble side") else 0
        did[obj.name] = {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons)}
    return did
