"""The closed lid (step 1.4b): its outline, its hinges on the spine, and what it works out to.

The published size of a grand is its closed lid's (shell.py): the lid is the rim's outline moved out by
its overhang, ¾ in all round (a design within the ½-1 in reported). Its front flap folds back on a
sectional brass hinge across the case, eleven 5 in sections and one of 4 in on a 60⅝ in pin, sold as
an exact replacement for Steinway's: that pin is 1,540 mm, which fits a lid 1,560 mm wide with 10 mm
to spare at each end. The lid and the flap keep the prototype's 25.5 mm (about 1 in), a design: a
typical grand's lid is a solid core just over ½ in under cross-banding and veneer on both faces, about
17 mm, but a concert lid spans 1.5 m, and a grand's lid ordinarily weighs 40-50 kg (Kawai's patent).

The main lid turns on three brass butt hinges on the spine (an estimate: no count for the D was found,
and one generic source gives grands two), straight-style as Steve's lists for the D: one leaf
mortised into the outer rim's top, the other into the lid's underside, the knuckle at the rim's outside
face, under the lid's overhang. Its pin is the axis the lid opens about.

The lid opens (step 1.4c) on the Pose folder's Lid slider: closed, on the short stick or on the long,
about 10° and 38° (Robjohns, for grands in general). Opened, the flap lies folded back on the lid. The
model draws the lid closed, where the collision check checks it; the open poses are turns of rigid
bodies (turns) that Blender's pivots make and its self-test follows, and the prop's geometry
(prop.py) is worked out so each stick meets the lid square in them.
Sources: docs/research/shell.md.
"""

import math

from model import placement, shell
from model.section_parts import PARTS as PORTED
from model.section_types import Part
from model.shapes import Circle, Plan, Point, Rect, Side

STEVES_HINGES = (
    "Steve's Piano Service, piano cabinet hardware (a Steinway straight-style lid hinge for the Model D, "
    "2771-1/2B, brass, no dimensions; the front lid's sectional hinge SH565AB, eleven 5 in sections and one of "
    "4 in on a 60⅝ in pin). https://www.stevespianoservice.com/Online-Piano-Parts-Catalog/piano-cabinet-hardware.htm "
    "(read 2026-12-13)"
)
PTG_PINS = (
    "P. Grey, PTG discussion, Feb 2018 (technicians' forum: Steinway's lid hinge pins are .140 and .151 in). "
    "https://my.ptg.org (read 2026-12-13)"
)
HANCOCK = (
    "K. Hancock, Steps to a quality piano refinishing, part 2, Piano Technicians Journal, Feb 2006 (a lid's "
    "solid core just over ½ in, cross-banding and face veneers of 1/28 in on each face). "
    "http://www.hancockrestorations.com/PDF%20Files/Hancock%20PTG%20Articles%201%20and%202.pdf (read 2026-12-13)"
)
KAWAI_PATENT = "Kawai, US patent 6,469,237 (a grand's top board ordinarily weighs 40-50 kg)"
ROBJOHNS = (
    "H. Robjohns, Recording real pianos, Sound On Sound, May 1999 (a grand's lid about 38° open on the long "
    "stick, 10° on the short). https://www.soundonsound.com/techniques/recording-real-pianos (read 2026-12-13)"
)

BUTTON = (14.3, 3.6)  # the lid button, along x and high (the prototype's)
THICKNESS = 25.5  # the lid's and the flap's (the prototype's, kept as a design)
# Heights in the drawing: the lid rests on its buttons on the outer rim's top.
RIM_TOP = placement.heights(next(p for p in PORTED if p.id == "100"))[1]  # the outer rim's top
UNDERSIDE = RIM_TOP + BUTTON[1]  # the closed lid's underside
TOP = UNDERSIDE + THICKNESS  # the closed lid's top
# kg/mm³: yellow poplar's 455 kg/m³ at 12% moisture (The Wood Database, wood-database.com/yellow-poplar,
# read 2026-12-13), for the core (estimate: the core's wood isn't published; veneers ignored)
DENSITY = 455e-9
FLAP_FRONT, FLAP_BACK = 139.6, 600.5  # the front flap, along x (the prototype's)
LID_FRONT = 604.1  # the main lid's front edge, behind the flap's hinge (the prototype's)
FLAP_PIN = 60.625 * 25.4  # the flap hinge's pin, across the case (Steve's)
FLAP_KNUCKLE: Point = (602.3, 1004.5)  # the flap hinge's pin in the section (the prototype's)

