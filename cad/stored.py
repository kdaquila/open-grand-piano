"""Solids that take long to make, kept between runs in artifacts/stored/ (local, git-ignored): the plate's rounded
casting takes over two minutes, and the checks, the export and the drawings each want it.

A solid is stored under a hash of everything it's made from: what its maker is given, the code that makes it and the
libraries' versions. So a stale one is never read; one not read for a week is deleted when the next is made (delete the
folder whenever you like). The solid handed back is always the one read from the file, just made or not, so its faces
and edges come in one order."""

import contextlib
import hashlib
import json
import os
import time
from collections.abc import Callable, Iterable
from importlib.metadata import version
from pathlib import Path

from build123d import Solid, export_brep, import_brep

FOLDER = Path(__file__).resolve().parents[1] / "artifacts" / "stored"
WEEK = 7 * 24 * 3600.0  # s


def keep(
    name: str, given: object, code: Iterable[Path], make: Callable[[], tuple[Solid, list[str]]]
) -> tuple[Solid, list[str]]:
    """The solid `make` makes, with its notes (what it wants said about it, such as an edge left sharp)."""
    h = hashlib.sha256(
        json.dumps([given, version("build123d"), version("cadquery-ocp-novtk")], sort_keys=True).encode()
    )
    for path in code:
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    stem = f"{name}-{h.hexdigest()[:24]}"
    solid, notes = FOLDER / f"{stem}.brep", FOLDER / f"{stem}.json"
    if not (solid.exists() and notes.exists()):
        made, said = make()
        FOLDER.mkdir(parents=True, exist_ok=True)
        for old in FOLDER.glob(f"{name}-*"):
            with contextlib.suppress(FileNotFoundError):  # another process's, swapped in meanwhile
                if time.time() - old.stat().st_mtime > WEEK:
                    old.unlink()
        # Another process may be making it too: each writes its own, then swaps it in.
        mine = FOLDER / f"{stem}.{os.getpid()}"
        export_brep(made, str(mine))
        os.replace(mine, solid)
        mine.write_text(json.dumps(said), encoding="utf-8")
        os.replace(mine, notes)
    os.utime(solid)
    os.utime(notes)
    (read,) = import_brep(str(solid)).solids()
    return read, list(json.loads(notes.read_text(encoding="utf-8")))
