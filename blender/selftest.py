"""The drawing's self-test, run by `uv run piano <drawing> --selftest` (see src/grandpiano/cli.py),
which runs Blender twice:

- **Headless** (`headless`): the scene's settings, every part of the model drawn once, in its
  system's collection, with its facts and materials; every parameter at its minimum and maximum
  (each build must finish, leave valid meshes, change the drawing, and put every part where the
  model puts it: moved with its anchor, and the string path drawn from its parameters); the Piano
  tab's operators; and every panel drawn against a stand-in layout that checks each property,
  operator, icon and argument it's given.
- **In the window** (`window`), with Blender's simulated events (--enable-event-simulate): the
  Piano tab's own sliders are found with WindowManager.try_activate_rna_button and worked with
  simulated keys and the mouse wheel; the operators run from the F3 search, as a person would find
  them; Ctrl+Z undoes. Screenshots are saved for a look.

Blender prints errors in callbacks and drawing without stopping, so the launcher also fails the run
on any traceback or error in Blender's output.
"""

import json
import math
import os
import sys
import tempfile
import time
import traceback
from collections.abc import Callable, Generator, Iterable
from types import SimpleNamespace
from typing import Any, cast

import bpy

import kit
from model import section
from model.section import PARTS, SYSTEMS, anchor_offsets

# Where the window test saves its screenshots.
SHOTS = os.path.join(tempfile.gettempdir(), "open-grand-piano-selftest")


class Results:
    """Counts the checks; prints each failure as it happens."""

    def __init__(self) -> None:
        self.passed = 0
        self.failures: list[str] = []

    def check(self, ok: bool, what: str) -> bool:
        if ok:
            self.passed += 1
        else:
            self.failures.append(what)
            print(f"FAIL {what}", flush=True)
        return ok

    def crashed(self, what: str) -> None:
        traceback.print_exc()
        self.check(False, f"{what}: raised an exception (traceback above)")

    def summary(self, part: str) -> int:
        """Prints the totals; returns the exit code."""
        total = self.passed + len(self.failures)
        if self.failures:
            print(f"\nSelftest ({part}): {len(self.failures)} of {total} checks failed:", flush=True)
            for f in self.failures:
                print(f"  {f}", flush=True)
            return 1
        print(f"\nSelftest ({part}): all {total} checks pass", flush=True)
        return 0


# ---------- What every build must leave true ----------


def part_objects(key: str = "part_id") -> dict[str, bpy.types.Object]:
    """The built parts' flat objects (or with key "solid_of", their solids), by part number."""
    root = bpy.data.collections.get(kit.ROOT)
    objects: list[bpy.types.Object] = list(root.all_objects) if root else []
    return {str(o[key]): o for o in objects if o.get(key) is not None}


# The parts drawn in the section (the rest, like the legs, are off middle C's slice and only in 3D).
FLAT = {p.id for p in PARTS if section.part_outlines(p, 0.0)}


