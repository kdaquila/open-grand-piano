"""The CAD parts' exported files, made locally and never committed (artifacts/ is git-ignored): per part a STEP
(for CAD viewers and the FEM study) and a high-poly glTF (for Blender), and artifacts/manifest.json, which
records each part's input hash and its files' hashes: a cache key, not a record.

`uv run piano export` writes them all. `uv run piano render` and the self-test call `--ensure` first, which
re-exports when a part's inputs no longer hash to its manifest's (its parameters, its CAD code, the
libraries' versions or its tessellation changed) or a file is missing or altered. Run as
`python -m cad.artifacts [--write | --ensure]`; with no option it lists what's stale.

Beside the parts' own files, one STEP of the whole assembly (#407), artifacts/step/piano.step, for FreeCAD or
any CAD viewer: every solid in its place, named as in its part's STEP, in the material's colour, grouped by
part and the parts by the model's system (Piano > system > part > solid). Its manifest entry is ASSEMBLY.

A part is one or more solids (cad/solids.py's Body). One solid is named `<number> <name>`; several are each
`<number> <name> [k]`, k from 0, bass first. The STEP holds each as its own named body, the glTF one named node
each, and the manifest lists each with its placement. The test-only parts (TEST_PARTS, cad/sample.py) export
the same way to artifacts/test/, with their own manifest: `--write-test`, `--ensure-test`."""

import hashlib
import json
import math
import re
import sys
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING

from build123d import Color, Compound, Solid, export_step
from OCP.gp import gp_Trsf, gp_Vec

import cad
from cad import (
    agraffe,
    backcheck,
    boxes,
    bridge,
    fasteners,
    felts,
    gltf,
    hammer,
    hinge,
    hitch_pin,
    pinblock,
    plate,
    plate_faces,
    sample,
    string,
    tuning_pin,
)
from cad.solids import Body, own, transformed
from model import frame, section
from model.materials import MATERIALS
from model.section import Values

if TYPE_CHECKING:
    from cad.posing import Spring

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts"
MANIFEST = FOLDER / "manifest.json"
# The tessellation: chords within a part's chord of the surface (Part.chord, LINEAR unless the part sets its
# own), and no more than ANGULAR between neighbouring normals (Part.angle, where a part sets its own). At 10° the
# agraffe's glTF is a quarter of its size at 5°; its normals are the surfaces' own, so it shades smooth, and its
# outline is held by the chord. A large part sets a coarser chord from its size, so its glTF stays under MESH_BUDGET
# (.claude/rules/cad.md).
LINEAR = 0.01  # mm, the default chord
ANGULAR = math.radians(10.0)
MESH_BUDGET = 4_000_000  # bytes: the most a part's glTF may weigh
# model/ modules whose code, not only their numbers, shapes a solid: hashed with cad/'s (string_path.py's ties
# and the plate's bank, which cad/bank.py's curves follow; plate.py's outlines and curves).
MODEL_CODE = [
    ROOT / "model" / f"{name}.py" for name in ("agraffe", "hammer_shape", "plate", "string_path", "wire_path")
]
# The STEP's frame: Z up, as CAD viewers expect and as Blender shows the model. model/ is y-up (x towards the
# tail, y up, z across towards the treble); the STEP turns it to X towards the treble, Y towards the tail, Z
# up (model (x, y, z) → STEP (z, x, y)), exactly, with no trigonometry: a cyclic swap of the axes, a rotation.
Z_UP = gp_Trsf()
Z_UP.SetValues(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0)
# STEP files carry a date in their header: one fixed date keeps an unchanged part's file byte for byte.
STEP_DATE = "2026-12-17T00:00:00"
# The whole assembly's STEP (#407): its file's stem, its manifest key, and its top node's name.
ASSEMBLY = "assembly"
ASSEMBLY_STEM = "piano"
NAUO = re.compile(rb"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('\d+',([^;]*);")


