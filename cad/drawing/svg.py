"""What the 2D sections (cad/drawing/draw.py, picture.py) need from build123d beyond its public API, kept in one
place because it leans on build123d 0.14.0's and svgpathtools 1.8.0's internals (both pinned: build123d in
pyproject.toml, svgpathtools through it). tests/test_drawing.py fails if an upgrade breaks any of it.

- ClosedExportSVG: ExportSVG writes each edge's ends from its own curve, and neighbouring edges' ends differ by
  about 1e-6 mm, so a cut face's outline comes out as open subpaths and its fill breaks. This subclass takes
  each edge's ends from the B-rep's vertices, which neighbouring edges share, so an outline is one closed
  subpath. It overrides the private ExportSVG._edge_segments and calls the private ExportSVG._path_point.
- open_outlines: the check that every outline in a layer of the SVG is closed.
- analytic_guard: drawing_view turns the kernel's edges into lines and arcs with Edge.to_analytic, which can
  raise (an IndexError in common_plane) on some views; inside the guard an edge it can't turn stays as it is.
"""

import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import svgpathtools as svgpt  # type: ignore[import-untyped]  # it ships no types
from build123d import Edge, ExportSVG
from OCP.BRep import BRep_Tool
from OCP.TopExp import TopExp

SVG_NS = "{http://www.w3.org/2000/svg}"


class ClosedExportSVG(ExportSVG):
    """ExportSVG whose paths run edge to edge through the B-rep's shared vertices (see the module's docstring)."""

    def _edge_segments(self, edge: Edge, reverse: bool) -> list[Any]:
        segments: list[Any] = super()._edge_segments(edge, reverse)
        if not segments:
            return segments
        ends = [(self._path_point(BRep_Tool.Pnt_s(v)), BRep_Tool.Tolerance_s(v))
                for v in (TopExp.FirstVertex_s(edge.wrapped), TopExp.LastVertex_s(edge.wrapped))]  # fmt: skip
        segments[0] = moved(segments[0], start=self.snap(segments[0].start, ends))
        segments[-1] = moved(segments[-1], end=self.snap(segments[-1].end, ends))
        return segments

    def snap(self, p: complex, ends: list[tuple[complex, float]]) -> complex:
        """The vertex nearest p, if it's within that vertex's tolerance (and the SVG's rounding) of p."""
        q, tol = min(ends, key=lambda e: abs(e[0] - p))
        if abs(q - p) > tol + 2 * 10.0**-self.precision:
            raise ValueError(
                f"an edge's end at {p} is {abs(q - p):.3g} mm from its vertex, beyond its tolerance {tol:g}"
            )
        return q


def moved(seg: Any, start: complex | None = None, end: complex | None = None) -> Any:
    """A path segment with its start or end moved, made afresh through svgpathtools' public constructors."""
    s = seg.start if start is None else start
    e = seg.end if end is None else end
    if isinstance(seg, svgpt.Line):
        return svgpt.Line(s, e)
    if isinstance(seg, svgpt.QuadraticBezier):
        return svgpt.QuadraticBezier(s, seg.control, e)
    if isinstance(seg, svgpt.CubicBezier):
        return svgpt.CubicBezier(s, seg.control1, seg.control2, e)
    if isinstance(seg, svgpt.Arc):
        return svgpt.Arc(s, seg.radius, seg.rotation, seg.large_arc, seg.sweep, e)
    raise TypeError(f"an SVG path segment of an unknown kind: {type(seg).__name__}")


def open_outlines(svg: str, layer: str) -> list[str]:
    """Each outline in the SVG's layer (a group with that id) that isn't closed: a path's subpaths must each end
    where they start, exactly as written. A face is one path, its outer wire and each hole a subpath."""
    found = []
    for group in ET.fromstring(svg).iter(f"{SVG_NS}g"):
        if group.get("id") != layer:
            continue
        for k, el in enumerate(group.iter(f"{SVG_NS}path")):
            path = svgpt.parse_path(el.get("d", ""))
            subpaths = split_subpaths(path)
            gaps = [sp for sp in subpaths if sp[0].start != sp[-1].end]
            if gaps:
                found.append(f"outline {k} of layer {layer!r}: {len(gaps)} of its {len(subpaths)} subpaths open")
    return found


def split_subpaths(path: Any) -> list[list[Any]]:
    """A path's subpaths as written: a new one wherever a segment doesn't start where the last one ended."""
    out: list[list[Any]] = []
    for seg in path:
        if not out or out[-1][-1].end != seg.start:
            out.append([seg])
        else:
            out[-1].append(seg)
    return out


@contextmanager
def analytic_guard() -> Iterator[None]:
    """Edge.to_analytic, made to keep an edge as it is when it raises (see the module's docstring)."""
    original = Edge.to_analytic

    def safe(self: Edge, *args: Any, **kwargs: Any) -> Edge:
        try:
            return original(self, *args, **kwargs)
        except (IndexError, ValueError):
            return self

    Edge.to_analytic = safe  # type: ignore[method-assign]
    try:
        yield
    finally:
        Edge.to_analytic = original  # type: ignore[method-assign]
