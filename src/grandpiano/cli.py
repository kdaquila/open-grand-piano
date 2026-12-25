"""The command line, run through uv from anywhere in the repository:

    uv run piano check                            the quality gate: formatting, lint, types, rules and skills,
                                                  tests, the model's data, the CAD parts' solids
    uv run piano overlaps [--times]               the CAD parts' overlaps and joins, at rest and in every pose:
                                                  a tool for the builds that call for it, not a stage of
                                                  check (cad/overlaps.py)
    uv run piano format                           reformat the Python with ruff
    uv run piano export                           rebuild the CAD parts' files and the whole assembly's
                                                  STEP, artifacts/step/piano.step (artifacts/, git-ignored;
                                                  render re-exports stale ones itself)
    uv run piano render <part> [options]          a CAD part in Blender: its dressing, a beauty still
                                                  (see blender/cad_render.py)
    uv run piano render --selftest                every CAD part's dressing (and the test part T1's), and the
                                                  assembly scene, headless, checked
    uv run piano drawing --cut "middle C" [options]
                                                  a named 2D section cut from the CAD solids, as an SVG and
                                                  a PNG (--list for the cuts; see cad/drawing/__main__.py)
    uv run piano struts [--quick] [--out f.svg]   what the plate's struts carry under the strings' pull, as a frame
    uv run piano plan [--out plate.svg]           the whole plate from above, in the rim, with every boss, as an
                                                  SVG and a PNG (see cad/drawing/plan.py)
    uv run piano open [--screenshot out.png]      the CAD parts' assembly in Blender's window, with the Piano
                                                  tab's Hide/show the case button (see blender/cad_scene.py)
    uv run piano report [--set key=value ...]     what the piano measures, at rest or in a pose
                                                  (model/report.py)
    uv run piano snapshot <out.json>              everything the model knows, as JSON, and
    uv run piano snapshot --compare <a> <b>       what a holds that b doesn't (src/grandpiano/snapshot.py)

Paths are relative to the folder the command was run from.

Blender is found through the BLENDER environment variable (the path to blender.exe), or as the
newest "Blender x.y" folder under Program Files\\Blender Foundation; the dressing needs 5.3 or newer.
"""

import functools
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
# Options whose value is a path, resolved against the folder the command was run from.
PATH_OPTIONS = {"--render", "--save", "--screenshot"}
MINIMUM = (5, 3)


class Failed(Exception):
    """An expected failure, shown without a traceback."""


def find_blender() -> Path:
    from_env = os.environ.get("BLENDER")
    if from_env:
        path = Path(from_env)
        if not path.exists():
            raise Failed(f"BLENDER is set to {from_env}, which doesn't exist.")
        return path
    base = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Blender Foundation"
    versions: list[tuple[int, int, Path]] = []
    if base.exists():
        for folder in base.iterdir():
            match = re.fullmatch(r"Blender (\d+)\.(\d+)", folder.name)
            if match and (folder / "blender.exe").exists():
                versions.append((int(match[1]), int(match[2]), folder / "blender.exe"))
    if not versions:
        raise Failed(
            r"Blender was not found under Program Files\Blender Foundation. Install Blender 5.3 or newer, "
            "or set BLENDER to the path of blender.exe."
        )
    major, minor, path = max(versions)
    if (major, minor) < MINIMUM:
        raise Failed(f"The newest Blender found is {major}.{minor}; the dressing needs 5.3 or newer.")
    return path


# What Blender prints for errors it reports without stopping: Python tracebacks (from property
# callbacks too), its own errors and warnings, and the dressing's own warnings.
ERRORS = [
    re.compile(r"Traceback \(most recent call last\)"),
    re.compile(r"^Error:"),
    re.compile(r"^Warning:"),
    re.compile(r"\| (ERROR|WARNING) "),
    re.compile(r"not found"),
]
# Not errors: Cycles saying, as it looks for a GPU, that this computer has no NVIDIA (CUDA) or
# AMD (HIP) driver to load.
NOT_ERRORS = [re.compile(r"\| WARNING (CUEW|HIPEW) initialization failed")]


def selftest_run(args: Sequence[str]) -> None:
    """Runs Blender for one part of the self-test, showing its output as it comes; fails on its
    exit code or any error it printed."""
    errors: list[str] = []
    with subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace"
    ) as blender:
        assert blender.stdout is not None
        for line in blender.stdout:
            print(line, end="", flush=True)
            if any(e.search(line) for e in ERRORS) and not any(e.search(line) for e in NOT_ERRORS):
                errors.append(line.rstrip())
    if errors:
        raise Failed("Blender printed errors:\n  " + "\n  ".join(errors))
    if blender.returncode != 0:
        raise Failed(f"The self-test failed (exit code {blender.returncode}).")


