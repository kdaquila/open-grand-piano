"""A Drawing (draw.py) as an SVG and a PNG. Layers, drawn in this order: "visible" (what lies beyond, in
sight: black), "cut" (the cut faces, each filled with its material's colour from model/materials.py, outlined in
black), "hidden" (beyond, out of sight: grey, dashed, drawn over the cut faces so what's behind them shows),
"plate" and "felt" (the plate's top over its bank and the understring felt's, not yet CAD solids: solid lines,
iron grey and felt red), "strings" (centre lines dash-dot, crossings as circles the wire's size) and the caption
with a scale bar. Line weights and text scale with the window, so a drawing of the agraffe and one of the whole
piano read alike at the PNG's width. The SVG's viewBox is the window, so whatever
reaches beyond it is cropped."""

import xml.etree.ElementTree as ET
from io import BytesIO

import resvg_py
from build123d import Color, Edge, LineType, Plane, Unit

from cad.drawing.draw import Drawing, scale_bar
from cad.drawing.svg import SVG_NS, ClosedExportSVG, open_outlines
from model.materials import MATERIALS

INK = (0.0, 0.0, 0.0)
HIDDEN = (0.45, 0.45, 0.45)
STRING = (0.12, 0.3, 0.62)
PLATE = (0.3, 0.29, 0.28)
FELT = (0.75, 0.15, 0.15)
# Line weights, a share of the window's larger side: at a 1600-pixel PNG, about 4, 3, 2 and 2.5 pixels.
WEIGHTS = {"cut": 0.0025, "visible": 0.0018, "hidden": 0.0011, "strings": 0.0015}
WIDTH = 1600  # px: the PNG's width


def svg(d: Drawing) -> str:
    """The drawing as an SVG (see the module's docstring); every cut face's outline is closed, or it raises."""
    x0, y0, x1, y1 = d.window
    span = max(x1 - x0, y1 - y0)
    out = ClosedExportSVG(unit=Unit.MM, margin=0, fit_to_stroke=False, precision=6)
    out.add_layer("visible", line_color=INK, line_weight=WEIGHTS["visible"] * span)
    out.add_layer("cut", line_color=INK, line_weight=WEIGHTS["cut"] * span)
    out.add_layer("hidden", line_color=HIDDEN, line_weight=WEIGHTS["hidden"] * span, line_type=LineType.HIDDEN)
    out.add_layer("plate", line_color=PLATE, line_weight=WEIGHTS["visible"] * span)
    out.add_layer("felt", line_color=FELT, line_weight=WEIGHTS["visible"] * span)
    out.add_layer("strings", line_color=STRING, line_weight=WEIGHTS["strings"] * span, line_type=LineType.DASHDOT)
    out.add_layer("crossings", line_color=STRING, line_weight=WEIGHTS["strings"] * span)
    if not (d.hidden or d.visible or d.sections or any(s.edges or s.crossings for s in d.strings)):
        raise ValueError(f"the cut {d.cut.name!r} draws nothing in its window")
    if d.hidden:
        out.add_shape(d.hidden, layer="hidden")
    if d.visible:
        out.add_shape(d.visible, layer="visible")
    for s in d.sections:
        for f in s.faces:
            f.color = Color(MATERIALS[s.material][0])
            out.add_shape(f, layer="cut")
    if d.plate:
        out.add_shape(d.plate, layer="plate")
    if d.felt:
        out.add_shape(d.felt, layer="felt")
    for line in d.strings:
        if line.edges:
            out.add_shape(line.edges, layer="strings")
        for p in line.crossings:
            out.add_shape(Edge.make_circle(d.wire / 2, Plane(origin=p)), layer="crossings")
    buf = BytesIO()
    out.write(buf)
    text = framed(buf.getvalue().decode("utf-8"), d)
    gaps = open_outlines(text, "cut")
    if gaps:
        raise ValueError("cut faces with open outlines (their fill would break):\n  " + "\n  ".join(gaps))
    return text


def framed(text: str, d: Drawing) -> str:
    """The SVG fitted to the drawing's window, on white, with a caption and a scale bar."""
    ET.register_namespace("", SVG_NS[1:-1])
    root = ET.fromstring(text)
    x0, y0, x1, y1 = d.window
    w, h = x1 - x0, y1 - y0
    font = 0.028 * max(w, h)
    lines = [
        f"{d.cut.name}, seen from {d.cut.seen}",
        f"beyond (the {d.cut.beyond} side): {', '.join(d.beyond) or 'nothing'}",
    ]
    font = min(font, w / (0.56 * max(len(t) for t in lines) + 1))  # the caption fits the window's width
    pad = 3.6 * font  # room for the caption above and the scale bar below
    top = -y1 - pad
    root.set("viewBox", f"{x0:.6f} {top:.6f} {w:.6f} {h + 2 * pad:.6f}")
    root.set("width", f"{w:.6f}mm")
    root.set("height", f"{h + 2 * pad:.6f}mm")
    root.insert(0, element("rect", x=x0, y=top, width=w, height=h + 2 * pad, fill="white"))
    text_style: dict[str, object] = {"font-family": "sans-serif", "font-size": font}
    for n, line in enumerate(lines):
        root.append(element("text", line, x=x0 + font * 0.5, y=top + (1.3 + 1.25 * n) * font, **text_style))
    bar = scale_bar(w)
    by = -y0 + pad * 0.6
    left = x0 + font * 0.5
    root.append(element("line", x1=left, y1=by, x2=left + bar, y2=by, stroke="black", **{"stroke-width": font * 0.2}))
    root.append(element("text", f"{bar:g} mm", x=left + bar + font * 0.5, y=by + font * 0.35, **text_style))
    return ET.tostring(root, encoding="unicode")


def element(tag: str, text: object = None, **attrs: object) -> ET.Element:
    """An SVG element with its attributes written as strings."""
    el = ET.Element(f"{SVG_NS}{tag}", {k: str(v) for k, v in attrs.items()})
    el.text = None if text is None else str(text)
    return el


def png(text: str, width: int = WIDTH) -> bytes:
    """The SVG as a PNG width pixels wide. resvg needs the size in pixels, so the SVG's millimetres are
    rewritten first."""
    ET.register_namespace("", SVG_NS[1:-1])
    root = ET.fromstring(text)
    _, _, w, h = (float(n) for n in root.get("viewBox", "").split())
    root.set("width", f"{width}")
    root.set("height", f"{round(width * h / w)}")
    return bytes(resvg_py.svg_to_bytes(svg_string=ET.tostring(root, encoding="unicode"), background="white"))