# The spine hinges (design, but their pin): each leaf 6 in along the spine, 30 mm across (inside the
# outer rim's 31.75), 2.4 mm thick, mortised flush; the knuckle 9 mm across round a .151 in pin.
HINGE_XS = (700.0, 1600.0, 2500.0)  # along the spine's straight run (estimate)
LEAF_LENGTH = 152.4
LEAF_WIDTH = 30.0
LEAF_THICK = 2.4
KNUCKLE = 9.0
PIN = 0.151 * 25.4  # the pin's diameter (a technician's figure for Steinway's); not drawn
KNUCKLE_STEPS = 16  # sides of the knuckle's outline
# The pin's axis: along x, at the rim's outside face, halfway between the rim's top and the lid's underside.
AXIS: Point = (shell.BASS_SIDE, (RIM_TOP + UNDERSIDE) / 2)  # (z, y)

# The lid's poses, the Pose folder's Lid slider: 0 closed, 1 on the short stick, 2 on the long.
ANGLES = (0.0, 10.0, 38.0)  # the lid's opening on each, degrees (Robjohns, grands in general)
SHORT, LONG = 1, 2

# The rigid bodies the lid's poses turn: the lid (with its button, the flap's hinge, the spine hinges'
# lid leaves and the prop's cups, prop.py) about the spine hinges' pin; the flap, on the lid, about its
# hinge's pin. The spine hinges' rim leaves and knuckles stay on the case.
# Parts drawn wholly out of middle C's cut (validate.py): the spine hinges' lid leaves, on the spine.
OFF_CUT = {"102E"}
BODY: dict[str, str] = {"102": "lid", "102A": "lid", "102B": "lid", "102E": "lid", "102C": "flap"}
BODY_PARENT: dict[str, str | None] = {"lid": None, "flap": "lid"}
BODY_ANCHOR = {"lid": "keyBed", "flap": "keyBed"}  # on the rim, which hangs from the key bed

Vec3 = tuple[float, float, float]
# A turn in 3D: a point on its axis (x, y, z), the axis (a unit vector) and the angle (degrees,
# anticlockwise looking down the axis towards its tail).
Turn = tuple[Vec3, Vec3, float]


def stick(lid_pose: float) -> int:
    """Which pose the Lid slider's value is: 0 closed, 1 on the short stick, 2 on the long."""
    return min(max(math.floor(lid_pose + 0.5), 0), LONG)  # halves up, not to even


def angle(lid_pose: float) -> float:
    """How far the lid is open, degrees."""
    return ANGLES[stick(lid_pose)]


def turned(pt: Vec3, turn: Turn) -> Vec3:
    """A point turned about a turn's axis (Rodrigues' rotation)."""
    (cx, cy, cz), (kx, ky, kz), deg = turn
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    vx, vy, vz = pt[0] - cx, pt[1] - cy, pt[2] - cz
    dot = kx * vx + ky * vy + kz * vz
    wx, wy, wz = ky * vz - kz * vy, kz * vx - kx * vz, kx * vy - ky * vx  # k cross v
    return (
        cx + vx * c + wx * s + kx * dot * (1 - c),
        cy + vy * c + wy * s + ky * dot * (1 - c),
        cz + vz * c + wz * s + kz * dot * (1 - c),
    )


def carried(pt: Vec3, body: str | None, turns_: dict[str, Turn], parent: dict[str, str | None]) -> Vec3:
    """A point on a body, turned with it and then with each body it rides on."""
    while body is not None:
        pt = turned(pt, turns_[body])
        body = parent[body]
    return pt


def turns(lid_pose: float) -> dict[str, Turn]:
    """The lid's and the flap's turns from closed: the lid about the spine hinges' pin (anticlockwise
    seen from the front, its treble edge rising), the flap folded right back over onto the lid."""
    a = angle(lid_pose)
    z, y = AXIS
    fx, fy = FLAP_KNUCKLE
    return {
        "lid": ((HINGE_XS[0], y, z), (-1.0, 0.0, 0.0), a),
        "flap": ((fx, fy, 0.0), (0.0, 0.0, 1.0), -180.0 if a else 0.0),
    }


