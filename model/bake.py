"""The bake: each mesh's cage (shapes.Mesh) with its modifiers applied in Blender, the applied mesh that's
checked, measured, cut for the section and handed on (.claude/rules/model.md's meshing standard).

`python -m model.bake --blender <blender.exe>` is the gate's bake (`uv run piano check` runs it): it
builds the model at the defaults and at every parameter's minimum and maximum, with the sample cages
(model/cages.py), and has headless Blender (blender/bake.py) apply every cage the cache lacks. Each
applied mesh is a JSON file in CACHE/<Blender's version>/<key>.json, its key a hash of the cage, its
edge data and its recipe (key): an unchanged mesh isn't baked again. `--skip <why>` records that the
bake didn't run (no Blender), and the baked checks are skipped, loudly.

Plain Python with no packages, as Blender imports it too: blender/bake.py turns cages into Blender's
objects and reads what its modifiers make. The applied mesh is triangles. Landmarks are carried through
Blender as named point attributes (blender/bake.py says how) and come back as the applied mesh's
vertices, in order.

A cage made by model/mesh.py's Builder has its applied mesh attached as it's made (attach), so moving
the cage (Mesh.moved) moves it too; surface gives the mesh a check works on.
"""

import hashlib
import json
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from model.shapes import Bevel, Mesh, Modifier, SmoothByAngle, Subdivision

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".bake"  # git-ignored
STATE = CACHE / "state.json"  # what the last bake did: {"blender": version or None, "why": ...}
FORMAT = 1  # the cache files' format: a change to it, or to what the bake does, bakes everything again
LANDMARK = "landmark "  # a landmark's point attribute in Blender: this, then its name
NAME_MAX = 60  # characters in a landmark's attribute name (Blender keeps up to 63 bytes)
LANDMARK_MAX = 1000  # vertices in one landmark, so its attribute's mixes stay apart from its own (blender/bake.py)


def landmark_problems(mesh: Mesh) -> list[str]:
    """Landmarks the bake can't carry: a name too long for Blender's attribute names (NAME_MAX), more than
    LANDMARK_MAX vertices, or a vertex given twice."""
    out = []
    for name, idx in mesh.landmarks:
        if len(name.encode()) > NAME_MAX:
            out.append(f"landmark {name!r}: its name is over {NAME_MAX} bytes, more than Blender's attributes keep")
        if len(idx) > LANDMARK_MAX:
            out.append(f"landmark {name!r}: {len(idx)} vertices, over {LANDMARK_MAX}")
        if len(set(idx)) != len(idx):
            out.append(f"landmark {name!r} repeats a vertex")
    return out


# In Blender: a function applying a mesh's recipe there and then (blender/bake.py installs it).
APPLIER: Callable[[Mesh], Mesh] | None = None

# The cages looked up since this process started, by key: those found and those missing.
SEEN: dict[str, Mesh] = {}
MISSING: dict[str, Mesh] = {}


# ---------- A cage as data ----------


def modifier_data(mod: Modifier) -> dict[str, Any]:
    if isinstance(mod, Bevel):
        return {"kind": "bevel", "width": mod.width, "segments": mod.segments, "profile": mod.profile}
    if isinstance(mod, SmoothByAngle):
        return {"kind": "smooth by angle", "angle": mod.angle}
    return {"kind": "subdivision", "levels": mod.levels}


def modifier_of(d: dict[str, Any]) -> Modifier:
    if d["kind"] == "bevel":
        return Bevel(float(d["width"]), int(d["segments"]), float(d["profile"]))
    if d["kind"] == "subdivision":
        return Subdivision(int(d["levels"]))
    if d["kind"] == "smooth by angle":
        return SmoothByAngle(float(d["angle"]))
    raise ValueError(f"no modifier {d['kind']!r}")


def cage_data(mesh: Mesh) -> dict[str, Any]:
    """What the bake needs of a cage, as JSON: what makes its applied mesh (not its material, fem or
    shading, which the applied mesh takes from the cage; so a recipe's SmoothByAngle, shading alone, isn't
    in it, and the bake doesn't apply it)."""
    return {
        "verts": [list(v) for v in mesh.verts],
        "faces": [list(f) for f in mesh.faces],
        "landmarks": [[name, list(idx)] for name, idx in mesh.landmarks],
        "bevels": [list(e) for e in mesh.bevels],
        "creases": [list(e) for e in mesh.creases],
        "recipe": [modifier_data(m) for m in mesh.recipe if not isinstance(m, SmoothByAngle)],
    }