def selftest() -> None:
    """Dresses each CAD part in Blender, headless (blender/cad_render.py --report), the test-only parts too
    (cad/sample.py's several solids), and fails on what cad_dress.problems finds in any of a part's solids:
    an untagged polygon, an open edge, no seams or no UV map. Then builds the assembly scene headless
    (blender/cad_scene.py --selftest) with the test-only parts filed in the case: every part in it, dressed
    and in its system's collection, and the case button hiding the case systems and the floor, and nothing
    else."""
    blender = str(find_blender())
    meshes = cad_meshes()
    for number, glb in meshes.items():
        args = [blender, "--background", "--factory-startup", *render_tail([number], [glb], ["--report"])]
        timed(f"Self-test, CAD part {number} dressed in Blender", functools.partial(selftest_run, args))
    args = [blender, "--background", "--factory-startup", *scene_tail(scene_plan(meshes, test=True), ["--selftest"])]
    timed("Self-test, the assembly scene in Blender", functools.partial(selftest_run, args))


# The manifests' entry for the whole assembly's STEP (cad/artifacts.py's ASSEMBLY): not a part, and no mesh.
ASSEMBLY = "assembly"


def manifest_parts(folder: Path) -> dict[str, Any]:
    """A manifest's parts, by number: every entry but the assembly's."""
    entries = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return {n: e for n, e in entries.items() if n != ASSEMBLY}


def cad_meshes() -> dict[str, Path]:
    """Each CAD part's glTF, by its number, as the manifests list them (artifacts/manifest.json, then the
    test-only parts' artifacts/test/manifest.json), after re-exporting any that are stale or missing
    (cad/artifacts.py --ensure, --ensure-test): the files aren't committed."""
    meshes: dict[str, Path] = {}
    for option, folder in (("--ensure", ROOT / "artifacts"), ("--ensure-test", ROOT / "artifacts" / "test")):
        if subprocess.run([sys.executable, "-m", "cad.artifacts", option], cwd=ROOT, check=False).returncode != 0:
            raise Failed("The CAD parts' export failed.")
        entries = manifest_parts(folder)
        meshes |= {n: folder / e["mesh"]["path"] for n, e in entries.items()}
    return meshes


def scene_plan(meshes: dict[str, Path], test: bool) -> Path:
    """Writes the assembly scene's plan (artifacts/scene.json, git-ignored): the systems, in the model's
    order, and each CAD part's number, name, system, lift (how far its anchor stands above where the part
    is drawn, mm; the model's data, model/section.py) and glTF, from the
    meshes cad_meshes() found. With test, the test-only parts too, as the self-test's stand-ins (no system:
    it files them in the case); without, they're left out."""
    sys.path.insert(0, str(ROOT))
    from model import section

    names: dict[str, str] = {}
    test_numbers: set[str] = set()
    for folder in (ROOT / "artifacts", ROOT / "artifacts" / "test"):
        entries = manifest_parts(folder)
        names |= {n: e["name"] for n, e in entries.items()}
        if folder.name == "test":
            test_numbers = set(entries)
    systems = {p.id: p.system for p in section.PARTS}
    lifts = section.lifts(section.defaults())
    real = {n: glb for n, glb in meshes.items() if n not in test_numbers}
    missing = sorted(n for n in real if n not in systems)
    if missing:
        raise Failed(f"CAD parts with no part in the model's data: {', '.join(missing)}.")
    stand_ins = {n: glb for n, glb in meshes.items() if n in test_numbers} if test else {}
    plan = {
        "systems": [list(s) for s in section.SYSTEMS],
        "parts": [{"number": n, "name": names[n], "system": systems[n], "glb": str(glb), "lift": lifts[n]}
                  for n, glb in real.items()],
        "stand_ins": [{"number": n, "name": names[n], "glb": str(glb)} for n, glb in stand_ins.items()],
    }  # fmt: skip
    path = ROOT / "artifacts" / "scene.json"
    path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def anchor_lifts() -> dict[str, float]:
    """How far each part's anchor stands above where the part is drawn, at the defaults (mm)."""
    sys.path.insert(0, str(ROOT))
    from model import section

    return section.lifts(section.defaults())


def scene_tail(plan: Path, options: Sequence[str]) -> list[str]:
    script = str(ROOT / "blender" / "cad_scene.py")
    return ["--python-exit-code", "1", "--python", script, "--", str(plan), *options]


def open_scene(rest: Sequence[str]) -> int:
    """Opens Blender's window on the assembly scene; with --screenshot, saves the window and quits."""
    options = list(rest)
    if options and (options[0] != "--screenshot" or len(options) != 2):
        raise Failed("uv run piano open [--screenshot out.png]")
    if options:
        options[1] = str(Path(options[1]).resolve())
    args = [str(find_blender()), "--factory-startup", *scene_tail(scene_plan(cad_meshes(), test=False), options)]
    return subprocess.run(args, check=False).returncode


def render_tail(numbers: Sequence[str], glbs: Sequence[Path], options: Sequence[str]) -> list[str]:
    script = str(ROOT / "blender" / "cad_render.py")
    return [
        "--python-exit-code",
        "1",
        "--python",
        script,
        "--",
        ",".join(numbers),
        os.pathsep.join(map(str, glbs)),
        *options,
    ]