@dataclass(frozen=True)
class Part:
    """One CAD part: its number and name (as the glossary's), its material and the colour its glTF carries until
    Blender dresses it (a part whose solids aren't all of one material lists each solid's in `materials`, as the
    assembly's STEP and the drawings colour them; its glTF keeps the one), its inputs at given values (as plain
    data, the staleness key: everything `build` and `spring` read of them), how to build it at given values (its
    solids, bass first), its tessellation's chord in mm (LINEAR unless its size calls for a coarser one, the same
    for all its solids: .claude/rules/cad.md) and angle in radians (likewise ANGULAR), and how many solids it has
    (the check counts them exactly). A spring that changes shape between poses gives its seats and how to build it
    between them, at given values (spring): the overlap check rebuilds it in each pose (cad/posing.py); any other
    part is moved with its body.

    `key`, `build` and `spring` take the model's values, whole (model/section.py's `defaults()`, some changed: the
    string path's parameters and the anchors' heights, by key), and read nothing else that varies. A solid is built
    where its profiles are drawn, in its anchor's drawn frame, and lifted by its anchor wherever parts are put
    together (model/section.py's `lifts`)."""

    number: str
    name: str
    material: str
    color: tuple[float, float, float, float]
    key: Callable[[Values], dict[str, object]]
    build: Callable[[Values], list[Body]]
    chord: float = LINEAR
    angle: float = ANGULAR
    smallest: float = 0.0  # mm: the least side of its triangles, for a big part of many small rounds (cad/gltf.py)
    solids: int = 1
    test: bool = False  # a test-only part (TEST_PARTS), its files in artifacts/test/
    spring: "Callable[[Values], Spring] | None" = None
    prepare: Callable[[Values], None] | None = None  # makes what `build` keeps between runs (cad/stored.py), if missing
    materials: tuple[str, ...] = ()  # each solid's material, if they differ (else every solid's is `material`)

    @property
    def stem(self) -> str:
        return f"{self.number}-{self.name.lower().replace(' ', '-')}"

    @property
    def files(self) -> dict[str, Path]:
        folder = artifacts_folder(self.test)
        return {"step": folder / "step" / f"{self.stem}.step", "mesh": folder / "mesh" / f"{self.stem}.glb"}

    @property
    def label(self) -> str:
        return f"{self.number} {self.name}"

    def labels(self) -> list[str]:
        """Each solid's name: `<number> <name>` for a part of one solid, else `<number> <name> [k]`, bass first."""
        if self.solids == 1:
            return [self.label]
        return [f"{self.label} [{k}]" for k in range(self.solids)]

    def solid_materials(self) -> list[str]:
        """Each solid's material, in the solids' order."""
        if self.materials and len(self.materials) != self.solids:
            raise ValueError(f"part {self.label}: {len(self.materials)} materials for {self.solids} solids")
        return list(self.materials) or [self.material] * self.solids

    def bodies(self, values: Values | None = None) -> list[tuple[str, Body]]:
        """The part built at the model's values (the defaults, unless given), each solid with its name; fails if it
        built a different number of solids."""
        built = self.build(section.defaults() if values is None else values)
        if len(built) != self.solids:
            raise ValueError(f"part {self.label}: built {len(built)} solids, not {self.solids}")
        return list(zip(self.labels(), built, strict=True))


def agraffe_part() -> Part:
    def key(v: Values) -> dict[str, object]:
        return agraffe.inputs(v).key()

    def build(v: Values) -> list[Body]:
        i = agraffe.inputs(v)
        return [own(agraffe.solid(i), lambda f: agraffe.feature(f, i))]

    return Part(agraffe.NUMBER, agraffe.NAME, "brass", linear_rgba(MATERIALS["brass"][0]), key, build)


def string_part() -> Part:
    def key(v: Values) -> dict[str, object]:
        return string.inputs(v).key()

    def build(v: Values) -> list[Body]:
        i = string.inputs(v)
        return [own(s, partial(string.feature, path=p)) for s, p in zip(string.solids(i), i.paths, strict=True)]

    return Part(string.NUMBER, string.NAME, "steel", linear_rgba(MATERIALS["steel"][0]), key, build,
                chord=string.CHORD, angle=string.ANGLE, solids=string.STRINGS)  # fmt: skip


