"""Part 76, the plate's support dowels: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Plain maple,
end grain on the two ends and in the bore. UV seams on every feature's edge, then unwrapped."""

import bpy

import cad_hammer

NUMBER = "76"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses every dowel; returns what it did for each, for the report."""
    return cad_hammer.dress(objs, cad_hammer.wood(), lambda name: int(name in ("top", "end", "bore")))
