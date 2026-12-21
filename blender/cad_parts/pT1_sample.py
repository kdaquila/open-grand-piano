"""Part T1, the test-only part of several solids (cad/sample.py, #412): its dressing in Blender, which proves a
part's script dresses each of its solids. Not a piano part. Every solid is joined, tagged, seamed on its
features' edges and unwrapped; one steel material, the pins' flats a little brighter so a mirrored copy shows
which way it faces."""

import bpy

import cad_dress

NUMBER = "T1"
STEEL = (0.55, 0.56, 0.58)  # linear RGB, for looks only
FLAT = (0.85, 0.86, 0.88)


def steel(name: str, color: tuple[float, float, float]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = 1.0  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = 0.3  # type: ignore[attr-defined]
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses every solid; returns what it did per solid, for the report."""
    body, flat = steel("steel", STEEL), steel("steel flat", FLAT)
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        mesh.materials.append(body)
        mesh.materials.append(flat)
        for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
            poly.material_index = 1 if name == "flat" else 0
        did[obj.name] = {"faces": len(cad_dress.feature_names(obj)), "seams": seams, "polygons": len(mesh.polygons)}
    return did
