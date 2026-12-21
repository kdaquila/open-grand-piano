"""The CAD parts' exported files, made locally and never committed (artifacts/ is git-ignored): per part a STEP
(for CAD viewers and the FEM study) and a high-poly glTF (for Blender), and artifacts/manifest.json, which
records each part's input hash and its files' hashes: a cache key, not a record.

`uv run piano export` writes them all. `uv run piano render` and the self-test call `--ensure` first, which
re-exports when a part's inputs no longer hash to its manifest's (its parameters, its CAD code, the
libraries' versions or its tessellation changed) or a file is missing or altered. Run as
`python -m cad.artifacts [--write | --ensure]`; with no option it lists what's stale."""

import hashlib
import json
import math
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

from build123d import Face, Solid, export_step
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Trsf

from cad import agraffe, gltf
from model import string_path
from model.materials import MATERIALS

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "artifacts"
MANIFEST = FOLDER / "manifest.json"
# The tessellation: chords within a part's chord of the surface (Part.chord, LINEAR unless the part sets its
# own), and no more than ANGULAR between neighbouring normals. At 10° the agraffe's glTF is a quarter of its
# size at 5°; its normals are the surfaces' own, so it shades smooth, and its outline is held by the chord.
# A large part sets a coarser chord from its size, so its glTF stays under MESH_BUDGET (.claude/rules/cad.md).
LINEAR = 0.01  # mm, the default chord
ANGULAR = math.radians(10.0)
MESH_BUDGET = 4_000_000  # bytes: the most a part's glTF may weigh
# model/ modules whose code, not only their numbers, shapes a solid: hashed with cad/'s.
MODEL_CODE = [ROOT / "model" / "agraffe.py"]
# The STEP's frame: Z up, as CAD viewers expect and as Blender shows the model. model/ is y-up (x towards the
# tail, y up, z across towards the treble); the STEP turns it to X towards the treble, Y towards the tail, Z
# up (model (x, y, z) → STEP (z, x, y)), exactly, with no trigonometry: a cyclic swap of the axes, a rotation.
Z_UP = gp_Trsf()
Z_UP.SetValues(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0)
# STEP files carry a date in their header: one fixed date keeps an unchanged part's file byte for byte.
STEP_DATE = "2026-12-17T00:00:00"


@dataclass(frozen=True)
class Part:
    """One CAD part: its number and name (as the glossary's), its material and the colour its glTF carries
    until Blender dresses it, its inputs (as plain data, the staleness key), how to build it, and its
    tessellation's chord in mm (LINEAR unless its size calls for a coarser one: .claude/rules/cad.md)."""

    number: str
    name: str
    material: str
    color: tuple[float, float, float, float]
    key: Callable[[], dict[str, object]]
    build: Callable[[], tuple[Solid, Callable[[Face], str]]]
    chord: float = LINEAR

    @property
    def stem(self) -> str:
        return f"{self.number}-{self.name.lower().replace(' ', '-')}"

    @property
    def files(self) -> dict[str, Path]:
        return {"step": FOLDER / "step" / f"{self.stem}.step", "mesh": FOLDER / "mesh" / f"{self.stem}.glb"}


def agraffe_part() -> Part:
    def key() -> dict[str, object]:
        return agraffe.inputs(string_path.defaults()).key()

    def build() -> tuple[Solid, Callable[[Face], str]]:
        i = agraffe.inputs(string_path.defaults())
        return agraffe.solid(i), lambda f: agraffe.feature(f, i)

    return Part(agraffe.NUMBER, agraffe.NAME, "brass", linear_rgba(MATERIALS["brass"][0]), key, build)


def linear_rgba(hex_rgb: int) -> tuple[float, float, float, float]:
    """A material's sRGB colour (model/materials.py) as glTF's linear base colour factor, rounded."""

    def channel(c: int) -> float:
        s = c / 255
        return round(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4, 4)

    return (channel(hex_rgb >> 16 & 255), channel(hex_rgb >> 8 & 255), channel(hex_rgb & 255), 1.0)


PARTS = [agraffe_part()]


