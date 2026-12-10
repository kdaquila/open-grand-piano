"""Checks the model's data without Blender: `python -m model.validate` (part of `uv run piano check`).

Every part has a unique id and a name, belongs to a known system, hangs from a known anchor, has
shapes in known materials whose outlines are real (at least three points, some area), and says
where its dimensions come from; and the glossary's parts tables list exactly the parts, with
their names. Exits 1 and lists the problems if there are any.
"""

import sys
from pathlib import Path

from model.materials import MATERIALS
from model.section import ANCHORS, PARTS, SYSTEMS, anchor_offsets
from model.shapes import Line, loop_area, outlines

# Each outline of a part sits a little nearer the viewer than the last (blender/kit.py: LAYER, SHAPE_LAYER):
# more than this many would reach the next part's depth.
MAX_OUTLINES = 9


def problems() -> list[str]:
    found: list[str] = []
    systems = {key for key, _ in SYSTEMS}
    anchors = {"floor"} | {a.key for a in ANCHORS}
    seen: set[str] = set()
    for p in PARTS:
        where = f"part {p.id} ({p.name})"
        if p.id in seen:
            found.append(f"{where}: the id is used twice")
        seen.add(p.id)
        if not p.name.strip() or not p.desc.strip():
            found.append(f"{where}: no name or description")
        if p.system not in systems:
            found.append(f"{where}: no system {p.system!r}")
        if p.anchor not in anchors:
            found.append(f"{where}: no anchor {p.anchor!r}")
        if not p.src.strip():
            found.append(f"{where}: no source (write 'estimate' if it has none)")
        if not p.shapes:
            found.append(f"{where}: no shapes")
        if sum(len(outlines(s)) for s in p.shapes) > MAX_OUTLINES:
            found.append(f"{where}: more than {MAX_OUTLINES} outlines (split it, or space the parts further apart)")
        for i, s in enumerate(p.shapes):
            if s.m not in MATERIALS:
                found.append(f"{where}, shape {i + 1}: no material {s.m!r}")
            loops = outlines(s)
            if not loops:
                found.append(f"{where}, shape {i + 1}: no outline")
            for loop in loops:
                if len(loop) < 3 or abs(loop_area(loop)) < 1e-3:
                    found.append(f"{where}, shape {i + 1}: an outline with no area")
            if isinstance(s, Line) and s.w <= 0:
                found.append(f"{where}, shape {i + 1}: a line with no width")
    for a in ANCHORS:
        if a.parent not in anchors or a.parent == a.key:
            found.append(f"anchor {a.key}: no parent {a.parent!r}")
        if not a.lo <= a.drawn <= a.hi:
            found.append(f"anchor {a.key}: its drawn height {a.drawn} is outside its range {a.lo}-{a.hi}")
    drawn = anchor_offsets({a.key: a.drawn for a in ANCHORS})
    if any(abs(v) > 1e-9 for v in drawn.values()):
        found.append(f"the anchors at their drawn heights move parts: {drawn}")
    return found


GLOSSARY = Path(__file__).resolve().parents[1] / "docs" / "glossary.md"


def glossary_problems() -> list[str]:
    """The differences between the glossary's parts tables and the parts: (id, name, also called)."""
    text = GLOSSARY.read_text(encoding="utf-8")
    _, _, parts_section = text.partition("\n## Parts\n")
    listed: set[tuple[str, str, str]] = set()
    for line in parts_section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("| ") and len(cells) == 3 and cells[0] not in ("No.", "---"):
            listed.add((cells[0], cells[1], cells[2]))
    data = {(p.id, p.name, p.aka) for p in PARTS}
    missing = [f"the glossary lacks part {i} ({n}, also called {a!r})" for i, n, a in sorted(data - listed)]
    extra = [
        f"the glossary lists part {i} ({n}, also called {a!r}), not in the data" for i, n, a in sorted(listed - data)
    ]
    return missing + extra


def main() -> None:
    found = problems() + glossary_problems()
    for line in found:
        print(line)
    print(f"Model data: {len(PARTS)} parts, " + (f"{len(found)} problems" if found else "no problems"))
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