def understring_felt_part() -> Part:
    def key(v: Values) -> dict[str, object]:
        return felts.under_inputs(v).key()

    def build(v: Values) -> list[Body]:
        i = felts.under_inputs(v)
        return [own(felts.under_solid(i), lambda f: felts.under_feature(f, i))]

    color = linear_rgba(MATERIALS["felt_red"][0])
    return Part(felts.UNDER_NUMBER, felts.UNDER_NAME, "felt_red", color, key, build)


def rear_felt_part() -> Part:
    def key(v: Values) -> dict[str, object]:
        return felts.rear_inputs(v).key()

    def build(v: Values) -> list[Body]:
        i = felts.rear_inputs(v)
        return [own(felts.rear_solid(i), lambda f: felts.rear_feature(f, i))]

    color = linear_rgba(MATERIALS["felt_red"][0])
    return Part(felts.REAR_NUMBER, felts.REAR_NAME, "felt_red", color, key, build)


def plate_part() -> Part:
    """Its chord is for its 2 m (.claude/rules/cad.md); its hundreds of small rounds make its triangles, and at the
    usual 10° they take its glTF to 22 MB."""

    def key(v: Values) -> dict[str, object]:
        return plate.inputs(v).key()

    def build(v: Values) -> list[Body]:
        i = plate.inputs(v)
        return [own(plate.solid(i), lambda f: plate_faces.feature(f, i))]

    def prepare(v: Values) -> None:
        plate.casting(plate.inputs(v))

    return Part(plate.NUMBER, plate.NAME, "iron", linear_rgba(MATERIALS["iron"][0]), key, build,
                chord=0.1, angle=math.radians(20.0), smallest=0.8,
                prepare=prepare)  # fmt: skip


def hitch_pin_part() -> Part:
    def key(v: Values) -> dict[str, object]:
        return hitch_pin.inputs(v).key()

    def build(v: Values) -> list[Body]:
        i = hitch_pin.inputs(v)
        return [own(s, lambda f: hitch_pin.feature(f, i)) for s in hitch_pin.solids(i)]

    return Part(hitch_pin.NUMBER, hitch_pin.NAME, "steel", linear_rgba(MATERIALS["steel"][0]), key, build, solids=3)


def pinblock_parts() -> list[Part]:
    """Middle C's tuning pins (64) and the pinblock (71) they're driven into."""
    steel, maple = (linear_rgba(MATERIALS[m][0]) for m in ("steel", "maple"))
    return [
        Part(tuning_pin.NUMBER, tuning_pin.NAME, "steel", steel, lambda v: tuning_pin.inputs(v).key(),
             tuning_pin.build, solids=tuning_pin.COUNT),
        Part(pinblock.NUMBER, pinblock.NAME, "maple", maple, lambda v: pinblock.inputs(v).key(), pinblock.build,
             chord=pinblock.CHORD),
    ]  # fmt: skip


def fastener_parts() -> list[Part]:
    """What holds the plate down (cad/fasteners.py): its bolts and screws (74, 75, 75A, 75B) and the dowels under its
    rim flange (76), one in every boss."""

    def part(number: str) -> Part:
        material = "maple" if number == frame.DOWEL else "steel"
        return Part(number, fasteners.NAMES[number], material, linear_rgba(MATERIALS[material][0]),
                    lambda v: fasteners.inputs(number, v).key(), lambda v: fasteners.build(number, v),
                    solids=fasteners.COUNTS[number])  # fmt: skip

    return [part(number) for number in fasteners.NAMES]


def sample_part() -> Part:
    """The test-only part of several solids (cad/sample.py), never a piano part."""

    def key(_v: Values) -> dict[str, object]:
        return {"module": sample.NUMBER}  # its numbers are cad/sample.py's own, hashed with cad/'s code

    return Part(sample.NUMBER, sample.NAME, "steel", linear_rgba(MATERIALS["steel"][0]), key, sample.build,
                solids=sample.SOLIDS, test=True)  # fmt: skip


