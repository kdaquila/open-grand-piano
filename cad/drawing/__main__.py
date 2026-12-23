"""`uv run piano drawing`: a named cut through the CAD solids, as an SVG and a PNG beside it (draw.py, picture.py).

    python -m cad.drawing --cut "middle C" [--frame 63,strings] [--depth 25] [--width 1600] [--out drawing.svg]
    python -m cad.drawing --list

--out defaults to artifacts/drawings/<the cut's name>.svg (local, git-ignored)."""

import argparse
import sys
import time
from pathlib import Path

from cad.drawing import draw, picture
from cad.drawing.cuts import CUTS

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="piano drawing", description="A named 2D section cut from the CAD solids.")
    parser.add_argument("--cut", help="the cut's name (--list lists them)")
    parser.add_argument("--list", action="store_true", help="list the named cuts")
    parser.add_argument("--frame", help="draw round these parts or systems, by number or name, comma-separated "
                        "(default: every solid the cut meets)")  # fmt: skip
    parser.add_argument("--depth", type=float, default=draw.DEPTH, help="mm beyond the plane a solid is still drawn")
    parser.add_argument("--width", type=int, default=picture.WIDTH, help="the PNG's width in pixels")
    parser.add_argument("--out", type=Path, help="the SVG's path; the PNG is written beside it")
    args = parser.parse_args(argv)
    if args.list:
        for name, make in CUTS.items():
            print(f"{name}: {' '.join((make.__doc__ or '').split())}")
        return 0
    if not args.cut:
        parser.error(f"--cut is needed; the cuts: {', '.join(repr(n) for n in CUTS)}")
    start = time.perf_counter()
    frame = [t for t in args.frame.split(",") if t.strip()] if args.frame else None
    try:
        d = draw.draw(args.cut, frame, args.depth)
        text = picture.svg(d)
        image = picture.png(text, args.width)
    except (KeyError, ValueError) as e:
        print(f"piano drawing: {e.args[0] if e.args else e}", file=sys.stderr)
        return 1
    for note in d.notes:
        print(f"note: {note}")
    out = args.out or ROOT / "artifacts" / "drawings" / f"{d.cut.name.replace(' ', '-').lower()}.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    out.with_suffix(".png").write_bytes(image)
    cut = ", ".join(s.label for s in d.sections) or "nothing"
    lines = sum(len(s.edges) for s in d.strings)
    crossings = sum(len(s.crossings) for s in d.strings)
    beyond = ", ".join(d.beyond) or "nothing"
    print(f"{d.cut.name}, seen from {d.cut.seen}: cut {cut}; beyond, {beyond} ({len(d.visible)} visible edges, "
          f"{len(d.hidden)} hidden); strings: {lines} lines, {crossings} crossings")  # fmt: skip
    x0, y0, x1, y1 = d.window
    print(f"window {x0:.2f}..{x1:.2f} x {y0:.2f}..{y1:.2f} mm, drawn in {time.perf_counter() - start:.1f} s")
    why = f"; no current box stored for {d.unboxed} of the parts, so they were built for them" if d.unboxed else ""
    print(f"solids: {d.built} built, {d.skipped} skipped by their boxes{why}")
    print(f"  SVG  {out}\n  PNG  {out.with_suffix('.png')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
