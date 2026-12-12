"""Draws the model's section (model/section.py) in Blender: each part a flat object in its
system's collection, moved with its anchor, with its facts as custom properties."""

import math

import bpy

import kit
from model import action, section, string_path
from model.section import ANCHORS, NOTE, SYSTEMS
from model.shapes import Solid, outlines

NAME = "section"
TITLE = f"Section along {NOTE}"

# Pose first: the slider played with most, and in view without scrolling the sidebar.
SCHEMA: list[kit.SchemaEntry] = (
    [["Pose", section.KEY_DEPTH, "Key depth, at its touch point", 0.0, 0.0, action.DIP, 0.1, "mm"]]
    + [["Anchors", a.key, a.label, a.drawn, a.lo, a.hi, 0.1, "mm"] for a in ANCHORS]
    + [[f"String path ({NOTE})", p.key, p.label, p.value, p.lo, p.hi, 0.1, p.unit] for p in string_path.PARAMS]
)

# The views: name -> (centre x mm, centre y mm, width mm) in the section's axes, or a 3D look (kit.Look).
CAMERAS: kit.Cameras = {
    "Whole piano": (870.0, 520.0, 1950.0),
    "Keys and action": (330.0, 760.0, 680.0),
    "Action": (405.0, 765.0, 230.0),
    "String path": (780.0, 850.0, 1150.0),
    "String's front": (370.0, 862.0, 260.0),
    "Agraffe": (409.9, 868.0, 24.0),
    "Bridge and hitch pin": (1170.0, 845.0, 300.0),
    "Hammer and string": (430.0, 812.0, 270.0),
    "String path and hammer": (950.0, 818.0, 1500.0),
    "Pedals": (500.0, 330.0, 1150.0),
    "3D: whole piano": kit.Look((-1900.0, 2300.0, -2300.0), (1250.0, 650.0, 0.0), 30.0),
    "3D: middle C's slice": kit.Look((-300.0, 1500.0, -1700.0), (850.0, 700.0, 0.0), 35.0),
    "3D: hammer and strings": kit.Look((150.0, 1050.0, -450.0), (480.0, 830.0, 0.0), 35.0),
}

# The views that show only some parts (the owner's, 2026-12-11): the string path and what it rests
# on, and the hammer with its shank and flange.
VIEW_PARTS: kit.ViewParts = {
    "String path and hammer": {
        "44", "45", "46", "47", "48", "48A", "62", "62A", "62B", "63", "64", "71", "73", "73B", "77", "79", "80",
        "81", "82",
    },
    # Inside the case: every part but the lid's (the lid, its props, the music desk), which would hide it.
    "3D: middle C's slice": {p.id for p in section.PARTS if p.system != "lid"},
    "3D: hammer and strings": {p.id for p in section.PARTS if p.system != "lid"},
}  # fmt: skip

ANCHOR_LABELS = {"floor": "Floor"} | {a.key: a.label for a in ANCHORS}

FLOOR_FROM, FLOOR_TO = -150.0, 1900.0  # mm: the floor's band, a little past the piano at each end


# The sliders that only pose the drawing (kit: they turn its pivots, with no rebuild).
POSE_KEYS = {section.KEY_DEPTH}
SHELL = {dict(SYSTEMS)["case"], dict(SYSTEMS)["lid"]}  # the parts "Hide the case, lid and floor" hides
PIVOT = "Pivot: "  # the pivots' object names: "Pivot: key", "Pivot: wippen" ...


def build(P: kit.Params, root: bpy.types.Collection) -> None:
    """Builds every part at rest, the moving ones on pivots that pose() turns."""
    mats = kit.make_materials()
    moved = section.anchor_offsets(P.as_dict())
    collections: dict[str, bpy.types.Collection] = {}
    for key, label in SYSTEMS:
        c = bpy.data.collections.new(label)
        root.children.link(c)
        collections[key] = c
    # The solids, for the 3D views, in a collection of their own with the same systems.
    solid_root = bpy.data.collections.new("3D")
    root.children.link(solid_root)
    solid_collections: dict[str, bpy.types.Collection] = {}
    for key, label in SYSTEMS:
        c = bpy.data.collections.new(f"{label} (3D)")
        solid_root.children.link(c)
        solid_collections[key] = c
    objects: dict[str, bpy.types.Object] = {}
    solid_objects: dict[str, bpy.types.Object] = {}
    rest = P.as_dict() | {section.KEY_DEPTH: 0.0}
    for i, part in enumerate(section.parts(rest)):
        dy = moved[part.anchor]
        facts = {
            "part_name": part.name, "part_aka": part.aka,
            "part_system": dict(SYSTEMS)[part.system], "part_anchor": ANCHOR_LABELS[part.anchor],
            "part_src": part.src, "part_note": part.note, "part_desc": part.desc,
        }  # fmt: skip
        solid = kit.solid_object(f"{part.id} {part.name} (3D)", section.part_solids(part, dy), mats,
                                 solid_collections[part.system])  # fmt: skip
        # Its number under its own key, so a part's flat object and its solid can be told apart.
        for key, value in {"solid_of": part.id, **facts}.items():
            solid[key] = value
        solid_objects[part.id] = solid
        if part.parent:
            fix_to(solid, solid_objects[part.parent])
        loops = section.part_outlines(part, dy)
        if not loops:
            continue  # nowhere near middle C's slice (the legs, the key bed's end blocks): 3D only
        obj = kit.flat_object(f"{part.id} {part.name}", loops, i * kit.LAYER, mats, collections[part.system])
        objects[part.id] = obj
        if part.parent in objects:  # a parent off middle C's slice has no flat object to follow
            # Fixed to its parent (the hammer's head and felt to its shank), staying where it's drawn.
            fix_to(obj, objects[part.parent])
        for key, value in {"part_id": part.id, **facts}.items():
            obj[key] = value
    make_pivots(rest, root, objects, solid_objects)
    room = bpy.data.collections.new("Floor and views")
    root.children.link(room)
    kit.make_floor(mats, room, FLOOR_FROM, FLOOR_TO)["view_kind"] = "section"
    floor = kit.solid_object("Floor (3D)", [FLOOR_3D], mats, room)
    floor["view_kind"] = "3d"
    kit.make_cameras(CAMERAS, room)


