"""Part 62B, the rear felt: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md). A red felt strip woven
over and under the strings (blender/cad_felt.py): one material on every face, the felt's texture left out of the
solid and the shader alike. UV seams on every feature's edge (its wraps and runs), then unwrapped."""

import bpy

import cad_felt

NUMBER = "62B"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the felt (one solid); returns what it did, for the report."""
    return cad_felt.dress(objs)
