"""The command line, run through uv from anywhere in the repository:

    uv run piano <model> [file.blend] [options]   open a model in Blender (see blender/main.py)
    uv run piano <model> --selftest               test it and its Piano tab in Blender, headless
    uv run piano check                            the quality gate: formatting, lint, types, rules and skills,
                                                  tests, the model's data
    uv run piano format                           reformat the Python with ruff
    uv run piano export                           rebuild the CAD parts' files (artifacts/, git-ignored;
                                                  render and the self-test re-export stale ones themselves)
    uv run piano render <part> [options]          a CAD part in Blender: its dressing, a beauty still
                                                  (see blender/cad_render.py)

A model opens in the Blender window, built by its script. With a .blend file, that file opens as it
was saved, with the Piano tab. With --report, --render or --save, Blender runs headless
instead. Paths are relative to the folder the command was run from.

Blender is found through the BLENDER environment variable (the path to blender.exe), or as the
newest "Blender x.y" folder under Program Files\\Blender Foundation; the drawing needs 5.3 or newer.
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

ROOT = Path(__file__).resolve().parents[2]
MODELS = ["section"]
HEADLESS = {"--report", "--render", "--save"}
# Options whose value is a path, resolved against the folder the command was run from.
PATH_OPTIONS = {"--render", "--save"}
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
        raise Failed(f"The newest Blender found is {major}.{minor}; the drawing needs 5.3 or newer.")
    return path


def open_model(model: str, rest: Sequence[str]) -> int:
    """Runs Blender on a model: in the window, or headless for the headless options."""
    file: Path | None = None
    options: list[str] = []
    for i, arg in enumerate(rest):
        after_path_option = i > 0 and rest[i - 1] in PATH_OPTIONS
        if after_path_option:
            options.append(str(Path(arg).resolve()))
        elif arg.endswith(".blend") and file is None:
            file = Path(arg).resolve()
            if not file.exists():
                raise Failed(f"No such file: {file}")
        else:
            options.append(arg)
    headless = any(o in HEADLESS for o in options)
    args = [
        str(find_blender()),
        *(["--background", "--factory-startup"] if headless else []),
        *([str(file)] if file is not None else []),
        "--python-exit-code",
        "1",
        "--python",
        str(ROOT / "blender" / "main.py"),
        "--",
        model,
        *options,
    ]
    return subprocess.run(args, check=False).returncode


# What Blender prints for errors it reports without stopping: Python tracebacks (from property
# callbacks and drawing too), its own errors and warnings (such as a panel naming a property that
# doesn't exist), and the drawing's own warnings.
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
    """Runs Blender for one half of the self-test, showing its output as it comes; fails on its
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


def selftest(model: str) -> None:
    """Tests a model and its Piano tab in Blender, headless (see blender/selftest.py), then each CAD part's
    dressing (blender/cad_render.py --report: tagged, joined closed, seamed and unwrapped)."""
    blender = str(find_blender())
    tail = ["--python-exit-code", "1", "--python", str(ROOT / "blender" / "main.py"), "--", model, "--selftest"]
    timed("Self-test, headless", lambda: selftest_run([blender, "--background", "--factory-startup", *tail]))
    for number, glb in cad_meshes().items():
        args = [blender, "--background", "--factory-startup", *render_tail(number, glb, ["--report"])]
        timed(f"Self-test, CAD part {number} dressed in Blender", functools.partial(selftest_run, args))


def cad_meshes() -> dict[str, Path]:
    """Each CAD part's glTF, by its number, as the manifest lists them (artifacts/manifest.json), after
    re-exporting any that are stale or missing (cad/artifacts.py --ensure): the files aren't committed."""
    if subprocess.run([sys.executable, "-m", "cad.artifacts", "--ensure"], cwd=ROOT, check=False).returncode != 0:
        raise Failed("The CAD parts' export failed.")
    folder = ROOT / "artifacts"
    entries = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return {n: folder / e["mesh"]["path"] for n, e in entries.items()}


def render_tail(number: str, glb: Path, options: Sequence[str]) -> list[str]:
    script = str(ROOT / "blender" / "cad_render.py")
    return ["--python-exit-code", "1", "--python", script, "--", number, str(glb), *options]


def render(rest: Sequence[str]) -> int:
    """Runs Blender headless on a CAD part: its dressing, and with --render a beauty still."""
    if not rest:
        raise Failed("uv run piano render <part number> [--render out.png] [--samples N] [--size WxH] [--report]")
    number, options = rest[0], list(rest[1:])
    meshes = cad_meshes()
    if number not in meshes:
        raise Failed(f"Part {number} isn't a CAD part; the CAD parts: {', '.join(meshes)}.")
    for i in range(1, len(options)):
        if options[i - 1] in PATH_OPTIONS:
            options[i] = str(Path(options[i]).resolve())
    args = [str(find_blender()), "--background", "--factory-startup", *render_tail(number, meshes[number], options)]
    return subprocess.run(args, check=False).returncode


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
    tests (tests/), then the model's own data (model/validate.py), that no two of its parts
    overlap in 3D unless they're a declared join (model/overlaps.py, model/joins.py), and the CAD
    parts' solids as designed (cad/check.py)."""
    stage("Format check (ruff)", ["ruff", "format", "--check", "."])
    stage("Lint (ruff)", ["ruff", "check", "."])
    stage("Type check (mypy)", ["mypy"])
    stage("Rules and skills", ["grandpiano.rules_check"])
    stage("Tests (pytest)", ["pytest", "-q"])
    stage("Model data", ["model.validate"])
    stage("Overlaps", ["model.overlaps"])
    stage("CAD parts: solids measured", ["cad.check"])


def usage() -> str:
    return (
        f"uv run piano <{'|'.join(MODELS)}> [file.blend] [options], uv run piano render <part> [options], "
        "or uv run piano check | format | export"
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
        elif command == "render":
            sys.exit(render(rest))
        elif command in MODELS and "--selftest" in rest:
            if rest != ["--selftest"]:
                raise Failed("--selftest takes no file and no other options.")
            selftest(command)
        elif command in MODELS:
            sys.exit(open_model(command, rest))
        else:
            raise Failed(usage())
    except Failed as e:
        print(f"piano: {e}", file=sys.stderr)
        sys.exit(1)
