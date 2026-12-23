"""Part 44A, the hammer's centre pin: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): plain
steel (blender/cad_hammer.py)."""

import bpy

import cad_hammer

NUMBER = "44A"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints it (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("centre pin steel", cad_hammer.STEEL, 0.35, metallic=1.0)])
