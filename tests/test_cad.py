"""The CAD parts' exports (cad/): deterministic, re-exported when stale, and tagged face by face."""

import dataclasses
import json
import math
import struct
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from cad import agraffe, artifacts, check
from model import string_path
from model.materials import MATERIALS

PART = next(p for p in artifacts.PARTS if p.number == "63")  # the agraffe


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


def test_the_agraffes_rounds_keep_some_slant_between_them() -> None:
    """The check passes at the defaults, each round's ends and both rounds at their most, and names the hole and the
    end where the slant is only thin (0.7 mm) and where the rim's round has run into the bearing round (0.8)."""
    d = string_path.defaults()
    ends = {p.key: (p.lo, p.hi) for p in string_path.PARAMS if p.key in ("agraffeBearingRound", "agraffeRimRound")}
    at: list[dict[str, float]] = [{}, {key: hi for key, (_, hi) in ends.items()}]
    at += [{key: x} for key, both in ends.items() for x in both]
    for change in at:
        assert check.agraffe_problems(d | change, "") == [], change
    for big, left in ((0.7, "0.01"), (0.8, "0.000")):
        found = check.agraffe_problems(d | {"agraffeBearingRound": big}, "")
        want = [f"hole {k}'s {end} countersink keeps {left}" for k in range(3) for end in ("front", "rear")]
        assert len(found) == len(want), found
        assert all(w in p for w, p in zip(want, found, strict=True)), found


def test_a_countersink_with_no_slant_face_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    names = agraffe.face_names
    gone = "hole 1 countersink rear"
    monkeypatch.setattr(agraffe, "face_names", lambda b, i: ["gone" if n == gone else n for n in names(b, i)])
    (found,) = check.agraffe_problems(string_path.defaults(), "")
    assert "hole 1's rear countersink keeps 0.000 mm of slant" in found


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


# A part of several solids (#412): cad/sample.py's test-only part, a block and three copies of one pin.
SAMPLE = artifacts.TEST_PARTS[0]


@pytest.fixture(scope="module")
def sample_exported() -> artifacts.Exported:
    return artifacts.export(SAMPLE)


def test_sample_builds_four_named_solids_three_of_them_copies() -> None:
    bodies = SAMPLE.bodies()
    assert [n for n, _ in bodies] == [f"T1 Sample [{k}]" for k in range(4)]
    assert [b.copy.shape if b.copy else None for _, b in bodies] == [None, "pin", "pin", "pin"]
    assert PART.labels() == ["63 Agraffe"]  # one solid keeps its plain name
    assert SAMPLE not in artifacts.PARTS  # never a piano part


def test_sample_step_has_four_named_bodies(sample_exported: artifacts.Exported, tmp_path: Path) -> None:
    from build123d import import_step

    path = tmp_path / "sample.step"
    path.write_bytes(sample_exported.step)
    step = import_step(path)
    assert [c.label for c in step.children] == [f"T1 Sample [{k}]" for k in range(4)]
    assert len(step.solids()) == 4
    volumes = [s.volume for s in step.solids()]
    assert volumes[1] == pytest.approx(volumes[2]) == pytest.approx(volumes[3])


def test_sample_gltf_has_four_named_nodes(sample_exported: artifacts.Exported) -> None:
    doc = gltf_json(sample_exported.mesh)
    names = [f"T1 Sample [{k}]" for k in range(4)]
    assert [n["name"] for n in doc["nodes"]] == names
    assert doc["scenes"] == [{"nodes": [0, 1, 2, 3]}]
    assert [m["name"] for m in doc["meshes"]] == names
    assert doc["meshes"][0]["extras"]["faces"].count("top") == 1
    for mesh in doc["meshes"][1:]:
        assert sorted(mesh["extras"]["faces"]) == ["bottom", "flat", "side", "top"]


