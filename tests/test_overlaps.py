"""The overlap check in 3D (model/overlap_mesh.py): solids as meshes, their common volume and depth,
against volumes worked out by hand."""

import math

import pytest

from model.overlap_mesh import VOLUME_EPS, MeshError, built, common_volume, depth, overlap, swallows
from model.section import ANCHORS, PARTS, anchor_offsets, part_solids
from model.shapes import Loop, Solid, rod_loop, rod_solid
from model.shapes import Rod as RodShape


def square(x0: float, y0: float, x1: float, y1: float) -> Loop:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def turned(loop: Loop, angle: float) -> Loop:
    """A loop turned about the origin by angle (degrees)."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [(x * c - y * s, x * s + y * c) for x, y in loop]


def test_boxes_overlapping_by_more_than_volume_eps_are_reported() -> None:
    a = Solid("xy", square(0, 0, 10, 10), 0, 10, "wood")
    b = Solid("xy", square(9, 0, 19, 10), 0, 10, "wood")  # 1 by 10, 10 deep: 100 mm³
    assert common_volume(a, b) == pytest.approx(100.0)
    assert overlap(a, b)


def test_boxes_overlapping_by_less_than_volume_eps_touch() -> None:
    a = Solid("xy", square(0, 0, 10, 10), 0, 10, "wood")
    b = Solid("xy", square(9.9995, 0, 20, 1), 0, 1, "wood")  # 0.0005 by 1, 1 deep: 0.0005 mm³
    assert not overlap(a, b)
    c = Solid("xy", square(9.99, 0, 20, 1), 0, 1.5, "wood")  # 0.01 by 1, 1.5 deep: 0.015 mm³
    assert common_volume(a, c) == pytest.approx(0.015, rel=1e-3)
    assert common_volume(a, c) > VOLUME_EPS


def test_faces_that_only_touch_dont_overlap() -> None:
    a = Solid("xy", square(0, 0, 10, 10), 0, 10, "wood")
    b = Solid("xy", square(10, 0, 20, 10), 0, 10, "wood")
    assert not overlap(a, b)
    assert depth(a, b) == 0.0


def test_a_tilted_overlap_is_as_deep_as_its_thinnest_side() -> None:
    # Two 40 by 10 slabs turned 30°, the second lifted 9.7 mm square to them: they share a sliver
    # 0.3 mm thick, which the box square to the axes would overstate.
    a = Solid("xy", turned(square(-20, 0, 20, 10), 30), 0, 50, "wood")
    lift = (-9.7 * math.sin(math.radians(30)), 9.7 * math.cos(math.radians(30)))
    b = Solid("xy", [(x + lift[0], y + lift[1]) for x, y in a.loop], 0, 50, "wood")
    assert depth(a, b) == pytest.approx(0.3, abs=1e-3)
    assert common_volume(a, b) == pytest.approx(0.3 * 40 * 50, rel=1e-6)


def test_a_rod_crossing_a_prism_shares_its_section_times_its_run_through_it() -> None:
    # A slab 10 thick across the keyboard (z), and a rod 2 wide leaning 30° from z: it runs
    # 10 / cos 30° inside the slab, and shares its cross-section times that.
    slab = Solid("xy", square(-100, -100, 100, 100), -5, 5, "wood")
    lean = math.radians(30)
    rod = rod_solid(
        RodShape(
            (-60 * math.sin(lean), 0, -60 * math.cos(lean)), (60 * math.sin(lean), 0, 60 * math.cos(lean)), 2.0, "steel"
        )
    )
    section = 0.5 * 8 * 1.0**2 * math.sin(2 * math.pi / 8)  # a regular octagon's area, its corners 1 mm out
    assert common_volume(rod, slab) == pytest.approx(section * 10 / math.cos(lean), rel=1e-6)
    assert depth(rod, slab) == pytest.approx(2 * math.cos(math.pi / 8), rel=1e-3)  # the octagon across its flats


def test_a_plan_solid_against_a_swept_one_shares_its_exact_volume() -> None:
    # A triangle in plan (x, z), 5 high from y = 0; a box in the section, x 0 to 10 and y 2 to 8,
    # swept across z 0 to 10: they share the triangle's 50 mm² times y 2 to 5.
    plan = Solid("xz", [(0, 0), (10, 0), (0, 10)], 0, 5, "wood")
    box = Solid("xy", square(0, 2, 10, 8), 0, 10, "wood")
    assert common_volume(plan, box) == pytest.approx(150.0, rel=1e-6)
    assert depth(plan, box) == pytest.approx(3.0, rel=1e-6)


def test_a_side_solid_is_swept_back_along_x() -> None:
    # A square drawn from the side (z, y), swept from x = 2 to 6, against a box in the section
    # (x 0 to 10, y 0 to 10) swept across z 0 to 1: they share 4 by 10 by 1.
    side = Solid("zy", square(0, 0, 3, 10), 2, 6, "steel")
    box = Solid("xy", square(0, 0, 10, 10), 0, 1, "wood")
    assert common_volume(side, box) == pytest.approx(40.0, rel=1e-6)


def test_a_clockwise_outline_makes_the_same_mesh() -> None:
    loop = square(0, 0, 10, 10)
    assert built(Solid("xy", loop[::-1], 0, 2, "wood")).volume() == pytest.approx(200.0)


def test_a_part_inside_its_host_is_swallowed_but_not_the_host() -> None:
    host = [Solid("xy", square(0, 0, 10, 10), 0, 10, "wood")]
    pin = [Solid("xy", square(4, 4, 6, 6), 2, 8, "steel")]
    assert swallows(host, pin)
    assert not swallows(pin, host)


def test_an_outline_that_makes_no_mesh_fails() -> None:
    with pytest.raises(MeshError):
        built(Solid("xy", [(0, 0), (10, 10), (10, 0), (0, 10)], 0, 2, "wood"))  # a figure of eight


def test_every_part_at_rest_builds_closed_outward_meshes_of_its_size() -> None:
    moved = anchor_offsets({a.key: a.value for a in ANCHORS})
    for p in PARTS:
        for s in part_solids(p, moved[p.anchor]):
            m = built(s)  # raises MeshError unless closed, manifold, outwards and its expected volume
            assert m.volume() > 0, f"{p.id} {p.name}"
            assert m.genus() == 0, f"{p.id} {p.name}: a solid with a hole through it"


def test_a_rod_mesh_is_its_octagonal_tube() -> None:
    rod = rod_solid(RodShape((0, 0, 0), (3, 4, 12), 1.0, "steel"))
    area = (
        abs(
            sum(
                x0 * y1 - x1 * y0
                for (x0, y0), (x1, y1) in zip(rod_loop(1.0), rod_loop(1.0)[1:] + rod_loop(1.0)[:1], strict=True)
            )
        )
        / 2
    )
    assert built(rod).volume() == pytest.approx(area * 13.0, rel=1e-9)