def code_hash() -> str:
    """The code that makes the files, hashed: every module of this package, and model/'s modules the solids
    call beyond their numbers (model/agraffe.py's axis_of turns the holes' angles into axes)."""
    h = hashlib.sha256()
    for path in [*sorted((ROOT / "cad").glob("*.py")), *MODEL_CODE]:
        h.update(path.relative_to(ROOT).as_posix().encode())
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def input_hash(part: Part) -> str:
    """What a part's files are made from, hashed: its inputs, the CAD code, the libraries and its tessellation."""
    data = {
        "part": [part.number, part.name, part.material, list(part.color)],
        "inputs": part.key(),
        "code": code_hash(),
        "build123d": version("build123d"),
        "ocp": version("cadquery-ocp-novtk"),
        "tessellation": [repr(part.chord), repr(ANGULAR)],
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


def export(part: Part) -> Exported:
    """Builds a part and exports it, in memory: its STEP and its glTF."""
    start = time.perf_counter()
    body, name_of = part.build()
    body.label = f"{part.number} {part.name}"
    # Turned in its geometry (a copy), not by a location, which STEP would write as an assembly's instance.
    upright = Solid(BRepBuilderAPI_Transform(body.wrapped, Z_UP, True).Shape())
    upright.label = body.label
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder) / f"{part.stem}.step"
        if not export_step(upright, scratch, timestamp=STEP_DATE):
            raise RuntimeError(f"part {part.number}: the STEP export failed")
        step = scratch.read_bytes()
    mesh = gltf.tessellate(body, name_of, part.chord, ANGULAR)
    glb = gltf.glb(mesh, f"{part.number} {part.name}", part.material, part.color)
    if len(glb) > MESH_BUDGET:
        raise ValueError(
            f"part {part.number} {part.name}: its glTF is {len(glb):,} bytes, over the {MESH_BUDGET:,} budget at a "
            f"{part.chord:g} mm chord; give the part a coarser chord (Part.chord, .claude/rules/cad.md)"
        )
    return Exported(step, glb, len(mesh.triangles), time.perf_counter() - start)


def write() -> None:
    """Exports every part and writes the manifest."""
    manifest: dict[str, object] = {}
    for part in PARTS:
        out = export(part)
        entry: dict[str, object] = {"name": f"{part.number} {part.name}", "inputs": input_hash(part)}
        for kind, data in (("step", out.step), ("mesh", out.mesh)):
            path = part.files[kind]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            entry[kind] = {"path": path.relative_to(FOLDER).as_posix(), "sha256": hashlib.sha256(data).hexdigest(),
                           "bytes": len(data)}  # fmt: skip
        entry["tessellation"] = {"chord mm": part.chord, "angle degrees": round(math.degrees(ANGULAR), 6)}
        entry["triangles"] = out.triangles
        manifest[part.number] = entry
        print(f"part {part.number} {part.name}, exported in {out.seconds:.1f} s:\n"
              f"  STEP  {part.files['step']}  ({len(out.step):,} bytes)\n"
              f"  glTF  {part.files['mesh']}  ({len(out.mesh):,} bytes, {out.triangles:,} triangles, "
              f"{part.chord:g} mm chord)")  # fmt: skip
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"manifest  {MANIFEST}")


def stale() -> list[str]:
    """What's out of date, each naming its file; quick, as nothing is built."""
    if not MANIFEST.exists():
        return ["artifacts/manifest.json is missing: run `uv run piano export`"]
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    found = []
    for part in PARTS:
        entry = manifest.get(part.number)
        label = f"part {part.number} {part.name}"
        if entry is None:
            found.append(f"{label}: not in the manifest; run `uv run piano export`")
            continue
        if entry["inputs"] != input_hash(part):
            found += [f"{label}: {entry[k]['path']} is stale (its inputs changed); run `uv run piano export`"
                      for k in ("step", "mesh")]  # fmt: skip
            continue
        for kind in ("step", "mesh"):
            path = FOLDER / entry[kind]["path"]
            if not path.exists():
                found.append(f"{label}: {entry[kind]['path']} is missing; run `uv run piano export`")
            elif file_hash(path) != entry[kind]["sha256"]:
                found.append(f"{label}: {entry[kind]['path']} doesn't match the manifest; run `uv run piano export`")
    known = {p.number for p in PARTS}
    found += [f"the manifest lists part {n}, which has no CAD code" for n in manifest if n not in known]
    return found


def main() -> None:
    if sys.argv[1:] == ["--write"]:
        write()
        return
    if sys.argv[1:] == ["--ensure"]:
        if stale():
            write()
        return
    problems = stale()
    for p in problems:
        print(p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