def test_manifest_lists_each_solid(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(artifacts, "FOLDER", tmp_path)
    assert any("manifest.json is missing" in f for f in artifacts.stale(test=True))
    artifacts.write(test=True)
    assert artifacts.stale(test=True) == []
    solids = json.loads((tmp_path / "test" / "manifest.json").read_text(encoding="utf-8"))["T1"]["solids"]
    assert [s["name"] for s in solids] == [f"T1 Sample [{k}]" for k in range(4)]
    assert solids[0] == {"name": "T1 Sample [0]", "shape": None, "placement": None}
    assert solids[2]["placement"][3::4] == [0.0, 0.0, 8.0]  # the second pin, one pitch across
    assert solids[3]["placement"][10] == -1.0  # the third, mirrored across


def test_check_counts_the_solids_and_compares_copies() -> None:
    from dataclasses import replace

    from cad import check, sample
    from cad.solids import transformed

    bodies = SAMPLE.bodies()
    assert check.solids_problems(SAMPLE.label, 4, bodies) == []
    assert check.solids_problems(SAMPLE.label, 5, bodies) == ["part T1 Sample: 4 solids, not 5"]
    # A copy that isn't its shape: the second pin 1 % larger, placed where it was, still claiming to be a copy.
    name, pin = bodies[2]
    assert pin.copy is not None
    wrong = replace(pin, solid=transformed(sample.pin().scale(1.01), pin.copy.place.trsf))
    found = check.solids_problems(SAMPLE.label, 4, [*bodies[:2], (name, wrong), bodies[3]])
    assert any("T1 Sample [2] (a copy of pin" in f and "volume" in f for f in found)
    # Listed out of order (the block after the pins): not bass first.
    found = check.solids_problems(SAMPLE.label, 4, [*bodies[1:], bodies[0]])
    assert any("bass first" in f for f in found)


def test_steps_are_the_same_bytes_whatever_was_exported_before() -> None:
    """OpenCascade numbers a STEP's assembly links from a counter that runs on in the process: a part of several
    solids exported after others must still write the same bytes (cad/artifacts.py's steady_links)."""
    first = artifacts.export(SAMPLE).step
    for _ in range(10):  # past the ids' first digit, where the writer would wrap the links' lines
        artifacts.export(SAMPLE)
    assert artifacts.export(SAMPLE).step == first
    assert b"NEXT_ASSEMBLY_USAGE_OCCURRENCE('1','T1 Sample [0]'" in first


# The whole assembly's STEP (#407): every part's solids, named and in place, grouped by system.
def tree(node: Any) -> list[Any]:
    """A STEP read back by build123d as nested [label, children...]; a solid as its label alone."""
    return [node.label, *[tree(c) for c in node.children]] if node.children else node.label


def leaves(node: Any) -> list[Any]:
    return [x for c in node.children for x in leaves(c)] if node.children else [node]


@pytest.mark.parametrize("test", [False, True], ids=["piano", "test parts"])
def test_assembly_names_every_solid_in_its_place(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, test: bool) -> None:
    from build123d import Vector, import_step

    monkeypatch.setattr(artifacts, "FOLDER", tmp_path)
    artifacts.write(test=test)
    parts = artifacts.TEST_PARTS if test else artifacts.PARTS
    folder = artifacts.artifacts_folder(test)
    entry = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))[artifacts.ASSEMBLY]
    assert entry["step"]["path"] == "step/piano.step"
    whole = import_step(artifacts.assembly_file(test))
    if test:
        assert tree(whole) == ["Test parts", ["Case", ["T1 Sample", *[f"T1 Sample [{k}]" for k in range(4)]]]]
    else:
        strings = ["62 String", *[f"62 String [{k}]" for k in range(3)]]
        pins = ["77 Hitch pin", *[f"77 Hitch pin [{k}]" for k in range(3)]]
        felts = ["62A Understring felt", "62B Rear felt"]
        tuning_pins = ["64 Tuning pin", *[f"64 Tuning pin [{k}]" for k in range(3)]]
        bridge_pins = ["79 Bridge pin", *[f"79 Bridge pin [{k}]" for k in range(6)]]
        backcheck = ["22 Backcheck", *[f"22 Backcheck [{k}]" for k in range(3)]]
        bushings = ["46A Hammer shank bushing", *[f"46A Hammer shank bushing [{k}]" for k in range(2)]]
        assert tree(whole) == ["Piano",
            ["Action", backcheck, "23 Backcheck wire", "43 Hammer rail", "44 Hammer shank flange",
             "44A Hammer centre pin", "44B Hammer flange screw", "45 Drop screw", "46 Hammer shank", bushings,
             "47A Knuckle core", "47B Knuckle covering", "47C Knuckle strip", "48 Hammer head", "48B Hammer head pin",
             "48A Hammer felt"],
            ["Strings and soundboard", strings, *felts, "63 Agraffe", "73 Plate", pins, bridge_pins, "80 Bridge",
             tuning_pins, "71 Pinblock"]]  # fmt: skip
    placed = {s.label: s for s in leaves(whole)}
    assert len(placed) == sum(p.solids for p in parts)
    for part in parts:
        own = import_step(part.files["step"])
        lift = Vector(0, 0, artifacts.lift_of(part.number))  # the assembly stands each part on its anchor
        materials = dict(zip(part.labels(), part.solid_materials(), strict=True))
        for solid in leaves(own):
            name = solid.label
            got = placed[name]
            assert got.volume == pytest.approx(solid.volume, rel=1e-9)
            a, b = got.bounding_box(), solid.bounding_box()
            assert (a.min - b.min - lift).length < 1e-6 and (a.max - b.max - lift).length < 1e-6
            assert got.color is not None
            want = MATERIALS[materials[name]][0]
            assert [round(c * 255) for c in tuple(got.color)[:3]] == [want >> 16 & 255, want >> 8 & 255, want & 255]
    assert artifacts.stale(test=test) == []


