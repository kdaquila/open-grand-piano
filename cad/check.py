"""The CAD parts' checks, run by `uv run piano check` (as `python -m cad.check`): each solid is valid, closed
and measures its design, at the defaults and at the ends of every parameter that changes it. Their exported
files aren't committed, so they aren't checked here; cad/artifacts.py re-exports them when stale."""

import sys
import time

from OCP.BRep import BRep_Tool

from cad import agraffe
from model import string_path
from model.joins import CONTACT_DEPTH

EXACT = 1e-6  # mm, or radians: an exact feature against its design value
ROUND = 1e-4  # mm: a fillet's radius (OpenCascade's rolling ball is a B-spline, within about 5e-6 of it)
TOUCH = 0.01  # mm: a wire this close to its bore bears on it (as model/validate.py's)
MIN_WALL = 1.0  # mm: the outer holes' walls to the body's side, at the least (as model/validate.py's)


def agraffe_problems(v: dict[str, float], at: str) -> list[str]:
    """Part 63's solid at parameters v: valid, one closed solid, its features as designed."""
    where = f"part 63 (Agraffe), its solid{at}"
    i = agraffe.inputs(v)
    try:
        body = agraffe.solid(i)
    except ValueError as e:
        return [f"{where}: {e}"]
    found = []
    if not body.is_valid:
        found.append(f"{where}: not a valid solid")
    if len(body.solids()) != 1 or len(body.shells()) != 1 or not BRep_Tool.IsClosed_s(body.shells()[0].wrapped):
        found.append(f"{where}: not one closed solid")
    if body.volume <= 0:
        found.append(f"{where}: its volume is {body.volume:g} mm³")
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
    for at, v in settings():
        found += agraffe_problems(v, at)
    return found


def main() -> None:
    start = time.perf_counter()
    found = problems()
    for p in found:
        print(p)
    n = len(settings())
    print(f"CAD: {n} settings of part 63 built and measured in {time.perf_counter() - start:.1f} s")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
