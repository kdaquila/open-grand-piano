"""The CAD parts' exports (cad/): deterministic, current, and tagged face by face."""

import json
import struct
from collections import Counter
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


def test_committed_files_are_this_export(exported: artifacts.Exported) -> None:
    """The committed files, when the manifest says they're current, are byte for byte what this machine
    exports now: the export doesn't depend on the process that ran it."""
    if artifacts.stale():
        pytest.skip("the artifacts are stale; cad.check fails on that")
    assert PART.files["step"].read_bytes() == exported.step
    assert PART.files["mesh"].read_bytes() == exported.mesh


def test_a_changed_parameter_makes_the_files_stale(monkeypatch: pytest.MonkeyPatch) -> None:
    defaults = string_path.defaults()
    if artifacts.stale():
        pytest.skip("the artifacts are already stale")
    monkeypatch.setattr(string_path, "defaults", lambda: defaults | {"agraffeArchRise": 0.7})
    found = artifacts.stale()
    assert any("artifacts/step/63-agraffe.step is stale" in f for f in found)
    assert any("artifacts/mesh/63-agraffe.glb is stale" in f for f in found)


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
