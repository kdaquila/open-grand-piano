"""Part 46A, the hammer shank's two bushings: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md): red
wool cloth (blender/cad_hammer.py)."""

import bpy

import cad_hammer

NUMBER = "46A"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints each bushing; returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("red bushing cloth", cad_hammer.CLOTH, 1.0, sheen=0.15)])
