"""Part 48A, the hammer felt: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): white wool felt, new
and unvoiced (blender/cad_hammer.py)."""

import bpy

import cad_hammer

NUMBER = "48A"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the felt (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("hammer felt", cad_hammer.FELT, 1.0, sheen=0.2)])
