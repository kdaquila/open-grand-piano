"""A frame of straight beams in three dimensions: what it does under loads, and the load that buckles it.

Every joint moves six ways (three shifts, three turns). A beam stretches, bends both ways, shears and twists; its
stiffness against sideways movement falls with the push along it (the geometric stiffness), which gives both the
bending that grows as a pushed beam bows and the load that buckles it. Formulas: J. S. Przemieniecki, Theory of Matrix
Structural Analysis, McGraw-Hill, 1968 (the textbook beam with shear, and its geometric stiffness).
tests/test_strength.py checks them against cases with a known answer.

Axes are the model's: x to the tail, y up, z to the treble. Units: mm, N, N/mm².
"""

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt
import scipy.sparse as sp
from scipy.sparse.linalg import LinearOperator, eigsh, splu

Array = npt.NDArray[np.float64]
Point3 = tuple[float, float, float]
Held = list[tuple[int, float]]  # a place in the frame, as shares of joints: (joint, share), the shares adding up to 1


@dataclass(frozen=True)
class Shape:
    """A beam's section as stacked upright rectangles, (width across, bottom, top), its heights measured in y."""

    parts: tuple[tuple[float, float, float], ...]

    @property
    def area(self) -> float:
        return sum(w * (b - a) for w, a, b in self.parts)

    @property
    def middle(self) -> float:
        """The height of its centre."""
        return sum(w * (b - a) * (a + b) / 2 for w, a, b in self.parts) / self.area

    @property
    def vertical(self) -> float:
        """The second moment of area for bending up and down."""
        return sum(w * (b - a) ** 3 / 12 + w * (b - a) * ((a + b) / 2 - self.middle) ** 2 for w, a, b in self.parts)

    @property
    def sideways(self) -> float:
        """The second moment of area for bending across."""
        return sum((b - a) * w**3 / 12 for w, a, b in self.parts)

    @property
    def twist(self) -> float:
        """The torsion constant, each rectangle by itself (a little low)."""
        sides = [sorted((w, b - a)) for w, a, b in self.parts]
        return sum(long * thin**3 / 3 * (1 - 0.63 * thin / long) for thin, long in sides)

    @property
    def corners(self) -> list[tuple[float, float]]:
        """Its outer corners, (height over the centre, across)."""
        return [(y - self.middle, k * w / 2) for w, a, b in self.parts for y in (a, b) for k in (-1, 1)]


@dataclass(frozen=True)
class Stiff:
    """What a beam resists with: E times area, E times the second moments, G times the torsion constant, and G times
    the area that carries shear (infinite: no shear)."""

    stretch: float
    vertical: float
    sideways: float
    twist: float
    shear: float = np.inf


def stiff(shape: Shape, e: float, g: float) -> Stiff:
    """A solid section's: 5/6 of its area carries shear."""
    return Stiff(e * shape.area, e * shape.vertical, e * shape.sideways, g * shape.twist, g * shape.area * 5 / 6)


@dataclass
class Frame:
    """The frame being put together: joints, beams between them, joints tied stiffly to others, springs and loads."""

    joints: list[Point3] = field(default_factory=list)
    beams: list[tuple[int, int, Stiff]] = field(default_factory=list)
    ties: list[tuple[int, Held]] = field(default_factory=list)
    springs: list[tuple[Held, Point3, Point3, float, str]] = field(default_factory=list)
    loads: list[tuple[Held, Point3, Point3]] = field(default_factory=list)

    def joint(self, at: Point3) -> int:
        self.joints.append(at)
        return len(self.joints) - 1

    def beam(self, i: int, j: int, s: Stiff) -> int:
        self.beams.append((i, j, s))
        return len(self.beams) - 1

    def tie(self, joint: int, to: Held) -> None:
        """Moves a joint as if a stiff arm held it to a place in the frame (tied earlier than anything tied to it)."""
        self.ties.append((joint, to))

    def spring(self, to: Held, at: Point3, way: Point3, k: float, name: str) -> None:
        """Holds the point `at`, on a stiff arm from `to`, along `way` (a unit vector) with k N/mm."""
        self.springs.append((to, at, way, k, name))

    def load(self, to: Held, at: Point3, force: Point3) -> None:
        """Pulls with a force (N) at the point `at`, on a stiff arm from `to`."""
        self.loads.append((to, at, force))


def cross(r: Array) -> Array:
    """The matrix that takes a turn to the shift it gives a point r away: turn cross r."""
    x, y, z = r
    return np.array([[0.0, z, -y], [-z, 0.0, x], [y, -x, 0.0]])


