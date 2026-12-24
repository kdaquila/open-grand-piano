"""`uv run piano plan`: the whole plate from above (model/plate.py), lying in the rim, as an SVG and a PNG beside it.

    python -m cad.drawing.plan [--width 2400] [--out plate.svg]

Drawn from the model's numbers alone, in a second, not from the plate's solid (cad/plate.py): the rim and the
beams under it; the casting's web, hitch plate, raised panel and rim flange, its openings, struts and bar; middle C's
strings with their agraffe, damper, bridge and hitch pins; and every boss, its pad and its hole to scale, coloured and
numbered by family. The keyboard is on the left and the bass at the top: the piano seen from above. Millimetres
throughout: x along the strings from the key slip's front face, z across the keyboard from middle C.

--out defaults to artifacts/drawings/plate-plan.svg (local, git-ignored)."""

import argparse
import math
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from pathlib import Path

from cad.drawing import picture
from cad.drawing.svg import SVG_NS
from model import agraffe, case, plate, section, shell, string_path
from model.placement import NOTE_SHARE
from model.shapes import Point, disc, outlines

ROOT = Path(__file__).resolve().parents[2]
WIDTH = 2400  # px: the PNG's width
WINDOW = (-20.0, -790.0, 2780.0, 1000.0)  # x0, z0, x1, z1: the rim, with room for the key below it

IRON, PANEL, FOOT, RIB, BAR = "#ead9ad", "#d9bf7c", "#c79f45", "#8f6a1d", "#7c5a14"
LINE = "#5c4a22"
STRING, WOOD, BEAM_LINE = "#1f4e9e", "#b98552", "#7a4a1c"
# Each family's colour, letter and what holds it, in plate.FAMILIES' order.
FAMILY = {
    plate.FRONT_EDGE: ("#c0392b", "F", "on the front edge: bolts into the pinblock"),
    plate.ON_STRUTS: ("#7d3c98", "N", "on the struts: nose bolts into the beams"),
    plate.ON_RIM: ("#1e7d4f", "R", "on the rim flange: plate bolts through their dowels into the inner rim"),
    plate.ON_WEB: ("#1a5fb4", "W", "on the web: slotted screws into the pinblock"),
}


class Sheet:
    """An SVG being drawn, in plan millimetres."""

    def __init__(self) -> None:
        x0, z0, x1, z1 = WINDOW
        size = {"width": f"{x1 - x0:g}mm", "height": f"{z1 - z0:g}mm"}
        self.root = ET.Element(f"{SVG_NS}svg", {"viewBox": f"{x0:g} {z0:g} {x1 - x0:g} {z1 - z0:g}", **size})
        self.add("rect", x=x0, y=z0, width=x1 - x0, height=z1 - z0, fill="white")

    def add(self, tag: str, text: object = None, **attrs: object) -> None:
        named = {k.replace("_", "-"): f"{v:.2f}" if isinstance(v, float) else v for k, v in attrs.items()}
        self.root.append(picture.element(tag, text, **named))

    def area(self, pts: Iterable[Point], fill: str, stroke: str = LINE, **more: object) -> None:
        self.add("polygon", points=joined(pts), fill=fill, stroke=stroke, **({"stroke_width": 1.6} | more))

    def clip(self, name: str, pts: Iterable[Point]) -> str:
        """An outline that an area's `clip_path` cuts it off at."""
        path = picture.element("clipPath", None, id=name)
        path.append(picture.element("polygon", None, points=joined(pts)))
        self.root.append(path)
        return f"url(#{name})"

    def line(self, pts: Iterable[Point], stroke: str, wide: float, **more: object) -> None:
        self.add("polyline", points=joined(pts), fill="none", stroke=stroke, stroke_width=wide, **more)

    def text(self, at: Point, text: str, size: float = 24.0, fill: str = "#222", **more: object) -> None:
        self.add("text", text, x=at[0], y=at[1], fill=fill, font_size=size, font_family="sans-serif", **more)


def joined(pts: Iterable[Point]) -> str:
    return " ".join(f"{x:.2f},{z:.2f}" for x, z in pts)


def draw() -> str:
    """The plan, as an SVG, at the parameters' defaults."""
    v = string_path.defaults()
    at = string_path.frame_at(v)
    s = Sheet()
    s.area(shell.outline(), "#f3f1ee", "#777", stroke_width=2.5)
    for ring in (shell.RIM, shell.RIM_TOTAL):
        s.line(shell.inset(ring), "#999", 1.5)
    casting(s, at)
    for beam in case.outlines():
        s.area(beam, WOOD, BEAM_LINE, stroke_width=3.0, stroke_dasharray="14 7", fill_opacity=0.45)
    middle_c(s, v, at)
    ironwork_above(s, at)
    bosses(s, at)
    key(s, at)
    ET.register_namespace("", SVG_NS[1:-1])
    return ET.tostring(s.root, encoding="unicode")