def linear_rgba(hex_rgb: int) -> tuple[float, float, float, float]:
    """A material's sRGB colour (model/materials.py) as glTF's linear base colour factor, rounded."""

    def channel(c: int) -> float:
        s = c / 255
        return round(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4, 4)

    return (channel(hex_rgb >> 16 & 255), channel(hex_rgb >> 8 & 255), channel(hex_rgb & 255), 1.0)


def bridge_parts() -> list[Part]:
    """The bridge (80) and middle C's six bridge pins (79): one fit, built from one Inputs
    (cad/bridge.py), so each part's staleness key is the whole fit's."""

    def key(v: Values) -> dict[str, object]:
        return bridge.inputs(v).key()

    def colour(name: str) -> tuple[float, float, float, float]:
        return linear_rgba(MATERIALS[name][0])

    return [
        Part(bridge.PINS, bridge.PINS_NAME, "steel", colour("steel"), key,
             bridge.build_pins, solids=bridge.PIN_COUNT),
        Part(bridge.BRIDGE, bridge.BRIDGE_NAME, "maple", colour("maple"), key,
             bridge.build_bridge),
    ]  # fmt: skip


def backcheck_parts() -> list[Part]:
    """The backcheck (22: its leather, its cushion and its block) and its wire (23): one fit, built from one Inputs
    (cad/backcheck.py), so each part's staleness key is the whole fit's."""

    def key(v: Values) -> dict[str, object]:
        return backcheck.inputs(v).key()

    maple, steel = (linear_rgba(MATERIALS[m][0]) for m in ("maple", "steel"))
    return [
        Part(backcheck.NUMBER, backcheck.NAME, "maple", maple, key,
             backcheck.build_backcheck, solids=3, materials=backcheck.MATERIALS),
        Part(backcheck.WIRE, backcheck.WIRE_NAME, "steel", steel, key, backcheck.build_wire),
    ]  # fmt: skip


def hammer_parts() -> list[Part]:
    """The moving hammer (46 to 48A): one fit, built from one Inputs (cad/hammer.py), so each
    part's staleness key is the whole fit's."""

    def key(v: Values) -> dict[str, object]:
        return hammer.inputs(v).key()

    def part(number: str, material: str, solids: int = 1) -> Part:
        return Part(number, hammer.NAMES[number], material, linear_rgba(MATERIALS[material][0]), key,
                    lambda v: hammer.bodies(number, hammer.inputs(v)), solids=solids)  # fmt: skip

    return [part(hammer.SHANK, "maple_soft"), part(hammer.BUSHING, "cloth_red", solids=2),
            part(hammer.CORE, "maple"), part(hammer.COVERING, "leather"), part(hammer.STRIP, "maple"),
            part(hammer.HEAD, "maple_soft"), part(hammer.PIN, "steel"), part(hammer.FELT, "felt")]  # fmt: skip


def hinge_parts() -> list[Part]:
    """What the hammer hangs from (cad/hinge.py): its flange (44), its centre pin (44A) and screw (44B) and the hammer
    rail (43), one fit from one Inputs; and the drop screw (45), whose tip the regulation places, from its own."""

    def key(v: Values) -> dict[str, object]:
        return hinge.inputs(v).key()

    def color(material: str) -> tuple[float, float, float, float]:
        return linear_rgba(MATERIALS[material][0])

    def part(number: str, material: str) -> Part:
        return Part(number, hinge.NAMES[number], material, color(material), key,
                    lambda v: hinge.bodies(number, hinge.inputs(v)))  # fmt: skip

    return [
        part(hinge.RAIL, "maple"), part(hinge.FLANGE, "maple"), part(hinge.PIN, "steel"), part(hinge.SCREW, "steel"),
        Part(hinge.DROP, hinge.NAMES[hinge.DROP], "steel", color("steel"), lambda v: hinge.drop_inputs(v).key(),
             lambda v: hinge.drop_bodies(hinge.drop_inputs(v))),
    ]  # fmt: skip


