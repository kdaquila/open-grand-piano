"""Part 71, the pinblock: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). One solid of hard maple
whose seven plies are colour alone: bands up its height, each ply's grain turned from its neighbours', so on the front,
the rear and the ends they alternate light and dark with a thin glue line between. The top and the underside show their
one ply; the pins' holes are bored wood. UV seams on every feature's edge, then unwrapped."""

import bpy

import cad_hammer

NUMBER = "71"
PLIES = 7
LONG_GRAIN = (0.70, 0.47, 0.23)  # linear RGB: hard maple (for looks only)
END_GRAIN = (0.52, 0.32, 0.14)
GLUE = (0.16, 0.08, 0.035)
LINE = 0.05  # a glue line's thickness, of a ply's


def plies() -> bpy.types.Material:
    """Maple in bands up the block (its bounding box's height, 0 to 1, times PLIES: odd plies the darker)."""
    mat = cad_hammer.material("pinblock maple", LONG_GRAIN, 0.5)
    tree = mat.node_tree
    assert tree is not None

    def math_node(kind: str, a: bpy.types.NodeSocket, b: float) -> bpy.types.NodeSocket:
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = kind  # type: ignore[attr-defined]
        tree.links.new(a, n.inputs[0])
        n.inputs[1].default_value = b  # type: ignore[attr-defined]
        return n.outputs[0]

    def mix(
        by: bpy.types.NodeSocket, a: bpy.types.NodeSocket | None, b: tuple[float, float, float]
    ) -> bpy.types.NodeSocket:
        n = tree.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"  # type: ignore[attr-defined]
        tree.links.new(by, n.inputs[0])
        n.inputs[6].default_value = (*LONG_GRAIN, 1.0)  # type: ignore[attr-defined]
        if a is not None:
            tree.links.new(a, n.inputs[6])
        n.inputs[7].default_value = (*b, 1.0)  # type: ignore[attr-defined]
        return n.outputs[2]

    place = tree.nodes.new("ShaderNodeTexCoord")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(place.outputs["Generated"], split.inputs[0])
    up = math_node("MULTIPLY", split.outputs[2], PLIES * 0.99999)
    odd = math_node("GREATER_THAN", math_node("MODULO", up, 2.0), 1.0)
    glue = math_node("LESS_THAN", math_node("PINGPONG", up, 0.5), LINE / 2)
    colour = mix(glue, mix(odd, None, END_GRAIN), GLUE)
    tree.links.new(colour, tree.nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Paints the sides in plies, the top, the underside and the holes' floors plain; returns what it did."""
    plain = cad_hammer.material("pinblock maple, face ply", LONG_GRAIN, 0.5)
    return cad_hammer.dress(objs, [plies(), plain], lambda n: int(n in ("top", "underside") or n.endswith("floor")))
