"""Part 44, the hammer shank flange: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): bare maple
(blender/cad_hammer.py), its grain along the shank, so its front, its step, its shoulder and the tongue's round show end
grain."""

import bpy

import cad_hammer

NUMBER = "44"
END_GRAIN = ("foot front", "step", "shoulder", "tongue round")


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the flange (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, cad_hammer.wood(), lambda name: int(name in END_GRAIN))
