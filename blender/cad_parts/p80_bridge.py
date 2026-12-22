"""Part 80, the bridge: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). One board of solid hard
maple, plain (the owner's call, 2026-12-22, .claude/rules/frame-soundboard.md), its top graphited where the strings
bear (Steinway's Model D: "graphite coated, drilled, and notched by hand", as Troy University's Davis Theatre
reproduces it): the "top" faces (the cells' lands and the ribs) a dark graphite, the notches bare maple, the pin
holes dark, the bass and treble ends' end grain a little darker. The graphite is a dressing of the top face, not a
solid. UV seams on every feature's edge and each round face's own seam, then unwrapped."""

import bpy

import cad_dress

NUMBER = "80"
MAPLE = (0.76, 0.52, 0.26)  # linear RGB: maple's colour, for looks only
END_GRAIN = (0.60, 0.39, 0.18)
GRAPHITE = (0.05, 0.05, 0.055)


def wood(name: str, color: tuple[float, float, float], rough: float, metallic: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    assert tree is not None
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = rough  # type: ignore[attr-defined]
    bsdf.inputs["Metallic"].default_value = metallic  # type: ignore[attr-defined]
    return mat


def material_of(name: str) -> int:
    """0 bare maple, 1 the graphited top, 2 a pin hole's inside, 3 the end grain."""
    if name == "top":
        return 1
    if name.startswith("pin hole"):
        return 2
    return 3 if name in ("bass end", "treble end") else 0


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
    for mat in (wood("maple", MAPLE, 0.5), wood("graphite", GRAPHITE, 0.35, 0.3), wood("maple, bored", MAPLE, 0.8),
                wood("maple, end grain", END_GRAIN, 0.6)):  # fmt: skip
        mesh.materials.append(mat)
    for poly, name in zip(mesh.polygons, cad_dress.face_features(obj), strict=True):
        poly.material_index = material_of(name)
    return {"features": len(set(names)), "faces": len(names), "seams": seams, "polygons": len(mesh.polygons)}
