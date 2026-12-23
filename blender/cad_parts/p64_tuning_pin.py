"""Part 64, middle C's tuning pins: their dressing in Blender (the CAD pipeline, .claude/rules/cad.md). Steel, in the
two finishes a tuning pin has: its threaded length ("side, threaded" and the tapered nose below it) dark and dull, its
smooth length, flats and crown bright. The thread itself, very fine and shallow, is drawn as a bump on the dark length,
never as geometry; its pitch is for looks only (no source gives one). UV seams on every feature's edge, then
unwrapped."""

import math

import bpy

import cad_hammer

NUMBER = "64"
BRIGHT = (0.55, 0.56, 0.58)  # linear RGB: smooth steel (for looks only)
DARK = (0.10, 0.10, 0.115)  # the threaded length, blued
PITCH = 0.4  # mm between the bump's ridges (for looks only)
TILT = math.radians(5.0)  # the ridges run square to the pins, which lean back this far


def threaded() -> bpy.types.Material:
    mat = cad_hammer.material("tuning pin steel, threaded", DARK, 0.5, 1.0)
    tree = mat.node_tree
    assert tree is not None
    place = tree.nodes.new("ShaderNodeTexCoord")
    turn = tree.nodes.new("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (-TILT, 0.0, 0.0)  # type: ignore[attr-defined]
    wave = tree.nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "Z"  # type: ignore[attr-defined]
    wave.inputs["Scale"].default_value = 2 * math.pi / 20 / (PITCH / 1000)  # type: ignore[attr-defined]
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6  # type: ignore[attr-defined]
    bump.inputs["Distance"].default_value = 0.0001  # type: ignore[attr-defined]
    tree.links.new(place.outputs["Object"], turn.inputs["Vector"])
    tree.links.new(turn.outputs["Vector"], wave.inputs["Vector"])
    tree.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], tree.nodes["Principled BSDF"].inputs["Normal"])
    return mat


def dress(objs: list[bpy.types.Object]) -> dict[str, object]:
    """Dresses every pin; returns what it did per pin, for the report."""
    smooth = cad_hammer.material("tuning pin steel, smooth", BRIGHT, 0.25, 1.0)
    dark = ("side, threaded", "nose", "nose round", "end")
    return cad_hammer.dress(objs, [smooth, threaded()], lambda name: int(name in dark))
