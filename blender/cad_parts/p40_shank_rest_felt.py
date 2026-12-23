"""Part 40, the shank rest felt and its rail: its dressing in Blender (the CAD pipeline, .claude/rules/cad.md): the red
felt the understring felt is (blender/cad_felt.py), then its rail, bare maple with its grain across the keyboard
(blender/cad_hammer.py)."""

import bpy

import cad_felt
import cad_hammer

NUMBER = "40"


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Joins, tags, seams, unwraps and paints the felt and its rail, in the order cad/hinge.py lists them; returns what
    it did per solid, for the report."""
    felt, rail = objs
    return cad_hammer.dress([felt], [cad_felt.felt()]) | cad_hammer.dress(
        [rail], cad_hammer.wood(), lambda name: int(name.endswith(" end"))
    )