PARTS = [*backcheck_parts(), *hinge_parts(), *hammer_parts(), string_part(), understring_felt_part(), rear_felt_part(),
         agraffe_part(), plate_part(), hitch_pin_part(), *bridge_parts(), *pinblock_parts(),
         *fastener_parts()]  # fmt: skip
# Test-only parts: built, checked, exported (to artifacts/test/) and dressed like the piano's, never part of it.
TEST_PARTS = [sample_part()]


def artifacts_folder(test: bool) -> Path:
    """Where the piano's parts' files go, or the test parts'."""
    return FOLDER / "test" if test else FOLDER


def code_files() -> list[Path]:
    return [*sorted((ROOT / "cad").glob("*.py")), *MODEL_CODE]


def code_hash() -> str:
    """The code that makes the files, hashed: every module of this package, and model/'s modules the solids
    call beyond their numbers (model/agraffe.py's axis_of turns the holes' angles into axes; string_path.py
    gives the hitch pins' ties and the plate's bank, wire_path.py the strings' paths)."""
    h = hashlib.sha256()
    for path in code_files():
        h.update(path.relative_to(ROOT).as_posix().encode())
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def store_boxes(found: Mapping[str, tuple[str, Sequence[boxes.Box]]], test: bool = False) -> None:
    """Stores parts' boxes for the drawings (cad/boxes.py's store), unless a module that shapes them was edited since
    this process read it: the solids are then the old code's, and the input hash, read from the files, the new's."""
    if all(path.stat().st_mtime < cad.LOADED_AT for path in code_files()):
        boxes.store(artifacts_folder(test), found)


def input_hash(part: Part, code: str | None = None) -> str:
    """What a part's files are made from, hashed: its inputs, the CAD code, the libraries and its tessellation. code:
    code_hash(), when many parts are hashed at once (it reads every module)."""
    data = {
        "part": [part.number, part.name, part.material, list(part.color)],
        "solids' materials": part.solid_materials(),
        "inputs": part.key(section.defaults()),
        "code": code_hash() if code is None else code,
        "build123d": version("build123d"),
        "ocp": version("cadquery-ocp-novtk"),
        "tessellation": [repr(part.chord), repr(part.angle), repr(part.smallest)],
        "step date": STEP_DATE,
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Exported:
    step: bytes
    mesh: bytes
    triangles: int
    seconds: float


def lift_of(number: str) -> float:
    """How far a part stands above where it's built, at the defaults (mm): model/section.py's `lifts`, as the
    assembly's STEP, the Blender scene and the drawings raise it. 0 for a test part, which has no anchor."""
    return section.lifts(section.defaults()).get(number, 0.0)


def part_shape(
    part: Part, bodies: list[tuple[str, Body]], colored: bool = False, lift: float = 0.0
) -> Solid | Compound:
    """A part's solids as its STEP holds them, turned Z up: one solid named `<number> <name>`, or a compound of
    that name holding each named solid. Turned in their geometry (copies), not by a location, which STEP would
    write as an assembly's instance. A part's copies are written out too, each its own body (cad/solids.py's
    transformed): a mirror can't be an instance's location, the FEM study meshes bodies, not instances, and a
    shared instance would carry one name for all its copies (FreeCAD names each by its product). Colored, each
    solid is in its material's colour; lift raises it (the assembly's, lift_of)."""
    upright = []
    turn = gp_Trsf()
    turn.SetTranslation(gp_Vec(0, lift, 0))
    turn = Z_UP.Multiplied(turn) if lift else Z_UP
    for (name, body), material in zip(bodies, part.solid_materials(), strict=True):
        solid = transformed(body.solid, turn)
        solid.label = name
        if colored:
            solid.color = step_color(material)
        upright.append(solid)
    return upright[0] if len(upright) == 1 else Compound(children=upright, label=part.label)


def step_bytes(shape: Solid | Compound, stem: str) -> bytes:
    """A shape (a solid, or a tree of named compounds and solids) as an AP214 STEP, its header's date fixed."""
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder) / f"{stem}.step"
        if not export_step(shape, scratch, timestamp=STEP_DATE):
            raise RuntimeError(f"{stem}: the STEP export failed")
        step = scratch.read_bytes()
    return steady_styles(steady_links(step))


