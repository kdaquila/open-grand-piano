"""Where a solid's faces and edges nearly coincide, over the whole of it: a face so thin it has no width to speak of, an
edge too short to be meant, and two edges that run along together a hair apart (or meet in a needle point). Each is the
mark of two surfaces that were meant to be one, or of a cut that just grazes another; a round won't take there.

    uv run python -m cad.slivers

runs it on the plate's sharp casting, drilled."""

import math
from collections import defaultdict
from dataclasses import dataclass

from build123d import Edge, Solid

THIN = 1.0  # mm: a face whose mean width is under this
SHORT = 0.6  # mm: an edge under this
CLOSE, ALONG = 0.8, 5.0  # mm: two edges nearer than the one for longer than the other
STEP = 1.0  # mm between the places tried along an edge

type XYZ = tuple[float, float, float]


@dataclass(frozen=True)
class Flaw:
    """One such place: what it is, how wide and long, and where its middle is (mm, the model's frame)."""

    kind: str
    wide: float
    long: float
    at: XYZ

    def __str__(self) -> str:
        x, y, z = self.at
        return f"{self.kind}: {self.wide:.3f} mm by {self.long:.1f} at ({x:.1f}, {y:.1f}, {z:.1f})"


def places(edge: Edge) -> list[XYZ]:
    """Points along an edge, STEP apart at most, its ends among them."""
    n = max(2, math.ceil(edge.length / STEP))
    return [(p.X, p.Y, p.Z) for p in edge.positions([k / n for k in range(n + 1)])]


def from_piece(p: XYZ, a: XYZ, b: XYZ) -> float:
    """How far a point is from a straight piece."""
    ab, ap = tuple(q - r for q, r in zip(b, a, strict=True)), tuple(q - r for q, r in zip(p, a, strict=True))
    n = sum(c * c for c in ab)
    t = min(1.0, max(0.0, sum(c * d for c, d in zip(ab, ap, strict=True)) / n)) if n else 0.0
    return math.sqrt(sum((c - t * d) ** 2 for c, d in zip(ap, ab, strict=True)))


def close_edges(solid: Solid) -> list[Flaw]:
    """Pairs of edges that run nearer than CLOSE for longer than ALONG, each pair once."""
    lines = [places(e) for e in solid.edges()]
    cells = defaultdict[tuple[int, ...], set[tuple[int, int]]](set)
    size = STEP + CLOSE
    for n, line in enumerate(lines):
        for k, p in enumerate(line[:-1]):
            cells[tuple(math.floor(c / size) for c in p)].add((n, k))
    near = defaultdict[tuple[int, int], list[tuple[float, XYZ]]](list)
    around = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]
    for n, line in enumerate(lines):
        for p in line:
            cell = [math.floor(c / size) for c in p]
            best = dict[int, float]()
            for way in around:
                for m, k in cells.get(tuple(c + d for c, d in zip(cell, way, strict=True)), ()):
                    if m != n:
                        d = from_piece(p, lines[m][k], lines[m][k + 1])
                        if d < min(CLOSE, best.get(m, math.inf)):
                            best[m] = d
            for m, d in best.items():
                near[n, m].append((d, p))
    out = dict[tuple[int, int], Flaw]()
    for (n, m), found in near.items():
        long = (len(found) - 1) * math.dist(lines[n][0], lines[n][1])
        if long > ALONG and (m, n) not in out:
            out[n, m] = Flaw("edges close together", max(d for d, _ in found), long, found[len(found) // 2][1])
    return list(out.values())


def flaws(solid: Solid) -> list[Flaw]:
    """All of them, over the whole solid."""
    out = list[Flaw]()
    for face in solid.faces():
        half, c = sum(e.length for e in face.edges()) / 2, face.center()
        if half and face.area / half < THIN:
            out.append(Flaw("sliver face", face.area / half, half, (c.X, c.Y, c.Z)))
    for edge in solid.edges():
        if edge.length < SHORT:
            c = edge.center()
            out.append(Flaw("short edge", edge.length, edge.length, (c.X, c.Y, c.Z)))
    return out + close_edges(solid)


def main() -> None:
    from cad import plate
    from model import string_path

    i = plate.inputs(string_path.defaults())
    for flaw in flaws(plate.drilled(i, plate.rough(i))):
        print(flaw)


if __name__ == "__main__":
    main()
