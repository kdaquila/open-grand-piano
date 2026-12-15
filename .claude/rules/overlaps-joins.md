---
paths:
  - "model/overlaps.py"
  - "model/joins.py"
  - "model/placement.py"
---

# Overlaps and joins

How the check works, pose by pose, is in `model/overlaps.py`'s docstring; the join kinds are explained at the top of `model/joins.py`.

- **An overlap is either a join or a failure.** Parts meant to share space (a pin in its rail, a hinge on its centre pin) are declared in `model/joins.py`, each saying how they meet; any other overlap fails `uv run piano check`, and so does a join that no longer overlaps. A join whose parts only touch is removed.
- **Overlaps are checked in 3D, at rest and through every pose** the mechanisms press to: the key's stroke, each pedal's travel alone and with the key or the other pedals, the sostenuto's orders, the soft pedal at the keyboard anchor's ends. Outlines overlap where their common area is more than 0.01 mm² (less is the drawing's rounding).
- **Every join has a kind, and the kind bounds the overlap:** inserted (may not swallow its host), inlaid (its host may not lie inside it), hinged, contact (no deeper than 0.5 mm), notched (any depth, until its notch is cut) and drawn (on purpose, its reason given). Depth is the thinnest side of the box round the common outline, square to the axes or at any angle, or the bands' overlap across the keyboard, whichever is least. Joins between solids drawn in different planes, and a rod's joins (how deep the wire sits in the agraffe's hole or on the felt), are only checked to overlap, for now (#61).
- **A rod is checked by slicing:** every 0.2 mm along it, square to the other solid's sweep (two rods: square to the axis both run furthest along), each slice's outline against the other's.
- **A misfit the check finds is fixed or re-declared,** and a re-declared one says why in the join's `how`.
- **Parts that stand between notes move beside middle C's note** rather than having holes cut for them ([model.md](model.md)).
- **Kept as drawn, not redrawn:** the lid prop rail and the prop's hinge bracket, straight against the rim's curve (a real one is scribed to it; 3.4 and 3.0 mm); the tray spring, rigid until it's rebuilt per pose (up to 1.6 mm as the tray lifts); the string round its tuning pin, hitch pin and bridge pins. The music rack hinge's leaf counts as let into its frame, the music rack prop's two hinges as hinged, and the hammer's shank and head as inlaid.

## Why and sources
- Joins or failures (2026-12-12, steps 3.1 and 3.2): the solids have no holes drilled, so a join is how the check knows an overlap is meant. The 3D check came before the moving parts so the key's stroke could be checked.
- Kinds and depths (step 4.1a, 2026-12-14; the owner approved the design, the classification is the agent's): 0.5 mm is the drawing's rounding and a little crush of felt. The box square to the axes alone overstated slivers along a slanting face (the prop rail against the rim's curve read 20.8 mm; it's 3.4). The first proposal's inserted rule (an overlap no thicker than the part) always holds, so the check asks instead that it not swallow its host. The kinds found four misfits, fixed rather than declared (the damper stop rail, the lyre braces' feet, the leg plate wedges).
- Rods sliced (step 3.4a, PR #34, 2026-12-14): a rod runs at an angle to every other solid's sweep, so it's cut into slices that can be compared outline to outline; the 0.2 mm step (`ROD_STEP`) is a design.
- What's left: cutting the notched joins' holes and measuring the joins across two planes and the rods' (step 4.1b, #61), and the springs rebuilt per pose (4.3, #63).
