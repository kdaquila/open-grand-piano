"""The parts as CAD solids (build123d, on OpenCascade), built from model/'s parameters: exact, measured by
their own geometry and exported as STEP and a high-poly glTF for Blender (.claude/rules/cad.md). model/
never imports this package, so it stays light for Blender and the FEM study."""

import time

LOADED_AT = time.time()  # before any of the package's modules is read (cad/artifacts.py's store_boxes)
