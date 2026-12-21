"""A snapshot of everything the model knows, as JSON, and a comparison of two snapshots (#312).

    uv run piano snapshot <out.json>                  write the snapshot
    uv run piano snapshot --compare <a.json> <b.json>  what a has that b lacks or holds differently

The snapshot is the proof that a refactor keeps the model's knowledge: take one before, one after,
and compare. Nothing it writes is committed. It holds:

- **constants:** every module-level assignment in `model/`, by `module.NAME`, at its value (the parts,
  their shapes and every outline's coordinates, the parameters with their ranges, sources and notes,
  the anchors, bands and placement, the mechanism's bodies, the joins, the materials, every dimension
  kept as a constant), and in `blender/` and `src/` the assignments' source text;
- **derived:** what the model works out: each pose's body moves and the parts it moves, the parts
  each parameter's and anchor's ends change, and the measured report's rows at the defaults;
- **texts:** every comment and docstring in `model/`, `blender/` and `src/` (where the sources and
  reasons are written), and the glossary.

The comparison matches a constant that moved to another module by its name and value, and a text by
its words wherever it now sits, so only what is gone or changed is listed.
"""

import ast
import dataclasses
import importlib
import io
import json
import math
import sys
import tokenize
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TEXT_FOLDERS = ["model", "blender", "src"]