def casting(s: Sheet, at: plate.FrameAt) -> None:
    """The flat iron: the web with the pinblock's rear edge and bass end under it, the hitch plate, the rim flange's
    inner edge, the raised panel, and the openings."""
    s.area(plate.web(), IRON)
    s.line(plate.pinblock(at)[1:-1], LINE, 1.5, stroke_dasharray="10 7")
    flange = plate.FRONT + plate.FLANGE
    s.line(((flange, plate.SPAN[0]), (flange, plate.SPAN[1])), LINE, 1.5)
    whole = plate.hitch_plate(at)
    iron = s.clip("iron", whole)
    s.area(whole, IRON)
    s.area(plate.panel(at), PANEL, clip_path=iron)
    s.area([*plate.edge(), *plate.rim_line()[::-1]], IRON, stroke_width=1.2, clip_path=iron)
    s.area(whole, "none")
    for opening in plate.openings():
        s.area(opening, "white")


def ironwork_above(s: Sheet, at: plate.FrameAt) -> None:
    """The struts, each a rib on its foot, the treble side's wall, and the bar over them all."""

    def foot(strut: plate.Strut) -> None:
        end = max(plate.profile(strut, at).foot_end, strut.joints[-1] + 15.0)  # the bass ones run into the panel
        on = plate.cut_line(strut.line, plate.at_bar(strut), end)
        s.area(plate.ribbon(on, strut.section.foot), FOOT)

    def rib(strut: plate.Strut) -> None:
        line = plate.cut_line(strut.line, plate.FRONT, strut.line[-1][0])
        if not strut.swell:
            s.area(plate.ribbon(line, strut.section.rib), RIB)
            return
        x0, x1 = line[0][0], line[-1][0]
        xs = [x0 + (x1 - x0) * i / 100 for i in range(101)]
        along = [math.hypot(1.0, (strut.z(x + 1) - strut.z(x - 1)) / 2) * strut.rib(x) / 2 for x in xs]
        s.area([*((x, strut.z(x) - w) for x, w in zip(xs, along, strict=True)),
                *((x, strut.z(x) + w) for x, w in reversed([*zip(xs, along, strict=True)]))], RIB)  # fmt: skip

    for strut in reversed(plate.STRUTS):  # the crossing strut passes over the bass strut
        foot(strut)
        rib(strut)
    foot(plate.STRUTS[1])
    rib(plate.STRUTS[1])
    z, behind = plate.SPAN[1], plate.bar_x(plate.SPAN[1])
    s.area(((plate.FRONT, z - plate.SIDE_WIDE), (behind, z - plate.SIDE_WIDE), (behind, z), (plate.FRONT, z)), RIB)
    s.area(plate.side_wall(plate.SIDE_BEHIND, behind, plate.SIDE_TO), RIB)
    s.area(plate.ribbon(plate.BAR, plate.BAR_WIDE), BAR)


def middle_c(s: Sheet, v: dict[str, float], at: plate.FrameAt) -> None:
    """Middle C's three strings, tuning pins to hitch pins, and what they touch: the agraffe, the damper's head and the
    bridge across three notes."""
    x0, x1 = string_path.bridge_ends(v)
    z = 1.5 * NOTE_SHARE
    run = z / math.tan(math.radians(string_path.BRIDGE_ANGLE))
    s.area(((x0 + run, -z), (x1 + run, -z), (x1 - run, z), (x0 - run, z)), WOOD)
    s.area(disc(string_path.AGRAFFE_X, 0.0, agraffe.DIAMETER / 2), "#e0b23c")
    drawn = {p.id: p for p in section.PARTS}
    head = [x for shape in drawn["60"].shapes for x, _ in outlines(shape)[0]]
    front, rear = min(head), max(head)
    s.area(((front, -6.0), (rear, -6.0), (rear, 6.0), (front, 6.0)), "#444", "#222")
    for before, behind in zip(string_path.strings_3d(v), string_path.strings_behind(v), strict=True):
        s.line([(p[0], p[2]) for p in (*before, *behind)], STRING, 2.2)
    for x, pin_z in at.tuning_pins[middle_pin(at) : middle_pin(at) + 3]:
        s.area(disc(x, pin_z, string_path.TUNING_PIN / 2), "#555", "#222")
    for pin in string_path.hitch_pins(v):
        s.area(disc(pin.x, pin.z, 4.0), "#111", "none")