def cage_of(d: dict[str, Any]) -> Mesh:
    """A cage from its data (cage_data), in no material."""
    return Mesh(
        tuple((float(x), float(y), float(z)) for x, y, z in d["verts"]),
        tuple(tuple(int(i) for i in f) for f in d["faces"]),
        "cage",
        tuple((str(n), tuple(int(i) for i in idx)) for n, idx in d["landmarks"]),
        recipe=tuple(modifier_of(m) for m in d["recipe"]),
        bevels=tuple((int(a), int(b), float(w)) for a, b, w in d["bevels"]),
        creases=tuple((int(a), int(b), float(w)) for a, b, w in d["creases"]),
    )


_BAKER: list[str] = []  # the hash of blender/bake.py, read once


def baker() -> str:
    """A hash of Blender's side of the bake (blender/bake.py): a change to how it bakes bakes everything again."""
    if not _BAKER:
        _BAKER.append(hashlib.sha256((ROOT / "blender" / "bake.py").read_bytes()).hexdigest()[:16])
    return _BAKER[0]


def key(mesh: Mesh) -> str:
    """The cache's key for a cage: a hash of its data, the bake's format and Blender's side of the bake."""
    text = json.dumps({"format": FORMAT, "baker": baker(), "cage": cage_data(mesh)}, sort_keys=True,
                      separators=(",", ":"))  # fmt: skip
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def applied_of(d: dict[str, Any], cage: Mesh) -> Mesh:
    """The applied mesh from its data (a cache file: its vertices, triangles and landmarks), taking the
    cage's material, fem and shading."""
    return Mesh(
        tuple((float(x), float(y), float(z)) for x, y, z in d["verts"]),
        tuple((int(a), int(b), int(c)) for a, b, c in d["tris"]),
        cage.m,
        tuple((str(n), tuple(int(i) for i in idx)) for n, idx in d["landmarks"]),
        cage.fem,
        smooth=cage.smooth,
    )


# ---------- The cache ----------

_STATE: dict[str, Any] = {}  # STATE's contents, read once


