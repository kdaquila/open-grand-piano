"""`uv run python -m strength.pinblock`: how the pinblock hands the strings' pull to the plate, as a frame (#466): what
the pinblock lip takes along its length, what each screw and bolt still carries, and how far the web is bent, with the
lip and without it. model/pinblock.py works the lip itself out by hand.

The plate is strength/plate_frame.py's. The block is a second net of its own under the web, pulled by the strings at the
pins, that meets the iron only where it touches or is fastened:

- it presses up on the web, and never pulls it down;
- its rear presses on the lip, and the wood rubs on the iron there, up to FRICTION of the push;
- each screw and bolt holds it up, and holds it sideways by a wood screw's own give.

The stresses are nominal: no hole, thread or round is in them, and they're peaks of a net, so they move a little with
its side. How stiff the wood and the fasteners are is an estimate throughout."""

import io
import math
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np

from model import pinblock, plate, string_path
from strength import plate_frame as pf
from strength.beams import Array, Frame, Shape, Solved, Solver, Stiff, stiff
from strength.lattice import Net, net

SIDE = 20.0  # mm: the nets' triangles. At 26 the web's greatest tension reads a fifth lower, at 14 about the same
WOOD = 7_000.0  # N/mm²: the block's plies together, along and across the strings (estimate: half the plies each way)
WOOD_ACROSS = 1_000.0  # and squeezed through its thickness (estimate, near a tenth of maple's along the grain)
SCREW_PULL, SCREW_SIDE = 15_000.0, 8_000.0  # N/mm: how stiffly a web screw holds in wood (estimates)
BOLT = 1.5, 1.6  # how much more so a front edge bolt does, each way (estimates)
LIP_PRESS, LIP_RUB = 1_500.0, 750.0  # N/mm for each mm along the lip: wood and lip together, and the wood's rubbing
PINS_X = 264.0, 292.0, 320.0  # x: the pins' rows, which share a note's pull between them
STEP = 18.0  # mm: how long the links that stand for a fastener are; only their stiffness counts
LOOSE = 1e-6  # what's left of a link that doesn't touch
TRIES = 16  # rounds of finding out what touches and what slides


@dataclass(frozen=True)
class Case:
    lip: bool = True
    friction: float = pinblock.FRICTION[0]
    side: float = SIDE


CASES = {
    "the lip": Case(),
    "the lip, slippery": Case(friction=0.0),
    "no lip": Case(lip=False),
}


@dataclass(frozen=True)
class Result:
    lip: tuple[tuple[float, float], ...]  # (z, the push on it, N for each mm)
    rub: float  # the friction that holds the rear up, N
    side: dict[str, float]  # each fastener's share of the pull, N
    out: dict[str, float]  # and what pulls it out, N
    web: tuple[float, float, float]  # the greatest tension under the web ahead of the lip (N/mm²), and its (x, z)
    settled: bool  # whether what touches and what slides came to rest

    @property
    def taken(self) -> float:
        """How much of the pull the lip takes, N."""
        if len(self.lip) < 2:
            return 0.0
        return sum(p for _, p in self.lip) * (self.lip[1][0] - self.lip[0][0])


def only(k: float, long: float) -> Stiff:
    """A link that is only as stiff as `k` (N/mm) along itself."""
    return Stiff(k * long, 1e-3, 1e-3, 1e-3)


def weaker(f: Frame, beam: int, share: float) -> None:
    i, j, s = f.beams[beam]
    f.beams[beam] = (i, j, replace(s, stretch=s.stretch * share))


@dataclass(frozen=True)
class Joined:
    """The frame with the block in it, and the links between them."""

    frame: Frame
    web: Net
    touching: list[int]
    out: dict[str, int]
    side: dict[str, int]
    lip: list[tuple[float, int, int]]  # z, the push's link, the rubbing's


