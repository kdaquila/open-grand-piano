"""What Blender runs (through `uv run piano <drawing>`, see src/grandpiano/cli.py):

    blender [file.blend] --python main.py -- <drawing> [options]

With no options, the Blender window opens with the drawing built (or, given a .blend file, as it
was saved, without rebuilding it) and the Piano tab in the sidebar (N). Headless options:

    --report                 print what the build measured
    --render out.png         render a still: --view <view>, --engine workbench (the default: flat,
                             the materials' own colours) or eevee, --samples N, --size WxH
    --set key=value          a parameter, in its panel units (mm); repeatable
    --save out.blend         save the built scene
    --selftest               test the drawing and its Piano tab: headless, or in the window with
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))  # the repository, for the model package
import kit  # noqa: E402 (found through the paths just added)
import selftest  # noqa: E402

ENGINES = ("workbench", "eevee")


@dataclass
class Options:
    drawing: str
    sets: list[str] = field(default_factory=list)
    report: bool = False
    render: str | None = None
    selftest: bool = False
    save: str | None = None
    view: str | None = None
    engine: str = "workbench"
    samples: int | None = None
    size: str = "1600x1000"


def parse(argv: list[str]) -> Options:
    """The options after `--` on Blender's command line."""
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    if not args:
        raise SystemExit("Name the drawing: section")
    opts = Options(drawing=args[0])
    rest = iter(args[1:])

    def value(option: str) -> str:
        v = next(rest, None)
        if v is None:
            raise SystemExit(f"{option} needs a value")
        return v

    for a in rest:
        if a == "--report":
            opts.report = True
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
        else:
            raise SystemExit(f"Unknown option: {a}")
    if opts.engine not in ENGINES:
        raise SystemExit(f"No engine {opts.engine!r}: " + ", ".join(ENGINES))
    return opts


def apply_sets(drawing: kit.Drawing, scene: bpy.types.Scene, sets: list[str]) -> None:
    """Sets parameters given as key=value, in their panel units."""
    group = getattr(scene, kit.prop_name(drawing))
    units = {e[1]: e[7] for e in drawing.SCHEMA}
    for s in sets:
        key, _, v = s.partition("=")
        if key not in units:
            raise SystemExit(f"No parameter {key!r}: " + ", ".join(units))
        setattr(group, key, kit.to_stored(units[key], float(v)))


def clear_default_scene() -> None:
    """The startup file's cube, light and camera aren't part of the piano."""
    for name in ("Cube", "Light", "Camera"):
        o = bpy.data.objects.get(name)
        if o is not None and o.parent is None:
            bpy.data.objects.remove(o)


def find_camera(drawing: kit.Drawing, name: str) -> bpy.types.Object:
    """A named view's camera: its whole name, or else the start of it (case doesn't matter)."""
    exact = bpy.data.objects.get(next((c for c in drawing.CAMERAS if c.lower() == name.lower()), ""))
    if exact is not None:
        return exact
    for o in bpy.data.objects:
        if o.type == "CAMERA" and o.name.lower().startswith(name.lower()):
            return o
    raise SystemExit(f"No view {name!r}: " + ", ".join(drawing.CAMERAS))


def render(drawing: kit.Drawing, scene: bpy.types.Scene, opts: Options) -> None:
    """Renders a still from a named view to a PNG."""
    assert opts.render is not None
    w, _, h = opts.size.partition("x")
    scene.render.resolution_x, scene.render.resolution_y = int(w), int(h)
    scene.render.resolution_percentage = 100
    scene.camera = find_camera(drawing, opts.view or next(iter(drawing.CAMERAS)))
    for obj in scene.objects:  # the section's flat parts or the solids, and only a limited view's parts
        obj.hide_render = kit.view_hides(drawing, scene.camera.name, obj, bool(getattr(scene, kit.SHELL_PROP)))
    if opts.engine == "workbench":
        kit.use_workbench(scene)
        if kit.is_3d(drawing, scene.camera.name):
            kit.display_shading_of(scene).light = "STUDIO"
    else:
        scene.render.engine = "BLENDER_EEVEE"
        eevee = scene.eevee
        assert eevee is not None
        eevee.taa_render_samples = opts.samples or 32
    scene.render.filepath = os.path.abspath(opts.render)
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {scene.render.filepath}")


