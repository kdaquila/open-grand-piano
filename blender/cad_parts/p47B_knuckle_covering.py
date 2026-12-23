"""Part 47B, the knuckle's covering: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): leather all over
(blender/cad_hammer.py), though its inside is felt."""

import bpy

import cad_dress
import cad_hammer

NUMBER = "47B"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the covering (one solid); returns what it did, for the report."""
    return cad_hammer.dress(objs, [cad_hammer.material("leather", cad_dress.BUCKSKIN, cad_dress.BUCKSKIN_ROUGH)])
