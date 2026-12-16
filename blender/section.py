"""Builds the model (model/section.py) in Blender: each part a solid in its system's collection, moved
with its anchor, with its facts as custom properties. The section views look at the same solids, cut
at middle C's plane."""

import math

import bpy

import kit
from model import action, case, damper, lid, mechanism, pedals, prop, section, shift, sostenuto, string_path
from model.section import ANCHORS, NOTE, SYSTEMS
from model.shapes import Solid, outlines

NAME = "section"
TITLE = f"Section along {NOTE}"

# Pose first: the slider played with most, and in view without scrolling the sidebar.
SCHEMA: list[kit.SchemaEntry] = (
    [
        ["Pose", section.KEY_DEPTH, "Key depth, at its touch point", 0.0, 0.0, action.DIP, 0.1, "mm"],
        [
            "Pose",
            section.SUSTAIN_DEPTH,
            "Sustain pedal depth, at its front",
            0.0,
            0.0,
            pedals.DEPTH_MAX,
            0.1,
            "mm",
        ],
        [
            "Pose",
            section.SOSTENUTO_DEPTH,
            "Sostenuto pedal depth, at its front",
            0.0,
            0.0,
            sostenuto.DEPTH_MAX,
            0.1,
            "mm",
        ],
        ["Pose", section.SOFT_DEPTH, "Soft pedal depth, at its front", 0.0, 0.0, shift.DEPTH_MAX, 0.1, "mm"],
        [
            "Pose",
            section.LID_POSE,
            "Lid: 0 closed, 1 short stick, 2 long stick",
            0.0,
            0.0,
            float(lid.LONG),
            1.0,
            "pose",
        ],
    ]
    + [["Anchors", a.key, a.label, a.value, a.lo, a.hi, 0.1, "mm"] for a in ANCHORS]
    + [[f"String path ({NOTE})", p.key, p.label, p.value, p.lo, p.hi, 0.1, p.unit] for p in string_path.PARAMS]
)

# The views, in the Piano tab's order: each in the drawing's coordinates (as drawn, before any anchor
# moves), hanging from the anchor its subject hangs from (kit.Section, kit.Look), so it follows the Key
# bed and Plate sliders and a change to an anchor's default (#112). A plate-anchored view's heights are
# 22.3 mm above where it shows at the defaults, the Plate's default being that far below its drawn height.
CAMERAS: kit.Cameras = {
    "Whole piano": kit.Section(1380.0, 560.0, 2950.0, "floor"),
    "Keys and action": kit.Section(330.0, 760.0, 680.0, "keyboard"),
    "Action": kit.Section(405.0, 765.0, 230.0, "keyboard"),
    "String path": kit.Section(780.0, 872.3, 1150.0, "plate"),
    "String's front": kit.Section(370.0, 884.3, 260.0, "plate"),
    # The middle string's agraffe hole, the wire bearing on it, 24 mm wide as in step 1.2c.
    "Agraffe": kit.Section(string_path.AGRAFFE_X, string_path.geometry(string_path.defaults()).hole_y, 24.0, "plate"),
    "Bridge and hitch pin": kit.Section(1170.0, 867.3, 300.0, "plate"),
    "Pinblock": kit.Section(300.0, 867.3, 200.0, "plate"),
    "Plate's tail": kit.Section(2620.0, 812.3, 170.0, "plate"),
    "Hammer and string": kit.Section(430.0, 834.3, 270.0, "plate"),
    "String path and hammer": kit.Section(950.0, 840.3, 1500.0, "plate"),
    "Damper": kit.Section(545.0, 795.0, 330.0, "keyboard"),
    "Pedals": kit.Section(500.0, 330.0, 1150.0, "floor"),
    "Sostenuto rod": kit.Section(512.0, 727.0, 40.0, "keyboard"),
    "3D: whole piano": kit.Look((-2300.0, 2800.0, -2900.0), (1450.0, 650.0, 0.0), 30.0, "floor"),
    "3D: rim and beams": kit.Look((-900.0, 3700.0, -1900.0), (1350.0, 700.0, 0.0), 38.0, "keyBed"),
    "3D: middle C's slice": kit.Look((-300.0, 1500.0, -1700.0), (850.0, 700.0, 0.0), 35.0, "keyBed"),
    "3D: hammer and strings": kit.Look((150.0, 1072.3, -450.0), (480.0, 852.3, 0.0), 35.0, "plate"),
    "3D: agraffe": kit.Look((392.0, 907.3, -38.0), (410.0, 870.3, 0.0), 70.0, "plate"),
    "3D: pin field and agraffe": kit.Look((335.0, 1102.3, -40.0), (335.0, 890.3, -3.0), 40.0, "plate"),
    "3D: keys": kit.Look((-260.0, 900.0, 260.0), (170.0, 705.0, 0.0), 40.0, "keyboard"),
    "3D: damper": kit.Look((330.0, 930.0, -330.0), (545.0, 790.0, 0.0), 40.0, "keyboard"),
    "3D: pedals": kit.Look((1300.0, 420.0, 800.0), (470.0, 380.0, 70.0), 26.0, "floor"),
    "3D: soft pedal": kit.Look((-250.0, 380.0, -900.0), (480.0, 600.0, -150.0), 24.0, "keyBed"),
    "3D: bridge pins": kit.Look((1040.0, 982.3, -30.0), (1077.0, 875.3, -2.0), 50.0, "plate"),
    "3D: soundboard and ribs": kit.Look((1060.0, 322.3, -60.0), (1100.0, 827.3, 0.0), 35.0, "plate"),
    "3D: plate and strut": kit.Look((600.0, 1522.3, -500.0), (1000.0, 857.3, 15.0), 45.0, "plate"),
    "3D: spine hinge": kit.Look((480.0, 900.0, -960.0), (700.0, 975.0, -705.0), 50.0, "keyBed"),
    "3D: lid open": kit.Look((-2600.0, 2300.0, 2600.0), (1300.0, 1100.0, 0.0), 30.0, "keyBed"),
    "3D: prop": kit.Look((450.0, 1500.0, 1250.0), (1050.0, 940.0, 450.0), 32.0, "keyBed"),
}