def state() -> dict[str, Any]:
    """What the last bake recorded: {"blender": its version, or None if it was skipped, "why": ...}; a
    skip, if no bake has run here."""
    if not _STATE:
        try:
            _STATE.update(json.loads(STATE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            _STATE.update(blender=None, why="no bake has run here (`uv run piano check` runs it)")
    return _STATE


def skipped() -> bool:
    """Whether the baked checks are skipped: the last bake didn't run Blender."""
    return state()["blender"] is None


def cache_dir() -> Path:
    return CACHE / str(state()["blender"])


_LOADED: dict[str, dict[str, Any]] = {}


def lookup(mesh: Mesh) -> Mesh | None:
    """The cage's applied mesh from the cache, if the bake ran and has it (and it's noted, found or not)."""
    k = key(mesh)
    if skipped():
        MISSING[k] = mesh
        return None
    if k not in _LOADED:
        try:
            _LOADED[k] = json.loads((cache_dir() / f"{k}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            MISSING[k] = mesh
            return None
    SEEN[k] = mesh
    return applied_of(_LOADED[k], mesh)


def attach(mesh: Mesh) -> Mesh:
    """The cage with its applied mesh attached, if it can be had (Blender's, or the cache's)."""
    if mesh.applied is not None:
        return mesh
    got = APPLIER(mesh) if APPLIER is not None else lookup(mesh)
    return replace(mesh, applied=got) if got is not None else mesh


def applied(mesh: Mesh) -> Mesh | None:
    """The cage's applied mesh: attached, from Blender (in Blender) or from the cache; None if it can't be
    had (the bake was skipped, or it missed this cage)."""
    if mesh.applied is not None:
        return mesh.applied
    return APPLIER(mesh) if APPLIER is not None else lookup(mesh)


def surface(mesh: Mesh) -> Mesh | None:
    """The mesh a check works on: the applied mesh, or the cage itself where its recipe is empty and the
    bake hasn't got it (no modifiers to apply: the same surface, triangulated as a fan); None for a cage
    with a recipe and no applied mesh."""
    got = applied(mesh)
    if got is not None or mesh.recipe:
        return got
    return mesh


# ---------- The gate's bake ----------


def variants() -> list[dict[str, float]]:
    """The values the model is checked at: the defaults, and each parameter at its minimum and maximum."""
    from model import string_path

    return [{}] + [{p.key: v} for p in string_path.PARAMS for v in (p.lo, p.hi)]


def collect() -> None:
    """Builds every mesh the checks will look up, so each is noted (SEEN or MISSING): the model at
    every variant, its agraffe's head as string_path measures it, and the sample cages."""
    from model import cages, section, string_path

    _ = cages.SAMPLES
    for v in variants():
        try:
            section.parts(v)
            string_path.agraffe_measured(string_path.defaults() | v)
        except ValueError:
            pass  # the model fails there, and model/validate.py says so


def blender_version(blender: str) -> str:
    """Blender's version (as `blender --version` prints it), remembered by its path, size and time."""
    exe = Path(blender)
    stat = exe.stat()
    stamp = [str(exe.resolve()), stat.st_size, stat.st_mtime]
    memo = CACHE / "blender.json"
    try:
        known = json.loads(memo.read_text(encoding="utf-8"))
        if known["stamp"] == stamp:
            return str(known["version"])
    except (OSError, ValueError, KeyError):
        pass
    out = subprocess.run([blender, "--version"], capture_output=True, text=True, check=True).stdout
    version = next((line.split()[1] for line in out.splitlines() if line.startswith("Blender ")), None)
    if version is None:
        raise SystemExit(f"Bake: can't read Blender's version from `{blender} --version`:\n{out}")
    memo.write_text(json.dumps({"stamp": stamp, "version": version}), encoding="utf-8")
    return version


def write_state(blender: str | None, why: str) -> None:
    CACHE.mkdir(exist_ok=True)
    _STATE.clear()
    _STATE.update(blender=blender, why=why)
    STATE.write_text(json.dumps(_STATE), encoding="utf-8")


def sources() -> str:
    """A hash of the model's sources (model/*.py): the model, its parameters and their ranges are all
    written there, so the same sources make the same cages."""
    h = hashlib.sha256(f"{FORMAT} {baker()}".encode())
    for path in sorted((ROOT / "model").glob("*.py")):
        h.update(path.name.encode() + b"\0" + path.read_bytes())
    return h.hexdigest()[:32]


def bake(blender: str) -> int:
    """The gate's bake with this Blender: every cage the checks will look up that the cache lacks. The
    keys a model's sources wanted are kept (wanted-<sources>.json), so an unchanged model isn't built again
    just to find them all in the cache."""
    CACHE.mkdir(exist_ok=True)
    version = blender_version(blender)
    write_state(version, f"baked in Blender {version}")
    cache_dir().mkdir(exist_ok=True)
    wanted = cache_dir() / f"wanted-{sources()}.json"
    try:
        keys = json.loads(wanted.read_text(encoding="utf-8"))
        if all((cache_dir() / f"{k}.json").exists() for k in keys):
            print(f"Bake: {len(keys)} cages, all in the cache for these sources (Blender {version})", flush=True)
            return 0
    except (OSError, ValueError):
        pass
    collect()
    total = len(SEEN) + len(MISSING)
    print(f"Bake: {total} cages, {len(SEEN)} from the cache, {len(MISSING)} to bake in Blender {version}", flush=True)
    if not MISSING:
        wanted.write_text(json.dumps(sorted(SEEN)), encoding="utf-8")
        return 0
    job = CACHE / "job.json"
    job.write_text(json.dumps([{"key": k, "cage": cage_data(m)} for k, m in MISSING.items()]), encoding="utf-8")
    start = time.perf_counter()
    script = ROOT / "blender" / "bake.py"
    args = [blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script),
            "--", str(job), str(cache_dir())]  # fmt: skip
    done = subprocess.run(args, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        print(done.stdout + done.stderr, flush=True)
        write_state(None, "the bake failed")
        print("Bake: Blender failed (above)", flush=True)
        return 1
    lost = [k for k in MISSING if not (cache_dir() / f"{k}.json").exists()]
    if lost:
        print(f"Bake: Blender didn't write {len(lost)} of the cages", flush=True)
        return 1
    print(f"Bake: {len(MISSING)} cages baked in {time.perf_counter() - start:.1f} s", flush=True)
    wanted.write_text(json.dumps(sorted([*SEEN, *MISSING])), encoding="utf-8")
    return 0


def main() -> None:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--blender":
        sys.exit(bake(args[1]))
    if len(args) == 2 and args[0] == "--skip":
        write_state(None, args[1])
        print(f"Bake: SKIPPED ({args[1]})", flush=True)
        sys.exit(0)
    print("usage: python -m model.bake --blender <blender.exe> | --skip <why>", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    # Run as __main__, this file is a module apart from the model.bake the builders note their cages in.
    from model.bake import main as bake_main

    bake_main()
