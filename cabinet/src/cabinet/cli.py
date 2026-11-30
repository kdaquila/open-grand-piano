"""The command line, run through uv from anywhere in the repository:

    uv run cabinet <model> [file.blend] [options]   open a model in Blender (see models/main.py)
    uv run cabinet check                            the quality gate: formatting, lint, types
    uv run cabinet format                           reformat the Python with ruff

A model opens in the Blender window, built by its script. With a .blend file, that file opens as it
was saved, with the Piano tab. With --report, --render, --inspect or --save, Blender runs headless
instead. Paths are relative to the folder the command was run from.

Blender is found through the BLENDER environment variable (the path to blender.exe), or as the
newest "Blender x.y" folder under Program Files\\Blender Foundation; the models need 5.3 or newer.
"""

import os
import re
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ["grand"]
HEADLESS = {"--report", "--render", "--inspect", "--save"}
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
        raise Failed(f"The newest Blender found is {major}.{minor}; the models need 5.3 or newer.")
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
    if "--inspect" in options and file is None:
        raise Failed("--inspect needs a .blend file to inspect.")
    headless = any(o in HEADLESS for o in options)
    args = [
        str(find_blender()),
        *(["--background", "--factory-startup"] if headless else []),
        *([str(file)] if file is not None else []),
        "--python-exit-code",
        "1",
        "--python",
        str(ROOT / "models" / "main.py"),
        "--",
        model,
        *options,
    ]
    return subprocess.run(args, check=False).returncode


def stage(name: str, args: Sequence[str]) -> None:
    """Runs one stage of the gate with a header and its time; stops the gate if it fails."""
    print(f"\n=== {name}", flush=True)
    start = time.perf_counter()
    code = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, check=False).returncode
    took = f"({time.perf_counter() - start:.1f} s)"
    if code != 0:
        print(f"--- {name}: FAILED {took}", flush=True)
        raise Failed(f"{name} failed.")
    print(f"--- {name}: OK {took}", flush=True)


def check() -> None:
    """The quality gate, without Blender: formatting (checked, never changed), lint, then types
    against the stubs of Blender's API."""
    stage("Format check (ruff)", ["ruff", "format", "--check", "."])
    stage("Lint (ruff)", ["ruff", "check", "."])
    stage("Type check (mypy)", ["mypy"])


def usage() -> str:
    return f"uv run cabinet <{'|'.join(MODELS)}> [file.blend] [options], or uv run cabinet check | format"


def main() -> None:
    args = sys.argv[1:]
    try:
        if not args:
            raise Failed(usage())
        command, rest = args[0], args[1:]
        if command in ("check", "format") and rest:
            raise Failed(f"{command} takes no arguments.")
        if command == "check":
            check()
        elif command == "format":
            stage("Format (ruff)", ["ruff", "format", "."])
        elif command in MODELS:
            sys.exit(open_model(command, rest))
        else:
            raise Failed(usage())
    except Failed as e:
        print(f"cabinet: {e}", file=sys.stderr)
        sys.exit(1)
