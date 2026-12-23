"""Solids that take long to make, kept between runs in artifacts/stored/ (local, git-ignored): the plate's rounded
casting takes over a minute, and the checks, the export and the drawings each want it.

A solid is stored under a hash of everything it's made from: what its maker is given, the code that makes it and the
libraries' versions. So a stale one is never read, only left behind (delete the folder whenever you like). The solid
handed back is always the one read from the file, just made or not, so its faces and edges come in one order."""

import hashlib
import json
import os
from collections.abc import Callable, Iterable
from importlib.metadata import version
from pathlib import Path

from build123d import Solid, export_brep, import_brep

FOLDER = Path(__file__).resolve().parents[1] / "artifacts" / "stored"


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
        mine = (
            FOLDER / f"{stem}.{os.getpid()}"
        )  # another process may be making it too: each writes its own, then swaps it in
        export_brep(made, str(mine))
        os.replace(mine, solid)
        mine.write_text(json.dumps(said), encoding="utf-8")
        os.replace(mine, notes)
    (read,) = import_brep(str(solid)).solids()
    return read, list(json.loads(notes.read_text(encoding="utf-8")))