ENTITY = re.compile(rb"#(\d+) = (.*?);\r?\n", re.S)
REF = re.compile(rb"#(\d+)")
STYLES = b"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION"


def steady_styles(step: bytes) -> bytes:
    """OpenCascade writes the solids' colours last, one presentation block per styled solid, in an order that
    varies from one export to the next (it walks a map keyed by the shapes' addresses), and a colour several
    blocks share is defined in whichever comes first. So the same assembly could write other bytes (#409: the
    hitch pins, three solids of one colour). The tail from the first block to ENDSEC is written again in one
    order: the blocks sorted by what they style (the entities before the tail they point at), each entity
    written once, depth first from its block, on one line, numbered on from the tail's first number. A file
    with no colours, or whose tail isn't only those blocks, is left as it is."""
    head_end = step.find(STYLES)
    end = step.find(b"ENDSEC;", head_end)
    if head_end < 0 or end < 0:
        return step
    start = step.rfind(b"\n", 0, head_end) + 1
    tail = step[start:end]
    entities = {int(m.group(1)): re.sub(rb"\r?\n *", b"", m.group(2)) for m in ENTITY.finditer(tail)}
    if b"".join(m.group(0) for m in ENTITY.finditer(tail)) != tail or not entities:
        return step
    first = min(entities)
    if any(int(r) in entities for r in REF.findall(step[:start])):
        return step  # something before the tail points into it: leave the file alone

    def outside(n: int, seen: set[int]) -> list[int]:
        """What block n points at before the tail, depth first."""
        out: list[int] = []
        for r in (int(x) for x in REF.findall(entities[n])):
            if r in entities:
                if r not in seen:
                    seen.add(r)
                    out += outside(r, seen)
            else:
                out.append(r)
        return out

    roots = [n for n, text in entities.items() if text.startswith(STYLES)]
    roots.sort(key=lambda n: outside(n, {n}))
    order: list[int] = []
    placed: set[int] = set()

    def visit(n: int) -> None:
        placed.add(n)
        order.append(n)
        for r in (int(x) for x in REF.findall(entities[n])):
            if r in entities and r not in placed:
                visit(r)

    for n in roots:
        visit(n)
    if len(order) != len(entities):
        return step  # an entity no block reaches: leave the file alone
    new = {old: first + i for i, old in enumerate(order)}

    def renumber(text: bytes) -> bytes:
        return REF.sub(lambda m: b"#%d" % new.get(int(m.group(1)), int(m.group(1))), text)

    lines = b"".join(b"#%d = %s;\n" % (new[n], renumber(entities[n])) for n in order)
    return step[:start] + lines + step[end:]


def steady_links(step: bytes) -> bytes:
    """OpenCascade numbers each assembly link (a NEXT_ASSEMBLY_USAGE_OCCURRENCE's id, a label nothing refers
    to) from a counter that runs on across exports in one process, and wraps the entity's line where the longer
    id pushes it past its width, so the same shape exported after another would write other bytes. Each link is
    written again on one line, numbered from 1 in the file's order. The writer breaks lines only between an
    entity's tokens, after a newline's indent, and a name holds no line break or semicolon."""
    count = iter(range(1, 1_000_000))

    def again(m: re.Match[bytes]) -> bytes:
        rest = re.sub(rb"\r?\n *", b"", m.group(1))
        return b"NEXT_ASSEMBLY_USAGE_OCCURRENCE('%d',%s;" % (next(count), rest)

    return NAUO.sub(again, step)


def step_color(material: str) -> Color:
    """A material's sRGB colour (model/materials.py), as the assembly's STEP gives its solids."""
    return Color(f"#{MATERIALS[material][0]:06x}")


