"""Part 47, the knuckle: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): leather all over
(blender/cad_hammer.py), its core within not a solid of its own."""

import bpy

import cad_hammer

NUMBER = "47"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the knuckle (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("leather", cad_hammer.LEATHER, 0.75)])
