---
paths:
  - "blender/**"
---

# Blender: dressing and rendering the CAD parts

Blender gets settled geometry and does materials and lighting; it builds and checks no geometry of its own. How the pipeline runs is in [cad.md](cad.md); how to render is `/model-guide`.

- **Only what CAD exports:** each part is its glTF (`artifacts/mesh/`), imported unmerged and dressed by `blender/cad_render.py` with `blender/cad_dress.py` and the part's own script, `blender/cad_parts/p<number>_<name>.py`, which chooses seams and materials by feature name and nothing else ([cad.md](cad.md)). No modifiers, Geometry Nodes, constraints, drivers or Blender-only shapes.
- **No geometry checks:** geometry is checked where it's exact, on the CAD solids (`piano check`). Blender's one test is the dressing self-test.
- **Self-test before handing over:** `uv run piano render --selftest` dresses every CAD part headless and fails on an untagged polygon, an open edge, no seams or no UV map, or on any error Blender prints. Run it after any change to `blender/`, `cad/` or a CAD part's inputs.
- **No test in a window:** the self-test is headless only, because a Blender window takes a place on the owner's screen. To see a problem only the window shows, write a throwaway script for that one problem, run it once, and delete it; never commit one.
- **Check by rendering, not by reading:** `uv run piano render <part> --render out.png` to look before handing over. Never commit a `.blend` or a render.

## Why and sources
- Known features only (2026-12-09): the script is the only source of truth, so Blender must not add geometry the scripts don't say.
- Only dressing (the owner, #312, 2026-12-21): "Blender receives dense meshes from CAD and doesn't model anything." The section scene, its Piano tab of sliders and views, its cut faces and its pivots went with #312; the CAD parts' assembly scene is #404's.
- No window: a test window takes a place on the owner's screen (the cabinet's self-test went headless for the same reason, PR #19).