# The floor under the piano in 3D: a slab a little past the case all round.
FLOOR_3D = Solid("xz", [(-1500.0, -2600.0), (3600.0, -2600.0), (3600.0, 2600.0), (-1500.0, 2600.0)], -12.0, 0.0,
                 "floor")  # fmt: skip


def make_pivots(
    values: dict[str, float],
    root: bpy.types.Collection,
    objects: dict[str, bpy.types.Object],
    solid_objects: dict[str, bpy.types.Object],
) -> None:
    """An empty at each moving body's pin (action.BODY), nested as the bodies ride on each other, with
    the body's parts fixed to it (or to their parent part, which is)."""
    rig, rest = section.posed_rig(values)
    moved = section.anchor_offsets(values)
    c = bpy.data.collections.new("Pivots")
    root.children.link(c)
    pivots: dict[str, bpy.types.Object] = {}
    for body, ((x, y), _) in action.body_turns(rig, rest).items():
        e = bpy.data.objects.new(f"{PIVOT}{body}", None)
        e.empty_display_size = 0.005
        e["pivot"] = body
        dy = moved["plate" if body == "hammer" else "keyboard"]
        e.location = kit.at(x, y + dy)
        c.objects.link(e)
        pivots[body] = e
    for body, parent in action.BODY_PARENT.items():
        if parent:
            fix_to(pivots[body], pivots[parent])
    for pid, body in action.BODY.items():
        for objs in (objects, solid_objects):
            obj = objs.get(pid)
            if obj is not None and obj.parent is None:
                fix_to(obj, pivots[body])


def pose(values: dict[str, float]) -> None:
    """Turns the pivots to the pose the values give (the parameters the drawing was built with, and
    the Pose sliders' values)."""
    rig, p = section.posed_rig(values)
    for body, (_, angle) in action.body_turns(rig, p).items():
        e = bpy.data.objects.get(f"{PIVOT}{body}")
        if e is not None:
            e.rotation_euler = (math.radians(angle), 0.0, 0.0)  # the section's anticlockwise: about Blender's x


def fix_to(obj: bpy.types.Object, parent: bpy.types.Object) -> None:
    """Fixes an object to its parent, so it moves with it, staying where it's drawn."""
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_basis.inverted()  # matrix_world is stale until an update


def measure(P: kit.Params) -> kit.Report:
    """The anchors' heights above the floor, the string path's derived values, the action's regulation
    and the piano's overall size, as built."""
    values = P.as_dict()
    moved = section.anchor_offsets(values)
    ps = section.parts(values)
    derived: list[list[object]] = []
    for a in ANCHORS:
        derived.append([f"{a.label}, above the floor", drawn_height(a.key) + moved[a.key], "mm"])
    derived.extend(string_path.measured(values))
    derived.extend(action.report(action.rig_of(values, moved["plate"] - moved["keyboard"])))
    xs: list[float] = []
    ys: list[float] = []
    for part in ps:
        for shape in part.shapes:
            for loop in outlines(shape):
                xs.extend(x for x, _ in loop)
                ys.extend(y + moved[part.anchor] for _, y in loop)
    derived.append(["Length, key slip to tail", max(xs) - min(xs), "mm"])
    derived.append(["Height, floor to the highest point (the lid hinge)", max(ys), "mm"])
    cited, designed, _ = section.counts(ps)
    return {"derived": derived, "sourced": cited, "designed": designed, "parts": len(ps)}


def drawn_height(key: str) -> float:
    """An anchor's height above the floor in the drawing (the floor's is 0)."""
    if key == "floor":
        return 0.0
    a = next(a for a in ANCHORS if a.key == key)
    return a.drawn + drawn_height(a.parent)
