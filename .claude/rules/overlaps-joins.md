---
paths:
  - "model/joins.py"
  - "model/poses.py"
  - "model/mechanism.py"
  - "model/placement.py"
---

# Joins and poses

Which parts are meant to share space, and the poses the mechanisms press to. The join kinds are explained at the top of `model/joins.py`; the poses at the top of `model/poses.py`.

- **An overlap is either a join or a failure.** Parts meant to share space or touch (a pin in its rail, a hinge on its centre pin, a key resting on its bearing) are declared in `model/joins.py`, each with its kind and how they meet; any other overlap is a failure. The check that measures them is exact, on the CAD solids, at rest and in every pose (#406), for the parts in CAD so far; there's no overlap check on the profiles.
- **Every join has a kind:** inserted (may not swallow its host), inlaid (its host may not lie inside it), hinged, contact (no deeper than `CONTACT_DEPTH`, 0.5 mm), notched (in a notch not yet cut) and drawn (on purpose, its reason given). #406 reworks the kinds for exact solids and rewrites this rule.
- **The poses** (`model/poses.py`): the key through its stroke (and either side of where the jack trips), the sustain pedal through its travel, alone and with the key held, the sostenuto's orders, the soft pedal alone, with the key and with the sustain pedal, and at the keyboard anchor's ends; the strings with the side bearing and bridge pin spacing at their ends. `POSE_PARAMS` names the pose parameters and their ranges.
- **Posing is moving, never rebuilding:** every moving part rides rigidly on one body (`model/mechanism.py`: its turns, lifts and slides), so a part's solid is posed by its body's transform. `piano check` (validate) fails if a posed part isn't its rest shapes moved with its body and slid with it across the keyboard, through every pose. A spring that changes shape is the exception, rebuilt between its seats per pose (#406).
- **A misfit is fixed or re-declared,** and a re-declared one says why in the join's `how`.
- **Parts that stand between notes move beside middle C's note** rather than having holes cut for them ([model.md](model.md)).
- **Kept as drawn, not redrawn:** the lid prop rail and the prop's hinge bracket, straight against the rim's curve (a real one is scribed to it; 3.4 and 3.0 mm); the tray spring, rigid until it's rebuilt per pose (up to 1.6 mm as the tray lifts); the string round its tuning pin, hitch pin and bridge pins; the soundboard's ribs, flat on top in plan under the sloping board (up to 1.1 mm into it across the slice, until their CAD part). The music rack hinge's leaf counts as let into its frame, the music rack prop's two hinges as hinged, and the hammer's shank and head as inlaid.

## Why and sources
- Joins or failures (2026-12-12, steps 3.1 and 3.2): the solids have no holes drilled, so a join is how a check knows an overlap is meant. The 3D check came before the moving parts so the key's stroke could be checked.
- Kinds and depths (step 4.1a, 2026-12-14; the owner approved the design, the classification is the agent's): 0.5 mm is the drawing's rounding and a little crush of felt. The kinds found four misfits, fixed rather than declared (the damper stop rail, the lyre braces' feet, the leg plate wedges).
- The old check (#120, 2026-12-15 to #312, 2026-12-21): every profile as a closed triangle mesh (prisms, rods' 8-sided tubes, the agraffe's mesh) and their common volume with manifold3d, over 0.01 mm³, a join's depth the thinnest side of the smallest box round what two parts share, in about 67 s. At rest it found 122 overlapping pairs, all declared. #312 removed it with the meshes: geometry is checked where it's exact, on the CAD solids (the owner, 2026-12-21), and parts not yet in CAD go unchecked until their epic.
- The rigid-pose check moved to validate (#312): it compared posed solids with rest solids moved; it now compares profiles, to 1e-6 mm, so #406 can pose solids by their bodies' transforms.
- What's left: cutting the notched joins' holes (the parts' CAD issues), and the springs rebuilt per pose (#406).
