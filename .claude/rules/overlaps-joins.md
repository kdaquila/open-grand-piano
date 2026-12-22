---
paths:
  - "model/joins.py"
  - "model/poses.py"
  - "model/mechanism.py"
  - "model/placement.py"
  - "cad/overlaps.py"
  - "cad/posing.py"
  - "tests/test_overlaps.py"
---

# Overlaps, joins and poses

Which parts are meant to meet, the poses the mechanisms press to, and the exact check that measures them on the CAD solids (`cad/overlaps.py`, in `uv run piano check`). How to read its output is `/model-guide`.

- **An overlap is either a join or a failure,** and a join whose parts don't meet is a failure too. Parts meant to touch or share space (a pin in its rail, a hinge on its centre pin, a key resting on its bearing) are declared in `model/joins.py`, each with its kind and how they meet; parts not yet in CAD go unchecked until their epic, and there's no check on the profiles.
- **Exact, on the solids:** every pair of solids is taken (each solid of a part of several, `<number> <name> [k]`, and two solids of one part too); pairs whose bounding boxes come within the widest reach (1 mm) are measured. `BRepExtrema_DistShapeShape` first, face by face, nearest boxes first, stopping once no pair of boxes left is nearer than the least found (`shapes_apart`: exact, and a string against the bridge takes 0.01 s, not 12); a boolean `common` only where the distance is 0 or one solid lies wholly inside the other (the distance between two boundaries doesn't see nesting: a classifier does). Never tessellate to check.
- **The kinds' fits** (`joins.FIT`; every hole, recess, notch and slot is cut in an exact solid, so each kind is a fit):
  - **contact, inlaid:** meet within `TOUCH`, 0.01 mm, and overlap no deeper than `CONTACT_DEPTH`, 0.5 mm (a felt's crush, a wire bearing on its round).
  - **inserted, hinged, notched:** meet within `CLEARANCE`, 1.0 mm (a clearance fit's gap), and overlap no deeper than 0.5 mm (a driven pin's or a thread's interference).
  - **drawn:** meet within 0.01 mm and overlap any depth, its reason given in `how`.
  - Anything else overlapping by more than 1e-6 mm³ (a boolean's rounding) fails; touching without a join is fine.
- **An overlap's depth** is its volume over the smaller of the two areas that bound it, the one on each solid's surface alone (from the boolean's history; flush faces count for neither): exact for a slab or a tube (a crush, an interference), as deep as it's sunk for a wire or pin pushed into a part, infinite for a solid wholly inside another; only a corner sunk into a corner reads a third of its depth.
- **Joins meet at rest and in every pose:** a join's parts must meet in each pose that moves one of them, through any pair of their solids.
- **The poses** (`model/poses.py`): rest, then the key through its stroke (and either side of where the jack trips), the sustain pedal through its travel, alone and with the key held, the sostenuto's orders, the soft pedal alone, with the key and with the sustain pedal, the key with the soft pedal held, and the lid on each stick: 122. `POSE_PARAMS` names the pose parameters and their ranges. The keyboard anchor's ends (`anchored_poses`) and the strings' (`string_ends`) are parameters' ends, not poses: the check doesn't play them yet (#421).
- **Posing is moving** (`cad/posing.py`): every moving part rides rigidly on one body (`model/mechanism.py`), so its solid is moved by its body's transform, one `gp_Trsf` as a location, its geometry shared: the section's turns and lifts, the turns across the keyboard and the slide, or the lid's turns in 3D, all between its anchor's lift and its inverse. `piano check` (validate) fails if a posed part isn't its rest shapes moved with its body, and `tests/test_overlaps.py` that the transforms move the model's parts the same, to 1e-4 mm (a path's points are written to 4 places).
- **Springs are rebuilt:** a spring that changes shape between poses (37, 50, 90A) declares a `Spring` on its `cad/artifacts.py` part, its two seats (a point on a body, or on none) and how to build it between them; each pose rebuilds it between its seats as posed, so its contacts are measured, never declared as drawn. A spring that only turns on its pin (2A) is moved like any part.
- **Cheapest first:** rest measures every near pair; a pose measures only pairs with a solid it moved, and a pair once for each way its two solids stand to each other (two solids moved together stand as at rest). The check prints each pair's time (`python -m cad.overlaps --times` lists them all) and each spring's rebuilds.
- **The 2-minute stop rule:** the check stops and fails past `BUDGET`, 120 s. Then bring the owner the choice: fewer poses, the full sweep only in CI, parallel workers, or another way.
- **A misfit is fixed or re-declared,** and a re-declared one says why in the join's `how`.
- **The strings (62) only touch things:** a contact with each of the agraffe (63), the bridge (80) and its pins (79), both felts (62A, 62B) and the hitch pins (77), measured; with the tuning pins (64) and the plate (73), measured once those are CAD (#323).
- **Parts that stand between notes move beside middle C's note** rather than having holes cut for them ([model.md](model.md)).
- **Kept as drawn in the profiles, for their CAD parts to settle:** the lid prop rail and the prop's hinge bracket, straight against the rim's curve (a real one is scribed to it); the tray spring, rigid until its CAD part is rebuilt per pose; the soundboard's ribs, flat on top in plan under the sloping board. The music rack hinge's leaf counts as let into its frame, the music rack prop's two hinges as hinged, and the hammer's shank and head as inlaid.

## Why and sources
- Joins or failures (2026-12-12, steps 3.1 and 3.2): the profiles have no holes drilled, so a join is how a check knows an overlap is meant. The 3D check came before the moving parts so the key's stroke could be checked.
- Kinds (step 4.1a, 2026-12-14; the owner approved the design, the classification is the agent's): 0.5 mm was the drawing's rounding and a little crush of felt. The kinds found four misfits, fixed rather than declared.
- The old check (#120 to #312, 2026-12-21): every profile as a triangle mesh and their common volume with manifold3d, a join's depth the thinnest side of the smallest box round what two parts share, about 67 s. #312 removed it: geometry is checked where it's exact, on the CAD solids (the owner, 2026-12-21).
- The exact check (#406, 2026-12-21, built in batch mode; the fits, tolerances and depth are the agent's, for the owner's review): distances before booleans because booleans on touching faces are fragile and slow, and most pairs never touch (settled with the owner while planning #312). The kind names stay, so the classification the owner approved stands; on exact solids they collapse to two fits, touching and seated, as every hole is cut. The old depth (the box round the overlap) and the mean thickness (twice the volume over the area, tried first) both read a wire sunk 4 mm into its seat as about its radius deep; the depth from each solid's own bounding area reads it as sunk. `TOUCH` is the agraffe's wire-to-bore tolerance (`cad/check.py`); `CLEARANCE` covers a drilled clearance hole's gap (a hole up to 2 mm over its pin) and sets the pairs' margin.
- Springs posed by rebuild (the owner, 2026-12-21): a spring rebuilt between its seats is the shape it is in that pose, where a rigid one would be declared as drawn and its contacts left unmeasured. A test coil rebuilds in about 10 to 20 ms.
- Speed (#406, measured 2026-12-21): with the agraffe alone there are no pairs, and the check takes about 0.6 s after its imports (the agraffe built, 122 poses solved); test pairs measure in 1 to 200 ms each. On the whole string epic (#411, 2026-12-22): 16 solids, 51 pairs within 1 mm, no pose moves any, 4.1 s of measuring, 5.4 s in all with the parts built; the slowest pairs are the strings with the agraffe (0.4 s each), then strings with each other (0.15-0.3 s) and with the rear felt (0.13 s). Before the distance went face by face, the strings' pairs alone took about 95 s.
