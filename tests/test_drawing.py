"""The 2D sections (cad/drawing): exact enough to measure from, and every cut face's outline closed."""

import copyreg
import json
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import pytest
from build123d import Box, ExportSVG, Location, Plane, Unit, Vector

import cad
from cad import artifacts, boxes, check, solids
from cad.drawing import cuts, draw, picture
from cad.drawing.cuts import CUTS
from cad.drawing.svg import SVG_NS, ClosedExportSVG, open_outlines
from model import section, string_path, wire_path

# build123d pickles its shapes but not these, which a Drawing carries back from the process that drew it.
copyreg.pickle(Vector, lambda p: (Vector, (p.X, p.Y, p.Z)))
copyreg.pickle(Plane, lambda p: (Plane, (p.origin, p.x_dir, p.z_dir)))


def keep_in(folder: Path) -> None:
    """Keeps a drawing process's stored boxes in the tests' own folder, not the worktree's artifacts/."""
    artifacts.FOLDER = folder


@pytest.fixture(autouse=True, scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The tests' own artifacts folder, empty at first."""
    was, here = artifacts.FOLDER, tmp_path_factory.mktemp("artifacts")
    artifacts.FOLDER = here
    yield here
    artifacts.FOLDER = was


def drawn(name: str) -> draw.Drawing:
    """One cut, in a process that has read this module, and so knows how to send it back."""
    return draw.draw(name)


# mm: how far the bent string may stand from the rear felt, which is woven round model/'s straight lines
# (string_path.rear_3d); the bends at the rear bridge pins put the strings up to 0.013 mm
# across from them there, which is 0.0055 mm into the felt's wraps.
CONTACT = 0.01


@pytest.fixture(scope="module")
def drawings(folder: Path) -> dict[str, draw.Drawing]:
    """Every named cut, drawn in processes of their own: the long views of the strings' coils take half a minute."""
    with ProcessPoolExecutor(5, initializer=keep_in, initargs=(folder,)) as pool:
        return dict(zip(CUTS, pool.map(drawn, CUTS), strict=True))


def test_middle_string_bears_on_its_hole(drawings: dict[str, draw.Drawing]) -> None:
    """The middle string's centre line, bent through its hole, measured in the middle C cut to the agraffe's cut faces,
    stands the wire's radius from them: it bears on its hole's top. Its bend's middle touches the bore, so its legs,
    rising to both ends, press a few microns into the bearing rounds."""
    d = drawings["middle C"]
    faces = d.faces("63 Agraffe")
    line = d.strings[1]
    assert faces and line.edges
    in_cut = min(f.distance_to(e) for f in faces for e in line.edges) - d.wire / 2
    assert -0.01 < in_cut <= 1e-6


def test_across_the_agraffe_crosses_each_string_in_its_hole(drawings: dict[str, draw.Drawing]) -> None:
    """Square to the strings, each string crosses the plane once, at its hole's place across (the drawing's x
    is the model's z) and inside the agraffe's cut, which has a hole for each."""
    d = drawings["across the agraffe"]
    (face,) = d.faces("63 Agraffe")
    assert len(face.inner_wires()) == 3
    for line, z in zip(d.strings, string_path.HOLES, strict=True):
        (p,) = line.crossings
        assert abs(p.X - z) < 1e-3  # the wire bears a little to one side of its hole's axis
        assert face.distance_to(p) > 0  # in the hole, not in the brass
        (wire,) = d.faces(f"62 String [{line.k}]")
        assert wire.distance_to(p) < 1e-9  # the swept wire, cut there


def test_middle_c_behind_the_bridge_runs_the_rear_felt_under_the_middle_string(
    drawings: dict[str, draw.Drawing],
) -> None:
    """Along the middle string's rear segment the plane runs down the rear felt's wrap under that string: one cut
    face, below the string, its centre line the wire's radius from it, within CONTACT."""
    d = drawings["middle C behind the bridge"]
    (face,) = d.faces("62B Rear felt")
    line = d.strings[1]
    assert line.edges
    gap = min(face.distance_to(e) for e in line.edges)
    assert abs(gap - d.wire / 2) < CONTACT
    over = min(line.edges, key=face.distance_to)
    assert over.center().Y > face.center().Y


def test_across_the_rear_felt_weaves_over_and_under_the_strings(drawings: dict[str, draw.Drawing]) -> None:
    """Square to the strings through the rear felt: one strip, each string crossing the plane the wire's radius
    from it (touching every wire, within CONTACT), over the outer two and under the middle one."""
    d = drawings["across the rear felt"]
    (face,) = d.faces("62B Rear felt")
    assert len(d.strings) == 3
    for k, line in enumerate(d.strings):
        (p,) = line.crossings
        assert abs(face.distance_to(p) - d.wire / 2) < CONTACT
        above = Vector(p.X, p.Y + d.wire / 2 + 0.5, 0)
        below = Vector(p.X, p.Y - d.wire / 2 - 0.5, 0)
        assert face.distance_to(above if k != 1 else below) < 1e-9  # the strip on that side of it


def test_middle_c_shows_the_string_wrapping_the_felt_over_the_counter_bearing(
    drawings: dict[str, draw.Drawing],
) -> None:
    """In the middle C cut the middle string wraps the understring felt over the counter-bearing (the bank's round):
    its elastic bend touches the felt's tighter arc at its middle, so its centre line stands the wire's radius from
    the felt's cut face, but for the bank's slant, which the felt follows and the string doesn't (SLANTED)."""
    d = drawings["middle C"]
    (face,) = d.faces("62A Understring felt")
    gap = min(face.distance_to(e) for e in d.strings[1].edges)
    assert abs(gap - d.wire / 2) < check.SLANTED


def cut_svg(d: draw.Drawing, exporter: type[ExportSVG]) -> str:
    out = exporter(unit=Unit.MM)
    out.add_layer("cut")
    for s in d.sections:
        out.add_shape(s.faces, layer="cut")
    buf = BytesIO()
    out.write(buf)
    return buf.getvalue().decode("utf-8")


def test_open_outlines_are_caught_and_closed(drawings: dict[str, draw.Drawing]) -> None:
    """build123d's own exporter leaves the middle C cut's outlines open (its edges' ends differ by about 1e-6
    mm), and the check catches it; the vertex-snapping exporter closes every one. If an upgrade fixes the
    exporter, the first assertion fails: then cad/drawing/svg.py's subclass can go."""
    d = drawings["middle C"]
    assert open_outlines(cut_svg(d, ExportSVG), "cut")
    for d in drawings.values():
        assert open_outlines(cut_svg(d, ClosedExportSVG), "cut") == []


def test_the_pictures_layers(drawings: dict[str, draw.Drawing]) -> None:
    """Each drawing: cut faces filled, hidden lines dashed, the strings it meets drawn; its PNG renders."""
    for d in drawings.values():
        text = picture.svg(d)
        groups = {g.get("id"): g for g in ET.fromstring(text).iter(f"{SVG_NS}g") if g.get("id")}
        # A cut face is a path, or a circle where its outline is one whole circle (a pin cut across).
        faces = [e for e in groups["cut"].iter() if e.tag in {f"{SVG_NS}{t}" for t in ("path", "circle", "ellipse")}]
        assert len(faces) == sum(len(s.faces) for s in d.sections)
        assert all(p.get("fill", "none") != "none" for p in faces)
        assert not d.hidden or groups["hidden"].get("stroke-dasharray")  # the plan at the hitch pins hides nothing
        meets = any(line.edges or line.crossings for line in d.strings)  # the hammer's own cuts meet no string
        assert meets == ("strings" in groups or "crossings" in groups)
        assert picture.png(text, 200).startswith(b"\x89PNG")


def test_frame_names_parts_and_systems() -> None:
    bodies = draw.bodies()
    by_number, _ = draw.framed(bodies, ["63"])
    by_system, _ = draw.framed(bodies, ["Strings and soundboard"])
    assert [b.label for b in by_number] == ["63 Agraffe"]
    assert {
        "62A Understring felt",
        "62B Rear felt",
        "63 Agraffe",
        "80 Bridge",
        "79 Bridge pin [0]",
    } <= {b.label for b in by_system}
    _, notes = draw.framed(bodies, ["41"])
    assert notes == ["part 41 (Let off rail) isn't a CAD part yet: not drawn"]
    with pytest.raises(KeyError):
        draw.framed(bodies, ["nonsense"])


def test_a_solid_cut_into_pieces_beyond(monkeypatch: pytest.MonkeyPatch) -> None:
    """A solid whose far side falls in two pieces (a U whose legs reach beyond the plane, where split returns a
    list) is cut, and both legs are drawn beyond it."""
    x, y = string_path.AGRAFFE_X, 860.0
    u = (
        Box(10, 10, 2)
        .moved(Location((x, y, 4)))
        .fuse(Box(2, 10, 10).moved(Location((x - 4, y, -1))), Box(2, 10, 10).moved(Location((x + 4, y, -1))))
    )
    (solid,) = u.solids()
    part = replace(artifacts.TEST_PARTS[0], number="99", name="Test U", solids=1,
                   build=lambda _v: [solids.own(solid, lambda _f: "side")])  # fmt: skip
    original = draw.bodies
    monkeypatch.setattr(draw, "bodies", lambda anchor="plate", pose=None: original([part], anchor, pose))
    d = draw.draw("middle C")
    assert len(d.faces("99 Test U")) == 2  # each leg's cut
    assert d.beyond == ["99 Test U"]
    assert d.visible


def test_a_part_of_several_solids(monkeypatch: pytest.MonkeyPatch) -> None:
    """The test part T1 (cad/sample.py: a block and three pins), cut level across its pins and seen from above:
    each pin's cut is drawn and labelled on its own. The block, beside them and below the plane, falls outside the
    window round the cut pins, and comes in when the frame names the part."""
    original = draw.bodies
    monkeypatch.setattr(draw, "bodies", lambda anchor="plate", pose=None: original(artifacts.TEST_PARTS, anchor, pose))
    plane = Plane(origin=(0, 6, 0), x_dir=(0, 0, 1), z_dir=(0, 1, 0))
    monkeypatch.setitem(CUTS, "across the pins", lambda v: cuts.Cut("across the pins", plane, "above", "lower"))
    d = draw.draw("across the pins")
    assert [s.label for s in d.sections] == [f"T1 Sample [{k}]" for k in (1, 2, 3)]
    assert all(len(s.faces) == 1 for s in d.sections)
    assert "T1 Sample [0]" not in d.beyond
    assert "T1 Sample [0]" in draw.draw("across the pins", ["T1"]).beyond
    by_number, _ = draw.framed(draw.bodies(), ["T1"])
    assert len(by_number) == 4


def test_a_bend_seen_edge_on_is_drawn_straight() -> None:
    """A plane holding a bend's middle and direction, square to the bend's own plane, sees it as a straight line."""
    v = string_path.defaults()
    (bend,) = wire_path.wire_path(v, 1).named("front pin bend")
    assert isinstance(bend, wire_path.Bend)
    lines = draw.string_lines(
        Plane(
            Vector(*bend.at(0.5)),
            x_dir=bend.along(0.5),
            z_dir=tuple(wire_path.unit(wire_path.sub(bend.at(0.5), bend.centre))),
        ),
        v,
    )
    assert lines[1].edges


@pytest.fixture
def empty(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """An artifacts folder of its own, with nothing in it."""
    monkeypatch.setattr(artifacts, "FOLDER", tmp_path)
    return tmp_path


def part(number: str) -> artifacts.Part:
    return next(p for p in artifacts.PARTS if p.number == number)


def test_only_solids_near_the_cut_are_built(empty: Path) -> None:
    """The first drawing builds every part for want of its boxes, and stores them; the next builds only the solids it
    draws (each with its part's others), to the same window and the same picture. Neither makes a manifest."""
    name = "middle C at the knuckle"
    first, second = draw.draw(name), draw.draw(name)
    total = sum(p.solids for p in artifacts.PARTS)
    assert (first.built, first.skipped, first.unboxed) == (total, 0, len(artifacts.PARTS))
    assert second.built + second.skipped == total
    assert 0 < second.built < total / 2
    assert second.unboxed == 0
    assert second.window == first.window
    assert picture.svg(second) == picture.svg(first)
    assert [f.name for f in empty.iterdir()] == [boxes.FILE]


def test_a_stale_box_is_never_used(monkeypatch: pytest.MonkeyPatch, empty: Path) -> None:
    """A stored box is used only while its part's input hash is current: once the part's inputs or the CAD code
    change, the part is built for its box, which replaces the old one."""
    felt = part("62A")
    true = [b.box for b in draw.bodies([felt])]
    wrong = (0.0, 0.0, 0.0, 1.0, 1.0, 1.0)
    here = artifacts.input_hash(felt)
    boxes.store(empty, {"62A": (here, [wrong])})
    (b,) = draw.bodies([felt], anchor=section_anchor("62A"))
    assert b.box == wrong and not b.stock.built  # current: taken as stored, nothing built

    changed = replace(felt, key=lambda v: felt.key(v) | {"changed": 1})
    (b,) = draw.bodies([changed])
    assert b.stock.built and not b.stock.boxed and [b.box] == true
    assert boxes.current(boxes.entries(empty)["62A"], artifacts.input_hash(changed), 1) is not None
    assert boxes.current(boxes.entries(empty)["62A"], here, 1) is None

    boxes.store(empty, {"62A": (here, [wrong])})
    monkeypatch.setattr(artifacts, "code_hash", lambda: "other code")
    (b,) = draw.bodies([felt])
    assert b.stock.built and [b.box] == true


def test_boxes_of_code_edited_since_it_was_read_are_not_stored(monkeypatch: pytest.MonkeyPatch, empty: Path) -> None:
    """The solids are the old code's, but their input hash, read from the files, would be the new's."""
    monkeypatch.setattr(cad, "LOADED_AT", 0.0)
    draw.bodies([part("63")])
    assert not (empty / boxes.FILE).exists()


def section_anchor(number: str) -> str:
    return next(p.anchor for p in section.PARTS if p.id == number)


@pytest.mark.parametrize("text", ["", "[]", '{"63": 1}', '{"63": {"inputs": "HASH", "boxes": [[0.0, 1.0]]}}',
                                  '{"63": {"inputs": "HASH", "boxes": []}}',
                                  '{"63": {"inputs": "HASH", "boxes": [[0.0, 0.0, 0.0, 1.0, 1.0, NaN]]}}'])  # fmt: skip
def test_a_broken_box_file_is_built_over(empty: Path, text: str) -> None:
    agraffe = part("63")
    (empty / boxes.FILE).write_text(text.replace("HASH", artifacts.input_hash(agraffe)), encoding="utf-8")
    (b,) = draw.bodies([agraffe])
    assert b.stock.built
    (again,) = draw.bodies([agraffe])
    assert not again.stock.built and again.box == b.box


def test_a_part_the_pose_moves_is_built_for_its_box(empty: Path) -> None:
    """A moved part's box is its moved solid's own, stored boxes or none; a part at rest in the pose isn't built."""
    c = cuts.cut("middle C in check", string_path.defaults())
    parts = [part("22"), part("63")]
    draw.bodies(parts)
    moved = draw.bodies(parts, c.anchor, c.pose)
    assert [b.stock.built for b in moved] == [True] * 3 + [False]
    for b in moved:
        assert b.box == pytest.approx(boxes.box_of(b.solid), abs=1e-6)


def test_an_export_stores_the_boxes(empty: Path) -> None:
    """An export stores the boxes a drawing would: each solid's, taken before it's meshed."""
    artifacts.write(test=True)
    stored = boxes.entries(empty / "test")
    (empty / "test" / boxes.FILE).unlink()
    draw.bodies(artifacts.TEST_PARTS)
    assert json.dumps(stored) == json.dumps(boxes.entries(empty / "test"))