def join(at: plate.FrameAt, case: Case) -> Joined:
    p = pf.build(at, replace(pf.BASELINE, side=case.side))
    f, web, (rear, bottom, top), (z0, z1) = p.frame, p.web, at.pinblock, plate.SPAN
    pulls = list(f.loads)
    f.loads.clear()
    middle = (top + bottom) / 2

    def wood(x: float, z: float) -> tuple[float, float] | None:
        inside = plate.FRONT + plate.FLANGE - 2.0 < x < rear + 4.0 and z0 < z < z1
        return (middle, top - bottom) if inside else None

    block = net(f, (plate.FRONT, 500.0, z0, z1), case.side, wood, WOOD, 0.3)
    where = {(round(x, 3), round(z, 3)): n for n, (x, z) in web.places.items()}
    each = case.side**2 * math.sqrt(3) / 2  # the area a joint stands for
    touching = [
        f.beam(n, w, only(WOOD_ACROSS * each / (top - middle), f.joints[w][1] - middle))
        for n, (x, z) in block.places.items()
        if (w := where.get((round(x, 3), round(z, 3)))) is not None
    ]
    out: dict[str, int] = {}
    side: dict[str, int] = {}
    for b in plate.bosses(at):
        if b.into != "71":
            continue
        x, z = b.at
        pull, across = BOLT if b.family == plate.FRONT_EDGE else (1.0, 1.0)
        head, thread = f.joint((x, top + 3.0, z)), f.joint((x, top + 3.0 - STEP, z))
        f.tie(head, web.on(x, z))
        f.tie(thread, block.on(x, z))
        out[b.name] = f.beam(thread, head, only(SCREW_PULL * pull, STEP))
        for dx, dz in ((STEP, 0.0), (0.0, STEP)):
            a, c = f.joint((x + dx, top, z + dz)), f.joint((x, top, z))
            f.tie(a, web.on(x, z))
            f.tie(c, block.on(x, z))
            link = f.beam(c, a, only(SCREW_SIDE * across, STEP))
            side.setdefault(b.name, link)
    lip = _lip(at, f, web, block, case) if case.lip else []
    # The strings now pull the block, a third at each row, not the web; what they do at their other end stays.
    for k, (to, pin, force) in enumerate(pulls):
        if k % 2:
            f.load(to, pin, force)
            continue
        for x in PINS_X:
            y = pin[1] + force[1] / force[0] * (x - pin[0])
            f.load(block.on(x, pin[2]), (x, y, pin[2]), (force[0] / 3, force[1] / 3, force[2] / 3))
    return Joined(f, web, touching, out, side, lip)


def _lip(at: plate.FrameAt, f: Frame, web: Net, block: Net, case: Case) -> list[tuple[float, int, int]]:
    """The lip under the web: a beam across it, which the block's rear presses on and rubs."""
    (x, top), (_, tip), _, _ = plate.block_lip(at)
    lo, hi = pinblock.bearing(at)
    y, thick, foot = (lo + hi) / 2, sum(plate.BLOCK_LIP) / 2, x + case.side / 4
    shape = Shape(((thick, tip, top),))
    zs = np.arange(plate.BLOCK_LIP_Z[0], plate.BLOCK_LIP_Z[1], case.side)
    along = [f.joint((x + thick / 2, shape.middle, z)) for z in zs]
    for j, z in zip(along, zs, strict=True):
        f.tie(j, web.on(foot, z))
    for a, b in pairwise(along):
        f.beam(a, b, stiff(shape, plate.E_IRON, plate.E_IRON / 2 / (1 + pf.POISSON)))
    out: list[tuple[float, int, int]] = []
    for z in zs:
        wood, iron = f.joint((x, y, z)), f.joint((x + thick, y, z))
        low, high = f.joint((x, y, z)), f.joint((x, y + 12.0, z))
        for j, n in ((wood, block), (low, block), (iron, web), (high, web)):
            f.tie(j, n.at(x if n is block else foot, z))
        rub = LIP_RUB if case.friction else 1e-4
        push = f.beam(wood, iron, only(LIP_PRESS * case.side, thick))
        out.append((float(z), push, f.beam(low, high, only(rub * case.side, 12.0))))
    return out