# The views that show only some parts (the owner's, 2026-12-11): the string path and what it rests
# on, and the hammer with its shank and flange.
VIEW_PARTS: kit.ViewParts = {
    "String path and hammer": {
        "44", "45", "46", "47", "48", "48A", "62", "62A", "62B", "63", "64", "71", "73", "73B", "77", "79", "80",
        "80A", "81", "82",
    },
    # The plate, its strut and bolts, and what they stand over and are bolted to.
    "3D: plate and strut": {p.id for p in section.PARTS if p.system == "strings"} | {"101", "100A"},
    # Inside the case: every part but the lid's (the lid, its props, the music desk), which would hide it.
    "3D: middle C's slice": {p.id for p in section.PARTS if p.system != "lid"},
    "3D: hammer and strings": {p.id for p in section.PARTS if p.system != "lid"},
    # Middle C's key, its white key top and C sharp's beside it, on the key frame and its rails (step 1.5b).
    "3D: keys": {p.id for p in section.PARTS if p.system == "keys"} | {"21", "24"},
    # The damper, and what it works with: the key, the hammer and the strings.
    "3D: damper": {p.id for p in section.PARTS if p.system == "dampers"}
    | {"15", "24", "22", "23", "46", "47", "48", "48A", "62"},
    # The lyre and the sustain pedal's chain up to the dampers, with the key under them.
    "3D: pedals": {p.id for p in section.PARTS if p.system in ("pedals", "dampers")} | {"15", "24", "62"},
    # From below the key bed: the soft pedal's chain, and the key frame and keys it shifts.
    "3D: soft pedal": {p.id for p in section.PARTS if p.system in ("pedals", "keys")},
    # From above the pinblock: middle C's strings fanning from their tuning pins to the agraffe's three holes.
    "3D: pin field and agraffe": {"62", "62A", "63", "64", "71", "73"},
    "3D: agraffe": {"62", "62A", "63", "73"},
    # From above middle C's bridge: its strings turning round their staggered pins (the side bearing).
    "3D: bridge pins": {"62", "62B", "79", "80", "80A", "81"},
    # From above, without the soundboard: the rim, the belly rails and the five beams, on the key bed.
    "3D: rim and beams": {"1", "68", "83", "84", "85", "99", "100", "100A", "101"},
    # From below: the soundboard's diagonal ribs, cut to middle C's slice, with the bridge above them.
    "3D: soundboard and ribs": {"62", "79", "80", "80A", "81", "82"},
    # From outside the spine, under the lid's overhang: the front spine hinge, its leaves in the rim and the lid.
    "3D: spine hinge": {"100", "100A", "102", "102D", "102E"},
    # Inside the bent side's front, the lid hidden: the prop, its hinge, rail and catch, on the rims.
    "3D: prop": {"100", "100A", "103", "103A", "103B", "108", "108A", "108B", "108C"},
}  # fmt: skip