def show_piano_tab(drawing: kit.Drawing, view: bool) -> None:
    """Opens the sidebar on the Piano tab and, with `view`, looks at the whole section from the
    bass side, flat-shaded in the materials' colours (without looking through a camera)."""
    found = False
    wm = bpy.context.window_manager
    assert wm is not None
    first = bpy.data.objects[next(iter(drawing.CAMERAS))]
    camera = first.data
    assert isinstance(camera, bpy.types.Camera)
    for window in wm.windows:
        for area in window.screen.areas:
            space = area.spaces.active
            if not isinstance(space, bpy.types.SpaceView3D):
                continue
            space.show_region_ui = True
            if view:
                space.shading.type = "SOLID"
                space.shading.light = "FLAT"
                space.shading.color_type = "MATERIAL"
                space.overlay.show_ortho_grid = False
                space.overlay.show_floor = False
                space.overlay.show_axis_x = space.overlay.show_axis_y = False
                r3d = space.region_3d
                if r3d is not None:
                    r3d.view_perspective = "ORTHO"
                    r3d.view_rotation = first.rotation_euler.to_quaternion()
                    r3d.view_location = first.location + Vector((3.0, 0.0, 0.0))  # what the camera looks at
                    # In an orthographic view, the width shown is about the view distance times 1.1.
                    r3d.view_distance = camera.ortho_scale / 1.1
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


def setup(drawing: kit.Drawing, opts: Options, opened: bool) -> kit.Report | None:
    """Sets up the scene, applies --set, and builds the drawing (unless a saved file was opened
    without --set). Returns the report, if there is one."""
    scene = current_scene()
    if not opened:
        clear_default_scene()
    kit.setup_scene(scene)
    apply_sets(drawing, scene, opts.sets)
    if not opened or opts.sets:
        return kit.build(drawing, scene)
    return kit.stored_report(scene)


def setup_undoable(drawing: kit.Drawing, opts: Options) -> kit.Report | None:
    """setup() for a new window session. Blender starts the undo history when a file has loaded,
    from what the file holds; a script's build comes after that, so enough Ctrl+Z would take the
    whole drawing away. So the startup file is read again, and the drawing built as it loads."""
    reports: list[kit.Report | None] = []

    @persistent  # type: ignore[untyped-decorator]  # (untyped in the stubs) kept through the load
    def on_load(_file: str) -> None:
        bpy.app.handlers.load_post.remove(on_load)
        reports.append(setup(drawing, opts, opened=False))

    bpy.app.handlers.load_post.append(on_load)
    bpy.ops.wm.read_homefile(use_factory_startup=bpy.app.factory_startup)
    if not reports:
        raise SystemExit("The build failed (see the error above)")
    return reports[0]


def main() -> None:
    opts = parse(sys.argv)
    drawing = cast(kit.Drawing, importlib.import_module(opts.drawing))
    classes = kit.register(drawing)
    opened = bool(bpy.data.filepath)
    report = setup(drawing, opts, opened) if opened or bpy.app.background else setup_undoable(drawing, opts)
    scene = current_scene()
    if opts.report:
        print(kit.report_text(report) if report else "No report: the file was saved before any build")
    if opts.render:
        render(drawing, scene, opts)
    if opts.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opts.save))
    if opts.selftest:
        if bpy.app.background:
            sys.exit(selftest.headless(drawing, scene, classes))
        selftest.window(drawing)
    if not bpy.app.background:
        # The window and its sidebar are ready a moment after the script runs: until then,
        # try again.
        tries = [0]

        def later() -> float | None:
            tries[0] += 1
            try:
                show_piano_tab(drawing, view=not opened)
            # Until the sidebar has drawn once, its tab is read-only (AttributeError) or the
            # Piano tab isn't there yet (RuntimeError); the cameras may not exist yet (KeyError).
            except (AttributeError, RuntimeError, KeyError):
                return 0.5 if tries[0] < 20 else None
            return None

        bpy.app.timers.register(later, first_interval=0.5)


main()