def moved(frame: Frame, to: Held, at: Point3) -> list[tuple[int, Array]]:
    """The point's three shifts from its joints' six movements each: (joint, 3 by 6)."""
    return [(i, w * np.hstack([np.eye(3), cross(np.subtract(at, frame.joints[i]))])) for i, w in to]


class UnsettledError(ValueError):
    """The pushed beams bow further at every turn: the frame gives way, or is about to."""


@dataclass(frozen=True)
class Solved:
    """What a frame does under its loads."""

    shifts: Array  # each joint's six movements
    ends: Array  # each beam's twelve end forces, in its own axes (along, up, across; the turns about them)
    held: Array  # each spring's force on the frame (N)

    @property
    def push(self) -> Array:
        """Each beam's compression (N)."""
        return (self.ends[:, 0] - self.ends[:, 6]) / 2


class Solver:
    """A frame ready to solve."""

    def __init__(self, frame: Frame) -> None:
        self.frame = frame
        xyz = np.array(frame.joints)
        i, j = (np.array([b[k] for b in frame.beams]) for k in (0, 1))
        way = xyz[j] - xyz[i]
        self.long = np.linalg.norm(way, axis=1)
        a = way / self.long[:, None]
        # A beam's upright axis is as near straight up as it can be; an upright beam's, along x.
        up = np.where(np.abs(a[:, 1:2]) > 0.999, np.array([[1.0, 0.0, 0.0]]), np.array([[0.0, 1.0, 0.0]]))
        up = up - np.sum(up * a, axis=1)[:, None] * a
        up /= np.linalg.norm(up, axis=1)[:, None]
        axes = np.stack([a, up, np.cross(a, up)], axis=1)
        self.turn = np.zeros((len(a), 12, 12))
        for k in range(4):
            self.turn[:, 3 * k : 3 * k + 3, 3 * k : 3 * k + 3] = axes
        self.dofs = np.concatenate([6 * i[:, None] + np.arange(6), 6 * j[:, None] + np.arange(6)], axis=1)
        self.own = self._own()
        self.size = 6 * len(xyz)
        self.ties = self._ties()
        self.pull = np.zeros(self.size)
        for to, at, force in frame.loads:
            for n, m in moved(frame, to, at):
                self.pull[6 * n : 6 * n + 6] += m.T @ np.array(force)
        self.arms = np.zeros((len(frame.springs), self.size))
        for q, (to, at, along, _, _) in enumerate(frame.springs):
            for n, m in moved(frame, to, at):
                self.arms[q, 6 * n : 6 * n + 6] += np.array(along) @ m
        self.k_springs = np.array([s[3] for s in frame.springs])
        arms = sp.csr_matrix(self.arms)
        self.stiff = self._whole(self.own) + self._cut(arms.T @ sp.diags(self.k_springs) @ arms)
        self.lu = splu(self.stiff.tocsc())

    def _own(self) -> Array:
        """Each beam's stiffness in its own axes."""
        s = [b[2] for b in self.frame.beams]
        long = self.long
        k = np.zeros((len(s), 12, 12))
        ea, gj = np.array([q.stretch for q in s]) / long, np.array([q.twist for q in s]) / long
        for d, v in ((0, ea), (3, gj)):
            k[:, d, d] = k[:, d + 6, d + 6] = v
            k[:, d, d + 6] = k[:, d + 6, d] = -v
        shear = np.array([q.shear for q in s])
        for (v, r, sign), ei in (
            ((1, 5, 1.0), np.array([q.vertical for q in s])),
            ((2, 4, -1.0), np.array([q.sideways for q in s])),
        ):
            soft = 12 * ei / (shear * long**2)
            c = ei / (long**3 * (1 + soft))
            _bending(k, v, r, sign, long, (12 * c, 6 * c, (4 + soft) * c, (2 - soft) * c))
        return k

    def _pushed(self, push: Array) -> Array:
        """Each beam's geometric stiffness in its own axes, for its compression: what the push takes away."""
        long, p = self.long, -push / self.long
        k = np.zeros((len(push), 12, 12))
        for v, r, sign in ((1, 5, 1.0), (2, 4, -1.0)):
            _bending(k, v, r, sign, long, (6 / 5 * p, p / 10, 2 / 15 * p, -p / 30))
        return k

    def _whole(self, own: Array) -> sp.csr_matrix:
        """The beams' matrices put together, in the frame's axes, for the joints that move by themselves."""
        k = np.einsum("nji,njk,nkl->nil", self.turn, own, self.turn)
        rows, cols = (np.broadcast_to(d, k.shape) for d in (self.dofs[:, :, None], self.dofs[:, None, :]))
        return self._cut(sp.coo_matrix((k.ravel(), (rows.ravel(), cols.ravel())), shape=(self.size,) * 2))

    def _cut(self, k: sp.spmatrix) -> sp.csr_matrix:
        return (self.ties.T @ k @ self.ties).tocsr()

    def _ties(self) -> sp.csr_matrix:
        """Every joint's movements from those of the joints that move by themselves."""
        tied = {n for n, _ in self.frame.ties}
        if len(tied) < len(self.frame.ties):
            raise ValueError("a joint is tied twice")
        free = [n for n in range(len(self.frame.joints)) if n not in tied]
        place = {n: 6 * q for q, n in enumerate(free)}
        rows: dict[int, dict[int, Array]] = {n: {place[n]: np.eye(6)} for n in free}
        for n, to in self.frame.ties:
            row: dict[int, Array] = {}
            for (m, shift), (_, w) in zip(moved(self.frame, to, self.frame.joints[n]), to, strict=True):
                whole = np.vstack([shift, w * np.hstack([np.zeros((3, 3)), np.eye(3)])])
                for col, part in rows[m].items():
                    row[col] = row.get(col, np.zeros((6, 6))) + whole @ part
            rows[n] = row
        r, c, v = [], [], []
        for n, row in rows.items():
            for col, part in row.items():
                for a, b in zip(*np.nonzero(part), strict=True):
                    r.append(6 * n + a)
                    c.append(col + b)
                    v.append(part[a, b])
        return sp.csr_matrix((v, (r, c)), shape=(self.size, 6 * len(free)))

    def solve(self, bows: bool = True, share: float = 1.0) -> Solved:
        """Under `share` of the loads. bows: the pushed beams' bending makes itself worse (found by repeating)."""
        pull = self.ties.T @ self.pull * share
        own, lu, last = self.own, self.lu, np.zeros(len(self.own))
        for turn in range(12 if bows else 1):
            x = self.ties @ lu.solve(pull)
            ends = np.einsum("nij,njk,nk->ni", own, self.turn, x[self.dofs])
            push = (ends[:, 0] - ends[:, 6]) / 2
            if turn and np.max(np.abs(push - last)) < 1e-6 * np.max(np.abs(push)):
                break
            last = push
            if bows:
                own = self.own + self._pushed(push)
                lu = splu((self.stiff + self._whole(self._pushed(push))).tocsc())
        else:
            if bows:
                raise UnsettledError("the frame doesn't settle under its loads")
        return Solved(x.reshape(-1, 6), ends, -self.k_springs * (self.arms @ x))

    def buckles(self, modes: int = 1, only: list[int] | None = None) -> list[tuple[float, Array]]:
        """How many times its loads buckle the frame, lowest first, each with its shape. only: these beams' pushes
        count and no others', so they buckle and the rest of the frame just holds them."""
        push = self.solve(bows=False).push
        if only is not None:
            push = np.where(np.isin(np.arange(len(push)), only), push, 0.0)
        less = -self._whole(self._pushed(push))
        inverse = LinearOperator(self.stiff.shape, matvec=self.lu.solve, dtype=np.float64)
        start = np.random.default_rng(0).normal(size=self.stiff.shape[0])
        found, shapes = eigsh(less, modes, M=self.stiff, Minv=inverse, which="LA", v0=start)
        order = np.argsort(-found)
        return [(float(1 / found[q]), (self.ties @ shapes[:, q]).reshape(-1, 6)) for q in order if found[q] > 0]

    def balance(self, s: Solved, share: float = 1.0) -> tuple[Array, Array]:
        """The loads and the supports' forces added up, each as (force, moment about the origin)."""
        out = []
        pulls = [(at, share * np.array(f)) for _, at, f in self.frame.loads]
        holds = [(at, q * np.array(way)) for (_, at, way, _, _), q in zip(self.frame.springs, s.held, strict=True)]
        for every in (pulls, holds):
            out.append(sum((np.concatenate([f, np.cross(at, f)]) for at, f in every), np.zeros(6)))
        return out[0], out[1]


def _bending(k: Array, v: int, r: int, sign: float, long: Array, c: tuple[Array, Array, Array, Array]) -> None:
    """Puts one plane's bending into the beams' matrices: v the shift, r the turn, c the four terms (the turns' still
    to be multiplied by the length)."""
    shift, both, near, far = c[0], sign * c[1] * long, c[2] * long**2, c[3] * long**2
    terms = [
        (v, v, shift),
        (v, v + 6, -shift),
        (v + 6, v + 6, shift),
        (v, r, both),
        (v, r + 6, both),
        (v + 6, r, -both),
        (v + 6, r + 6, -both),
        (r, r, near),
        (r + 6, r + 6, near),
        (r, r + 6, far),
    ]
    for a, b, q in terms:
        k[:, a, b] = k[:, b, a] = q
