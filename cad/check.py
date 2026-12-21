"""The CAD parts' checks, run by `uv run piano check` (as `python -m cad.check`): every part, the test-only ones
too, builds as many solids as it says, each valid, closed, every face named, listed bass first, and each copy
the same shape as the others of its shape; and each part's solids measure their design, at the defaults and
at the ends of every parameter that changes them. Their exported
files aren't committed, so they aren't checked here; cad/artifacts.py re-exports them when stale."""

import sys
import time
from collections import defaultdict

from build123d import Solid
from OCP.BRep import BRep_Tool

from cad import agraffe, artifacts
from cad.solids import Body, faces_of, unplaced
from model import string_path
from model.joins import CONTACT_DEPTH

EXACT = 1e-6  # mm, or radians: an exact feature against its design value
ROUND = 1e-4  # mm: a fillet's radius (OpenCascade's rolling ball is a B-spline, within about 5e-6 of it)
TOUCH = 0.01  # mm: a wire this close to its bore bears on it (design)
MIN_WALL = 1.0  # mm: the outer holes' walls to the body's side, at the least (design)
SAME = 1e-6  # mm, and mm³ per mm³ of volume: copies of one shape put back where it was built agree this closely


def closed_problems(body: Solid, where: str) -> list[str]:
    """One valid solid, one closed shell, a positive volume."""
    found = []
    if not body.is_valid:
        found.append(f"{where}: not a valid solid")
    if len(body.solids()) != 1 or len(body.shells()) != 1 or not BRep_Tool.IsClosed_s(body.shells()[0].wrapped):
        found.append(f"{where}: not one closed solid")
    if body.volume <= 0:
        found.append(f"{where}: its volume is {body.volume:g} mm³")
    return found


def solids_problems(label: str, want: int, bodies: list[tuple[str, Body]]) -> list[str]:
    """A part's solids, as built: `want` of them, each closed with every face named, bass first (the lowest
    across, then the nearest the front, by their bounding boxes' middles), and the copies of each shape the same
    shape: equal volumes, equal bounding boxes and the same faces, in the same order, once put back where the
    shape was built (so they carry its feature names)."""
    if len(bodies) != want:
        return [f"part {label}: {len(bodies)} solids, not {want}"]
    found = []
    for name, body in bodies:
        found += closed_problems(body.solid, f"part {label}, solid {name}")
        n = len(faces_of(body.solid))
        if len(body.faces) != n or not all(body.faces):
            found.append(f"part {label}, solid {name}: {n} faces, {len([f for f in body.faces if f])} named")
    middles = [b.solid.bounding_box().center() for _, b in bodies]
    order = [(round(c.Z, 6), round(c.X, 6)) for c in middles]
    if order != sorted(order):
        found.append(f"part {label}: its solids aren't listed bass first: {[n for n, _ in bodies]}")
    shapes: dict[str, list[tuple[str, Body]]] = defaultdict(list)
    for name, body in bodies:
        if body.copy is not None:
            shapes[body.copy.shape].append((name, body))
    for shape, group in shapes.items():
        (first, base), rest = group[0], group[1:]
        home = unplaced(base)
        box, centres = home.bounding_box(), [f.center() for f in faces_of(home)]
        for name, body in rest:
            where = f"part {label}, solid {name} (a copy of {shape}, as {first} is)"
            back = unplaced(body)
            if abs(back.volume - home.volume) > SAME * max(home.volume, 1.0):
                found.append(f"{where}: its volume is {back.volume:.9g} mm³, not {home.volume:.9g}")
            b = back.bounding_box()
            if max((b.min - box.min).length, (b.max - box.max).length) > SAME:
                found.append(f"{where}: its bounding box, put back, isn't the shape's")
            got = [f.center() for f in faces_of(back)]
            if (
                body.faces != base.faces
                or len(got) != len(centres)
                or any((g - c).length > SAME for g, c in zip(got, centres, strict=False))
            ):
                found.append(f"{where}: its faces, put back, aren't the shape's, in order")
    return found


def part_problems(part: artifacts.Part) -> list[str]:
    """A part's solids at the defaults, as solids_problems checks them."""
    try:
        built = part.build()
    except ValueError as e:
        return [f"part {part.label}: {e}"]
    return solids_problems(part.label, part.solids, list(zip(part.labels(), built, strict=False)))


def agraffe_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 63's solid at parameters v: valid, one closed solid, its features as designed."""
    where = f"part 63 (Agraffe), its solid{at}"
    i = agraffe.inputs(v)
    try:
        body = agraffe.solid(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = closed_problems(body, where)
    try:
        m = agraffe.measure(body, i, agraffe.wires(v), string_path.geometry(v).r)
    except ValueError as e:
        return [*found, f"{where}: {e}"]

    def exact(what: str, got: float, want: float, tol: float = EXACT) -> None:
        if abs(got - want) > tol:
            found.append(f"{where}: {what} measures {got:.9g}, not {want:.9g}")

    for d in m.spacing:
        exact("the holes' spacing", d, string_path.AGRAFFE_SPACING)
    for k, (_, plan) in enumerate(i.holes):
        exact(f"hole {k}'s axis in the section (radians)", m.slope[k], i.slope)
        exact(f"hole {k}'s axis in plan (radians)", m.plan[k], plan)
        exact(f"hole {k}'s bore", m.bore[k], i.hole)
        if not -CONTACT_DEPTH <= m.bearing[k] <= TOUCH:
            found.append(f"{where}: wire {k} stands {m.bearing[k]:.4f} mm from its bore")
    for got in m.edges:
        exact("a bearing round's radius", got, i.form.bearing)
    for got in m.rims:
        exact("a rim round's radius", got, i.form.rim, ROUND)
    exact("the body's diameter", m.diameter, i.diameter)
    exact("the flats apart", m.thickness, i.thickness)
    exact("the top's crown above the floors", m.crest, i.head_high)
    if min(m.walls) < MIN_WALL:
        found.append(f"{where}: an outer hole's wall is {min(m.walls):.3f} mm, under {MIN_WALL:g}")
    return found


def settings() -> list[tuple[str, dict[str, float]]]:
    """The defaults, then each parameter's ends that change the agraffe's inputs (once each)."""
    d = string_path.defaults()
    out = [("", d)]
    seen = {agraffe.inputs(d)}
    for prm in string_path.PARAMS:
        for val in (prm.lo, prm.hi):
            v = d | {prm.key: val}
            try:
                i = agraffe.inputs(v)
            except ValueError:
                continue  # the string path itself fails there; model/validate.py says so
            if i not in seen:
                seen.add(i)
                out.append((f" (with {prm.key}={val:g})", v))
    return out


def problems() -> list[str]:
    found = []
    for part in [*artifacts.PARTS, *artifacts.TEST_PARTS]:
        found += part_problems(part)
    for at, v in settings():
        found += agraffe_problems(v, at)
    return found


def main() -> None:
    start = time.perf_counter()
    found = problems()
    for p in found:
        print(p)
    n = len(settings())
    parts = [*artifacts.PARTS, *artifacts.TEST_PARTS]
    counted = ", ".join(f"{p.number} ({p.solids})" for p in parts)
    print(f"CAD: parts {counted} built, their solids counted and checked; {n} settings of part 63 measured; "
          f"in {time.perf_counter() - start:.1f} s")  # fmt: skip
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
