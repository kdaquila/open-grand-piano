"""`uv run piano struts`: what each of the plate's struts carries under the strings' pull (strength/plate_frame.py),
with how far the answers move when what's assumed is changed, and a picture of it."""

import argparse
import io
import os
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from pathlib import Path

import numpy as np

from model import plate, string_path
from model.shapes import Point
from strength import plate_frame as pf
from strength.beams import Array

ROOT = Path(__file__).resolve().parent.parent
NAMES = [s.name for s in plate.STRUTS]
MEMBERS = [*NAMES, "treble wall"]


def at_nominal() -> plate.FrameAt:
    return string_path.frame_at(string_path.defaults())


def summary(how: pf.Assumed) -> tuple[dict[str, tuple[float, float]], float]:
    """Each strut's greatest compression (N) and tension (N/mm²), and the frame's lowest buckling load (times the
    pull)."""
    r = pf.study(at_nominal(), how)
    return {n: (r.members[n].push, r.members[n].tension) for n in NAMES}, r.buckles


def table(r: pf.Result) -> list[str]:
    """The struts' table in Markdown, beside the hand check's figures (plate.buckling)."""
    heads = ["Member", "Compression, greatest (least) (kN)", "Highest tension (MPa)", "at x (mm)",
             "Highest compression (MPa)", "Its own push buckles it at (times)", "Hand check: sized for (kN)",
             "nearest strings' load (kN)", "margin at the load it's sized for",
             "margin at the frame's load"]  # fmt: skip
    out = ["| " + " | ".join(heads) + " |", "|---" * len(heads) + "|"]
    hand = {b.strut.name: b for b in plate.buckling(at_nominal())}
    for n in MEMBERS:
        m, h = r.members[n], hand.get(n)
        cells = [n, f"{m.push / 1000:.0f} ({m.push_least / 1000:.0f})", f"{m.tension:.0f}", f"{m.tension_at:.0f}",
                 f"{m.compression:.0f}", f"{m.buckles:.1f}"]  # fmt: skip
        if h:
            cells += [f"{h.strut.load / 1000:.0f}", f"{h.share / 1000:.0f}", f"{h.margin:.2f}",
                      f"{h.margin * h.strut.load / m.push:.1f}"]  # fmt: skip
        out.append("| " + " | ".join([*cells, *["-"] * (len(heads) - len(cells))]) + " |")
    return out


def moves(found: dict[str, tuple[dict[str, tuple[float, float]], float]]) -> list[str]:
    """How the struts' compression and highest tension move with each assumption, in Markdown."""
    out = ["| Changed | " + " | ".join(f"{n} (kN, MPa)" for n in NAMES) + " | The frame buckles at (times) |",
           "|---" * (len(NAMES) + 2) + "|"]  # fmt: skip
    for what, (each, load) in found.items():
        cells = [f"{each[n][0] / 1000:.0f}, {each[n][1]:.0f}" for n in NAMES]
        out.append(f"| {what} | " + " | ".join(cells) + f" | {load:.1f} |")
    return out


