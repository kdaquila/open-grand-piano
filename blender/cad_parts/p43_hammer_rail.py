"""Part 43, the hammer rail: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): bare maple
(blender/cad_hammer.py), its grain across the keyboard, so its two ends show end grain."""

import bpy

import cad_hammer

NUMBER = "43"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the rail (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, cad_hammer.wood(), lambda name: int(name.endswith(" end")))
