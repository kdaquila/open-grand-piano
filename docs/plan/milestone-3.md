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
- The rim's outside meets middle C's plane at the section's tail (1702 mm).
- `uv run piano check` and `uv run piano section --selftest` pass.

## 3.2 No overlaps
- Every overlap from 3.1 resolved: joins declared (a pin in its rail, a capstan in its key), parts that sit side by side moved apart across the keyboard, and parts that don't fit redrawn.
- Then any overlap fails the check.

## Later
- Real solids, note by note, and the whole keyboard, after milestone 2 and steps 1.3 to 1.5.
