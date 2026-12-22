"""Part 62A, the understring felt: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Red woven felt
(blender/cad_felt.py): one material on every face, the weave left out of the solid and the shader alike. UV seams on
every feature's edge, then unwrapped."""

import bpy

import cad_felt

NUMBER = "62A"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the felt (one solid); returns what it did, for the report."""
    return cad_felt.dress(objs)
