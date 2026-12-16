"""The owner's topology rules for a cage (shapes.Mesh), as measured checks: part of `uv run piano check`,
through model/validate.py, in plain Python on the cage itself (no Blender).

The rules (.claude/rules/model.md's meshing standard): few triangles and n-gons; edge loops; few poles
(vertices where 3, or 5 or more, edges meet), placed deliberately; no geometry the structure doesn't need.
The measures:

- Triangles and n-gons (faces of five corners or more): each a share of the cage's faces.
- Poles: vertices not meeting 4 edges. A closed cage of quads alone must have some: the edges' count
  against 4 at each vertex sums to 4 times its Euler characteristic (V - E + F), 8 for a closed shape
  with no hole through it (a box's 8 corners), 0 for one with a hole (a tube can have none), -8 for two
  holes. That sum nets corners against holes, though: a block with a hole through it needs its 8 corners
  (3 edges each) and 8 more where the hole's ring of quads meets the faces round it (5 edges each), 16
  poles, while its sum is 0. So the poles a shape may need are a block's 8 corners and 8 for each hole
  through it, 8 + 4 (2 - (V - E + F)) (or |4 (V - E + F)|, if that's more: a cage in several pieces), and
  the excess is those beyond it. A shape with holes but no corners (a tube) is allowed its 8 too: the
  sum can't tell corners from holes, so the allowance is the most a block of that shape may need. (With
  triangles or n-gons the sum shifts, by one for each corner a face has under or over 4: their own limits
  catch those cages.)
- Fans: vertices where FAN or more triangles meet, a loop ending in a fan.

Each limit is a design (the owner's rules give no numbers): see MAX_TRIANGLES and the rest.
"""

from collections import Counter
from dataclasses import dataclass

from model.shapes import Mesh

MAX_TRIANGLES = 0.10  # of the faces: a few, where a loop must end (design)
MAX_NGONS = 0.05  # of the faces: an n-gon makes a pole as Subdivision fills it (design)
MAX_EXCESS_POLES = 8  # poles beyond those the shape needs: a few, where loops turn or end (design)
FAN = 3  # triangles meeting at a vertex: a fan
MAX_FANS = 0


@dataclass(frozen=True)
class Topology:
    """What a cage's topology measures."""

    faces: int
    triangles: int
    ngons: int
    verts: int
    poles: int  # vertices not meeting 4 edges
    needed: int  # the poles the shape may need: 8 corners and 8 a hole (see above)
    fans: int  # vertices where FAN or more triangles meet
    valences: tuple[tuple[int, int], ...]  # (edges at a vertex, how many vertices), fewest edges first

    @property
    def excess(self) -> int:
        return max(0, self.poles - self.needed)

    def summary(self) -> str:
        share = f"{self.triangles / self.faces:.0%} triangles, {self.ngons / self.faces:.0%} n-gons"
        valence = ", ".join(f"{n}: {c}" for n, c in self.valences)
        return (f"{self.faces} faces ({share}), {self.verts} vertices, {self.poles} poles ({self.needed} needed, "
                f"{self.excess} excess), {self.fans} fans; edges at a vertex {valence}")  # fmt: skip


def measure(mesh: Mesh) -> Topology:
    """The cage's topology."""
    edges = {(min(a, b), max(a, b)) for f in mesh.faces for a, b in zip(f, (*f[1:], f[0]), strict=True)}
    at = Counter(i for e in edges for i in e)
    tris_at = Counter(i for f in mesh.faces if len(f) == 3 for i in f)
    valence = [at[i] for i in range(len(mesh.verts))]
    euler = len(mesh.verts) - len(edges) + len(mesh.faces)
    return Topology(
        faces=len(mesh.faces),
        triangles=sum(1 for f in mesh.faces if len(f) == 3),
        ngons=sum(1 for f in mesh.faces if len(f) > 4),
        verts=len(mesh.verts),
        poles=sum(1 for v in valence if v != 4),
        needed=max(abs(4 * euler), 8 + 4 * (2 - euler)),
        fans=sum(1 for n in tris_at.values() if n >= FAN),
        valences=tuple(sorted(Counter(valence).items())),
    )


def problems(mesh: Mesh) -> list[str]:
    """Where the cage breaks the topology rules' limits (none if it keeps them)."""
    t = measure(mesh)
    out: list[str] = []
    if not t.faces:
        return ["no faces"]
    if t.triangles / t.faces > MAX_TRIANGLES:
        out.append(f"{t.triangles} of its {t.faces} faces are triangles, over {MAX_TRIANGLES:.0%}")
    if t.ngons / t.faces > MAX_NGONS:
        out.append(f"{t.ngons} of its {t.faces} faces are n-gons, over {MAX_NGONS:.0%}")
    if t.excess > MAX_EXCESS_POLES:
        out.append(f"{t.poles} poles, {t.excess} more than its shape needs ({t.needed}), over {MAX_EXCESS_POLES}")
    if t.fans > MAX_FANS:
        out.append(f"{t.fans} fans (vertices where {FAN} or more triangles meet)")
    return out