def middle_pin(at: plate.FrameAt) -> int:
    """Where middle C's three tuning pins start among the section's (its bass string's is the furthest forward of the
    three nearest middle C's plane)."""
    v = string_path.defaults()
    z = string_path.pin_z(0, v["frontLength"], v["wireDiameter"])
    return next(i for i, p in enumerate(at.tuning_pins) if abs(p[1] - z) < 1e-6)


def bosses(s: Sheet, at: plate.FrameAt) -> None:
    """Every boss: its pad and its hole to scale, with its family's letter and its number beside it."""
    count = dict.fromkeys(plate.FAMILIES, 0)
    for b in plate.bosses(at):
        colour, letter, _ = FAMILY[b.family]
        count[b.family] += 1
        s.area(disc(*b.at, b.pad / 2, 48), "white", colour, stroke_width=4.0)
        s.area(disc(*b.at, b.hole / 2, 32), "#111", "none")
        x, z = b.at
        s.text((x + b.pad / 2 + 5.0, z + 9.0), f"{letter}{count[b.family]}", 25.0, colour, font_weight="bold")


def key(s: Sheet, at: plate.FrameAt) -> None:
    """The title, the features' names, the bosses' key and a scale bar."""
    s.text((0.0, -752.0), f"The plate in the rim, from above: {plate.mass(at):.0f} kg of grey iron", 34.0,
           font_weight="bold")  # fmt: skip
    names: tuple[tuple[Point, str], ...] = (
        ((20.0, -10.0), "keyboard"), ((640.0, -20.0), "middle C's strings"), ((930.0, -545.0), "bass strut"),
        ((960.0, -330.0), "crossing strut"), ((890.0, -170.0), "middle strut"), ((640.0, 192.0), "first treble strut"),
        ((560.0, 545.0), "second treble strut"), ((1400.0, 75.0), "hitch plate"), ((2060.0, 10.0), "tail panel"),
        ((1890.0, -115.0), "for the bass bridge"), ((492.0, 330.0), "capo bar"), ((475.0, -190.0), "bar"),
        ((388.0, -36.0), "agraffe"), ((500.0, 40.0), "damper"), ((1225.0, 22.0), "hitch pins"),
        ((1000.0, -34.0), "bridge"),
    )  # fmt: skip
    for p, name in names:
        s.add("text", name, x=p[0], y=p[1], font_size=22.0, font_family="sans-serif", fill="#222", stroke="white",
              stroke_width=5.0, paint_order="stroke")  # fmt: skip
    x, z = 1180.0, 640.0
    every = plate.bosses(at)
    for family, (colour, letter, what) in FAMILY.items():
        mine = [b for b in every if b.family == family]
        s.area(disc(x, z - 8.0, 12.0, 32), "white", colour, stroke_width=4.0)
        s.text((x + 24.0, z), f"{letter}  {len(mine)} {what}, {mine[0].hole:g} mm holes in "
               f"{mine[0].pad:g} mm pads", 24.0)  # fmt: skip
        z += 40.0
    s.area(((x - 14.0, z - 18.0), (x + 14.0, z - 18.0), (x + 14.0, z + 2.0), (x - 14.0, z + 2.0)), WOOD, BEAM_LINE,
           stroke_width=2.0, stroke_dasharray="8 5", fill_opacity=0.45)  # fmt: skip
    s.text((x + 24.0, z), "the case's five beams and its corner brace, under the soundboard", 24.0)
    z += 40.0
    s.line(((x - 12.0, z - 8.0), (x + 12.0, z - 8.0)), LINE, 1.5, stroke_dasharray="8 5")
    s.text((x + 24.0, z), "the pinblock's rear edge and bass end, under the web", 24.0)
    s.line(((x, 940.0), (x + 500.0, 940.0)), "black", 6.0)
    s.text((x + 512.0, 948.0), "500 mm", 24.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="piano plan", description="The whole plate from above, lying in the rim.")
    parser.add_argument("--width", type=int, default=WIDTH, help="the PNG's width in pixels")
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "drawings" / "plate-plan.svg",
                        help="the SVG's path; the PNG is written beside it")  # fmt: skip
    args = parser.parse_args(argv)
    text = draw()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    args.out.with_suffix(".png").write_bytes(picture.png(text, args.width))
    print(f"SVG  {args.out}\nPNG  {args.out.with_suffix('.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
