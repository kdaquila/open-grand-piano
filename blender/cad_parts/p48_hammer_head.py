"""Part 48, the hammer head: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): bare soft maple
(blender/cad_hammer.py), its grain along the head, so its tail and the round of its point show end grain."""

import bpy

import cad_hammer

NUMBER = "48"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the head (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, cad_hammer.wood(), lambda name: int(name in ("tail", "tip round")))
