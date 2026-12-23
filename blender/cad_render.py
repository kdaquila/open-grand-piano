"""A CAD part's beauty render (the CAD pipeline, .claude/rules/cad.md), run through `uv run piano render <part>`:

    blender --background --factory-startup --python cad_render.py -- <parts> <files> [options]

<parts> is a part's number and <files> its glTF, or several of each that fit together (the hammer's: the numbers
joined by commas, the files by the system's path separator), which stand in one still, each in its place.
Imports each part's glTF (artifacts/mesh/), one object per solid, applies its own script
(blender/cad_parts/p<number>_*.py, whose dress(objects) joins, tags, seams, unwraps and paints every solid),
lights it and renders a still with Cycles. Options:

    --render out.png      the still (without it, only the dressing runs, and --report says what it did)
    --samples N           Cycles' samples (default 256), denoised
    --size WxH            the image (default 1600x1200)
    --view whole|side|top|front
                          the whole part (default), the whole part from its bass side (one long from front to rear), or
                          a close-up of its top quarter (the agraffe's head) or of the end nearest the keyboard (the
                          hammer shank's fork)
    --lifts mm,...        how far each part's anchor stands above where its mesh was built, in the parts' order (the
                          command line gives them), so parts of different anchors stand right to each other
    --report              print what the part's script did, as JSON, and check it (cad_dress.problems)
    --save out.blend      save the scene (to look at it in Blender; never committed)
"""

import json
import os
import sys
from dataclasses import dataclass
from typing import Any, cast

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cad_dress  # noqa: E402 (found through the path just added)


@dataclass
class Options:
    part: str
    glb: str
    render: str | None = None
    samples: int = 256
    size: str = "1600x1200"
    view: str = "whole"
    report: bool = False
    save: str | None = None
    lifts: tuple[float, ...] = ()


def parse(argv: list[str]) -> Options:
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    if len(args) < 2:
        raise SystemExit("Give the part's number and its glTF file")
    opts = Options(args[0], args[1])
    rest = iter(args[2:])
    for a in rest:
        if a == "--report":
            opts.report = True
            continue
        v = next(rest, None)
        if v is None:
            raise SystemExit(f"{a} needs a value")
        if a == "--render":
            opts.render = v
        elif a == "--samples":
            opts.samples = int(v)
        elif a == "--size":
            opts.size = v
        elif a == "--view":
            if v not in VIEWS:
                raise SystemExit(f"--view is one of {', '.join(VIEWS)}")
            opts.view = v
        elif a == "--lifts":
            opts.lifts = tuple(float(x) for x in v.split(","))
        elif a == "--save":
            opts.save = v
        else:
            raise SystemExit(f"Unknown option {a}")
    return opts


VIEWS = ("whole", "side", "top", "front")


