---
paths:
  - "model/overlaps.py"
  - "model/overlap_mesh.py"
  - "model/joins.py"
  - "model/placement.py"
---

# Overlaps and joins

How the check works, pose by pose, is in `model/overlaps.py`'s docstring; the join kinds are explained at the top of `model/joins.py`.

- **An overlap is either a join or a failure.** Parts meant to share space (a pin in its rail, a hinge on its centre pin) are declared in `model/joins.py`, each saying how they meet; any other overlap fails `uv run piano check`, and so does a join that no longer overlaps. A join whose parts only touch is removed.
- **Overlaps are checked in 3D, at rest and through every pose** the mechanisms press to: the key's stroke, each pedal's travel alone and with the key or the other pedals, the sostenuto's orders, the soft pedal at the keyboard anchor's ends.
- **Every solid is a closed triangle mesh in the check** (`model/overlap_mesh.py`): a solid drawn in the section, in plan or from the side is its outline extruded along its sweep, a rod its 8-sided tube, a mesh its own triangles (the fans of its faces, as Blender and the FEM take them). Each is checked as it's built: closed, manifold, wound outwards and its outline's area times its length; one that isn't stops the check. Two solids overlap where their meshes share more than `VOLUME_EPS`, 0.01 mm³ (less is rounding, parts that touch); there's no second threshold on depth.
- **Every join has a kind, and the kind bounds the overlap:** inserted (may not swallow its host), inlaid (its host may not lie inside it), hinged, contact (no deeper than 0.5 mm), notched (any depth, until its notch is cut) and drawn (on purpose, its reason given). Depth is the thinnest side of the smallest box round what the two share in 3D, square to the axes or at any angle, whichever is less; it's measured for every join, whatever planes its parts are drawn in, rods included. Swallowing is in 3D too: every solid of one part inside the other's, but for `VOLUME_EPS`.
- **The checks are the reference:** where a generator in `model/` and the overlap check disagree, the check wins. Nothing Blender runs imports `overlap_mesh.py`, so it uses the gate's libraries, pinned in `pyproject.toml`'s dev group: manifold3d for the meshes and their common volume, trimesh for the box at any angle (its convex hulls from scipy). Check their current docs before relying on a function.
- **A misfit the check finds is fixed or re-declared,** and a re-declared one says why in the join's `how`.
- **Parts that stand between notes move beside middle C's note** rather than having holes cut for them ([model.md](model.md)).
- **Kept as drawn, not redrawn:** the lid prop rail and the prop's hinge bracket, straight against the rim's curve (a real one is scribed to it; 3.4 and 3.0 mm); the tray spring, rigid until it's rebuilt per pose (up to 1.6 mm as the tray lifts); the string round its tuning pin, hitch pin and bridge pins; the soundboard's ribs, flat on top in plan under the sloping board (up to 1.1 mm into it across the slice, until their remesh, #175). The music rack hinge's leaf counts as let into its frame, the music rack prop's two hinges as hinged, and the hammer's shank and head as inlaid.

## Why and sources
- Joins or failures (2026-12-12, steps 3.1 and 3.2): the solids have no holes drilled, so a join is how the check knows an overlap is meant. The 3D check came before the moving parts so the key's stroke could be checked.
- Kinds and depths (step 4.1a, 2026-12-14; the owner approved the design, the classification is the agent's): 0.5 mm is the drawing's rounding and a little crush of felt. The box square to the axes alone overstated slivers along a slanting face (the prop rail against the rim's curve read 20.8 mm; it's 3.4). The first proposal's inserted rule (an overlap no thicker than the part) always holds, so the check asks instead that it not swallow its host. The kinds found four misfits, fixed rather than declared (the damper stop rail, the lyre braces' feet, the leg plate wedges).
- The check in 3D (#120, 2026-12-15, split out of #39 with the owner): Model M3 turns every part into a mesh, and the 2D outline tests, the rods' slicing (step 3.4a's) and the conservative boxes between planes couldn't measure a join across two planes or a rod's, so the remesh issues couldn't have their fits checked. `VOLUME_EPS` is a design, the 2D check's 0.01 mm² a hair thick; the owner kept it with no depth floor (2026-12-15), so slivers it newly catches are misfits. At rest the 3D check found the same 122 overlapping pairs as the 2D one, and one more: the key resting 0.02 mm into the balance rail bearing's crown over its 12.9 mm band (0.09 mm³), declared a contact. Measuring the joins across planes found the ribs 1.09 mm into the board, declared drawn. The check runs in about 67 s against the 2D check's 104 s. manifold3d 4.0.0, trimesh 5.2.5 and scipy 1.18.1 were read on PyPI on 2026-12-15; scipy because trimesh's oriented box takes its convex hull from it.
- Meshes in the check (#39, 2026-12-15): the agraffe's head and collar go in as they are; they touch the string and the plate (0 mm³ shared), so they need no join.
- What's left: cutting the notched joins' holes (step 4.1b, #61, and the remesh issues), and the springs rebuilt per pose (4.3, #63).