def lid_band() -> tuple[float, float]:
    """The closed lid across the case: its bass and treble edges (z)."""
    zs = [z for _, z in shell.lid_outline()]
    return min(zs), max(zs)


def lid_plan() -> tuple[Point, ...]:
    """The main lid in plan, behind its front flap."""
    return placement.clipped(shell.lid_outline(), LID_FRONT)


def flap_plan() -> tuple[Point, ...]:
    """The front flap in plan, across the lid's whole width."""
    b, t = lid_band()
    return ((FLAP_FRONT, b), (FLAP_BACK, b), (FLAP_BACK, t), (FLAP_FRONT, t))


def flap_hinge_band() -> tuple[float, float]:
    """The flap hinge's pin across the case, centred on the lid."""
    b, t = lid_band()
    mid = (b + t) / 2
    return mid - FLAP_PIN / 2, mid + FLAP_PIN / 2


def knuckle() -> tuple[Point, ...]:
    """The knuckle's outline seen from the front, (z, y), round the pin's axis."""
    z, y = AXIS
    r = KNUCKLE / 2
    return tuple(
        (z + r * math.cos(2 * math.pi * i / KNUCKLE_STEPS), y + r * math.sin(2 * math.pi * i / KNUCKLE_STEPS))
        for i in range(KNUCKLE_STEPS)
    )


def hinge_shapes(half: str) -> tuple[Plan | Side, ...]:
    """The three spine hinges' halves: on the "rim", each a leaf in the rim's top and the knuckle; on
    the "lid", each a leaf in the lid's underside."""
    z0, z1 = shell.BASS_SIDE, shell.BASS_SIDE + LEAF_WIDTH
    spine_end = shell.station(*shell.STATIONS[0])[0]  # where the spine's straight run ends
    out: list[Plan | Side] = []
    for x in HINGE_XS:
        x0, x1 = x - LEAF_LENGTH / 2, x + LEAF_LENGTH / 2
        if x0 < LID_FRONT or x1 > spine_end:
            raise ValueError(f"the spine hinge at x = {x:g} isn't under the main lid on the spine's straight run")
        leaf = ((x0, z0), (x1, z0), (x1, z1), (x0, z1))
        if half == "rim":
            out.append(Plan(leaf, RIM_TOP - LEAF_THICK, RIM_TOP, "brass"))
            out.append(Side(knuckle(), x0, x1, "brass"))
        else:
            out.append(Plan(leaf, UNDERSIDE, UNDERSIDE + LEAF_THICK, "brass"))
    return tuple(out)


def button_x() -> float:
    """Where the lid button starts along x: in the middle of the outer rim's top at the tail, across
    middle C's slice (the rim crosses it on a slant)."""
    lo, hi = placement.SLICE
    inside = shell.offset(shell.outline(), shell.RIM)
    # The band's ends and middle, and every point of either face inside it.
    zs = [lo, (lo + hi) / 2, hi, *(z for _, z in [*inside, *shell.outline()] if lo < z < hi)]
    x0 = max(shell.tail_at(z, inside) for z in zs)
    x1 = min(shell.tail_at(z) for z in zs)
    if x1 - x0 < BUTTON[0]:
        raise ValueError("the lid button doesn't fit on the outer rim's top at middle C's slice")
    return (x0 + x1 - BUTTON[0]) / 2


