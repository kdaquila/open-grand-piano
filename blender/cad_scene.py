"""The CAD parts' assembly scene (the CAD pipeline, .claude/rules/cad.md; .claude/rules/blender.md), run
through `uv run piano open`:

    blender [--background] --factory-startup --python cad_scene.py -- <plan.json> [option]

Imports every CAD part's glTF (artifacts/mesh/), each glTF node (a part's solid) one object, in its place
in the piano (the glTF's axes put it where it's drawn, Blender = model (z, x, y)/1000, and the plan's lift moves it
with its anchor), dresses each with its
part's own script (blender/cad_parts/), and files it in its system's collection. A plain studio (Blender's
bundled studio light for the world) and a floor at the model's floor (z = 0). The sidebar's Piano tab has
one button, Hide/show the case, which hides or shows the systems in CASE_SYSTEMS and the floor.

The plan (written by the command line from the model's data and artifacts/manifest.json) is JSON:
{"systems": [[key, label], ...], "parts": [{"number", "name", "system", "glb", "lift"}, ...],
"stand_ins": [...]}. Options:

    --selftest            headless: build, file the plan's stand-ins (the test-only parts) in the case, check
                          every part is in, dressed and filed, and that the button hides and shows the right ones
    --screenshot out.png  in the window: show the Piano tab, save a screenshot of the window, and quit
"""

import json
import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, Literal, cast

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cad_dress  # noqa: E402 (found through the path just added)

# The systems the case button hides, with the floor: what stands between the eye and the inside.
CASE_SYSTEMS = ("case", "lid", "legs")
ROOT = "Piano"  # the collection holding one collection per system
FLOOR = "Floor"  # the floor's own collection, hidden with the case
FLOOR_SIZE = 6.0  # m: the plane's side, well past a concert grand's 2.7 m
STAND_IN_SYSTEM = "case"  # where the self-test files the test-only parts (cad/sample.py), its stand-ins


@dataclass(frozen=True)
class PlanPart:
    number: str
    name: str
    system: str
    glb: str
    lift: float = 0.0  # mm: how far its anchor stands above where its mesh was built


@dataclass(frozen=True)
class Plan:
    systems: list[tuple[str, str]]  # (key, label), in the model's order
    parts: list[PlanPart]
    stand_ins: list[PlanPart]  # the test-only parts, for the self-test alone

    def label(self, system: str) -> str:
        return dict(self.systems)[system]


def read_plan(path: str) -> Plan:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    systems = [(str(k), str(v)) for k, v in data["systems"]]
    parts = [PlanPart(str(p["number"]), str(p["name"]), str(p["system"]), str(p["glb"]), float(p["lift"]))
             for p in data["parts"]]  # fmt: skip
    keys = {k for k, _ in systems}
    for p in parts:
        if p.system not in keys:
            raise SystemExit(f"part {p.number}: its system {p.system!r} isn't one of {sorted(keys)}")
    stand_ins = [
        PlanPart(str(p["number"]), str(p["name"]), STAND_IN_SYSTEM, str(p["glb"])) for p in data.get("stand_ins", [])
    ]
    return Plan(systems, parts, stand_ins)


def parse(argv: list[str]) -> tuple[str, bool, str | None]:
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    if not args:
        raise SystemExit("Give the scene's plan (JSON)")
    selftest, screenshot = False, None
    rest = iter(args[1:])
    for a in rest:
        if a == "--selftest":
            selftest = True
        elif a == "--screenshot":
            screenshot = next(rest, None)
            if screenshot is None:
                raise SystemExit("--screenshot needs a file")
        else:
            raise SystemExit(f"Unknown option {a}")
    return args[0], selftest, screenshot


def current_scene() -> bpy.types.Scene:
    scene = bpy.context.scene
    assert scene is not None
    return scene


def collection_name(plan: Plan, system: str) -> str:
    return plan.label(system)


def build_collections(plan: Plan) -> None:
    """The Piano collection, holding one collection per system (all eight, in the model's order, so a new
    part lands in its place), and the floor's."""
    scene = current_scene()
    root = bpy.data.collections.new(ROOT)
    scene.collection.children.link(root)
    for key, _ in plan.systems:
        root.children.link(bpy.data.collections.new(collection_name(plan, key)))
    scene.collection.children.link(bpy.data.collections.new(FLOOR))


def add_part(plan: Plan, part: PlanPart) -> list[bpy.types.Object]:
    """Imports one part's glTF (cad_dress.import_part: one object per solid, bass first), moves its objects into
    its system's collection, lifts them to where its anchor stands, and dresses them with the part's own script; tags
    each with its part's number and system (custom properties), for the self-test and for whoever looks."""
    into = bpy.data.collections[collection_name(plan, part.system)]
    objects = cad_dress.import_part(part.glb)
    for obj in objects:
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        into.objects.link(obj)
        obj.location.z += part.lift / 1000.0  # the model's y, in Blender's metres
    cad_dress.part_script(part.number).dress(objects)  # type: ignore[attr-defined]
    for obj in objects:
        obj["cad_part"] = part.number
        obj["cad_system"] = part.system
    return objects


