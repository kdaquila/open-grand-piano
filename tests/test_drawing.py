"""The 2D sections (cad/drawing): exact enough to measure from, and every cut face's outline closed."""

import xml.etree.ElementTree as ET
from io import BytesIO

import pytest
from build123d import Box, ExportSVG, Location, Plane, Unit, Vector

from cad import agraffe, artifacts
from cad.drawing import cuts, draw, picture
from cad.drawing.cuts import CUTS
from cad.drawing.svg import SVG_NS, ClosedExportSVG, open_outlines
from model import string_path


@pytest.fixture(scope="module")
def drawings() -> dict[str, draw.Drawing]:
    return {name: draw.draw(name) for name in CUTS}


def test_middle_string_clearance_matches_the_check(drawings: dict[str, draw.Drawing]) -> None:
    """The middle string's clearance to its hole, measured in the middle C cut (its centre line to the agraffe's
    cut faces, less the wire's radius), is cad/check.py's figure for its bore: the plane holds that string from
    its hole on. The cut sees the bearing rounds too: the wire's legs, bent 6.4° at the hole's middle, rise
    towards its top at both ends and meet the rear round just past the bore (0.26 µm nearer at the defaults,
    #409), so the cut's figure is at most the bore's and within a micron of it."""
    d = drawings["middle C"]
    faces = d.faces("63 Agraffe")
    line = d.strings[1]
    assert faces and line.edges
    in_cut = min(f.distance_to(e) for f in faces for e in line.edges) - d.wire / 2
    v = string_path.defaults()
    i = agraffe.inputs(v)
    m = agraffe.measure(agraffe.solid(i), i, agraffe.wires(v), string_path.geometry(v).r)
    assert m.bearing[1] - 1e-3 < in_cut <= m.bearing[1] + 1e-6


def test_across_the_agraffe_crosses_each_string_in_its_hole(drawings: dict[str, draw.Drawing]) -> None:
    """Square to the strings, each string crosses the plane once, at its hole's place across (the drawing's x
    is the model's z) and inside the agraffe's cut, which has a hole for each."""
    d = drawings["across the agraffe"]
    ((face,),) = [s.faces for s in d.sections]
    assert len(face.inner_wires()) == 3
    for line, z in zip(d.strings, string_path.HOLES, strict=True):
        (p,) = line.crossings
        assert abs(p.X - z) < 1e-9
        assert face.distance_to(p) > 0  # in the hole, not in the brass


def test_middle_c_behind_the_bridge_runs_the_rear_felt_under_the_middle_string(
    drawings: dict[str, draw.Drawing],
) -> None:
    """Along the middle string's rear segment the plane runs down the rear felt's wrap under that string: one cut
    face, below the string, its centre line the wire's radius from it (touching, not cut into)."""
    d = drawings["middle C behind the bridge"]
    (face,) = d.faces("62B Rear felt")
    line = d.strings[1]
    assert line.edges
    gap = min(face.distance_to(e) for e in line.edges)
    assert abs(gap - d.wire / 2) < 1e-6
    assert min(e.center().Y for e in line.edges) > face.center().Y


def test_across_the_rear_felt_weaves_over_and_under_the_strings(drawings: dict[str, draw.Drawing]) -> None:
    """Square to the strings through the rear felt: one strip, each string crossing the plane the wire's radius
    from it (touching every wire, cutting none), over the outer two and under the middle one."""
    d = drawings["across the rear felt"]
    (face,) = d.faces("62B Rear felt")
    assert len(d.strings) == 3
    for k, line in enumerate(d.strings):
        (p,) = line.crossings
        assert abs(face.distance_to(p) - d.wire / 2) < 1e-5
        above = Vector(p.X, p.Y + d.wire / 2 + 0.5, 0)
        below = Vector(p.X, p.Y - d.wire / 2 - 0.5, 0)
        assert face.distance_to(above if k != 1 else below) < 1e-9  # the strip on that side of it


def test_middle_c_shows_the_string_wrapping_the_felt_over_the_counter_bearing(
    drawings: dict[str, draw.Drawing],
) -> None:
    """In the middle C cut the middle string wraps the understring felt over the counter-bearing (the bank's round):
    its straight runs either side touch the felt's arc, so its centre line stands the wire's radius from the felt's
    cut face, exactly."""
    d = drawings["middle C"]
    (face,) = d.faces("62A Understring felt")
    gap = min(face.distance_to(e) for e in d.strings[1].edges)
    assert abs(gap - d.wire / 2) < 1e-6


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
    """Each drawing has its cut faces filled, hidden lines (if any) dashed and the strings drawn; its PNG renders."""
    for d in drawings.values():
        text = picture.svg(d)
        groups = {g.get("id"): g for g in ET.fromstring(text).iter(f"{SVG_NS}g") if g.get("id")}
        # A cut face is a path, or a circle where its outline is one whole circle (a pin cut across).
        faces = [e for e in groups["cut"].iter() if e.tag in {f"{SVG_NS}{t}" for t in ("path", "circle", "ellipse")}]
        assert len(faces) == sum(len(s.faces) for s in d.sections)
        assert all(p.get("fill", "none") != "none" for p in faces)
        assert not d.hidden or groups["hidden"].get("stroke-dasharray")  # the plan at the hitch pins hides nothing
        assert "strings" in groups or "crossings" in groups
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
        "80A Bridge cap",
        "79 Bridge pin [0]",
    } <= {b.label for b in by_system}
    _, notes = draw.framed(bodies, ["64"])
    assert notes == ["part 64 (Tuning pin) isn't a CAD part yet: not drawn"]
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
    monkeypatch.setattr(draw, "bodies", lambda: [draw.Body("99", "99 Test U", "", "steel", solid)])
    d = draw.draw("middle C")
    assert len(d.faces("99 Test U")) == 2  # each leg's cut
    assert d.beyond == ["99 Test U"]
    assert d.visible


def test_a_part_of_several_solids(monkeypatch: pytest.MonkeyPatch) -> None:
    """The test part T1 (cad/sample.py: a block and three pins), cut level across its pins and seen from above:
    each pin's cut is drawn and labelled on its own. The block, beside them and below the plane, falls outside the
    window round the cut pins, and comes in when the frame names the part."""
    original = draw.bodies
    monkeypatch.setattr(draw, "bodies", lambda: original(artifacts.TEST_PARTS))
    plane = Plane(origin=(0, 6, 0), x_dir=(0, 0, 1), z_dir=(0, 1, 0))
    monkeypatch.setitem(CUTS, "across the pins", lambda v: cuts.Cut("across the pins", plane, "above", "lower"))
    d = draw.draw("across the pins")
    assert [s.label for s in d.sections] == [f"T1 Sample [{k}]" for k in (1, 2, 3)]
    assert all(len(s.faces) == 1 for s in d.sections)
    assert "T1 Sample [0]" not in d.beyond
    assert "T1 Sample [0]" in draw.draw("across the pins", ["T1"]).beyond
    by_number, _ = draw.framed(draw.bodies(), ["T1"])
    assert len(by_number) == 4