def parts() -> dict[str, Part]:
    """The lid, its front flap, its hinges and its button, by number."""
    hinge = flap_hinge_band()
    b, t = lid_band()
    return {
        "102": Part(
            "102", "Lid", "", "lid", "keyBed", "The main lid.",
            (Plan(lid_plan(), UNDERSIDE, TOP, "lacquer"),),
            f"{shell.STEINWAY_D}; {shell.YAMAHA}; {shell.LIVING_PIANOS}; {HANCOCK}; {KAWAI_PATENT}",
            f"The closed lid's outline is Steinway's published 274 by 156 cm: a grand is measured to the lid's "
            f"tail (Yamaha; dealers), and its width taken the same way (no source says). It overhangs the rim by "
            f"{shell.LID_OVERHANG:g} mm all round (¾ in, a design within the ½-1 in a dealer and forum posts "
            f"give). Its {TOP - UNDERSIDE:g} mm thickness is the prototype's, kept as a design: a typical lid is "
            "about 17 mm (Hancock), but a concert lid is larger, and a grand's lid ordinarily weighs 40-50 kg (Kawai's "
            "patent).",
        ),
        "102C": Part(
            "102C", "Front lid", "", "lid", "keyBed", "The front flap of the lid, which folds back.",
            (Plan(flap_plan(), UNDERSIDE, TOP, "lacquer"),),
            f"{shell.STEINWAY_D}; {shell.YAMAHA}",
            "As wide as the lid, overhanging the rim with it; as thick as the lid. Its depth, front to back, is the "
            "prototype's estimate (none found).",
        ),
        "102A": Part(
            "102A", "Lid button", "", "lid", "keyBed", "Bumper under the lid where it rests on the rim.",
            (Rect(button_x(), RIM_TOP, *BUTTON, "felt"),),
            note="On the outer rim's top at the tail, in middle C's slice; its size is the prototype's.",
        ),
        "102B": Part(
            "102B", "Lid hinge", "", "lid", "keyBed", "Hinge joining the front lid to the main lid.",
            (Circle(*FLAP_KNUCKLE, 4.2, "brass", z=hinge), Rect(600.5, 999.7, 3.6, 4.8, "steel", z=hinge)),
            STEVES_HINGES,
            f"The sectional brass hinge sold for Steinway's front lid: eleven 5 in sections and one of 4 in on a "
            f"60⅝ in ({FLAP_PIN:.0f} mm) pin, centred on the lid ({(t - b - FLAP_PIN) / 2:.0f} mm short of each "
            "end). Its section, a knuckle on the lid's top, is the prototype's.",
        ),
        "102D": Part(
            "102D", "Spine hinge", "Lid butt hinge", "lid", "keyBed",
            "Brass butt hinges joining the main lid to the outer rim along the spine; the lid opens about their "
            "pin. The leaves in the rim and the knuckles, which stay on the case.",
            hinge_shapes("rim"),
            f"{STEVES_HINGES}; {PTG_PINS}",
            f"Three (an estimate: no count for the D was found; one generic source gives grands two), at x = "
            f"{', '.join(f'{x:g}' for x in HINGE_XS)} mm. Straight-style (Steve's, for the D, no dimensions): "
            f"leaves {LEAF_LENGTH:g} by {LEAF_WIDTH:g} by {LEAF_THICK:g} mm mortised into the rim's top and the "
            f"lid's underside, a {KNUCKLE:g} mm knuckle at the rim's outside face round a .151 in ({PIN:.2f} mm) "
            "pin (a technician's figure for Steinway's); the leaves and knuckle are designs.",
        ),
        "102E": Part(
            "102E", "Spine hinge lid leaf", "", "lid", "keyBed",
            "The spine hinges' leaves in the lid's underside, which turn with the lid.",
            hinge_shapes("lid"),
            f"{STEVES_HINGES}; {PTG_PINS}",
            "The other half of each spine hinge (102D), drawn apart so it turns with the lid: a design.",
        ),
    }  # fmt: skip


def area(pts: tuple[Point, ...]) -> float:
    """A polygon's area (the shoelace formula)."""
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1], strict=True))) / 2


def mass() -> float:
    """The closed lid's mass, main lid and flap, kg."""
    return (area(lid_plan()) + area(flap_plan())) * (TOP - UNDERSIDE) * DENSITY


def report() -> list[list[object]]:
    """What the lid works out to, as [label, value, unit] rows."""
    lid = shell.lid_outline()
    rim = shell.outline()
    b, t = lid_band()
    length = max(x for x, _ in lid) - shell.KEY_SLIP_X
    return [
        ["Closed lid's length, key slip to its tail (Steinway D: 2,740)", length, "mm"],
        ["Closed lid's width (Steinway D: 1,560)", t - b, "mm"],
        ["Rim's length, key slip to its tail", max(x for x, _ in rim) - shell.KEY_SLIP_X, "mm"],
        ["Rim's width", shell.TREBLE_SIDE - shell.BASS_SIDE, "mm"],
        ["Lid's overhang, all round", shell.LID_OVERHANG, "mm"],
        ["Lid's mass, main lid and flap, at a poplar core's density (a grand's: 40-50 kg)", mass(), "kg"],
    ]  # fmt: skip
