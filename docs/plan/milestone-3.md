# Milestone 3: into 3D

The piano in 3D. Its first two steps come early, before milestone 2, because the collision check that milestone 2 runs through the key's stroke needs to know which parts sit side by side and which really meet.

## 3.1 A placeholder case, and middle C's slice in it
- **Axes:** x and y as in the section (x from the key slip's front face towards the tail, y up from the floor); z across the keyboard, from middle C's plane (its middle string) towards the treble.
- **The case:** the rim, the lid and its front flap drawn in plan and swept up to their heights in the section, at a Steinway D's published length and width (274 by 156 cm, Steinway UK); the keyboard (52 white keys of 23.5 mm) centred in it. The bent side is a design that meets middle C's plane where the section has the tail. A placeholder until step 1.4.
- **The legs:** the section's leg, copied to the case's two front corners and its tail (places by design); the key bed's end block copied to either end of the keyboard.
- **Middle C's slice:** every other part swept across a band: middle C's moving parts (its key, action and damper) one note's share (13.9 mm, less 1 mm clearance); its white key top a white key's, and C sharp's black key top beside it; the hammer as wide as its head; the frame, rails, soundboard and pedal works a slice three notes wide; the case's cross members (the key slip, fallboard, stretcher, belly rails, music desk) the inside of the case.
- **The strings:** middle C's three strings 4.6 mm apart, each with its own tuning pin, hitch pin and pair of bridge pins (front pin on the string's bass side, rear on its treble side). The side bearing's angle waits for a later step.
- **The section:** unchanged, but drawn from the same parts: it shows what lies in middle C's slice, so the legs and end blocks are 3D only.
- **Views:** three 3D views (the whole piano, middle C's slice, the hammer and strings), the inner two without the lid.
- **Overlaps:** `uv run piano check` reports how many pairs of parts overlap in 3D (`python -m model.overlaps --list` names them), without failing yet.

**Acceptance checks**
- The rim's outside meets middle C's plane at the section's tail (1702 mm). (Superseded in step 1.4a: the rim is now a D's, and middle C's plane meets it at the tail, 2,695 mm behind the key slip; 2,677 since 1.4b put the rim inside the lid's outline.)
- `uv run piano check` and `uv run piano section --selftest` pass.