def render(rest: Sequence[str]) -> int:
    """Runs Blender headless on a CAD part, or several that fit together: their dressing, and with --render a still."""
    if not rest:
        raise Failed(
            "uv run piano render <part number>[,<part number>...] [--render out.png] [--view whole|side|top|front] "
            "[--samples N] [--size WxH] [--report], "
            "or uv run piano render --selftest"
        )
    numbers, options = rest[0].split(","), list(rest[1:])
    meshes = cad_meshes()
    unknown = [n for n in numbers if n not in meshes]
    if unknown:
        raise Failed(f"No CAD part {', '.join(unknown)}; the CAD parts: {', '.join(meshes)}.")
    for i in range(1, len(options)):
        if options[i - 1] in PATH_OPTIONS:
            options[i] = str(Path(options[i]).resolve())
    if len(numbers) > 1:
        lifts = anchor_lifts()  # a test-only part hangs from no anchor
        options += ["--lifts", ",".join(str(lifts.get(n, 0.0)) for n in numbers)]
    args = [
        str(find_blender()),
        "--background",
        "--factory-startup",
        *render_tail(numbers, [meshes[n] for n in numbers], options),
    ]
    return subprocess.run(args, check=False).returncode


def drawing(module: str, rest: Sequence[str]) -> int:
    """A named 2D section (cad.drawing) or the plate's plan (cad.drawing.plan), run from the repository's root with
    --out resolved from here."""
    options = list(rest)
    for i in range(1, len(options)):
        if options[i - 1] == "--out":
            options[i] = str(Path(options[i]).resolve())
    return subprocess.run([sys.executable, "-m", module, *options], cwd=ROOT, check=False).returncode


def timed(name: str, body: Callable[[], None]) -> None:
    """Runs one stage with a header and its time; stops if it fails."""
    print(f"\n=== {name}", flush=True)
    start = time.perf_counter()
    try:
        body()
    except Failed:
        print(f"--- {name}: FAILED ({time.perf_counter() - start:.1f} s)", flush=True)
        raise
    print(f"--- {name}: OK ({time.perf_counter() - start:.1f} s)", flush=True)


def stage(name: str, args: Sequence[str]) -> None:
    """Runs one stage of the gate (a tool in this environment); stops the gate if it fails."""

    def body() -> None:
        if subprocess.run([sys.executable, "-m", *args], cwd=ROOT, check=False).returncode != 0:
            raise Failed(f"{name} failed.")

    timed(name, body)


def check() -> None:
    """The quality gate, without Blender: formatting (checked, never changed), lint, types against
    the stubs of Blender's API, the rules and skills (their links and paths:, rules_check.py) and the
    tests (tests/), then the model's own data and poses (model/validate.py) and the CAD parts'
    solids as designed (cad/check.py). Their overlaps and joins are `piano overlaps`, run when a build
    calls for it."""
    stage("Format check (ruff)", ["ruff", "format", "--check", "."])
    stage("Lint (ruff)", ["ruff", "check", "."])
    stage("Type check (mypy)", ["mypy"])
    stage("Rules and skills", ["grandpiano.rules_check"])
    stage("Tests (pytest)", ["pytest", "-q"])
    stage("Model data", ["model.validate"])
    stage("CAD parts: solids measured", ["cad.check"])


def usage() -> str:
    return (
        "uv run piano check | format | export, uv run piano overlaps [--times], "
        "uv run piano render <part> [options] | --selftest, "
        'uv run piano drawing --cut "<name>" [options] | --list, '
        "uv run piano plan [--out plate.svg], uv run piano struts [--quick], uv run piano open [--screenshot out.png], "
        "uv run piano report [--set key=value ...], or uv run piano snapshot <out.json> | --compare <a> <b>"
    )


def main() -> None:
    args = sys.argv[1:]
    try:
        if not args:
            raise Failed(usage())
        command, rest = args[0], args[1:]
        if command in ("check", "format", "export") and rest:
            raise Failed(f"{command} takes no arguments.")
        if command == "check":
            check()
        elif command == "format":
            stage("Format (ruff)", ["ruff", "format", "."])
        elif command == "export":
            stage("Export the CAD parts", ["cad.artifacts", "--write"])
        elif command == "overlaps":
            sys.exit(subprocess.run([sys.executable, "-m", "cad.overlaps", *rest], cwd=ROOT, check=False).returncode)
        elif command == "render" and "--selftest" in rest:
            if rest != ["--selftest"]:
                raise Failed("--selftest takes no part and no other options.")
            selftest()
        elif command == "render":
            sys.exit(render(rest))
        elif command == "drawing":
            sys.exit(drawing("cad.drawing", rest))
        elif command == "plan":
            sys.exit(drawing("cad.drawing.plan", rest))
        elif command == "struts":
            sys.exit(drawing("strength.report", rest))
        elif command == "open":
            sys.exit(open_scene(rest))
        elif command == "report":
            sys.exit(subprocess.run([sys.executable, "-m", "model.report", *rest], cwd=ROOT, check=False).returncode)
        elif command == "snapshot":
            from grandpiano import snapshot

            paths = [a if a.startswith("-") else str(Path(a).resolve()) for a in rest]
            sys.exit(snapshot.main(paths))
        else:
            raise Failed(usage())
    except Failed as e:
        print(f"piano: {e}", file=sys.stderr)
        sys.exit(1)
