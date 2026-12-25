"""What the piano measures, at rest or in a pose: `uv run piano report [--set key=value ...]`, each key a pose
parameter (poses.POSE_PARAMS: the key's and the pedals' depths, the lid's stand).

The anchors' heights above the floor, the string path's derived values, the action's regulation, the
dampers', pedals' and lid's figures, and the piano's overall size, each as a [label, value, unit] row;
and how many parts are cited and designed.
"""

import io
import sys

from model import (
    action,
    case,
    damper,
    lid,
    pedals,
    pinblock,
    poses,
    prop,
    section,
    shift,
    sostenuto,
    string_path,
    wire_path,
)
from model.section import ANCHORS, IN_CAD
from model.shapes import Rod, outlines


def drawn_height(key: str) -> float:
    """An anchor's height above the floor in the drawing (the floor's is 0)."""
    if key == "floor":
        return 0.0
    a = next(a for a in ANCHORS if a.key == key)
    return a.drawn + drawn_height(a.parent)


def rows(values: dict[str, float]) -> list[list[object]]:
    """The measured figures at the values (by key; any missing are the nominal piano's, at rest)."""
    values = {a.key: a.value for a in ANCHORS} | string_path.defaults() | values
    moved = section.anchor_offsets(values)
    ps = section.parts(values)
    out: list[list[object]] = []
    for a in ANCHORS:
        out.append([f"{a.label}, above the floor", drawn_height(a.key) + moved[a.key], "mm"])
    out.extend(string_path.measured(values))
    if wrong := wire_path.pinblock_problems(values):
        raise ValueError("; ".join(wrong))
    out.extend(wire_path.tuning_pin_rows(values))
    out.extend(pinblock.rows(string_path.frame_at(values)))
    rig = action.rig_of(values, moved["plate"] - moved["keyboard"])
    out.extend(action.report(rig))
    out.extend(action.stack_report(rig, drawn_height("keyBed") + moved["keyBed"] - moved["keyboard"]))
    out.extend(damper.report(rig))
    out.extend(pedals.report(rig))
    out.extend(sostenuto.report(rig))
    out.extend(shift.report(rig, section.posed_rig(values)[1].frame_up))
    out.extend(case.report(section.board_offset(moved)))
    out.extend(lid.report())
    out.extend(prop.report(moved))
    xs: list[float] = []
    ys: list[float] = []
    for part in ps:
        if part.id in IN_CAD:
            continue
        for shape in part.shapes:
            if isinstance(shape, Rod):
                continue  # inside the case: never the piano's extent
            for loop in outlines(shape):
                xs.extend(x for x, _ in loop)
                ys.extend(y + moved[part.anchor] for _, y in loop)
    out.append(["Middle C's section, front to back (the closed lid's length is above)", max(xs) - min(xs), "mm"])
    out.append(["Height, floor to the highest point (the lid hinge)", max(ys), "mm"])
    return out


def text(values: dict[str, float]) -> str:
    """The figures as lines of text, and the parts' sources."""
    cited, designed, estimated = section.counts(section.parts(values))
    lines = [f"{label}: {value:.2f} {unit}" if isinstance(value, float) else f"{label}: {value} {unit}"
             for label, value, unit in rows(values)]  # fmt: skip
    lines.append(f"Parts: {cited + designed + estimated}, {cited} with a cited source, {designed} designed")
    return "\n".join(lines)


def parse(args: list[str]) -> dict[str, float]:
    """--set key=value options as values; fails on anything else, or a key that isn't a pose parameter: the piano's
    dimensions have one value each."""
    known = {p.key for p in poses.POSE_PARAMS}
    values: dict[str, float] = {}
    it = iter(args)
    for arg in it:
        if arg != "--set":
            raise ValueError(f"unknown option {arg!r}: report takes --set key=value")
        key, _, value = next(it, "").partition("=")
        if key not in known:
            raise ValueError(f"no pose parameter {key!r}; the pose parameters: {', '.join(sorted(known))}")
        values[key] = float(value)
    return values


def main() -> None:
    try:
        values = parse(sys.argv[1:])
    except ValueError as e:
        print(f"report: {e}", file=sys.stderr)
        sys.exit(1)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # the degree signs, on any console
    print(text(values))


if __name__ == "__main__":
    main()