## 3.2 No overlaps
- **Joins declared:** where two parts are meant to share space (a pin driven into its rail, a screw in its part, a hinge's halves on one centre pin), `model/joins.py` names the pair and how they meet. The solids have no holes drilled, so a join is how the check knows the overlap is meant.
- **Side by side:** parts that stand between notes in a real piano move beside middle C's note: the action's and the sostenuto rod's brackets, the key stop rail's prop, the plate's strut and its nose bolt. The key slip and the fallboard span the keyboard between the end blocks; the fallboard's flanges are let into the end blocks; the lid's two props sit side by side; the lyre has two posts, a brace behind each, with the pedal and its rod between them.
- **Redrawn to fit** (all estimates or designs):
  - the key rests on the balance rail's bearing and the back rail's cloth, its front 6.5 mm above the front rail's punching, and ends 1 mm in front of the damper's underlever tray instead of running under it
  - the pinblock ends 2 mm in front of the hammer's flange, and the plate's nose behind it is 2 mm above the flange at rest and the shank at the strike; the drop screw hangs from the flange's front
  - the bridge's cap is notched where the string falls away behind the rear pin, and the damper's felt sits on the sloping string
  - at the tail, where the rim crosses middle C's slice on a slant, the plate and the soundboard end 1 mm inside it, the soundboard rests on the inner rim, and the beam is 50 mm wide and runs to the rim's inside; the back bottom is drawn in plan under the tail
  - the lid is flat, resting on its buttons on the rim and on the lid prop rail's felt; the front legs are shorter, hanging under the key bed rather than the back bottom
  - felts and small parts nudged to sit on what they touch
- **The check:** outlines overlap where they share more than 0.01 mm² (less is the drawing's rounding); any overlap that isn't a join fails `uv run piano check`, and so does a join that no longer overlaps.

**Acceptance checks**
- `uv run piano check` passes with no overlaps; `uv run piano section --selftest` passes.

## 3.3 The section, cut from the solids
- **One model:** every part is one solid in Blender; the flat drawing, its own collections and its own floor are gone.
- **Section views cut the solids at middle C's plane:** each solid that crosses the plane carries a sealed face there (its cut, which never shows in 3D), and the section cameras clip to a hair-thin slab round it, so they see each part's cut in its own colour. Each part's cut lies a thousandth of a millimetre nearer than the one drawn before it, so where joined parts meet, the drawing order still decides which shows.
- **The true cut** (the owner's choice): only what middle C's plane cuts shows in the section views. Parts beside middle C's note (the action's and the sostenuto rod's brackets, the black key top, the plate's strut and nose bolt nut, a bridge pin, the key stop rail's prop, the lid props, the music rack's stop and prop hinge) and the other two strings' pins show only in 3D.
- **Poses, the case switch and the views** work as before, on the one set of objects.

**Acceptance checks**
- The section views match the flat drawing's renders, but for the parts beside middle C's note.
- `uv run piano check` and `uv run piano section --selftest` pass.

## 3.4 Middle C's string supports in 3D, for the FEM
What the FEM study's string model needs from the reference piano ([fem-study-plan.md](../fem-study-plan.md),
Support geometry; its plan's session A), in two steps. The research and every dimension call are in
[string-supports.md](../research/string-supports.md).

### 3.4a The fan and the agraffe's holes
- **A rod solid** (`model/shapes.py`): a wire or pin straight between two points in 3D, for parts that run
  neither along a section shape's sweep nor in one plane. Blender draws it (its cross-section an octagon), the
  section views cut it at middle C's plane, and the overlap check slices it every 0.2 mm square to the other
  solid's sweep. A rod's joins, like those between solids drawn in different planes, aren't measured yet (how
  deep the wire sits on the agraffe's hole or the felt): step 4.1b. The self-test checks every rod's corners are drawn.
- **The agraffe's holes 3.0 mm apart** (the Steinway D poster and the owner's photo), so the unison widens from
  3.0 mm at the agraffe to 4.6 mm at the bridge; each hole's axis in plan halves its wire's sideways turn.
- **The pin field:** four rows over the D's 65 mm, a lattice that repeats every four notes, the strings in
  lanes that keep each 0.5 mm or more clear of every other string's coil (each string leaves its pin's treble
  side) and the pins at least 18.5 mm apart (`string_path.lane`, `pin_field`). Middle C's pins stand 155, 90
  and 112 mm in front of the agraffe (bass, middle, treble), so its strings fan −2.7°, +1.6° and +0.7°, and
  turn 2.8°, 1.6° and 0.9° sideways at the agraffe (41, 28 and 22 N on the holes). The frontLength slider is now
  the field's middle (122.5 mm, from 115). Each string coils three turns round its pin.
- **What follows:** the soft pedal's shift reads the unison where the hammer strikes (3.19 mm apart), so it
  grows from 2.35 to 3.76 mm, and the pedal's travel from 8.3 to 13.1 mm, the clearances still 0.45 mm each side;
  the damper's wedge felts narrow to fit the strings where they're closest; the plate's strut stands 1 mm beyond
  the shifted hammer (10.8 mm across, from 9.2).
- **Seen:** two 3D views, **3D: pin field and agraffe** and **3D: agraffe**. The section views show the front
  segments only where they cross middle C's plane (the true cut): the middle string's first 20 mm or so.
- **The report** gives each string's pin, fan, turns and force at the agraffe, the unison's spacing at the
  agraffe, the strike and the bridge, and the pin field's tightest clearances. `string_path.strings_3d` gives
  each string's path from its coil to the front bridge pin, for the FEM's file (its session B).

**Acceptance checks**
- Every string clears every other string's coil and the pins stand 18 mm or more apart, at the wire slider's
  ends too (`uv run piano check`'s model data).
- `uv run piano check` and `uv run piano section --selftest` pass.

### 3.4b The bridge pins' lean, the cap and friction (next)
- The bridge pins leaning sideways, their tops over the string, as rods: 20° (Igrec's 20-30° and the
  technicians' 15-20° meet there), bisecting the wrap; the 7.5° lean along the string kept.
- The cap graphited (Steinway's specification); the notch's edge at the pins almost vertical, eased to a 0.5 mm
  radius (a design: no source gives one).
- Friction for each pair, a central value and a range with their sources, as model data the FEM's file carries.
- The FEM plan's Support geometry brought up to date.

## Later
- Real solids, note by note, and the whole keyboard, after milestone 2 and steps 1.3 to 1.5.