def plain(value: Any) -> Any:
    """A value as JSON: a dataclass as its fields and its type's name, sets sorted, floats as they are."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
        return {"__type__": type(value).__name__, **fields}
    if isinstance(value, dict):
        return {str(plain(k)) if not isinstance(k, str) else k: plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    if isinstance(value, set | frozenset):
        return sorted((plain(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if value is None or isinstance(value, bool | int | float | str):
        return value
    raise TypeError(f"not data: {type(value).__name__}")


def assigned(path: Path) -> list[str]:
    """The names a module assigns at its top level (not those it imports)."""
    names: list[str] = []
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        targets = (
            node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        )
        for t in targets:
            if isinstance(t, ast.Name):
                names.append(t.id)
            elif isinstance(t, ast.Tuple):
                names.extend(e.id for e in t.elts if isinstance(e, ast.Name))
    return names


def model_constants() -> dict[str, Any]:
    """Every module-level assignment in model/, at its value (those that are data)."""
    out: dict[str, Any] = {}
    for path in sorted((ROOT / "model").glob("*.py")):
        module = importlib.import_module(f"model.{path.stem}")
        for name in assigned(path):
            if name == "__all__":
                continue
            try:
                out[f"model.{path.stem}.{name}"] = plain(getattr(module, name))
            except TypeError:
                continue  # a type alias or a function: code, not data
    return out


def source_constants() -> dict[str, str]:
    """Every module-level assignment in blender/ and src/, as its source text (Blender's can't be imported
    here)."""
    out: dict[str, str] = {}
    for folder in ("blender", "src"):
        for path in sorted((ROOT / folder).rglob("*.py")):
            module = ".".join(path.relative_to(ROOT).with_suffix("").parts)
            for node in ast.parse(path.read_text(encoding="utf-8")).body:
                if isinstance(node, ast.Assign | ast.AnnAssign) and node.value is not None:
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    for t in targets:
                        if isinstance(t, ast.Name):
                            out[f"{module}.{t.id}"] = ast.unparse(node.value)
    return out


def texts() -> dict[str, list[str]]:
    """Every comment and docstring, by file, each as its words (whitespace collapsed)."""
    out: dict[str, list[str]] = {}
    for folder in TEXT_FOLDERS:
        for path in sorted((ROOT / folder).rglob("*.py")):
            source = path.read_text(encoding="utf-8")
            found = [
                " ".join(t.string.lstrip("#").split())
                for t in tokenize.generate_tokens(io.StringIO(source).readline)
                if t.type == tokenize.COMMENT
            ]
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                    doc = ast.get_docstring(node)
                    if doc:
                        found.append(" ".join(doc.split()))
            out[path.relative_to(ROOT).as_posix()] = [t for t in found if t]
    return out


def changed_parts(parts: list[Any], rest: dict[str, Any]) -> dict[str, Any]:
    """The parts that differ from rest, by id."""
    return {p.id: plain(p) for p in parts if rest.get(p.id) != p}


def poses_module() -> Any:
    """Where the poses the mechanisms press to are defined."""
    return importlib.import_module("model.poses")


def derived() -> dict[str, Any]:
    """What the model works out: the poses' moves and the parts they move, the parts each parameter's and
    anchor's ends change, and the report's rows."""
    from model import action, case, damper, lid, mechanism, pedals, prop, section, shift, sostenuto, string_path

    poses = poses_module()
    rest = {p.id: p for p in section.PARTS}

    def pose_entry(values: dict[str, float], base: dict[str, Any]) -> dict[str, Any]:
        rig, pose = section.posed_rig(values)
        return {
            "values": values,
            "pose": plain(pose),
            "body_moves": plain(mechanism.body_moves(rig, pose)),
            "body_turns": plain(mechanism.body_turns(rig, pose)),
            "body_lifts": plain(mechanism.body_lifts(rig, pose)),
            "slides": plain(mechanism.slides(pose)),
            "side_turns": plain(mechanism.side_turns(pose)),
            "turns": plain(mechanism.turns(pose)),
            "moved_parts": changed_parts(section.parts(values), base),
        }

    out: dict[str, Any] = {"poses": [pose_entry(v, rest) for v in poses.poses()]}
    out["anchored_poses"] = []
    for at, posed in poses.anchored_poses():
        base = {p.id: p for p in section.parts(at)}
        out["anchored_poses"].append({"at": at, "poses": [pose_entry(v, base) for v in posed]})
    out["lid_poses"] = [pose_entry({section.LID_POSE: float(k)}, rest) for k in range(int(lid.LONG) + 1)]
    ends: dict[str, Any] = {}
    for key, lo, hi in [(p.key, p.lo, p.hi) for p in string_path.PARAMS] + [
        (a.key, a.lo, a.hi) for a in section.ANCHORS
    ]:
        for end in (lo, hi):
            try:
                ends[f"{key}={end:g}"] = changed_parts(section.parts({key: end}), rest)
            except ValueError as e:
                ends[f"{key}={end:g}"] = f"fails: {e}"
    span = {p.key: (p.lo, p.hi) for p in string_path.PARAMS}
    for bearing in span["sideBearing"]:
        for spacing in span["bridgePinSpacing"]:
            values = {"sideBearing": bearing, "bridgePinSpacing": spacing}
            try:
                ends[f"sideBearing={bearing:g},bridgePinSpacing={spacing:g}"] = changed_parts(
                    section.parts(values), rest
                )
            except ValueError as e:
                ends[f"sideBearing={bearing:g},bridgePinSpacing={spacing:g}"] = f"fails: {e}"
    out["ends"] = ends
    v = string_path.defaults()
    moved = section.anchor_offsets({a.key: a.value for a in section.ANCHORS})
    rig, pose = section.posed_rig({})
    key_bed = next(a for a in section.ANCHORS if a.key == "keyBed").value
    rows: list[Any] = [
        *string_path.measured(v),
        *action.report(rig),
        *action.stack_report(rig, key_bed - moved["keyboard"] + moved["keyBed"]),
        *damper.report(rig),
        *pedals.report(rig),
        *sostenuto.report(rig),
        *shift.report(rig, pose.frame_up),
        *case.report(section.board_offset(moved)),
        *lid.report(),
        *prop.report(moved),
    ]
    out["report"] = plain(rows)
    out["counts"] = list(section.counts())
    return out


def snapshot() -> dict[str, Any]:
    sys.path.insert(0, str(ROOT))
    return {
        "constants": model_constants(),
        "sources": source_constants(),
        "derived": derived(),
        "texts": texts(),
        "glossary": (ROOT / "docs" / "glossary.md").read_text(encoding="utf-8"),
    }


def short(value: Any, limit: int = 160) -> str:
    text = json.dumps(value, sort_keys=True)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def differences(a: Any, b: Any, where: str, out: list[str]) -> None:
    """Where a and b differ, as paths into them: what a has that b lacks, or holds differently."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            if k not in b:
                out.append(f"{where}.{k}: gone (was {short(a[k])})")
            else:
                differences(a[k], b[k], f"{where}.{k}", out)
        out.extend(f"{where}.{k}: new ({short(b[k])})" for k in b if k not in a)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            differences(x, y, f"{where}[{i}]", out)
    elif isinstance(a, list) and isinstance(b, list):
        # Lengths differ: match the elements by a part's id or a row's label where they have one.
        ka, kb = keyed(a), keyed(b)
        if ka is not None and kb is not None:
            differences(ka, kb, where, out)
        else:
            out.extend(f"{where}: element gone: {short(x)}" for x in a if x not in b)
            out.extend(f"{where}: element new: {short(x)}" for x in b if x not in a)
    elif a != b:
        out.append(f"{where}: {short(a)} -> {short(b)}")


