"""Part 62B, the rear felt: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Red woven felt
(blender/cad_felt.py), its bores as the rest: one material on every face, the weave left out of the solid and the
shader alike. UV seams on every feature's edge and each bore's own seam, then unwrapped."""

import bpy

import cad_felt

NUMBER = "62B"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the felt (one solid); returns what it did, for the report."""
    return cad_felt.dress(objs)
