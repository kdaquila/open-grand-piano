"""Part 74, the nose bolts: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Bright
steel, the length in the beam threaded. UV seams on every feature's edge, then unwrapped."""

import bpy
import cad_fastener

NUMBER = "74"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses every one; returns what it did for each, for the report."""
    return cad_fastener.dress(objs, 1.5875)  # mm: 3/8-16 UNC: 16 to the inch