def studio() -> None:
    """Blender's bundled studio light for the world, and a matt grey floor at the model's floor (z = 0)."""
    scene = current_scene()
    world = bpy.data.worlds.new("studio")
    scene.world = world
    assert world.node_tree is not None
    env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    hdri = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "studiolights", "world", "studio.exr")
    env.image = bpy.data.images.load(hdri)  # type: ignore[attr-defined]
    background = world.node_tree.nodes["Background"]
    world.node_tree.links.new(env.outputs["Color"], background.inputs["Color"])
    mesh = bpy.data.meshes.new(FLOOR)
    h = FLOOR_SIZE / 2
    mesh.from_pydata([(-h, -h, 0.0), (h, -h, 0.0), (h, h, 0.0), (-h, h, 0.0)], [], [(0, 1, 2, 3)])
    mat = bpy.data.materials.new("floor")
    assert mat.node_tree is not None
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.18, 0.18, 0.19, 1.0)  # type: ignore[attr-defined]
    bsdf.inputs["Roughness"].default_value = 0.8  # type: ignore[attr-defined]
    mesh.materials.append(mat)
    floor = bpy.data.objects.new(FLOOR, mesh)
    bpy.data.collections[FLOOR].objects.link(floor)


def layer_collections(layer: bpy.types.LayerCollection) -> Iterator[bpy.types.LayerCollection]:
    yield layer
    for child in layer.children:
        yield from layer_collections(child)


def case_layers(scene: bpy.types.Scene) -> list[bpy.types.LayerCollection]:
    """The view layer's collections the case button hides: the case systems' (found by the systems the
    scene's plan stored) and the floor's."""
    names = {*cast(Any, scene).get("cad_case_collections", []), FLOOR}
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    return [lc for lc in layer_collections(view_layer.layer_collection) if lc.name in names]


def case_hidden(scene: bpy.types.Scene) -> bool:
    layers = case_layers(scene)
    return bool(layers) and all(lc.hide_viewport for lc in layers)


def set_case_hidden(scene: bpy.types.Scene, hidden: bool) -> None:
    for lc in case_layers(scene):
        lc.hide_viewport = hidden


class PIANO_OT_toggle_case(bpy.types.Operator):
    """Hide or show the case, the lid and desk, the legs and the floor, to look inside"""

    bl_idname = "piano.toggle_case"
    bl_label = "Hide/show the case"

    def execute(
        self, context: bpy.types.Context
    ) -> set[Literal["RUNNING_MODAL", "CANCELLED", "FINISHED", "PASS_THROUGH", "INTERFACE"]]:
        scene = context.scene
        assert scene is not None
        set_case_hidden(scene, not case_hidden(scene))
        return {"FINISHED"}


class PIANO_PT_assembly(bpy.types.Panel):
    """The sidebar's Piano tab: the one button."""

    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Piano"
    bl_label = "Piano"
    bl_idname = "PIANO_PT_assembly"

    def draw(self, context: bpy.types.Context) -> None:
        scene = context.scene
        layout = self.layout
        if scene is None or layout is None:
            return
        hidden = case_hidden(scene)
        col = layout.column()
        col.scale_y = 1.4
        col.operator(
            PIANO_OT_toggle_case.bl_idname,
            text="Show the case" if hidden else "Hide the case",
            icon="HIDE_ON" if hidden else "HIDE_OFF",
        )
        count = int(cast(Any, scene).get("cad_part_count", 0))
        layout.label(text=f"{count} CAD part{'' if count == 1 else 's'} in place")


CLASSES = (PIANO_OT_toggle_case, PIANO_PT_assembly)