def draw(r: pf.Result) -> str:
    """The frame from above as an SVG: each member as wide as its load, with its load and highest tension."""
    at = at_nominal()
    x0, x1, z0, z1 = 190.0, 2760.0, plate.SPAN[0] - 150.0, plate.SPAN[1] + 190.0
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {z0} {x1 - x0} {z1 - z0}" width="{x1 - x0}mm" '
           f'height="{z1 - z0}mm" font-family="sans-serif" font-size="34">',
           f'<rect x="{x0}" y="{z0}" width="{x1 - x0}" height="{z1 - z0}" fill="white"/>']  # fmt: skip

    def loop(points: Sequence[Point]) -> str:
        return "M" + " L".join(f"{x:.1f},{z:.1f}" for x, z in points) + " Z"

    iron = " ".join(loop(p) for p in (plate.web(), plate.hitch_plate(at), *plate.openings()))
    out.append(f'<path d="{iron}" fill="#e4e4e0" fill-rule="evenodd" stroke="#b0b0aa" stroke-width="2"/>')
    for p in pf.pulls(at)[::4]:
        out.append(f'<line x1="{p.front[0]:.1f}" y1="{p.front[2]:.1f}" x2="{p.back[0]:.1f}" y2="{p.back[2]:.1f}" '
                   'stroke="#b9803a" stroke-width="1.5"/>')  # fmt: skip
    joints, push = r.frame.frame.joints, r.solved.push
    labels = []
    for name in ("bar", *MEMBERS):
        m = r.frame.members[name]
        for q in range(len(m.beams)) if name == "bar" else pf.free(r.frame, name):
            (xa, _, za), (xb, _, zb) = joints[m.joints[q]], joints[m.joints[q + 1]]
            wide = 6.0 if name == "bar" else max(4.0, push[m.beams[q]] / 1000)
            ink = "#77777a" if name == "bar" else "#2b5c8a"
            out.append(f'<line x1="{xa:.1f}" y1="{za:.1f}" x2="{xb:.1f}" y2="{zb:.1f}" stroke="{ink}" '
                       f'stroke-width="{wide:.1f}" stroke-linecap="round"/>')  # fmt: skip
    where = {"bass strut": (1150.0, -640.0), "crossing strut": (820.0, -375.0), "middle strut": (960.0, -120.0),
             "first treble strut": (930.0, 290.0), "second treble strut": (850.0, 600.0),
             "treble wall": (850.0, 850.0)}  # fmt: skip
    for name in MEMBERS:
        c = r.members[name]
        x, z = where[name]
        labels.append(f'<text x="{x}" y="{z}" fill="#1d1d1f" stroke="white" stroke-width="8" paint-order="stroke">'
                      f'<tspan font-weight="bold">{name}</tspan>: {load(c)} kN, tension up to '
                      f'{c.tension:.0f} MPa</text>')  # fmt: skip
        labels.append(f'<circle cx="{c.tension_at:.1f}" cy="{_z(r, name, c.tension_at):.1f}" r="13" fill="white" '
                      'stroke="#b3261e" stroke-width="6"/>')  # fmt: skip
    out += labels
    foot = ("The keyboard is at the left, the bass at the top. Blue: a strut, as wide as the push it carries. Brown: "
            "every fourth note's strings.", "Red ring: where its tension is highest. Grey: the iron, and the bar "
            "across. The strings' spread is an estimate until every note is laid out (#65).")  # fmt: skip
    for i, text in enumerate(foot):
        out.append(f'<text x="{x0 + 25}" y="{z1 - 75 + 42 * i}" font-size="28" fill="#444">{text}</text>')
    return "\n".join([*out, "</svg>"])


def load(c: pf.Carried) -> str:
    """A member's compression in kN; from the least to the greatest where they differ."""
    lo, hi = round(c.push_least / 1000), round(c.push / 1000)
    return f"{hi}" if hi - lo < 2 else f"{lo} to {hi}"


def _z(r: pf.Result, name: str, x: float) -> float:
    return min((r.frame.frame.joints[q] for q in r.frame.members[name].joints), key=lambda p: abs(p[0] - x))[2]


def main() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # a Windows console's own may not have a degree sign
    parser = argparse.ArgumentParser(prog="piano struts", description="The plate's struts as a frame (#452).")
    parser.add_argument("--quick", action="store_true", help="leave out the changed assumptions")
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "drawings" / "plate-struts.svg",
                        help="the picture's path; a PNG is written beside it")  # fmt: skip
    args = parser.parse_args()
    r = pf.study(at_nominal())
    print("\n".join(table(r)))
    pull: Array = sum((np.array(p.force) for p in pf.pulls(at_nominal())), np.array(0.0))
    print(f"\nThe strings pull {pull / 1000:.0f} kN. Across x = 550 the iron pushes back "
          f"{pf.across(r, 550.0)[0] / 1000:.1f} kN along the piano, the strings pulling "
          f"{pf.strings_across(at_nominal())[0] / 1000:.1f}.")  # fmt: skip
    x, _, z = r.buckles_at
    print(f"The whole frame buckles first at {r.buckles:.1f} times the pull, moving most at x = {x:.0f}, z = {z:.0f}.")
    breaks = pf.breaks_at(r)
    when = f"at {breaks:.2f} times the strings' pull" if np.isfinite(breaks) else "at no pull short of buckling"
    print(f"The first strut's tension reaches {pf.BREAKS:.0f} MPa, where class 30 iron breaks, {when}.")
    print(
        f"Published working limits for cast iron of no stated class, in tension: {pf.TENSION_STRICT} MPa (New York "
        f"1938) and {pf.TENSION_BRIDGES:.0f} (UK bridges); in compression {pf.COMPRESSION:.0f} (the same)."
    )
    if not args.quick:
        with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as each:
            found = dict(zip(pf.VARIANTS, each.map(summary, pf.VARIANTS.values()), strict=True))
        print("\n" + "\n".join(moves(found)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = draw(r)
    from cad.drawing import picture  # here, not above: slow to load, and the worker processes don't need it

    args.out.write_text(text, encoding="utf-8")
    args.out.with_suffix(".png").write_bytes(picture.png(text))
    print(f"\nWrote {args.out} and its PNG.")


if __name__ == "__main__":
    import_module("strength.report").main()  # by its own name, so the worker processes can find summary
