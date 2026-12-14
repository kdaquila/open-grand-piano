# Milestone 4: fits and finish

Later: after step 1.5 (the keys). Recorded at the owner's request (2026-12-13); not planned in detail yet. It makes the model's joins real fits rather than declared overlaps, and its 3D views clean.

## 4.1 Typed joins
- **Each declared join gets a kind and its geometry.** Today `model/joins.py` lists about 120 overlaps that are allowed, each with only a sentence saying how the parts meet. Each would get a kind (a press-fit pin, a glued tenon, a screw, a hinge pin, a seated felt) and its geometry (its axis and depth).
- **Real holes and seats where they're cheap:** the host part gets the hole or seat, so the join becomes a contact rather than an overlap, and the overlap check can grow stricter.
- **How to start:** classify the joins automatically from their parts and descriptions, with the owner reviewing the odd ones.
- **Expect misfits:** a stricter check will likely turn up parts the joins were hiding, each to be fixed or re-declared.

## 4.2 Proud ends
- The visible ends of inserted parts (pin heads, screw heads, the tuning pins' coils) stand proud of their hosts by a set amount, so no two faces are coplanar and the 3D views have no z-fighting.

## 4.3 Springs between their seats
- The springs are rebuilt for each pose between their two seats, so they stretch and compress instead of turning rigidly with a pivot:
  - the repetition spring (37);
  - the underlever tray's spring (50);
  - the soft pedal's return spring (`model/shift.py`).
- This needs a light path in Blender that rebuilds a mesh when the pose changes.
- **Not here:** the springs' rates and forces (a sourced rate, free length and preload) go with milestone 2's touch-weight item.
