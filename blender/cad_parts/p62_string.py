"""Part 62, middle C's three strings: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Plain
music wire, bright: one polished steel over every face, the two cut ends a little duller. UV seams on every
feature's edge and each round face's own seam, then unwrapped; each string dressed on its own."""

import bpy

import cad_dress

NUMBER = "62"
WIRE = (0.60, 0.61, 0.63)  # linear RGB: bright steel wire (a design, for looks only)
CUT = (0.35, 0.36, 0.38)  # linear RGB: a nipped end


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
    """Dresses every string; returns what it did per string, for the report."""
    wire, cut = metal("music wire", WIRE, 0.18), metal("nipped wire", CUT, 0.45)
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        mesh.materials.append(wire)
        mesh.materials.append(cut)
        for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
            poly.material_index = 1 if name in ("becket end", "twist end") else 0
        did[obj.name] = {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons)}
    return did
