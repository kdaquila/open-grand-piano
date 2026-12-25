"""Part 75, the plate bolts: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Bright
steel, the length in the rim threaded. UV seams on every feature's edge, then unwrapped."""

import bpy
import cad_fastener

NUMBER = "75"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses every one; returns what it did for each, for the report."""
    return cad_fastener.dress(objs, 1.25)  # mm: M8's coarse pitch, ISO 261
