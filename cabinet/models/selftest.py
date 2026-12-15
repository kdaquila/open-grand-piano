"""The models' self-test, run by `uv run cabinet <model> --selftest` (see src/cabinet/cli.py),
headless (`headless`): every view switch, every parameter at its minimum and maximum (each build
must finish and leave valid meshes), the Piano tab's operators, every panel drawn against a
stand-in layout that checks each property, operator, icon and argument it's given, and an inspect
round trip through a saved file.

There's no test in a window: it would take a place on the owner's screen. To see a problem only the
window shows, write a throwaway script for that problem (Blender's --enable-event-simulate and
Window.event_simulate drive it), and delete it once the problem is understood.

After each step, the parts must sit where the view switches say (`pose_errors`). Blender prints
errors in callbacks and drawing without stopping, so the launcher also fails the run on any
traceback or error in Blender's output.
"""

import json
import math
import os
import shutil
import tempfile
import time
import traceback
from collections.abc import Callable, Iterable
from types import SimpleNamespace
from typing import Any, cast

import bpy

import edits
import kit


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


# ---------- What every step must leave true ----------


def snapshot() -> dict[str, tuple[list[float], bool]]:
    """Every part's own transform and whether it's shown."""
    root = bpy.data.collections.get(kit.ROOT)
    if root is None:
        return {}
    return {o.name: ([v for row in o.matrix_basis for v in row], o.hide_viewport) for o in root.all_objects}


def pose_errors(model: kit.Model, scene: bpy.types.Scene) -> list[str]:
    """The parts not where the view switches put them: posing again mustn't move anything."""
    before = snapshot()
    kit.apply_view(model, scene)
    after = snapshot()
    wrong = []
    for name, (m, hidden) in before.items():
        m2, hidden2 = after.get(name, (m, hidden))
        if hidden != hidden2 or any(abs(a - b) > 1e-5 for a, b in zip(m, m2, strict=True)):
            wrong.append(name)
    return wrong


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
            flat = sum(1 for p in me.polygons if p.area < 1e-10)
            if flat:
                bad.append(f"{o.name} ({flat} faces of no area)")
    return bad


def material_value_errors(key: str, want: float) -> list[str]:
    """The materials whose Value node for a material slider doesn't hold `want` (or, if no
    material has one, a note saying so)."""
    found, wrong = 0, list[str]()
    for m in bpy.data.materials:
        node = m.node_tree.nodes.get(key) if m.node_tree is not None else None
        if node is not None:
            found += 1
            got = cast(Any, node.outputs[0]).default_value
            if abs(got - want) > 1e-5:
                wrong.append(f"{m.name} ({got:g}, want {want:g})")
    return wrong if found else [f"no material has {key}"]


def report_errors(report: kit.Report) -> list[str]:
    """The report's numbers that aren't finite."""
    rows = [(r[0], r[1]) for r in report["derived"]] + [(r[0], r[1]) for r in report["checks"]]
    return [label for label, v in rows if not math.isfinite(v)]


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