def stage(objs: list[bpy.types.Object], opts: Options) -> None:
    """A studio: a dark floor under the part, Blender's own studio light for the world (its reflections in the
    brass), a large soft key light and a camera looking down on the head's front flat from the bass side."""
    scene = bpy.context.scene
    assert scene is not None
    corners = [obj.matrix_world @ Vector(c) for obj in objs for c in obj.bound_box]
    lo = Vector([min(c[k] for c in corners) for k in range(3)])
    hi = Vector([max(c[k] for c in corners) for k in range(3)])
    middle, size = (lo + hi) / 2, max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
    # The floor, a little under the shank's end.
    bpy.ops.mesh.primitive_plane_add(size=size * 40, location=(middle.x, middle.y, lo.z - size * 0.02))
    floor = bpy.context.active_object
    assert floor is not None
    mat = bpy.data.materials.new("floor")
    assert mat.node_tree is not None
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = 0.8  # type: ignore[attr-defined]
    floor.data.materials.append(mat)  # type: ignore[union-attr]
    # The world: Blender's bundled studio light (datafiles/studiolights/world), dimmed.
    world = bpy.data.worlds.new("studio")
    scene.world = world
    assert world.node_tree is not None
    env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    hdri = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "studiolights", "world", "studio.exr")
    env.image = bpy.data.images.load(hdri)  # type: ignore[attr-defined]
    background = world.node_tree.nodes["Background"]
    background.inputs["Strength"].default_value = 0.35  # type: ignore[attr-defined]
    world.node_tree.links.new(env.outputs["Color"], background.inputs["Color"])
    # The key light, above and to the treble side, and a camera from the front, bass side, above.
    key = cast(bpy.types.AreaLight, bpy.data.lights.new("key", "AREA"))
    key.energy = 2.5  # W, for a part a few centimetres across
    key.size = size * 3
    light = bpy.data.objects.new("key", key)
    scene.collection.objects.link(light)
    light.location = middle + Vector((size * 2.5, -size * 2.0, size * 3.0))
    light.rotation_euler = (middle - light.location).to_track_quat("-Z", "Y").to_euler()
    cam_data = bpy.data.cameras.new("camera")
    cam_data.lens = 100.0
    cam_data.clip_start, cam_data.clip_end = size / 20, size * 200  # the default 0.1 m would clip a small part
    cam = bpy.data.objects.new("camera", cam_data)
    scene.collection.objects.link(cam)
    toward = Vector((-0.5, -1.0, 0.45)).normalized()
    aim, reach = middle, size * 4.2
    if opts.view == "top":  # the top quarter of the part's height, from a little closer to level
        aim = Vector((middle.x, middle.y, hi.z - (hi.z - lo.z) / 6))
        reach, toward = size * 1.6, Vector((-0.45, -1.0, 0.3)).normalized()
    elif opts.view == "front":  # the end nearest the keyboard, as deep as the part is wide, from a little higher
        width = hi.x - lo.x
        ends = [c for c in (o.matrix_world @ v.co for o in objs for v in cast(bpy.types.Mesh, o.data).vertices)
                if c.y < lo.y + width]  # fmt: skip
        aim = sum(ends, Vector()) / len(ends)
        reach, toward = width * 9.0, Vector((-0.55, -1.0, 0.7)).normalized()
    elif opts.view == "side":  # the whole part from its bass side, so one long from front to rear isn't foreshortened
        reach, toward = size * 3.6, Vector((-1.0, -0.6, 0.4)).normalized()
    cam.location = aim + toward * reach
    cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    w, h = (int(v) for v in opts.size.split("x"))
    scene.render.resolution_x, scene.render.resolution_y = w, h
    cast(Any, scene.render).engine = "CYCLES"  # the stubs list only EEVEE (as kit.use_workbench says)
    cycles = cast(Any, scene).cycles  # Cycles' settings come with its add-on, which the stubs leave out
    cycles.samples = opts.samples
    cycles.use_denoising = True
    view = scene.view_settings
    assert view is not None
    cast(Any, view).view_transform = "AgX"  # the stubs list only "NONE" (as kit.use_workbench says)
    scene.render.film_transparent = False


def main() -> None:
    opts = parse(sys.argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs: list[bpy.types.Object] = []
    did: dict[str, object] = {}
    numbers = opts.part.split(",")
    lifts = opts.lifts or (0.0,) * len(numbers)
    for part, glb, lift in zip(numbers, opts.glb.split(os.pathsep), lifts, strict=True):
        solids = cad_dress.import_part(os.path.abspath(glb))
        did[part] = cad_dress.part_script(part).dress(solids)  # type: ignore[attr-defined]
        for obj in solids:
            obj.location.z += lift / 1000.0  # the model's y, in Blender's metres
        objs += solids
    bpy.context.view_layer.update()  # type: ignore[union-attr]  # so matrix_world has the lifts
    if opts.report:
        print("CAD dress:", json.dumps(did))
        found = [p for obj in objs for p in cad_dress.problems(obj)]
        for p in found:
            print(f"Error: {p}")
        if found:
            raise SystemExit(1)
    if opts.render:
        stage(objs, opts)
        scene = bpy.context.scene
        assert scene is not None
        scene.render.filepath = os.path.abspath(opts.render)
        bpy.ops.render.render(write_still=True)
    if opts.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opts.save))


main()
