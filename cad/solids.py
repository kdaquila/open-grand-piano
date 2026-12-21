"""A CAD part's solids (.claude/rules/cad.md): a part is one or more named solids, each a Body. A Body is either
built from its own numbers, in its place in the piano, or a copy: one shape built once and placed (moved, and
mirrored where the copy is mirrored) several times, like a row of bridge pins or an end block and its mirror.

Every Body carries its faces' feature names, by the faces' order (TopExp_Explorer's, the order cad/gltf.py and
OpenCascade's own tools walk them in). A copy's faces are the shape's, in the same order, so its names are the
shape's; the check (cad/check.py) confirms that each copy, put back by its placement's inverse, is the shape."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from build123d import Face, Location, Plane, Solid
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Ax2, gp_Trsf
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


@dataclass(frozen=True)
class Placement:
    """Where a copy of a shape sits: mirrored first (about `mirror`, a plane in the shape's own frame), if
    it's a mirrored copy, then moved by `at`."""

    at: Location
    mirror: Plane | None = None

    @property
    def trsf(self) -> gp_Trsf:
        t = gp_Trsf()
        if self.mirror is not None:
            p = self.mirror
            t.SetMirror(gp_Ax2(p.origin.to_pnt(), p.z_dir.to_dir()))
        return self.at.wrapped.Transformation().Multiplied(t)

    def matrix(self) -> list[float]:
        """Its transformation as the top three rows of a 4-by-4 matrix, row by row (mm): the manifest's form."""
        t = self.trsf
        return [t.Value(r, c) for r in (1, 2, 3) for c in (1, 2, 3, 4)]


@dataclass(frozen=True)
class Copy:
    """What makes a Body a copy: which shape (the same `shape` for every copy of it) and where it sits."""

    shape: str
    place: Placement


@dataclass(frozen=True)
class Body:
    """One solid of a part, in its place in the piano, with each face's feature name by the faces' order. `copy`
    is set when it's a copy of a shape placed several times; None when it's built from its own numbers."""

    solid: Solid
    faces: tuple[str, ...]
    copy: Copy | None = None


def faces_of(solid: Solid) -> list[Face]:
    """A solid's faces in TopExp_Explorer's order: the order Body.faces names them in."""
    out = []
    it = TopExp_Explorer(solid.wrapped, TopAbs_FACE)
    while it.More():
        out.append(Face(TopoDS.Face(it.Current())))
        it.Next()
    return out


def own(solid: Solid, feature: Callable[[Face], str]) -> Body:
    """A solid built from its own numbers, its faces named by `feature`."""
    return Body(solid, tuple(feature(f) for f in faces_of(solid)))


def transformed(solid: Solid, trsf: gp_Trsf) -> Solid:
    """The solid moved (and mirrored) in its geometry, a copy: no location, which a STEP would write as an
    assembly's instance, and which can't hold a mirror. The faces keep their order."""
    return Solid(BRepBuilderAPI_Transform(solid.wrapped, trsf, True).Shape())


def copies(shape: str, solid: Solid, feature: Callable[[Face], str], places: Sequence[Placement]) -> list[Body]:
    """One shape (built once, its faces named by `feature`) placed at each of `places`: a Body for each."""
    names = tuple(feature(f) for f in faces_of(solid))
    return [Body(transformed(solid, p.trsf), names, Copy(shape, p)) for p in places]


def unplaced(body: Body) -> Solid:
    """A copy put back where its shape was built (its placement undone); a Body of its own numbers as it is."""
    if body.copy is None:
        return body.solid
    return transformed(body.solid, body.copy.place.trsf.Inverted())
