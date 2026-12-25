"""Part 75A, the front edge bolts: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Bright
steel, the length in the pinblock threaded. UV seams on every feature's edge, then unwrapped."""

import bpy
import cad_fastener

NUMBER = "75A"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses every one; returns what it did for each, for the report."""
    return cad_fastener.dress(objs, 1.25)  # mm: M8's coarse pitch, ISO 261