def export(part: Part, bodies: list[tuple[str, Body]] | None = None) -> Exported:
    """Builds a part (unless its bodies are given) and exports it, in memory: its STEP and its glTF, each solid
    its own named body or node."""
    start = time.perf_counter()
    bodies = part.bodies() if bodies is None else bodies
    step = step_bytes(part_shape(part, bodies), part.stem)
    meshes = [
        (name, gltf.tessellate(body.solid, body.faces, part.chord, part.angle, part.smallest)) for name, body in bodies
    ]
    glb = gltf.glb(meshes, part.material, part.color)
    if len(glb) > MESH_BUDGET:
        raise ValueError(
            f"part {part.number} {part.name}: its glTF is {len(glb):,} bytes, over the {MESH_BUDGET:,} budget at a "
            f"{part.chord:g} mm chord; give the part a coarser chord (Part.chord, .claude/rules/cad.md)"
        )
    return Exported(step, glb, sum(len(m.triangles) for _, m in meshes), time.perf_counter() - start)


def solid_entries(bodies: list[tuple[str, Body]]) -> list[dict[str, object]]:
    """The manifest's list of a part's solids: each one's name, and for a copy its shape and its placement
    (the top three rows of its 4-by-4 matrix, in the model's frame, mm); None for a solid of its own numbers."""
    out: list[dict[str, object]] = []
    for name, body in bodies:
        c = body.copy
        out.append({"name": name, "shape": None if c is None else c.shape,
                    "placement": None if c is None else [v + 0.0 for v in c.place.matrix()]})  # fmt: skip
    return out


def system_of(part: Part) -> str:
    """The model's system a part belongs to (model/section.py's PARTS); a test-only part goes in the case, as
    the assembly scene files it (its stand-in there)."""
    if part.test:
        return "case"
    systems = {p.id: p.system for p in section.PARTS}
    if part.number not in systems:
        raise ValueError(f"part {part.label} has no part in the model's data (model/section.py)")
    return systems[part.number]


def assembly_name(test: bool) -> str:
    return "Test parts" if test else "Piano"


def assembly_key(parts: list[Part], test: bool) -> dict[str, object]:
    """What the assembly's STEP is made from: each part's input hash, system and lift, and the systems' names."""
    return {"name": assembly_name(test), "systems": [list(s) for s in section.SYSTEMS],
            "parts": [[p.number, system_of(p), lift_of(p.number), input_hash(p)] for p in parts]}  # fmt: skip


def assembly_hash(parts: list[Part], test: bool) -> str:
    return hashlib.sha256(json.dumps(assembly_key(parts, test), sort_keys=True).encode()).hexdigest()


def assembly(parts: list[Part], built: dict[str, list[tuple[str, Body]]], test: bool = False) -> Compound:
    """The whole assembly (#407): a compound named Piano (or Test parts) holding a compound per system that has
    parts, in the model's order (model/section.py's SYSTEMS) and named as it names them, each holding its parts
    in their list's order, each as its own STEP holds it (part_shape), each solid in its material's colour,
    lifted to where its anchor stands (lift_of)."""
    groups = []
    for key, label in section.SYSTEMS:
        members = [
            part_shape(p, built[p.number], colored=True, lift=lift_of(p.number)) for p in parts if system_of(p) == key
        ]
        if members:
            groups.append(Compound(children=members, label=label))
    return Compound(children=groups, label=assembly_name(test))


def assembly_file(test: bool = False) -> Path:
    return artifacts_folder(test) / "step" / f"{ASSEMBLY_STEM}.step"