def settle(j: Joined, friction: float) -> tuple[Solved, bool]:
    """The frame solved with every link that would pull let go, one let go put back if it would press again, and every
    one that rubs too hard let slide."""
    f, free = j.frame, set[int]()
    share = dict.fromkeys((rub for _, _, rub in j.lip), 1.0)
    presses = [*j.touching, *(push for _, push, _ in j.lip)]
    solved = Solver(f).solve(bows=False)
    for _ in range(TRIES):
        push = solved.push
        gone = {b for b in presses if b not in free and push[b] < 0}
        back = {b for b in free if push[b] / LOOSE > 1.0}  # N, were it whole: what is left of it is squeezed
        for b in gone:
            weaker(f, b, LOOSE)
        for b in back:
            weaker(f, b, 1 / LOOSE)
        free = (free | gone) - back
        slid = False
        for _, press, rub in j.lip:
            most, got = friction * max(float(push[press]), 0.0), abs(float(push[rub]))
            over = got > most * 1.05 and got > 1.0
            under = share[rub] < 1.0 and got < most * 0.95 and most > 1.0
            if over or under:
                to = min(1.0, max(share[rub] * most / max(got, 1e-9), 1e-4))
                slid = slid or abs(to - share[rub]) > 1e-9
                weaker(f, rub, to / share[rub])
                share[rub] = to
        if not gone and not back and not slid:
            return solved, True
        solved = Solver(f).solve(bows=False)
    return solved, False


def web_tension(web: Net, joints: Array, shifts: Array, keep: Callable[[float, float], bool]) -> Array:
    """The greatest tension in the web's underside, a triangle at a time: rows of (N/mm², x, z). A triangle that spans
    a step in the web's height isn't flat iron, so it's left out."""
    e, nu, rows = plate.E_IRON, pf.POISSON, []
    plane = e / (1 - nu**2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    for t, xz in zip(web.triangles, web.corners, strict=True):
        x, z = xz.mean(0)
        if not keep(x, z) or np.ptp(joints[t, 1]) > 0.1:
            continue
        slope = np.linalg.inv(np.c_[np.ones(3), xz])[1:]  # a corner value's slopes, along x and z
        ux, uz, tx, tz = (slope @ shifts[t, k] for k in (0, 2, 3, 5))
        flat = np.array([ux[0], uz[1], ux[1] + uz[0]])
        bent = np.array([tz[0], -tx[1], tz[1] - tx[0]])
        sx, sz, shear = plane @ (flat + plate.WEB / 2 * bent)
        rows.append((float((sx + sz) / 2 + math.hypot((sx - sz) / 2, shear)), float(x), float(z)))
    return np.array(rows)


def study(case: Case) -> Result:
    at = string_path.frame_at(string_path.defaults())
    j = join(at, case)
    solved, settled = settle(j, case.friction)
    push, rear, (z0, z1) = solved.push, at.pinblock[0], plate.BLOCK_LIP_Z

    def ahead(x: float, z: float) -> bool:
        return x < rear + plate.BLOCK_LIP[0] and z0 < z < z1

    rows = web_tension(j.web, np.array(j.frame.joints), solved.shifts, ahead)
    worst = rows[int(np.argmax(rows[:, 0]))]
    return Result(
        tuple((z, float(push[b]) / case.side) for z, b, _ in j.lip),
        sum(abs(float(push[b])) for _, _, b in j.lip),
        {n: float(push[b]) for n, b in j.side.items()},
        {n: -float(push[b]) for n, b in j.out.items()},
        (float(worst[0]), float(worst[1]), float(worst[2])),
        settled,
    )


def table(found: dict[str, Result]) -> list[str]:
    """The cases side by side, in Markdown."""
    heads = ["Case", "The lip takes (kN)", "at the most (N/mm)", "Friction holds up (kN)",
             "A web screw, sideways (kN)", "pulled out (kN)", "A front bolt, sideways (kN)", "pulled out (kN)",
             "Highest tension under the web (MPa)", "at x, z (mm)"]  # fmt: skip
    out = ["| " + " | ".join(heads) + " |", "|---" * len(heads) + "|"]
    for name, r in found.items():
        cells = [name + ("" if r.settled else " (unsettled)"), f"{r.taken / 1000:.0f}",
                 f"{max((p for _, p in r.lip), default=0.0):.0f}", f"{r.rub / 1000:.0f}"]  # fmt: skip
        for family in ("web", "front edge"):
            for what in (r.side, r.out):
                cells.append(f"{max(v for n, v in what.items() if n.startswith(family)) / 1000:.1f}")
        cells += [f"{r.web[0]:.0f}", f"{r.web[1]:.0f}, {r.web[2]:.0f}"]
        out.append("| " + " | ".join(cells) + " |")
    return out


def main() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    with ProcessPoolExecutor(2) as each:
        found = dict(zip(CASES, each.map(study, CASES.values()), strict=True))
    print("\n".join(table(found)))


if __name__ == "__main__":
    main()