def test_assembly_is_stale_when_a_part_changes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(artifacts, "FOLDER", tmp_path)
    artifacts.write()
    first = artifacts.assembly_file().read_bytes()
    artifacts.write()
    assert artifacts.assembly_file().read_bytes() == first  # an unchanged piano writes the same bytes
    defaults = string_path.defaults()
    monkeypatch.setattr(string_path, "defaults", lambda: defaults | {"agraffeArchRise": 0.7})
    assert any("the assembly: step/piano.step is stale" in f for f in artifacts.stale())
    monkeypatch.setattr(string_path, "defaults", lambda: defaults)
    artifacts.assembly_file().write_bytes(b"altered")
    assert artifacts.stale() == ["the assembly: step/piano.step doesn't match the manifest; run `uv run piano export`"]


def test_the_hitch_pins_are_three_solids_bass_first() -> None:
    (part,) = [p for p in artifacts.PARTS if p.number == "77"]
    named = part.bodies()
    assert [n for n, _ in named] == ["77 Hitch pin [0]", "77 Hitch pin [1]", "77 Hitch pin [2]"]
    xs = [b.solid.center().X for _, b in named]
    assert xs[1] - xs[0] == pytest.approx(string_path.HITCH_STAGGER)
    assert all(sorted(b.faces) == ["end", "side, free", "side, held", "top", "top round"] for _, b in named)


def test_the_middle_strings_downbearing_is_the_parameter() -> None:
    v = string_path.defaults()
    bass, middle, treble = string_path.downbearings(v)
    assert middle == pytest.approx(v["downbearing"], abs=1e-9)
    assert bass == treble > middle  # their pins stand nearer the bridge: a steeper rear segment


