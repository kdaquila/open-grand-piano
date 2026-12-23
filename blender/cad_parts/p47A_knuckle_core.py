"""Part 47A, the knuckle's core: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): bare maple
(blender/cad_hammer.py), its grain across the hammer, so its two ends show end grain."""

import bpy

import cad_hammer

NUMBER = "47A"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the solid; returns what it did, for the report."""
    return cad_hammer.dress(objs, cad_hammer.wood(), lambda name: int(name in ("bass end", "treble end")))