def positions() -> dict[str, tuple[float, float]]:
    """The middle of each part's bounding box in the section's axes (mm), as drawn (posed by its
    pivot, if it has one), by part number."""
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    view_layer.update()  # matrix_world is stale until the scene is evaluated
    out: dict[str, tuple[float, float]] = {}
    for pid, o in part_objects().items():
        me = o.data
        assert isinstance(me, bpy.types.Mesh)
        pts = [o.matrix_world @ v.co for v in me.vertices]
        ys, zs = [p.y / kit.MM for p in pts], [p.z / kit.MM for p in pts]
        out[pid] = ((min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    return out


def first_shape_key(drawing: kit.Drawing) -> str:
    """The first slider that changes the drawing's shapes (not a Pose one)."""
    return str(next(e[1] for e in drawing.SCHEMA if e[1] not in drawing.POSE_KEYS))


def placed(r: "Results", values: dict[str, float], what: str) -> None:
    """Checks every part is drawn where the model puts it, for the values."""
    after, model = positions(), expected(values)
    wrong = [p for p in model if math.dist(after[p], model[p]) > 1e-3]
    r.check(not wrong, f"{what}: parts not where the model puts them: {wrong[:5]}")


def expected(values: dict[str, float]) -> dict[str, tuple[float, float]]:
    """Where the model puts each part's origin (the middle of its outlines' bounding box, as
    kit.flat_object sets it), by part number."""
    moved = anchor_offsets(values)
    out: dict[str, tuple[float, float]] = {}
    for p in section.parts(values):
        pts = [pt for _, loop in section.part_outlines(p, moved[p.anchor]) for pt in loop]
        if not pts:
            continue  # only in 3D
        xs, ys = [x for x, _ in pts], [y for _, y in pts]
        out[p.id] = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    return out


def mesh_errors() -> list[str]:
    """The parts whose meshes are broken: repaired by Blender as they were built (kit.REPAIRED),
    with coordinates that aren't finite, or with faces of no area (collapsed)."""
    root = bpy.data.collections.get(kit.ROOT)
    bad = [f"{name} (repaired)" for name in kit.REPAIRED]
    objects: list[bpy.types.Object] = list(root.all_objects) if root else []
    for o in objects:
        me = o.data
        if not isinstance(me, bpy.types.Mesh):
            continue
        if not all(math.isfinite(c) for v in me.vertices for c in v.co.to_tuple()):
            bad.append(f"{o.name} (not finite)")
        else:
            flat = sum(1 for p in me.polygons if p.area < 1e-12)
            if flat:
                bad.append(f"{o.name} ({flat} faces of no area)")
    return bad


def piano_ops() -> Any:
    """The Piano tab's operators (bpy.ops.piano), registered at runtime, so unknown to the stubs."""
    return cast(Any, bpy.ops).piano


# ---------- A stand-in for a panel's layout ----------

# The stubs leave out bl_rna.functions.
LAYOUT_FUNCTIONS = cast(Any, bpy.types.UILayout.bl_rna).functions
LAYOUT_PROPERTIES = bpy.types.UILayout.bl_rna.properties


def operator_type(idname: str) -> Any:
    """The RNA type of an operator ("piano.rebuild"), or None if there's no such operator."""
    module, _, name = idname.partition(".")
    try:
        return getattr(getattr(bpy.ops, module), name).get_rna_type()
    except (AttributeError, KeyError):
        return None


class OperatorProps:
    """Stands in for the properties an operator button sets: only the operator's own."""

    _results: Results
    _where: str
    _rna: Any

    def __init__(self, results: Results, where: str, rna: Any) -> None:
        object.__setattr__(self, "_results", results)
        object.__setattr__(self, "_where", where)
        object.__setattr__(self, "_rna", rna)

    def __setattr__(self, name: str, value: Any) -> None:
        rna = self._rna
        self._results.check(
            rna is None or name in rna.properties, f"{self._where}: operator {rna.identifier} has no property {name!r}"
        )


class Layout:
    """Stands in for a panel's UILayout while its draw() runs headless. Checks each call against
    what UILayout declares: the function, its arguments' names and enum values (icons too), the
    properties given to prop() and the operators given to operator(). (Blender itself only prints
    a warning for most of these and draws the panel without the button.)"""

    _results: Results
    _where: str

    def __init__(self, results: Results, where: str) -> None:
        object.__setattr__(self, "_results", results)
        object.__setattr__(self, "_where", where)

    def __setattr__(self, name: str, value: Any) -> None:
        self._results.check(name in LAYOUT_PROPERTIES, f"{self._where}: UILayout has no attribute {name!r}")

    def __getattr__(self, name: str) -> Callable[..., Any]:
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *args, **kwargs: self._call(name, args, kwargs)

    def _call(self, name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
        r, where = self._results, self._where
        f = LAYOUT_FUNCTIONS.get(name)
        if not r.check(f is not None, f"{where}: UILayout has no function {name!r}"):
            return Layout(r, where)
        assert f is not None
        inputs = {p.identifier: p for p in f.parameters if not p.is_output}
        given = dict(zip(inputs, args, strict=False)) | kwargs
        r.check(len(args) <= len(inputs), f"{where}: {name}() given too many arguments")
        for key, v in given.items():
            p = inputs.get(key)
            if not r.check(p is not None, f"{where}: {name}() has no argument {key!r}"):
                continue
            assert p is not None
            if p.type == "ENUM" and isinstance(v, str) and not p.is_enum_flag:
                items = {i.identifier for i in cast(Any, p).enum_items}
                r.check(v in items, f"{where}: {name}({key}={v!r}) isn't one of its choices")
        missing = [k for k, p in inputs.items() if p.is_required and k not in given]
        r.check(not missing, f"{where}: {name}() missing {missing}")
        if name == "prop" and "data" in given and "property" in given:
            data, prop = given["data"], given["property"]
            r.check(
                prop in data.bl_rna.properties, f"{where}: prop(): {data.bl_rna.identifier} has no property {prop!r}"
            )
        if name == "operator" and "operator" in given:
            rna = operator_type(given["operator"])
            r.check(rna is not None, f"{where}: operator(): no operator {given['operator']!r}")
            return OperatorProps(r, where, rna)
        outputs = [p for p in f.parameters if p.is_output]
        if outputs and outputs[0].type == "POINTER":
            return Layout(r, where)
        return None


def draw_panels(results: Results, classes: Iterable[type]) -> None:
    """Draws each of the tab's panels (header and body) against the stand-in layout."""
    for cls in classes:
        if not issubclass(cls, bpy.types.Panel):
            continue
        for method in ("draw_header", "draw"):
            fn = cls.__dict__.get(method)
            if fn is None:
                continue
            where = f"{cls.__name__}.{method}"
            panel = SimpleNamespace(layout=Layout(results, where))
            try:
                fn(panel, bpy.context)
                results.check(True, where)
            except Exception:
                results.crashed(where)


# ---------- Headless ----------


# ---------- Headless ----------


def headless(drawing: kit.Drawing, scene: bpy.types.Scene, classes: list[type]) -> int:
    """The headless self-test, on a freshly built scene. Returns the exit code."""
    r = Results()
    group = getattr(scene, kit.prop_name(drawing))
    defaults = kit.defaults(drawing.SCHEMA)

    print("Selftest: the scene", flush=True)
    engine: str = scene.render.engine  # the stubs only know EEVEE; Workbench registers at runtime
    r.check(engine == "BLENDER_WORKBENCH", f"the scene renders with {engine}, not Workbench")
    shading = kit.display_shading_of(scene)
    r.check(shading.light == "FLAT" and shading.color_type == "MATERIAL", "renders aren't flat, in material colours")
    transform: str = cast(Any, kit.view_settings_of(scene)).view_transform
    r.check(transform == "Standard", f"colours are tone-mapped ({transform})")
    r.check(cast(Any, scene.unit_settings).length_unit == "MILLIMETERS", "lengths aren't shown in millimetres")

    print("Selftest: the parts", flush=True)
    objects, solids = part_objects(), part_objects("solid_of")
    r.check(len(objects) == len(FLAT), f"{len(objects)} part objects for {len(FLAT)} parts in the section")
    r.check(len(solids) == len(PARTS), f"{len(solids)} solids for {len(PARTS)} parts")
    labels = dict(SYSTEMS)
    for part in PARTS:
        sol = solids.get(part.id)
        if r.check(sol is not None, f"part {part.id}: no solid"):
            assert sol is not None
            r.check(sol.name == f"{part.id} {part.name} (3D)", f"part {part.id}: its solid named {sol.name!r}")
            r.check(
                [c.name for c in sol.users_collection] == [f"{labels[part.system]} (3D)"],
                f"part {part.id}: its solid in {[c.name for c in sol.users_collection]}",
            )
            r.check(sol["part_src"] == part.src, f"part {part.id}: its solid's source isn't the model's")
        o = objects.get(part.id)
        if part.id not in FLAT:
            r.check(o is None, f"part {part.id}: drawn in the section, though it's off middle C's slice")
            continue
        if not r.check(o is not None, f"part {part.id}: no object"):
            continue
        assert o is not None
        r.check(o.name == f"{part.id} {part.name}", f"part {part.id}: named {o.name!r}")
        r.check(
            [c.name for c in o.users_collection] == [labels[part.system]],
            f"part {part.id}: in {[c.name for c in o.users_collection]}, not {labels[part.system]}",
        )
        r.check(all(o.get(key) is not None for key, _ in kit.PART_FACTS), f"part {part.id}: facts missing")
        r.check(o["part_src"] == part.src, f"part {part.id}: the source isn't the model's")
        me = o.data
        used = {s.m for s in part.shapes}
        slots = {m.name for m in me.materials if m is not None} if isinstance(me, bpy.types.Mesh) else set()
        r.check(slots == used, f"part {part.id}: materials {sorted(slots)}, not {sorted(used)}")
    r.check(not mesh_errors(), f"broken meshes: {mesh_errors()[:5]}")
    for name in drawing.CAMERAS:
        cam = bpy.data.objects.get(name)
        r.check(cam is not None and cam.type == "CAMERA", f"no camera {name!r}")
    report = kit.stored_report(scene)
    r.check(report is not None and report["parts"] == len(PARTS), "the build's report is missing")

    print("Selftest: the panels", flush=True)
    by_label = {getattr(c, "bl_label", ""): c for c in classes}
    r.check("Anchors" in by_label, "no Anchors panel")
    r.check(any(label.startswith("String path") for label in by_label), "no String path panel")
    measured = by_label.get("Measured (no sliders)")
    r.check(
        measured is not None and "DEFAULT_CLOSED" in getattr(measured, "bl_options", set()), "Measured isn't folded"
    )
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    for active in (None, next(iter(objects.values()), None)):
        view_layer.objects.active = active
        draw_panels(r, classes)
    raw = scene.pop("piano_report", None)  # as in a file saved before any build
    draw_panels(r, [c for c in classes if "main" in c.__name__ or "measured" in c.__name__])
    if raw is not None:
        scene["piano_report"] = raw

    print("Selftest: each parameter at its minimum and maximum", flush=True)
    start = time.perf_counter()
    kit.build(drawing, scene)
    before = positions()
    default_parts = section.parts(kit.read_params(drawing, scene).as_dict())
    for e in drawing.SCHEMA:
        key, lo, hi, unit = e[1], e[4], e[5], e[7]
        for v in (lo, hi):
            what = f"{key}={v:g} {unit}"
            try:
                setattr(group, key, kit.to_stored(unit, v))
                built = kit.build(drawing, scene)
                bad = mesh_errors() + [str(row[0]) for row in built["derived"] if not math.isfinite(row[1])]
                r.check(not bad, f"{what}: {bad[:5]}")
                values = kit.read_params(drawing, scene).as_dict()
                placed(r, values, what)
                moved = anchor_offsets(values)
                changed = any(abs(m) > 1 for m in moved.values()) or section.parts(values) != default_parts
                # (A slider whose end is its default, as the key's depth at rest, needn't change anything there.)
                r.check(changed or kit.to_stored(unit, v) == defaults[key], f"{what}: changed nothing")
            except Exception:
                r.crashed(what)
        setattr(group, key, defaults[key])
    kit.build(drawing, scene)
    r.check(positions() == before, "the defaults don't build the same drawing again")
    print(f"  ({2 * len(drawing.SCHEMA)} builds in {time.perf_counter() - start:.1f} s)", flush=True)

    print("Selftest: the Pose sliders, live", flush=True)
    try:
        kit.build(drawing, scene)
        made = {pid: o.as_pointer() for pid, o in part_objects().items()}
        for key in drawing.POSE_KEYS:
            unit = next(e[7] for e in drawing.SCHEMA if e[1] == key)
            for v in (0.37 * next(e[5] for e in drawing.SCHEMA if e[1] == key), 9.3, 0.0):
                setattr(group, key, kit.to_stored(unit, v))  # its update poses the drawing
                placed(r, kit.read_params(drawing, scene).as_dict(), f"{key}={v:g} {unit}, posed live")
        r.check(made == {pid: o.as_pointer() for pid, o in part_objects().items()}, "posing rebuilt the parts")
    except Exception:
        r.crashed("the Pose sliders")

    print("Selftest: Hide the case, lid and floor", flush=True)
    try:
        piano_ops().camera(name=next(iter(drawing.CAMERAS)))
        for hide in (True, False):
            setattr(scene, kit.SHELL_PROP, hide)  # its update shows and hides the parts
            for o in part_objects().values():
                shell = o.get("part_system") in drawing.SHELL
                r.check(
                    o.hide_get() == (hide and shell),
                    f"hide the case, lid and floor={hide}: {o.name} hidden={o.hide_get()}",
                )
            floors = [o for o in bpy.data.objects if o.get("view_kind") is not None]
            r.check(len(floors) == 2, f"{len(floors)} floors, not 2")
            if hide:
                r.check(all(o.hide_get() for o in floors), "hide the case, lid and floor: a floor shows")
        pivots = [o for o in bpy.data.objects if o.get("pivot") is not None]
        r.check(len(pivots) > 0 and all(o.hide_get() for o in pivots), "the pivots aren't there, or show")
    except Exception:
        r.crashed("Hide the case, lid and floor")

    print("Selftest: the operators", flush=True)
    try:
        key = first_shape_key(drawing)
        setattr(group, key, defaults[key] * 1.01)
        r.check(piano_ops().rebuild() == {"FINISHED"}, "Rebuild: didn't finish")
        built_params = json.loads(scene["piano_built_params"])
        r.check(abs(built_params[key] - getattr(group, key)) < 1e-6, "Rebuild: didn't build from the parameters")
        r.check(piano_ops().reset_params() == {"FINISHED"}, "Reset: didn't finish")
        r.check(all(abs(getattr(group, k) - d) < 1e-6 for k, d in defaults.items()), "Reset: not all defaults")
        piano_ops().rebuild()
        for name in drawing.CAMERAS:
            r.check(piano_ops().camera(name=name) == {"FINISHED"}, f"View {name}: didn't finish")
            cam = scene.camera
            r.check(cam is not None and cam.name == name, f"View {name}: not the scene's camera")
            want = drawing.VIEW_PARTS.get(name, {p.id for p in PARTS})
            in_3d = kit.is_3d(drawing, name)
            shown = {pid for pid, o in part_objects().items() if not o.hide_get()}
            r.check(shown == (set() if in_3d else want & FLAT), f"View {name}: shows {sorted(shown)[:5]} flat")
            shown = {pid for pid, o in part_objects("solid_of").items() if not o.hide_get()}
            r.check(shown == (want if in_3d else set()), f"View {name}: shows {sorted(shown ^ want)[:5]} solids")
        view_3d = next(n for n in drawing.CAMERAS if kit.is_3d(drawing, n))
        piano_ops().camera(name=view_3d)
        kit.build(drawing, scene)
        cam = scene.camera
        r.check(cam is not None and cam.name == view_3d, f"a rebuild in {view_3d!r} left the view")
        r.check(not any(not o.hide_get() for o in part_objects().values()), f"a rebuild in {view_3d!r} shows 2D parts")
        scene.camera = bpy.data.objects.get(next(iter(drawing.CAMERAS)))
        piano_ops().camera(name=next(iter(drawing.CAMERAS)))  # every part shown again
    except Exception:
        r.crashed("the operators")
    return r.summary("headless")


# ---------- In the window ----------

Step = Generator[float | None]


class Events:
    """Simulated input for one window (Blender's --enable-event-simulate), at a mouse position."""

    def __init__(self, window: bpy.types.Window) -> None:
        self.window = window
        self.x, self.y = window.width // 2, window.height // 2

    def move(self, x: int, y: int) -> None:
        self.x, self.y = x, y
        self.window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)

    def tap(self, key: str, ctrl: bool = False, text: str | None = None, shift: bool = False) -> None:
        """Presses and releases a key (with Ctrl or Shift held, if asked)."""
        w, x, y = self.window, self.x, self.y
        if ctrl:
            w.event_simulate(type="LEFT_CTRL", value="PRESS", x=x, y=y, ctrl=True)
        if shift:
            w.event_simulate(type="LEFT_SHIFT", value="PRESS", x=x, y=y, ctrl=ctrl, shift=True)
        w.event_simulate(type=cast(Any, key), value="PRESS", x=x, y=y, ctrl=ctrl, shift=shift, unicode=text)
        w.event_simulate(type=cast(Any, key), value="RELEASE", x=x, y=y, ctrl=ctrl, shift=shift)
        if shift:
            w.event_simulate(type="LEFT_SHIFT", value="RELEASE", x=x, y=y, ctrl=ctrl)
        if ctrl:
            w.event_simulate(type="LEFT_CTRL", value="RELEASE", x=x, y=y)

    def wheel(self, down: bool, ctrl: bool = False) -> None:
        """One step of the mouse wheel (which has no release)."""
        w, x, y = self.window, self.x, self.y
        if ctrl:
            w.event_simulate(type="LEFT_CTRL", value="PRESS", x=x, y=y, ctrl=True)
        w.event_simulate(type="WHEELDOWNMOUSE" if down else "WHEELUPMOUSE", value="PRESS", x=x, y=y, ctrl=ctrl)
        if ctrl:
            w.event_simulate(type="LEFT_CTRL", value="RELEASE", x=x, y=y)

    def drag(self, dx: int) -> None:
        """Presses the left button where the mouse is, moves it dx pixels across in small steps, lets go."""
        w, x, y = self.window, self.x, self.y
        w.event_simulate(type="LEFTMOUSE", value="PRESS", x=x, y=y)
        for i in range(1, abs(dx) + 1):
            w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x + (i if dx > 0 else -i), y=y)
        self.x = x + dx
        w.event_simulate(type="LEFTMOUSE", value="RELEASE", x=self.x, y=y)

    def type_text(self, text: str) -> None:
        """Types text, as characters (the way Blender's own UI tests do)."""
        for ch in text:
            self.tap("F24", text=ch)


def idle_until(until: Callable[[], bool], timeout: float) -> Generator[float | None, None, bool]:
    """Waits (letting Blender run) until `until()` holds or the time runs out; says which."""
    end = time.monotonic() + timeout
    while not until():
        if time.monotonic() > end:
            return False
        yield 0.05
    return True


def run_steps(steps: Step, finish: Callable[[], None]) -> None:
    """Runs the steps from a timer: each yield lets Blender handle the events sent so far (a few
    ticks, as Blender's own UI tests do) or waits the seconds yielded. Calls finish() at the end,
    or after an exception."""
    ticks = [0]

    def tick() -> float | None:
        wm = bpy.context.window_manager
        if ticks[0] < 4 or (wm is not None and wm.is_event_handling_break):
            ticks[0] += 1
            return 0.0
        ticks[0] = 0
        try:
            wait = next(steps)
        except StopIteration:
            finish()
            return None
        except Exception:
            traceback.print_exc()
            print("FAIL the window steps stopped on an exception (traceback above)", flush=True)
            finish()
            return None
        return wait or 0.0

    bpy.app.timers.register(tick, first_interval=0.0, persistent=True)


def window(drawing: kit.Drawing) -> None:
    """Starts the window self-test; Blender quits when it's done, with exit code 1 if anything
    failed."""
    prefs = bpy.context.preferences
    assert prefs is not None
    prefs.view.show_developer_ui = True  # the F3 search lists operators outside menus only then
    prefs.view.use_save_prompt = False
    r = Results()
    stopped = [True]

    def steps() -> Step:
        yield from window_steps(drawing, r)
        stopped[0] = False

    def finish() -> None:
        if stopped[0]:
            r.check(False, "the window steps didn't finish")
        code = r.summary("window")
        sys.stdout.flush()
        sys.stderr.flush()
        # Straight out: quitting normally would save the session for recovery (quit.blend),
        # replacing the owner's own last session.
        os._exit(code)

    run_steps(steps(), finish)


def window_steps(drawing: kit.Drawing, r: Results) -> Step:
    wm = bpy.context.window_manager
    assert wm is not None
    win = wm.windows[0]
    e = Events(win)
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    sidebar = next(g for g in area.regions if g.type == "UI")
    viewport = next(g for g in area.regions if g.type == "WINDOW")
    centre = (viewport.x + viewport.width // 2, viewport.y + viewport.height // 2)
    os.makedirs(SHOTS, exist_ok=True)

    def scene() -> bpy.types.Scene:
        s = bpy.context.scene
        assert s is not None
        return s

    def group() -> Any:
        return getattr(scene(), kit.prop_name(drawing))

    def built() -> dict[str, float]:
        return cast(dict[str, float], json.loads(scene()["piano_built_params"]))

    def shot(name: str) -> Step:
        for a in win.screen.areas:
            a.tag_redraw()
        yield 0.5
        path = os.path.join(SHOTS, f"{drawing.NAME}-{name}.png")
        with bpy.context.temp_override(window=win, area=area):
            bpy.ops.screen.screenshot(filepath=path)
        print(f"  screenshot: {path}", flush=True)

    def button(data: Any, prop: str) -> tuple[int, int] | None:
        """Finds a property's button in the sidebar and puts the mouse on it."""
        xy = cast(Any, wm.try_activate_rna_button(sidebar, data, prop, "HIGHLIGHT"))
        if not r.check(bool(xy), f"no button for {prop} in the Piano tab"):
            return None
        e.move(int(xy[0]), int(xy[1]))
        return int(xy[0]), int(xy[1])

    print("Selftest: the Piano tab opens", flush=True)
    ok = yield from idle_until(lambda: cast(Any, sidebar).active_panel_category == "Piano", timeout=20)
    r.check(ok, "the sidebar didn't open on the Piano tab")
    # Blender's splash screen takes all input until it's closed.
    e.move(*centre)
    e.tap("ESC")
    yield 0.3
    yield from shot("open")

    print("Selftest: the sliders, with Ctrl+wheel and Backspace", flush=True)
    # The whole Piano tab must fit without scrolling: Blender 5.3 crashes in try_activate_rna_button
    # when it has to scroll the sidebar to a button (view2d_curRect_changed). Smaller text fits it;
    # --factory-startup keeps this out of the user's preferences.
    prefs = bpy.context.preferences
    assert prefs is not None
    prefs.view.ui_scale = 0.7
    for a in win.screen.areas:
        a.tag_redraw()
    yield 0.5
    defaults = kit.defaults(drawing.SCHEMA)
    for entry in drawing.SCHEMA:
        key = entry[1]
        if button(group(), key) is None:
            continue
        before = getattr(group(), key)
        e.wheel(down=False, ctrl=True)
        yield None
        r.check(getattr(group(), key) != before, f"{key}: Ctrl+wheel didn't change it")
        e.tap("BACK_SPACE")
        yield None
        r.check(abs(getattr(group(), key) - defaults[key]) < 1e-7, f"{key}: Backspace didn't reset it")

    print("Selftest: the Pose sliders, dragged in small steps", flush=True)
    for key in drawing.POSE_KEYS:
        entry = next(e for e in drawing.SCHEMA if e[1] == key)
        span = entry[5] - entry[4]
        if button(group(), key) is None:
            continue
        before = kit.to_shown(entry[7], getattr(group(), key))
        e.drag(20)
        yield 0.3
        step = (kit.to_shown(entry[7], getattr(group(), key)) - before) / 20
        print(f"  {key}: {step:.3f} {entry[7]} a pixel", flush=True)
        r.check(0 < step < span / 50, f"{key}: a drag moves {step:.3f} {entry[7]} a pixel, not small steps")
        setattr(group(), key, kit.defaults(drawing.SCHEMA)[key])
        yield 0.3

    print("Selftest: rebuilt by itself; Rebuild and Reset, from the F3 search", flush=True)

    def search(text: str) -> Step:
        e.move(*centre)
        e.tap("F3")
        yield 0.3
        e.type_text(text)
        yield 0.3
        e.tap("RET")
        yield 0.5

    key = first_shape_key(drawing)
    default = defaults[key]
    setattr(group(), key, default * 1.05)
    ok = yield from idle_until(lambda: abs(built()[key] - default * 1.05) < 1e-6, timeout=10)
    r.check(ok, f"{key}, changed: the drawing didn't rebuild by itself")
    yield from shot("key-bed-raised")

    def agree() -> bool:
        return kit.geometry_moved(drawing, scene()) is None

    # A change by hand is an undo step (its new value, the old drawing), the rebuild another: Ctrl+Z
    # and redo carry on through the first to where the sliders and the drawing agree.
    setattr(group(), key, default)
    ok = yield from idle_until(agree, timeout=10)
    if button(group(), key) is not None:
        e.wheel(down=False, ctrl=True)
        yield 0.3
        changed = getattr(group(), key)
        ok = yield from idle_until(lambda: agree() and abs(built()[key] - changed) < 1e-6, timeout=10)
        r.check(ok and abs(changed - default) > 1e-6, f"{key}, Ctrl+wheel: the drawing didn't rebuild by itself")
        e.move(*centre)
        e.tap("Z", ctrl=True)
        yield 1.0
        ok = yield from idle_until(lambda: agree() and abs(getattr(group(), key) - default) < 1e-6, timeout=10)
        r.check(ok, f"{key}, rebuilt by itself, then Ctrl+Z: not back to the default, built")
        e.tap("Z", ctrl=True, shift=True)
        yield 1.0
        ok = yield from idle_until(lambda: agree() and abs(getattr(group(), key) - changed) < 1e-6, timeout=10)
        r.check(ok, f"{key}: then Ctrl+Shift+Z: not forward to the change, built")
    setattr(group(), key, default * 1.1)
    yield from search("Rebuild")
    r.check(abs(built()[key] - default * 1.1) < 1e-6, "Rebuild (F3): didn't build from the changed parameter")
    yield from search("Reset parameters")
    r.check(abs(getattr(group(), key) - default) < 1e-6, "Reset parameters (F3): not back to the default")
    ok = yield from idle_until(lambda: abs(built()[key] - default) < 1e-6, timeout=10)
    r.check(ok, "Reset parameters: the drawing didn't rebuild by itself")

    print("Selftest: a part, selected, in the Selected part panel", flush=True)
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    hammer = part_objects()["48"]  # the hammer head, by its number (names can change)
    view_layer.objects.active = hammer
    hammer.select_set(True)
    yield from shot("part-selected")

    print("Selftest: the views", flush=True)
    r3d = cast(bpy.types.SpaceView3D, area.spaces.active).region_3d
    assert r3d is not None
    for name in drawing.CAMERAS:
        with bpy.context.temp_override(window=win, area=area, region=viewport):
            done = piano_ops().camera(name=name)
        cam = scene().camera
        r.check(done == {"FINISHED"} and cam is not None and cam.name == name, f"View {name}: not looking through it")
        r.check(r3d.view_perspective == "CAMERA", f"View {name}: the viewport isn't looking through a camera")
        yield from shot("view-" + "".join(c if c.isalnum() else "-" for c in name.lower()))
    r3d.view_perspective = "ORTHO"

    print("Selftest: Ctrl+Z, all the way back", flush=True)
    e.move(*centre)
    for _ in range(30):
        e.tap("Z", ctrl=True)
        yield 0.1
    r.check(len(part_objects()) == len(FLAT), "Ctrl+Z all the way back: parts are gone")
    r.check(len(part_objects("solid_of")) == len(PARTS), "Ctrl+Z all the way back: solids are gone")
    r.check(scene().get("piano_built_params") is not None, "Ctrl+Z all the way back: the build's record is gone")
    yield from shot("undone")
