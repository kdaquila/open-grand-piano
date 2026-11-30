"""What Blender runs (through `uv run cabinet <model>`, see src/cabinet/cli.py):

    blender [file.blend] --python main.py -- <model> [options]

With no options, the Blender window opens with the model built (or, given a .blend file, as it
was saved, without rebuilding it) and the Piano tab in the sidebar (N). Headless options:

    --report                 print the derived dimensions and the checks
    --render out.png         render a still: --view <camera>, --engine eevee|cycles,
                             --samples N, --size WxH
    --inspect                (with a .blend file) list how it differs from what the script builds
    --set key=value          a parameter, in its panel units (cm, degrees, %); repeatable
    --state key=value        a view switch, e.g. lid=open, fallboard=closed; repeatable
    --save out.blend         save the built scene
    --selftest               test the model and its Piano tab: headless, or in the window with
                             --enable-event-simulate (see selftest.py)
"""

import importlib
import os
import sys
from dataclasses import dataclass, field
from typing import Any, cast

import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edits
import kit
import selftest


@dataclass
class Options:
    model: str
    sets: list[str] = field(default_factory=list)
    states: list[str] = field(default_factory=list)
    report: bool = False
    render: str | None = None
    inspect: bool = False
    selftest: bool = False
    save: str | None = None
    view: str = "Three-quarter"
    engine: str = "eevee"
    samples: int | None = None
    size: str = "1600x1000"


def parse(argv: list[str]) -> Options:
    """The options after `--` on Blender's command line."""
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    if not args:
        raise SystemExit("Name the model: grand or upright")
    opts = Options(model=args[0])
    rest = iter(args[1:])

    def value(option: str) -> str:
        v = next(rest, None)
        if v is None:
            raise SystemExit(f"{option} needs a value")
        return v

    for a in rest:
        if a == "--report":
            opts.report = True
        elif a == "--inspect":
            opts.inspect = True
        elif a == "--selftest":
            opts.selftest = True
        elif a == "--render":
            opts.render = value(a)
        elif a == "--save":
            opts.save = value(a)
        elif a == "--view":
            opts.view = value(a)
        elif a == "--engine":
            opts.engine = value(a)
        elif a == "--samples":
            opts.samples = int(value(a))
        elif a == "--size":
            opts.size = value(a)
        elif a == "--set":
            opts.sets.append(value(a))
        elif a == "--state":
            opts.states.append(value(a))
        else:
            raise SystemExit(f"Unknown option: {a}")
    return opts


def apply_sets(model: kit.Model, scene: bpy.types.Scene, sets: list[str]) -> None:
    """Sets parameters given as key=value, in their panel units."""
    group = getattr(scene, kit.prop_name(model))
    units = {e[1]: e[7] for e in model.SCHEMA}
    for s in sets:
        key, _, v = s.partition("=")
        if key not in units:
            raise SystemExit(f"No parameter {key!r}")
        setattr(group, key, kit.to_stored(units[key], float(v)))


def apply_states(model: kit.Model, scene: bpy.types.Scene, states: list[str]) -> None:
    """Sets view switches given as key=value (wall=hide, lid=open ...)."""
    view = getattr(scene, kit.state_name(model))
    for s in states:
        key, _, v = s.partition("=")
        if key == "wall":
            view.show_wall = v.lower() in ("1", "true", "yes", "show", "on")
        else:
            setattr(view, key, v.upper())


def clear_default_scene() -> None:
    """The startup file's cube, light and camera aren't part of the piano."""
    for name in ("Cube", "Light", "Camera"):
        o = bpy.data.objects.get(name)
        if o is not None and o.parent is None:
            bpy.data.objects.remove(o)


def find_camera(name: str) -> bpy.types.Object:
    """A named camera, by the start of its name (case doesn't matter)."""
    for o in bpy.data.objects:
        if o.type == "CAMERA" and o.name.lower().startswith(name.lower()):
            return o
    raise SystemExit(f"No camera {name!r}: " + ", ".join(kit.CAMERAS))


def render(scene: bpy.types.Scene, opts: Options) -> None:
    """Renders a still from a named camera to a PNG."""
    assert opts.render is not None
    w, _, h = opts.size.partition("x")
    scene.render.resolution_x, scene.render.resolution_y = int(w), int(h)
    scene.render.resolution_percentage = 100
    scene.camera = find_camera(opts.view)
    if opts.engine == "cycles":
        # The engine enum lists what's registered at runtime; the stubs only know EEVEE.
        cast(Any, scene.render).engine = "CYCLES"
        cycles = cast(Any, scene).cycles  # Cycles' settings come from its add-on, not in the stubs
        cycles.samples = opts.samples or 128
        cycles.use_denoising = True
        try:
            prefs = cast(Any, bpy.context.preferences).addons["cycles"].preferences
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            cycles.device = "GPU"
        except Exception:  # no supported GPU: render on the CPU
            cycles.device = "CPU"
    elif opts.engine == "workbench":
        cast(Any, scene.render).engine = "BLENDER_WORKBENCH"
    else:
        scene.render.engine = "BLENDER_EEVEE"
        eevee = scene.eevee
        assert eevee is not None
        eevee.taa_render_samples = opts.samples or 64
    scene.render.filepath = os.path.abspath(opts.render)
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {scene.render.filepath}")


