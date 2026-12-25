"""The dressing of the plate's bolts and screws (parts 74 to 75B), shared by their scripts: bright steel, and on the
length the wood holds a thread, drawn as a bump and never as geometry: a machine bolt's, fine and even, running out at
its blunt end's plain chamfer, or a wood screw's, coarse and on down its point. The colours are for looks only."""

import math

import bpy

import cad_hammer

BRIGHT = (0.50, 0.51, 0.53)  # linear RGB: bright steel
THREADED = (0.34, 0.35, 0.37)


def threaded(pitch: float) -> bpy.types.Material:
    """Steel ridged every `pitch` mm up the bolt."""
    mat = cad_hammer.material("fastener steel, threaded", THREADED, 0.4, 1.0)
    tree = mat.node_tree
    assert tree is not None
    place = tree.nodes.new("ShaderNodeTexCoord")
    wave = tree.nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "Z"  # type: ignore[attr-defined]
    wave.inputs["Scale"].default_value = 2 * math.pi / 20 / (pitch / 1000)  # type: ignore[attr-defined]
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8  # type: ignore[attr-defined]
    bump.inputs["Distance"].default_value = 0.0002 * pitch  # type: ignore[attr-defined]
    tree.links.new(place.outputs["Object"], wave.inputs["Vector"])
    tree.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], tree.nodes["Principled BSDF"].inputs["Normal"])
    return mat


def dress(objs: list[bpy.types.Object], pitch: float) -> dict[str, object]:
    """Paints each one steel, what the wood holds threaded; returns what it did, for the report."""
    smooth = cad_hammer.material("fastener steel", BRIGHT, 0.28, 1.0)
    return cad_hammer.dress(objs, [smooth, threaded(pitch)], lambda name: int(name in ("side, held", "point")))
