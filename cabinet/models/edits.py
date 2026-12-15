"""How a saved .blend differs from what the script builds, for `uv run cabinet <model> file.blend
--inspect` (main.py) and the self-test (selftest.py).
"""

import json
import math

import bpy
from mathutils import Matrix, Vector

import kit


def cm(v: Vector) -> str:
    """A position or offset in Blender's axes, in cm."""
    return f"({v.x * 100:.1f}, {v.y * 100:.1f}, {v.z * 100:.1f}) cm"


def world(o: bpy.types.Object) -> Matrix:
    """An object's transform in the world, from its own transform and its parents'. (Its
    matrix_world isn't kept up to date while it's hidden, as the cameras are.)"""
    m = o.matrix_basis.copy()
    while o.parent is not None:
        m = o.matrix_parent_inverse @ m
        o = o.parent
        m = o.matrix_basis @ m
    return m


def mesh_of(o: bpy.types.Object) -> bpy.types.Mesh | None:
    return o.data if isinstance(o.data, bpy.types.Mesh) else None


def compare(a: bpy.types.Object, b: bpy.types.Object) -> list[str]:
    """How an edited part (a) differs from the freshly built one (b), in words."""
    notes = []
    if a.hide_viewport != b.hide_viewport:
        notes.append("shown" if not a.hide_viewport else "hidden")
    la, lb = world(a).translation, world(b).translation
    if (la - lb).length > 1e-4:
        notes.append(f"origin moved by {cm(la - lb)}")
    ra, rb = world(a).to_euler(), world(b).to_euler()
    turned = [ra[i] - rb[i] for i in range(3)]
    if any(abs(t) > 1e-4 for t in turned):
        notes.append("turned by (" + ", ".join(f"{math.degrees(t):.1f}" for t in turned) + ") degrees")
    sa, sb = world(a).to_scale(), world(b).to_scale()
    scaled = [sa[i] / sb[i] for i in range(3)]
    if any(abs(s - 1) > 1e-4 for s in scaled):
        notes.append("scaled by (" + ", ".join(f"{s:.3f}" for s in scaled) + ")")
    ma, mb = mesh_of(a), mesh_of(b)
    if ma is not None and mb is not None:
        if len(ma.vertices) != len(mb.vertices) or len(ma.polygons) != len(mb.polygons):
            notes.append(
                f"reshaped: {len(mb.vertices)} -> {len(ma.vertices)} vertices, "
                f"{len(mb.polygons)} -> {len(ma.polygons)} faces"
            )
        elif not notes:
            wa, wb = world(a), world(b)
            moved = [(wa @ va.co) - (wb @ vb.co) for va, vb in zip(ma.vertices, mb.vertices, strict=True)]
            big = [d for d in moved if d.length > 1e-4]
            if big:
                worst = max(big, key=lambda d: d.length)
                notes.append(f"reshaped: {len(big)} vertices moved, the most by {cm(worst)}")
        if [m.name if m else None for m in ma.materials] != [m.name if m else None for m in mb.materials]:
            notes.append(f"material {[m.name if m else None for m in ma.materials]}")
    return notes


def differences(model: kit.Model, scene: bpy.types.Scene) -> tuple[list[str], list[str]]:
    """How the open .blend differs from what the script builds: the parameters changed from their
    defaults, then each part moved, turned, resized, reshaped, added or deleted by hand (compared
    with a build from the parameters the file's parts were last built with). One line each.

    Leaves the scene with both: the edited parts renamed "edited:<name>", and a fresh build."""
    entries = {e[1]: e for e in model.SCHEMA}
    group = getattr(scene, kit.prop_name(model))
    defaults = kit.defaults(model.SCHEMA)
    raw = scene.get("piano_built_params")
    built: dict[str, float] = json.loads(raw) if isinstance(raw, str) else {}
    params: list[str] = []
    for key, d in defaults.items():
        v = getattr(group, key)
        b = built.get(key, v)
        if abs(v - d) > 1e-6 or abs(b - v) > 1e-6:
            unit = entries[key][7]
            note = (
                "" if abs(b - v) <= 1e-6 else f" (not rebuilt: the parts were built with {kit.to_shown(unit, b):.2f})"
            )
            params.append(
                f"{key} ({entries[key][0]}: {entries[key][2]}): {kit.to_shown(unit, d):g} -> "
                f"{kit.to_shown(unit, v):.2f} {unit}{note}"
            )
    current = {key: getattr(group, key) for key in defaults}
    for key, b in built.items():
        if key in defaults:
            setattr(group, key, b)

    # Set the edited objects aside under other names, build afresh from the same parameters, and
    # compare object by object (in world space, in cm).
    root = bpy.data.collections.get(kit.ROOT)
    edited: dict[str, bpy.types.Object] = {}
    if root is not None:
        for o in root.all_objects:
            edited[o.name] = o
        for name, o in edited.items():
            o.name = f"edited:{name}"
        root.name = "edited:Piano"
    kit.build(model, scene)
    fresh = {o.name: o for o in bpy.data.collections[kit.ROOT].all_objects}
    view_layer = bpy.context.view_layer
    if view_layer is not None:
        view_layer.update()
    for key, v in current.items():
        setattr(group, key, v)

    parts: list[str] = []
    for name in sorted(set(edited) | set(fresh)):
        a, b2 = edited.get(name), fresh.get(name)
        if a is None:
            parts.append(f"{name}: deleted")
            continue
        if b2 is None:
            line = f"{name}: added ({a.type.lower()}) at {cm(world(a).translation)}"
            ma = mesh_of(a)
            if ma is not None and not ma.vertices:
                line += " (no vertices yet)"
            elif ma is not None:
                wa = world(a)
                pts = [wa @ v.co for v in ma.vertices]
                lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
                hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
                line += f"\n      spans {cm(lo)} to {cm(hi)}, {len(pts)} vertices"
            parts.append(line)
            continue
        notes = compare(a, b2)
        if notes:
            parts.append(f"{name}: " + "; ".join(notes))
    return params, parts