ANCHOR_LABELS = {"floor": "Floor"} | {a.key: a.label for a in ANCHORS}

# The sliders that only pose the drawing (kit: they turn its pivots, with no rebuild).
POSE_KEYS = {section.KEY_DEPTH, section.SUSTAIN_DEPTH, section.SOSTENUTO_DEPTH, section.SOFT_DEPTH, section.LID_POSE}
# The pose's memory (kit.pose): whether the sostenuto holds the damper, from the order the sliders moved in.
STATE = [(section.SOSTENUTO_HELD, "Held by sostenuto")]
remember = section.remember
SHELL = {dict(SYSTEMS)[key] for key in ("case", "lid", "legs")}  # the parts "Hide the case, lid, legs and floor" hides
PIVOT = "Pivot: "  # the pivots' object names: "Pivot: key", "Pivot: wippen" ...


def build(P: kit.Params, root: bpy.types.Collection) -> None:
    """Builds every part as a solid, at rest, the moving ones on pivots that pose() turns. The section
    views look at the same solids, cut at middle C's plane (kit.make_cameras)."""
    mats = kit.make_materials()
    moved = section.anchor_offsets(P.as_dict())
    collections: dict[str, bpy.types.Collection] = {}
    for key, label in SYSTEMS:
        c = bpy.data.collections.new(label)
        root.children.link(c)
        collections[key] = c
    objects: dict[str, bpy.types.Object] = {}
    rest = P.as_dict() | dict.fromkeys(POSE_KEYS, 0.0)  # drawn at rest; pose() then turns the pivots
    drawn = section.parts(rest)
    for i, part in enumerate(drawn):
        dy = moved[part.anchor]
        facts = {
            "part_id": part.id, "part_name": part.name, "part_aka": part.aka,
            "part_system": dict(SYSTEMS)[part.system], "part_anchor": ANCHOR_LABELS[part.anchor],
            "part_src": part.src, "part_note": part.note, "part_desc": part.desc,
        }  # fmt: skip
        # Its cut at middle C's plane, which the section views show: each part's a little nearer than
        # the one before it, so where two meet (a pin in its rail) the later one shows, in drawing order.
        cap = kit.cap_at(i, len(drawn))
        obj = kit.solid_object(f"{part.id} {part.name}", section.part_solids(part, dy), mats,
                               collections[part.system], cap)  # fmt: skip
        for key, value in facts.items():
            obj[key] = value
        for child in obj.children:  # its meshes' cages, with their modifiers (kit.cage_child)
            child["cage_of"], child["part_system"] = part.id, facts["part_system"]
        objects[part.id] = obj
        if part.parent:
            # Fixed to its parent (the hammer's head and felt to its shank), staying where it's drawn.
            fix_to(obj, objects[part.parent])
    make_pivots(rest, root, objects)
    room = bpy.data.collections.new("Floor and views")
    root.children.link(room)
    # The floor's cut behind every part's, and the section cameras' far clip just behind that.
    kit.solid_object("Floor", [FLOOR], mats, room, kit.cap_at(-1, len(drawn)))["floor"] = True
    kit.make_cameras(CAMERAS, room, (0.0, kit.cap_at(-2, len(drawn))), moved)


# The floor under the piano: a slab a little past the case all round.
FLOOR = Solid("xz", [(-1500.0, -2600.0), (3600.0, -2600.0), (3600.0, 2600.0), (-1500.0, 2600.0)], -12.0, 0.0,
              "floor")  # fmt: skip