def test_the_tie_runs_from_the_pin_to_the_twists_end() -> None:
    """The eye's tip is where the twist begins; the standing wire starts where the twist ends, its turns at its
    pitch along, and the twist is three wires across."""
    v = string_path.defaults()
    e, t = string_path.tie(v, 1)
    w = v["wireDiameter"]
    assert t.a == e.b
    assert t.a[0] - t.b[0] == pytest.approx(string_path.TWIST_TURNS * string_path.TWIST_PITCH * w)
    assert t.ra == t.rb == pytest.approx(string_path.TWIST_ACROSS * w / 2)
    assert string_path.standing(v, 1).a == t.b


def test_a_tapers_gap_is_its_outlines() -> None:
    """model/'s golden-section gap between two eyes agrees with the brute-force least distance between their
    outlines' points, finely sampled."""
    v = string_path.defaults() | {"wireDiameter": 1.3}
    a, b = string_path.twist(v, 1), string_path.eye(v, 0)

    def to_outline(p: tuple[float, float], q: list[tuple[float, float]]) -> float:
        """A point's least distance to a closed outline's segments."""
        best = float("inf")
        for (x0, z0), (x1, z1) in zip(q, q[1:] + q[:1], strict=True):
            dx, dz = x1 - x0, z1 - z0
            t = max(0.0, min(1.0, ((p[0] - x0) * dx + (p[1] - z0) * dz) / (dx * dx + dz * dz)))
            best = min(best, ((p[0] - x0 - t * dx) ** 2 + (p[1] - z0 - t * dz) ** 2) ** 0.5)
        return best

    pa, pb = a.outline(200), b.outline(200)
    brute = min(*(to_outline(p, pb) for p in pa), *(to_outline(p, pa) for p in pb))
    assert string_path.gap(a, b) == pytest.approx(brute, abs=1e-3)


def test_the_bank_curves_follow_the_model() -> None:
    from build123d import Vertex

    from cad import bank

    for v in (string_path.defaults(), string_path.defaults() | {"counterBearingAt": 60.0, "wireDiameter": 1.3}):
        b = string_path.bank(v)
        for d in (0.0, string_path.FELT):
            edges = bank.edges(b, b.cx - 30, b.foot + 10, d)
            xs = [b.cx - 30 + k * 0.05 for k in range(int((b.foot + 40 - b.cx) / 0.05))]
            assert max(min(e.distance_to(Vertex(x, b.y(x, d), 0)) for e in edges) for x in xs) < 1e-9
            arc = bank.counter_bearing(b, d)
            assert arc.radius == pytest.approx(b.radius + d)
            assert pytest.approx(b.cx) == arc.arc_center.X and pytest.approx(b.cy) == arc.arc_center.Y
            foot = bank.fillet(b, d)
            assert foot.radius == pytest.approx(b.fillet - d)
            assert pytest.approx(b.fillet_centre[0]) == foot.arc_center.X
            assert pytest.approx(b.fillet_centre[1]) == foot.arc_center.Y


def test_the_string_bears_on_the_round() -> None:
    v = string_path.defaults()
    g = string_path.geometry(v)
    be = string_path.bearing(v, g.T, g.A)
    # Both tangent points sit rho from the round's centre, between its top and the face, and C lies just above.
    for p in (be.front, be.rear):
        assert math.dist(p, be.centre) == pytest.approx(be.rho)
    assert be.centre[0] <= be.front[0] < be.rear[0]
    assert 0 < math.dist(g.C, be.centre) - be.rho < 0.05
    assert g.turn > 0  # it comes down into the agraffe, pressing up onto the hole's top
    # The turn's sign is the tension's: the pulls towards C and towards F, summed, point up when it's positive.
    ux, uy = (sum((q[n] - g.A[n]) / math.dist(q, g.A) for q in (g.C, g.F)) for n in (0, 1))
    assert uy > 0 and math.hypot(ux, uy) == pytest.approx(2 * math.sin(g.turn / 2))
    with pytest.raises(ValueError):
        string_path.geometry(v | {"counterBearingAt": 70.0})
