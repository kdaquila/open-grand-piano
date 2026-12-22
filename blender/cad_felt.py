"""Red woven felt, the string felts' dressing (parts 62A and 62B), shared by their scripts: one material on every
face, rough and soft-edged (a sheen), its colour model/materials.py's felt_red made linear. The felt's texture is
left out of the solid and of the shader alike (#410). Each solid is joined, tagged, seamed on its features' edges and
unwrapped, as every part's is."""

import bpy

import cad_dress

# Linear RGB: a deep red, darker than felt_red (#C4554A), so the studio light, set for metals, keeps it red
# (for looks only).
RED = (0.25, 0.022, 0.016)


def felt() -> bpy.types.Material:
    """The felt: a dull red with a sheen, as wool's loose fibres catch the light at grazing angles."""
    mat = bpy.data.materials.new("red felt")
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*RED, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = 1.0  # type: ignore[attr-defined]
    bsdf.inputs["Specular IOR Level"].default_value = 0.0  # type: ignore[attr-defined]  # wool barely glints
    bsdf.inputs["Sheen Weight"].default_value = 0.15  # type: ignore[attr-defined]
    bsdf.inputs["Sheen Roughness"].default_value = 0.5  # type: ignore[attr-defined]
    bsdf.inputs["Sheen Tint"].default_value = (*RED, 1.0)  # type: ignore[attr-defined]
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints every solid in felt; returns what it did per solid, for the report."""
    mat = felt()
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        names = cad_dress.feature_names(obj)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        mesh.materials.append(mat)
        did[obj.name] = {"features": len(set(names)), "faces": len(names), "seams": seams,
                         "polygons": len(mesh.polygons),
                         "uv": mesh.uv_layers.active.name if mesh.uv_layers.active else None}  # fmt: skip
    return did
