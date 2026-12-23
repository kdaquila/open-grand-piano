"""The moving hammer's dressing (parts 46 to 48B), shared by their scripts: plain maple, leather, wool and steel,
each one material but where a feature shows another (a wood's end grain). Each solid is joined, tagged, seamed on its
features' edges and unwrapped, as every part's is. The colours are for looks only."""

from collections.abc import Callable

import bpy

import cad_dress

Color = tuple[float, float, float]  # linear RGB
MAPLE: Color = (0.68, 0.43, 0.20)  # soft maple
END_GRAIN: Color = (0.50, 0.30, 0.13)
LEATHER: Color = (0.30, 0.13, 0.05)
FELT: Color = (0.80, 0.76, 0.66)
CLOTH: Color = (0.35, 0.03, 0.025)
STEEL: Color = (0.30, 0.31, 0.33)


def material(name: str, color: Color, rough: float, metallic: float = 0.0, sheen: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = rough  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = metallic  # type: ignore[attr-defined]
    bsdf.inputs["Sheen Weight"].default_value = sheen  # type: ignore[attr-defined]
    if sheen:  # wool barely glints
        bsdf.inputs["Specular IOR Level"].default_value = 0.0  # type: ignore[attr-defined]
    return mat


def dress(
    objs: list[bpy.types.Object], materials: list[bpy.types.Material], which: Callable[[str], int] = lambda _: 0
) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints each solid, every face with materials[which(its feature)]; returns what
    it did per solid, for the report."""
    did: dict[str, object] = {}
    for obj in objs:
        cad_dress.join(obj)
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        names = cad_dress.feature_names(obj)
        seams = cad_dress.mark_seams(obj)
        cad_dress.unwrap(obj)
        mesh.materials.clear()
        for mat in materials:
            mesh.materials.append(mat)
        for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
            poly.material_index = which(name)
        did[obj.name] = {"features": len(set(names)), "faces": len(names), "seams": seams,
                         "polygons": len(mesh.polygons)}  # fmt: skip
    return did


def wood() -> list[bpy.types.Material]:
    """Bare soft maple, and its end grain."""
    return [material("soft maple", MAPLE, 0.5), material("soft maple, end grain", END_GRAIN, 0.65)]
