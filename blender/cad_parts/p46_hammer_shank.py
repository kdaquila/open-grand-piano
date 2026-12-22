"""Part 46, the hammer shank: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): bare soft maple
(blender/cad_hammer.py), its grain along the shank, so its fork's ends, slot floor, shoulders and tenon end show end
grain."""

import bpy

import cad_hammer

NUMBER = "46"
END_GRAIN = ("fork end", "slot floor", "shoulder", "tenon end")


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the shank (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, cad_hammer.wood(), lambda name: int(name.startswith(END_GRAIN)))
