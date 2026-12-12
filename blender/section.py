"""Draws the model's section (model/section.py) in Blender: each part a flat object in its
system's collection, moved with its anchor, with its facts as custom properties."""

import bpy

import kit
from model import section, string_path
from model.section import ANCHORS, NOTE, SYSTEMS
from model.shapes import outlines

NAME = "section"
TITLE = f"Section along {NOTE}"

SCHEMA: list[kit.SchemaEntry] = [["Anchors", a.key, a.label, a.drawn, a.lo, a.hi, 0.1, "mm"] for a in ANCHORS] + [
    [f"String path ({NOTE})", p.key, p.label, p.value, p.lo, p.hi, 0.1, p.unit] for p in string_path.PARAMS
]

# The views: name -> (centre x mm, centre y mm, width mm) in the section's axes.
CAMERAS: kit.Cameras = {
    "Whole piano": (870.0, 520.0, 1950.0),
    "Keys and action": (330.0, 760.0, 680.0),
    "String path": (780.0, 850.0, 1150.0),
    "String's front": (370.0, 862.0, 260.0),
    "Agraffe": (409.9, 868.0, 24.0),
    "Bridge and hitch pin": (1170.0, 845.0, 300.0),
    "Hammer and string": (430.0, 812.0, 270.0),
    "String path and hammer": (950.0, 818.0, 1500.0),
    "Pedals": (500.0, 330.0, 1150.0),
}

# The views that show only some parts (the owner's, 2026-12-11): the string path and what it rests
# on, and the hammer with its shank and flange.
VIEW_PARTS: kit.ViewParts = {
    "String path and hammer": {
        "44", "45", "46", "47", "48", "48A", "62", "62A", "62B", "63", "64", "71", "73", "73B", "77", "79", "80",
        "81", "82",
    },
}  # fmt: skip

ANCHOR_LABELS = {"floor": "Floor"} | {a.key: a.label for a in ANCHORS}

FLOOR_FROM, FLOOR_TO = -150.0, 1900.0  # mm: the floor's band, a little past the piano at each end


def build(P: kit.Params, root: bpy.types.Collection) -> None:
    mats = kit.make_materials()
    moved = section.anchor_offsets(P.as_dict())
    collections: dict[str, bpy.types.Collection] = {}
    for key, label in SYSTEMS:
        c = bpy.data.collections.new(label)
        root.children.link(c)
        collections[key] = c
    objects: dict[str, bpy.types.Object] = {}
    for i, part in enumerate(section.parts(P.as_dict())):
        loops = section.part_outlines(part, moved[part.anchor])
        obj = kit.flat_object(f"{part.id} {part.name}", loops, i * kit.LAYER, mats, collections[part.system])
        objects[part.id] = obj
        if part.parent:
            # Fixed to its parent (the hammer's head and felt to its shank), staying where it's drawn.
            parent = objects[part.parent]
            obj.parent = parent
            obj.matrix_parent_inverse = parent.matrix_basis.inverted()  # matrix_world is stale until an update
        facts = {
            "part_id": part.id, "part_name": part.name, "part_aka": part.aka,
            "part_system": dict(SYSTEMS)[part.system], "part_anchor": ANCHOR_LABELS[part.anchor],
            "part_src": part.src, "part_note": part.note, "part_desc": part.desc,
        }  # fmt: skip
        for key, value in facts.items():
            obj[key] = value
    room = bpy.data.collections.new("Floor and views")
    root.children.link(room)
    kit.make_floor(mats, room, FLOOR_FROM, FLOOR_TO)
    kit.make_cameras(CAMERAS, room)


def measure(P: kit.Params) -> kit.Report:
    """The anchors' heights above the floor, the string path's derived values and the piano's
    overall size, as built."""
    values = P.as_dict()
    moved = section.anchor_offsets(values)
    ps = section.parts(values)
    derived: list[list[object]] = []
    for a in ANCHORS:
        derived.append([f"{a.label}, above the floor", drawn_height(a.key) + moved[a.key], "mm"])
    derived.extend(string_path.measured(values))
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