def inspect(model: kit.Model, scene: bpy.types.Scene) -> None:
    """Prints how the open .blend differs from what the script builds (see edits.differences)."""
    params, parts = edits.differences(model, scene)
    print("Parameters changed from their defaults:")
    for line in params or ["none"]:
        print(f"  {line}")
    print("\nParts (Blender axes: x to the treble, y away from the player, z up):")
    for line in parts or ["no differences"]:
        print(f"  {line}")


def show_piano_tab(view: bool) -> None:
    """Opens the sidebar on the Piano tab and, with `view`, points the 3D viewport the way the
    three-quarter camera looks (without looking through it)."""
    cam = bpy.data.objects["Three-quarter"]
    found = False
    wm = bpy.context.window_manager
    assert wm is not None
    for window in wm.windows:
        for area in window.screen.areas:
            space = area.spaces.active
            if not isinstance(space, bpy.types.SpaceView3D):
                continue
            space.show_region_ui = True
            r3d = space.region_3d
            if view and r3d is not None:
                space.clip_start = 0.01
                space.clip_end = 100
                r3d.view_perspective = "PERSP"
                target = Vector(kit.bv((0, 0.6, 0)))
                r3d.view_location = target
                r3d.view_rotation = cam.rotation_euler.to_quaternion()
                r3d.view_distance = (cam.location - target).length
            for region in area.regions:
                if region.type == "UI":
                    # The tabs are the panels' categories, known only at runtime.
                    cast(Any, region).active_panel_category = "Piano"
                    found = found or cast(Any, region).active_panel_category == "Piano"
            area.tag_redraw()
    if not found:
        raise RuntimeError("The sidebar has no Piano tab yet")


def current_scene() -> bpy.types.Scene:
    """The current scene (always there while the script runs)."""
    scene = bpy.context.scene
    assert scene is not None
    return scene


def setup(model: kit.Model, opts: Options, opened: bool) -> kit.Report | None:
    """Sets up the scene, applies --set and --state, and builds the model (or, in an opened file,
    poses it). Returns the report, if there is one."""
    scene = current_scene()
    if not opened:
        clear_default_scene()
    kit.setup_scene(scene)
    apply_sets(model, scene, opts.sets)
    apply_states(model, scene, opts.states)
    if opts.inspect:
        return None
    if not opened or opts.sets:
        return kit.build(model, scene)
    kit.apply_view(model, scene)
    return kit.stored_report(scene)


def setup_undoable(model: kit.Model, opts: Options) -> kit.Report | None:
    """setup() for a new window session. Blender starts the undo history when a file has loaded,
    from what the file holds; a script's build comes after that, so enough Ctrl+Z would take the
    whole piano away. So the startup file is read again, and the piano built as it loads."""
    reports: list[kit.Report | None] = []

    @persistent  # type: ignore[untyped-decorator]  # (untyped in the stubs) kept through the load
    def on_load(_file: str) -> None:
        bpy.app.handlers.load_post.remove(on_load)
        reports.append(setup(model, opts, opened=False))

    bpy.app.handlers.load_post.append(on_load)
    bpy.ops.wm.read_homefile(use_factory_startup=bpy.app.factory_startup)
    if not reports:
        raise SystemExit("The build failed (see the error above)")
    return reports[0]


def main() -> None:
    opts = parse(sys.argv)
    model = cast(kit.Model, importlib.import_module(opts.model))
    classes = kit.register(model)
    opened = bool(bpy.data.filepath)
    if opts.inspect:
        if not opened:
            raise SystemExit("--inspect needs a .blend file")
        setup(model, opts, opened)
        inspect(model, current_scene())
        return
    report = setup(model, opts, opened) if opened or bpy.app.background else setup_undoable(model, opts)
    scene = current_scene()
    if opts.report:
        print(kit.report_text(report) if report else "No report: the file was saved before any build")
    if opts.render:
        render(scene, opts)
    if opts.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opts.save))
    if opts.selftest:
        if bpy.app.background:
            sys.exit(selftest.headless(model, scene, classes))
        selftest.window(model)
    if not bpy.app.background:
        # The window and its sidebar are ready a moment after the script runs: until then,
        # try again.
        tries = [0]

        def later() -> float | None:
            tries[0] += 1
            try:
                show_piano_tab(view=not opened)
            # Until the sidebar has drawn once, its tab is read-only (AttributeError) or the
            # Piano tab isn't there yet (RuntimeError); the camera may not exist yet (KeyError).
            except (AttributeError, RuntimeError, KeyError):
                return 0.5 if tries[0] < 20 else None
            return None

        bpy.app.timers.register(later, first_interval=0.5)


main()
