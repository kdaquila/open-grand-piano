"""The CAD parts' exports (cad/): deterministic, re-exported when stale, and tagged face by face."""

import dataclasses
import json
import struct
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from cad import agraffe, artifacts
from model import string_path

PART = artifacts.PARTS[0]


@pytest.fixture(scope="module")
def exported() -> artifacts.Exported:
    return artifacts.export(PART)


def test_export_is_deterministic(exported: artifacts.Exported) -> None:
    again = artifacts.export(PART)
    assert again.step == exported.step
    assert again.mesh == exported.mesh


def test_a_changed_parameter_makes_the_files_stale(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Freshly written files are current; a changed parameter makes them stale, and so does an altered file."""
    monkeypatch.setattr(artifacts, "FOLDER", tmp_path)
    monkeypatch.setattr(artifacts, "MANIFEST", tmp_path / "manifest.json")
    assert any("manifest.json is missing" in f for f in artifacts.stale())
    artifacts.write()
    assert artifacts.stale() == []
    defaults = string_path.defaults()
    monkeypatch.setattr(string_path, "defaults", lambda: defaults | {"agraffeArchRise": 0.7})
    found = artifacts.stale()
    assert any("step/63-agraffe.step is stale" in f for f in found)
    assert any("mesh/63-agraffe.glb is stale" in f for f in found)
    monkeypatch.setattr(string_path, "defaults", lambda: defaults)
    (tmp_path / "mesh" / "63-agraffe.glb").write_bytes(b"altered")
    assert any("doesn't match the manifest" in f for f in artifacts.stale())


def test_a_parts_chord_is_its_own_and_in_its_hash(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The manifest records each part's chord, and a part given another chord is stale."""
    monkeypatch.setattr(artifacts, "FOLDER", tmp_path)
    monkeypatch.setattr(artifacts, "MANIFEST", tmp_path / "manifest.json")
    artifacts.write()
    entry = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))[PART.number]
    assert entry["tessellation"] == {"chord mm": artifacts.LINEAR, "angle degrees": 10.0}
    monkeypatch.setattr(artifacts, "PARTS", [dataclasses.replace(PART, chord=0.05)])
    found = artifacts.stale()
    assert any("mesh/63-agraffe.glb is stale" in f for f in found)


def test_a_mesh_over_budget_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(artifacts, "MESH_BUDGET", 1000)
    with pytest.raises(ValueError, match="coarser chord"):
        artifacts.export(PART)


def gltf_json(glb: bytes) -> Any:
    magic, version, length = struct.unpack("<4sII", glb[:12])
    assert (magic, version, length) == (b"glTF", 2, len(glb))
    size, kind = struct.unpack("<I4s", glb[12:20])
    assert kind == b"JSON"
    return json.loads(glb[20 : 20 + size])


def test_gltf_tags_every_face(exported: artifacts.Exported) -> None:
    doc = gltf_json(exported.mesh)
    (mesh,) = doc["meshes"]
    (prim,) = mesh["primitives"]
    assert set(prim["attributes"]) == {"POSITION", "NORMAL", "_FACE_ID"}
    assert doc["nodes"] == [{"name": "63 Agraffe", "mesh": 0}]
    faces = mesh["extras"]["faces"]
    # Every feature the agraffe has, each hole's once per end.
    counts = Counter(faces)
    for name in ("side", "top", "seat", "shank", "shank end", "flat front", "flat rear", "floor front", "floor rear"):
        assert counts[name] == 1, name
    for k in range(3):
        assert counts[f"hole {k} bore"] == 1
        for end in ("front", "rear"):
            for kind in ("countersink", "bearing round", "rim round"):
                assert counts[f"hole {k} {kind} {end}"] >= 1, (k, kind, end)


def test_solid_measures_its_design() -> None:
    v = string_path.defaults()
    i = agraffe.inputs(v)
    body = agraffe.solid(i)
    m = agraffe.measure(body, i, agraffe.wires(v), string_path.geometry(v).r)
    assert body.is_valid
    assert all(abs(d - string_path.AGRAFFE_SPACING) < 1e-6 for d in m.spacing)
    assert all(abs(e - i.form.bearing) < 1e-6 for e in m.edges)
    assert abs(m.crest - i.head_high) < 1e-6


def test_step_is_z_up(exported: artifacts.Exported, tmp_path: Path) -> None:
    """The STEP is in the z-up frame: model (x, y, z) → STEP (z, x, y), the same solid turned."""
    from build123d import import_step

    path = tmp_path / "part.step"
    path.write_bytes(exported.step)
    step = import_step(path).bounding_box()
    model = agraffe.solid(agraffe.inputs(string_path.defaults())).bounding_box()
    pairs = [(step.min.X, model.min.Z), (step.max.X, model.max.Z), (step.min.Y, model.min.X),
             (step.max.Y, model.max.X), (step.min.Z, model.min.Y), (step.max.Z, model.max.Y)]  # fmt: skip
    for got, want in pairs:
        assert abs(got - want) < 1e-6