def headless(model: kit.Model, scene: bpy.types.Scene, classes: list[type]) -> int:
    """The headless self-test, on a freshly built scene. Returns the exit code."""
    r = Results()
    view = getattr(scene, kit.state_name(model))
    group = getattr(scene, kit.prop_name(model))
    defaults = kit.defaults(model.SCHEMA)

    print("Selftest: the view switches", flush=True)
    switches = [(e[0], [v for v, _ in e[2]], e[3]) for e in model.STATES]
    switches.append(("finish", ["WALNUT", "OAK", "BLACK"], "WALNUT"))
    for key, values, default in switches:
        for v in [*values, default]:
            try:
                setattr(view, key, v)
                wrong = pose_errors(model, scene)
                r.check(not wrong, f"{key}={v}: parts not posed: {wrong[:5]}")
            except Exception:
                r.crashed(f"{key}={v}")
    for shown in (False, True):
        view.show_wall = shown
        wall = bpy.data.objects.get("wall")
        r.check(wall is not None and wall.hide_viewport != shown, f"show_wall={shown}: the wall isn't {shown}")

    print("Selftest: the renderer", flush=True)
    cycles = cast(Any, scene).cycles  # Cycles' settings come from its add-on, not in the stubs
    engine: str = scene.render.engine  # the stubs only know EEVEE; Cycles registers at runtime
    r.check(engine == "CYCLES", f"the scene renders with {engine}, not Cycles")
    r.check(cycles.use_denoising, "stills aren't denoised")
    r.check(cycles.use_preview_denoising, "the Rendered view isn't denoised")
    r.check(cycles.preview_samples == kit.VIEWPORT_SAMPLES, f"the Rendered view takes {cycles.preview_samples} samples")

    print("Selftest: the layered materials", flush=True)
    for spec in kit.LAYERED:
        m = bpy.data.materials.get(spec.name)
        nt = m.node_tree if m is not None else None
        if not r.check(nt is not None, f"{spec.name}: no material"):
            continue
        assert nt is not None
        for mask in ("smudge mask", "wear mask", "dust mask"):
            r.check(mask in nt.nodes, f"{spec.name}: no {mask!r} node")
        for suffix, *_ in kit.LAYER_SLIDERS:
            r.check(spec.key + suffix in nt.nodes, f"{spec.name}: no Value node for {spec.key + suffix}")

    print("Selftest: the panels", flush=True)
    folded = {c.__name__ for c in classes if "DEFAULT_CLOSED" in getattr(c, "bl_options", set())}
    r.check("PIANO_PT_checks" in folded, "the Checks panel doesn't start folded")
    by_label = {getattr(c, "bl_label", ""): c for c in classes}
    materials = by_label.get("Materials")
    r.check(materials is not None and materials.__name__ in folded, "no Materials panel, folded")
    for spec in kit.LAYERED:
        sub = by_label.get(spec.label)
        r.check(
            sub is not None and materials is not None and getattr(sub, "bl_parent_id", "") == materials.__name__,
            f"the {spec.label} panel isn't inside the Materials panel",
        )
    draw_panels(r, classes)
    report = scene.pop("piano_report", None)  # as in a file saved before any build
    draw_panels(r, [c for c in classes if "checks" in c.__name__ or "derived" in c.__name__])
    if report is not None:
        scene["piano_report"] = report

    print("Selftest: each parameter at its minimum and maximum", flush=True)
    start = time.perf_counter()
    for e in model.SCHEMA:
        key, lo, hi, unit = e[1], e[4], e[5], e[7]
        live = e[0].startswith(kit.MATERIALS_FOLDER)
        for v in (lo, hi):
            what = f"{key}={v:g} {unit}"
            try:
                setattr(group, key, kit.to_stored(unit, v))
                if live:
                    # A material slider changes its material at once, with no rebuild, and the
                    # build's record follows (so --inspect doesn't call it "not rebuilt").
                    wrong = material_value_errors(key, kit.to_model(unit, kit.to_stored(unit, v)))
                    r.check(not wrong, f"{what}: not set live in {wrong}")
                    recorded = json.loads(scene["piano_built_params"])[key]
                    r.check(abs(recorded - getattr(group, key)) < 1e-6, f"{what}: not recorded as built")
                built = kit.build(model, scene)
                bad = mesh_errors() + report_errors(built)
                if live:
                    bad += material_value_errors(key, kit.to_model(unit, kit.to_stored(unit, v)))
                r.check(not bad, f"{what}: {bad[:5]}")
            except Exception:
                r.crashed(what)
        setattr(group, key, defaults[key])
    print(f"  ({2 * len(model.SCHEMA)} builds in {time.perf_counter() - start:.1f} s)", flush=True)

    print("Selftest: the operators", flush=True)
    try:
        key = model.SCHEMA[0][1]
        setattr(group, key, defaults[key] * 1.01)
        r.check(piano_ops().rebuild() == {"FINISHED"}, "Rebuild: didn't finish")
        built_params = json.loads(scene["piano_built_params"])
        r.check(abs(built_params[key] - getattr(group, key)) < 1e-6, "Rebuild: didn't build from the parameters")
        r.check(piano_ops().reset_params() == {"FINISHED"}, "Reset: didn't finish")
        r.check(all(abs(getattr(group, k) - d) < 1e-6 for k, d in defaults.items()), "Reset: not all defaults")
        piano_ops().rebuild()
        for name in kit.CAMERAS:
            r.check(piano_ops().camera(name=name) == {"FINISHED"}, f"Camera {name}: didn't finish")
            cam = scene.camera
            r.check(cam is not None and cam.name == name, f"Camera {name}: not the scene's camera")
        scene.camera = bpy.data.objects.get("Three-quarter")
    except Exception:
        r.crashed("the operators")

    print("Selftest: inspect, through a saved file", flush=True)
    try:
        inspect_round_trip(r, model)
    except Exception:
        r.crashed("inspect")
    return r.summary("headless")


def inspect_round_trip(r: Results, model: kit.Model) -> None:
    """Saves the built scene; an unedited copy must show no differences, and an edited one exactly
    its edits."""
    folder = tempfile.mkdtemp(prefix="open-grand-piano-cabinet-")
    try:
        inspect_saved(r, model, os.path.join(folder, "selftest.blend"))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def inspect_saved(r: Results, model: kit.Model, path: str) -> None:
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True, relative_remap=False)

    def reopen() -> bpy.types.Scene:
        bpy.ops.wm.open_mainfile(filepath=path)
        scene = bpy.context.scene
        assert scene is not None
        return scene

    scene = reopen()
    params, parts = edits.differences(model, scene)
    r.check(not params and not parts, f"inspect, unedited: found {params + parts}")

    scene = reopen()
    root = bpy.data.collections[kit.ROOT]
    meshes = sorted(o.name for o in root.all_objects if o.type == "MESH" and not o.children)
    moved, deleted = meshes[0], meshes[1]
    key, unit = model.SCHEMA[0][1], model.SCHEMA[0][7]
    group = getattr(scene, kit.prop_name(model))
    setattr(group, key, getattr(group, key) + kit.to_stored(unit, 1))  # changed, not rebuilt
    bpy.data.objects[moved].location.x += 0.01
    bpy.data.objects.remove(bpy.data.objects[deleted])
    added = bpy.data.objects.new("selftest-added", bpy.data.meshes.new("selftest-added"))
    root.objects.link(added)
    params, parts = edits.differences(model, scene)
    r.check(
        len(params) == 1 and params[0].startswith(key) and "not rebuilt" in params[0],
        f"inspect: the changed parameter: {params}",
    )
    expected = [f"{deleted}: deleted", f"{moved}: origin moved by (1.0, 0.0, 0.0) cm", "selftest-added: added (mesh)"]
    r.check(
        len(parts) == 3 and all(any(p.startswith(e) for p in parts) for e in expected),
        f"inspect: the edits: {parts} (want {expected})",
    )