def keyed(items: list[Any]) -> dict[str, Any] | None:
    """A list as a dict by each element's id (a part) or label (a report row), if every element has a
    different one; else None."""
    keys = [
        x["id"]
        if isinstance(x, dict) and "id" in x
        else x[0]
        if isinstance(x, list) and x and isinstance(x[0], str)
        else None
        for x in items
    ]
    if any(k is None for k in keys) or len(set(keys)) != len(keys):
        return None
    return {f"[{k}]": x for k, x in zip(keys, items, strict=True)}


def compare(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    """What snapshot a holds that b doesn't, or holds differently, with moved constants and texts matched."""
    out: list[str] = []
    for kind in ("constants", "sources"):
        before, after = a[kind], b[kind]
        by_name: dict[str, list[str]] = {}
        for key in after:
            by_name.setdefault(key.rsplit(".", 1)[1], []).append(key)
        for key, value in before.items():
            if key in after:
                differences(value, after[key], f"{kind}.{key}", out)
                continue
            same = [k for k in by_name.get(key.rsplit(".", 1)[1], []) if after[k] == value and k not in before]
            if same:
                out.append(f"{kind}.{key}: moved to {same[0]}")
            else:
                out.append(f"{kind}.{key}: gone (was {short(value)})")
        out.extend(f"{kind}.{key}: new" for key in after if key not in before)
    differences(a["derived"], b["derived"], "derived", out)
    gone = Counter(t for ts in a["texts"].values() for t in ts) - Counter(t for ts in b["texts"].values() for t in ts)
    where = {t: f for f, ts in a["texts"].items() for t in ts}
    out.extend(f"texts ({where[t]}): gone: {short(t, 400)}" for t in sorted(gone, key=lambda t: (where[t], t)))
    if a["glossary"] != b["glossary"]:
        old, new = a["glossary"].splitlines(), b["glossary"].splitlines()
        out.extend(f"glossary: line gone: {line}" for line in old if line not in new)
        out.extend(f"glossary: line new: {line}" for line in new if line not in old)
    return out


def main(argv: list[str] | None = None, write: Callable[[str], None] = print) -> int:
    args = sys.argv[1:] if argv is None else argv
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # the glossary's and the texts' characters, on any console
    if len(args) == 3 and args[0] == "--compare":
        a, b = (json.loads(Path(p).read_text(encoding="utf-8")) for p in args[1:])
        found = compare(a, b)
        for line in found:
            write(line)
        write(f"Snapshot: {len(found)} differences")
        return 0
    if len(args) == 1 and not args[0].startswith("-"):
        Path(args[0]).write_text(json.dumps(snapshot(), indent=1, sort_keys=True), encoding="utf-8")
        write(f"Snapshot written to {args[0]}")
        return 0
    write("uv run piano snapshot <out.json>, or uv run piano snapshot --compare <a.json> <b.json>")
    return 1


if __name__ == "__main__":
    sys.exit(main())
