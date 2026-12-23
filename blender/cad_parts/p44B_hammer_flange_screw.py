"""Part 44B, the hammer flange's screw: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): plain
steel (blender/cad_hammer.py)."""

import bpy

import cad_hammer

NUMBER = "44B"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints it (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("flange screw steel", cad_hammer.STEEL, 0.35, metallic=1.0)])