def build(plan: Plan) -> list[bpy.types.Object]:
    """The whole scene, in the factory start-up file emptied (not reloaded, which in a window leaves the script's
    context without its view layer); returns the parts' objects."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)
    scene = current_scene()
    build_collections(plan)
    objects = [obj for part in plan.parts for obj in add_part(plan, part)]
    studio()
    scene["cad_case_collections"] = [collection_name(plan, k) for k in CASE_SYSTEMS]
    scene["cad_part_count"] = len(plan.parts)
    return objects


def selftest(plan: Plan) -> int:
    """Builds the scene with the test-only parts (the plan's stand-ins, T1's four solids) filed in the case,
    then checks that every part is in, every solid dressed and in its system's collection, and that the button
    hides the case systems and the floor and nothing else, and shows them again. Returns the exit code."""
    if not plan.parts or not plan.stand_ins:
        print("Error: the plan needs CAD parts and the test-only parts as stand-ins")
        return 1
    objects = build(plan)
    objects += [obj for part in plan.stand_ins for obj in add_part(plan, part)]
    scene = current_scene()
    found: list[str] = []
    for part in [*plan.parts, *plan.stand_ins]:
        mine = [o for o in objects if o["cad_part"] == part.number and o["cad_system"] == part.system]
        if not mine:
            found.append(f"part {part.number} ({part.system}): not in the scene")
        for obj in mine:
            if collection_name(plan, part.system) not in {c.name for c in obj.users_collection}:
                found.append(f"{obj.name}: not in its system's collection, {collection_name(plan, part.system)}")
            found += cad_dress.problems(obj)
    floor = bpy.data.objects[FLOOR]
    view_layer = bpy.context.view_layer
    assert view_layer is not None

    def hidden_now() -> set[str]:
        return {o.name for o in [*objects, floor] if not o.visible_get(view_layer=view_layer)}

    def in_case(o: bpy.types.Object) -> bool:
        return o is floor or o["cad_system"] in CASE_SYSTEMS

    expected = {o.name for o in [*objects, floor] if in_case(o)}
    if hidden_now():
        found.append(f"hidden before the button: {sorted(hidden_now())}")
    bpy.ops.piano.toggle_case()  # type: ignore[attr-defined]
    if hidden_now() != expected or not case_hidden(scene):
        found.append(f"the button hid {sorted(hidden_now())}, not {sorted(expected)}")
    bpy.ops.piano.toggle_case()  # type: ignore[attr-defined]
    if hidden_now() or case_hidden(scene):
        found.append(f"the button didn't show the case again: {sorted(hidden_now())} still hidden")
    print("CAD scene:", json.dumps({"parts": len(plan.parts) + len(plan.stand_ins), "objects": len(objects),
                                    "hidden by the button": sorted(expected)}))  # fmt: skip
    for p in found:
        print(f"Error: {p}")
    return 1 if found else 0


def show(objects: list[bpy.types.Object], screenshot: str | None) -> None:
    """In the window, once it has drawn: the sidebar open on the Piano tab, the view framing the parts in
    Material Preview lit by the scene's world; with a screenshot, saves it and quits."""
    tries = [0]

    def later() -> float | None:
        tries[0] += 1
        try:
            look(objects)
        # Until the sidebar has drawn once, its tab is read-only (AttributeError) or the Piano tab isn't
        # there yet (RuntimeError).
        except (AttributeError, RuntimeError) as e:
            if tries[0] < 20:
                return 0.5
            # Ten seconds on, it isn't the sidebar still drawing: say so, and never leave a screenshot's
            # window open for good.
            print(f"Error: the window's Piano tab couldn't be shown: {e!r}", flush=True)
            if screenshot:
                os._exit(1)  # quit_blender has no exit code
            return None
        if screenshot:
            bpy.app.timers.register(lambda: shoot(screenshot), first_interval=1.5)
        return None

    bpy.app.timers.register(later, first_interval=0.5)


def look(objects: list[bpy.types.Object]) -> None:
    wm = bpy.context.window_manager
    assert wm is not None
    found = False
    for window in wm.windows:
        screen = window.screen
        if screen is None:
            continue
        for area in screen.areas:
            space = area.spaces.active
            if not isinstance(space, bpy.types.SpaceView3D):
                continue
            space.show_region_ui = True
            space.clip_start, space.clip_end = 0.001, 100.0  # m: a part is centimetres across, the piano metres
            shading = cast(Any, space.shading)
            shading.type = "MATERIAL"
            shading.use_scene_world = True
            overlay = space.overlay
            overlay.show_floor = overlay.show_axis_x = overlay.show_axis_y = False  # the floor plane is the floor
            for region in area.regions:
                if region.type == "UI":
                    # The tabs are the panels' categories, known only at runtime.
                    cast(Any, region).active_panel_category = "Piano"
                    found = found or cast(Any, region).active_panel_category == "Piano"
            window_region = next(r for r in area.regions if r.type == "WINDOW")
            for obj in bpy.data.objects:
                obj.select_set(obj in objects)
            with bpy.context.temp_override(window=window, area=area, region=window_region):
                bpy.ops.view3d.view_selected()
            for obj in objects:
                obj.select_set(False)
            area.tag_redraw()
    if not found:
        raise RuntimeError("The sidebar has no Piano tab yet")


def shoot(path: str) -> None:
    wm = bpy.context.window_manager
    assert wm is not None
    window = wm.windows[0]
    with bpy.context.temp_override(window=window):
        bpy.ops.screen.screenshot(filepath=path)
    print(f"screenshot {path}")
    bpy.ops.wm.quit_blender()


def main() -> None:
    plan_path, selftest_mode, screenshot = parse(sys.argv)
    if selftest_mode and not bpy.app.background:
        raise SystemExit("--selftest runs headless: start Blender with --background")
    plan = read_plan(plan_path)
    preferences = bpy.context.preferences
    if preferences is not None:
        preferences.view.show_splash = False  # read after the script runs; with --factory-startup, never saved
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if selftest_mode:
        sys.exit(selftest(plan))
    objects = build(plan)
    if not bpy.app.background:
        show(objects, os.path.abspath(screenshot) if screenshot else None)


main()