def make_pivots(values: dict[str, float], root: bpy.types.Collection, objects: dict[str, bpy.types.Object]) -> None:
    """An empty at each moving body's pin (mechanism.BODY), nested as the bodies ride on each other,
    with the body's parts fixed to it (or to their parent part, which is)."""
    rig, rest = section.posed_rig(values)
    moved = section.anchor_offsets(values)
    c = bpy.data.collections.new("Pivots")
    root.children.link(c)
    pivots: dict[str, bpy.types.Object] = {}
    # The pins that turn in the section (their axes across the keyboard), and those that turn across it
    # (their axes along x, through (z, y)).
    at: dict[str, tuple[float, float, float]] = {
        b: (x, y, 0.0) for b, ((x, y), _) in mechanism.body_turns(rig, rest).items()
    }
    at |= {b: (shift.SIDE_X, y, z) for b, ((z, y), _) in mechanism.side_turns(rest).items()}
    # And those that turn in 3D (the lid's and the prop's), each about its own axis.
    free = mechanism.turns(rest)
    at |= {b: pin for b, (pin, _, _) in free.items()}
    for body, (x, y, z) in at.items():
        e = bpy.data.objects.new(f"{PIVOT}{body}", None)
        e.empty_display_size = 0.005
        e["pivot"] = body
        if body in free:
            e.rotation_mode = "AXIS_ANGLE"
        dy = moved[mechanism.BODY_ANCHOR[body]]
        e.location = kit.at3(x, y + dy, z)
        c.objects.link(e)
        pivots[body] = e
    for body, parent in mechanism.BODY_PARENT.items():
        if parent:
            fix_to(pivots[body], pivots[parent])
    for pid, body in mechanism.BODY.items():
        obj = objects.get(pid)
        if obj is not None and obj.parent is None:
            fix_to(obj, pivots[body])


def pose(values: dict[str, float]) -> None:
    """Turns the pivots to the pose the values give (the parameters the drawing was built with, the
    Pose sliders' values and the pose's memory), lifts the ones that rise straight up (the damper, the
    pedal rods and the dowels), and slides the key frame across the keyboard."""
    rig, p = section.posed_rig(values)
    lifts, slides = mechanism.body_lifts(rig, p), mechanism.slides(p)
    turns = {b: (math.radians(a), 0.0, 0.0) for b, (_, a) in mechanism.body_turns(rig, p).items()}  # about Blender's x
    # Seen from the front (z towards the treble, y up), anticlockwise is clockwise about Blender's y.
    turns |= {b: (0.0, -math.radians(a), 0.0) for b, (_, a) in mechanism.side_turns(p).items()}
    for body, (_, (kx, ky, kz), a) in mechanism.turns(p).items():
        e = bpy.data.objects.get(f"{PIVOT}{body}")
        if e is not None:
            # The section's axis (x, y, z) is Blender's (z, x, y): kit.at3.
            e.rotation_axis_angle = (math.radians(a), kz, kx, ky)
    for body, euler in turns.items():
        e = bpy.data.objects.get(f"{PIVOT}{body}")
        if e is not None:
            e.rotation_euler = euler
            # Up is Blender's z; across the keyboard, its x.
            e.delta_location = (slides.get(body, 0.0) * kit.MM, 0.0, lifts.get(body, 0.0) * kit.MM)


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
    rig = action.rig_of(values, moved["plate"] - moved["keyboard"])
    derived.extend(action.report(rig))
    derived.extend(action.stack_report(rig, drawn_height("keyBed") + moved["keyBed"] - moved["keyboard"]))
    derived.extend(damper.report(rig))
    derived.extend(pedals.report(rig))
    derived.extend(sostenuto.report(rig))
    derived.extend(shift.report(rig, section.posed_rig(values)[1].frame_up))
    derived.extend(case.report(section.board_offset(moved)))
    derived.extend(lid.report())
    derived.extend(prop.report(moved))
    xs: list[float] = []
    ys: list[float] = []
    for part in ps:
        for shape in part.shapes:
            for loop in outlines(shape):
                xs.extend(x for x, _ in loop)
                ys.extend(y + moved[part.anchor] for _, y in loop)
    derived.append(["Middle C's section, front to back (the closed lid's length is above)", max(xs) - min(xs), "mm"])
    derived.append(["Height, floor to the highest point (the lid hinge)", max(ys), "mm"])
    cited, designed, _ = section.counts(ps)
    return {"derived": derived, "sourced": cited, "designed": designed, "parts": len(ps)}


def drawn_height(key: str) -> float:
    """An anchor's height above the floor in the drawing (the floor's is 0)."""
    if key == "floor":
        return 0.0
    a = next(a for a in ANCHORS if a.key == key)
    return a.drawn + drawn_height(a.parent)