def write(test: bool = False) -> None:
    """Exports every part (or every test part, to TEST_FOLDER) and writes the manifest."""
    folder, parts = artifacts_folder(test), (TEST_PARTS if test else PARTS)
    manifest: dict[str, object] = {}
    built: dict[str, list[tuple[str, Body]]] = {}
    found: dict[str, tuple[str, list[boxes.Box]]] = {}
    for part in parts:
        built[part.number] = bodies = part.bodies()
        found[part.number] = (input_hash(part), [boxes.box_of(body.solid) for _, body in bodies])
        out = export(part, bodies)
        entry: dict[str, object] = {"name": part.label, "inputs": found[part.number][0]}
        paths = part.files
        for kind, data in (("step", out.step), ("mesh", out.mesh)):
            path = paths[kind]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            entry[kind] = {"path": path.relative_to(folder).as_posix(), "sha256": hashlib.sha256(data).hexdigest(),
                           "bytes": len(data)}  # fmt: skip
        entry["tessellation"] = {"chord mm": part.chord, "angle degrees": round(math.degrees(part.angle), 6)}
        entry["triangles"] = out.triangles
        entry["solids"] = solid_entries(bodies)
        manifest[part.number] = entry
        print(f"part {part.label}, {part.solids} solid{'s' if part.solids > 1 else ''}, exported in "
              f"{out.seconds:.1f} s:\n"
              f"  STEP  {paths['step']}  ({len(out.step):,} bytes)\n"
              f"  glTF  {paths['mesh']}  ({len(out.mesh):,} bytes, {out.triangles:,} triangles, "
              f"{part.chord:g} mm chord)")  # fmt: skip
    start = time.perf_counter()
    step = step_bytes(assembly(parts, built, test), ASSEMBLY_STEM)
    path = assembly_file(test)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(step)
    manifest[ASSEMBLY] = {"name": assembly_name(test), "inputs": assembly_hash(parts, test),
                          "step": {"path": path.relative_to(folder).as_posix(),
                                   "sha256": hashlib.sha256(step).hexdigest(), "bytes": len(step)}}  # fmt: skip
    print(
        f"assembly {assembly_name(test)}, {len(parts)} part{'s' if len(parts) > 1 else ''}, exported in "
        f"{time.perf_counter() - start:.1f} s:\n  STEP  {path}  ({len(step):,} bytes)"
    )
    manifest_path = folder / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"manifest  {manifest_path}")
    store_boxes(found, test)


def stale(test: bool = False) -> list[str]:
    """What's out of date, each naming its file; quick, as nothing is built."""
    folder, parts = artifacts_folder(test), (TEST_PARTS if test else PARTS)
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        return [f"{manifest_path.relative_to(FOLDER.parent).as_posix()} is missing: run `uv run piano export`"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    found = []
    for part in parts:
        entry = manifest.get(part.number)
        label = f"part {part.number} {part.name}"
        if entry is None or "solids" not in entry:  # not there, or written before parts had several solids
            found.append(f"{label}: not in the manifest; run `uv run piano export`")
            continue
        if entry["inputs"] != input_hash(part):
            found += [f"{label}: {entry[k]['path']} is stale (its inputs changed); run `uv run piano export`"
                      for k in ("step", "mesh")]  # fmt: skip
            continue
        for kind in ("step", "mesh"):
            path = folder / entry[kind]["path"]
            if not path.exists():
                found.append(f"{label}: {entry[kind]['path']} is missing; run `uv run piano export`")
            elif file_hash(path) != entry[kind]["sha256"]:
                found.append(f"{label}: {entry[kind]['path']} doesn't match the manifest; run `uv run piano export`")
    entry = manifest.get(ASSEMBLY)
    if entry is None:
        found.append(f"the assembly ({ASSEMBLY_STEM}.step) is not in the manifest; run `uv run piano export`")
    elif entry["inputs"] != assembly_hash(parts, test):
        found.append(f"the assembly: {entry['step']['path']} is stale (a part or its system changed); "
                     "run `uv run piano export`")  # fmt: skip
    elif not (folder / entry["step"]["path"]).exists():
        found.append(f"the assembly: {entry['step']['path']} is missing; run `uv run piano export`")
    elif file_hash(folder / entry["step"]["path"]) != entry["step"]["sha256"]:
        found.append(f"the assembly: {entry['step']['path']} doesn't match the manifest; run `uv run piano export`")
    known = {p.number for p in parts} | {ASSEMBLY}
    found += [f"the manifest lists part {n}, which has no CAD code" for n in manifest if n not in known]
    return found


def main() -> None:
    args = sys.argv[1:]
    test = args[:1] in (["--write-test"], ["--ensure-test"])
    if args in (["--write"], ["--write-test"]):
        write(test)
        return
    if args in (["--ensure"], ["--ensure-test"]):
        if stale(test):
            write(test)
        return
    problems = stale()
    for p in problems:
        print(p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
