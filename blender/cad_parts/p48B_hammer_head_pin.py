"""Part 48B, the pin across the hammer head: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): plain
steel (blender/cad_hammer.py)."""

import bpy

import cad_hammer

NUMBER = "48B"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the pin (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("head pin steel", cad_hammer.STEEL, 0.35, metallic=1.0)])
