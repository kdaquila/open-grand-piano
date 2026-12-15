# Milestone 4: fits and finish

Recorded at the owner's request (2026-12-13); started 2026-12-14 with step 4.1a. It makes the model's joins real fits rather than declared overlaps, and its 3D views clean.

## 4.1 Typed joins
- **Each declared join gets a kind and its geometry.** Today `model/joins.py` lists about 120 overlaps that are allowed, each with only a sentence saying how the parts meet. Each would get a kind (a press-fit pin, a glued tenon, a screw, a hinge pin, a seated felt) and its geometry (its axis and depth).
- **Real holes and seats where they're cheap:** the host part gets the hole or seat, so the join becomes a contact rather than an overlap, and the overlap check can grow stricter.
- **How to start:** classify the joins automatically from their parts and descriptions, with the owner reviewing the odd ones.
- **Expect misfits:** a stricter check will likely turn up parts the joins were hiding, each to be fixed or re-declared.

### 4.1a Each join's kind (done, PR 28)
- **What it does:** every join in `model/joins.py` has a kind, and `model/overlaps.py` fails a join whose parts overlap more than its kind allows, at rest and in every pose it presses to: a **contact** deeper than 0.5 mm, or an **inserted** or **inlaid** part swallowing its host (every one of the host's solids inside it). **Hinged**, **notched** and **drawn** joins are only checked to overlap. The kinds are explained at the top of `joins.py`.
- **The inserted rule changed from the proposal:** it said an inserted part's overlap may be no thicker than the part, which always holds (the overlap lies inside it), so the check asks instead that it not swallow its host.
- **How deep:** the thinnest side of the box round the two outlines' common area, square to the axes or the smallest at any angle, or the bands' overlap across the keyboard, whichever is least. The box square to the axes alone overstated slivers along a slanting face (the prop rail against the rim's curve read 20.8 mm; it is 3.4).
- **The count:** 122 joins (126 before the four removed below; the pedal joins are made once per pedal): 59 inserted, 21 notched, 18 inlaid, 15 hinged, 6 drawn, 3 contact.
- **Misfits found and fixed:**
  - the damper stop rail's maple ran 2 mm into the spruce belly rail: it now ends at the rail's face (552.4 mm), its felt as before, so the stop sits where it did (the damper's free play unchanged);
  - the lyre braces' feet were drawn inside the lyre posts (18 mm deep): each brace now ends at its post's back face, where it's bolted on;
  - the leg plate wedges hung 2.4 mm below the leg plate into the leg tops: raised 2.4 mm, inside the plate's band.
  Their four joins only touch now, so they're gone.
- **Re-declared rather than moved (the agent's calls, for review):** the prop rail and the prop's hinge bracket as drawn (straight against the rim's curve); the tray spring in its tray as drawn, until 4.3; the music rack hinge's leaf as let into the frame; the music rack prop's two hinges as hinged; the hammer's shank and head as inlaid (the tenon in the head, whose cross pin sits inside the shank).
- **Left for 4.1b:** the 21 notched joins (`python -m model.overlaps --notched`), and the 12 joins between solids drawn in different planes (the plate bolt, the nose bolt, the ribs, the spine hinge's knuckle, the shift crank's and the return spring's arms through the key bed), which can't be measured yet.

### 4.1b Holes and seats (next)
- Cut the notched joins' holes, slots and seats, so they become contacts or inserted parts; measure the joins across two planes.

## 4.2 Proud ends
- The visible ends of inserted parts (pin heads, screw heads, the tuning pins' coils) stand proud of their hosts by a set amount, so no two faces are coplanar and the 3D views have no z-fighting.

## 4.3 Springs between their seats
- The springs are rebuilt for each pose between their two seats, so they stretch and compress instead of turning rigidly with a pivot:
  - the repetition spring (37);
  - the underlever tray's spring (50);
  - the soft pedal's return spring (`model/shift.py`).
- This needs a light path in Blender that rebuilds a mesh when the pose changes.
- **Not here:** the springs' rates and forces (a sourced rate, free length and preload) go with milestone 2's touch-weight item.
