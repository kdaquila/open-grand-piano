---
paths:
  - "blender/**"
---

# The Blender drawing and the Piano tab

The model's ground rules are in [model.md](model.md); how to open, view and render it is `/model-guide`.

- **Only Blender features whose result is known from the text:** meshes with their vertices and faces written out, collections, plain materials, named cameras, custom properties. No modifiers, Geometry Nodes, constraints or drivers.
- **Each part is one object,** in its material's colour, in its system's collection (case, lid and desk, keys, action, dampers, strings and soundboard, pedals, legs), with its facts (number, names, system, anchor, source, what it does) as custom properties.
- **The section views cut the solids:** each solid that crosses middle C's plane carries a sealed face there (its cut, never shown in 3D), and the section cameras clip to a hair-thin slab round it. Each part's cut lies a thousandth of a millimetre nearer than the one drawn before it, so where joined parts meet the drawing order decides which shows. A part wholly out of the cut is allowed by name.
- **A rod is drawn as an octagonal prism** between its two ends; the section views cut it at middle C's plane like any solid, so a front segment shows only where it crosses that plane. The self-test checks every rod's corners are drawn.
- **A mesh is drawn as given:** its vertices and faces in the model's order, flat shaded, no modifiers; where it crosses middle C's plane its cut is sealed like a prism's, each outline with the holes inside it (`shapes.nested`) triangulated on its own by `mathutils.geometry.tessellate_polygon`, which fills between outlines given side by side (the agraffe cut through its middle hole), and its triangles of no area (between points in a line) left out. The self-test checks each mesh's object holds its vertices in order (within 1e-6 mm, and Blender's 32-bit rounding away from the object's middle) and its faces as given, closed, with a cut of the model's area.
- **The section cameras' far clip doesn't take** in Workbench renders (found in #39; #298): only the near side of the slab is clipped. A solid's cut face hides what's beyond it, so prisms never showed it, but through a real hole a section view shows the hole's far wall in the cut's colour.
- **Posing rebuilds nothing:** every moving part rides rigidly on one body (`model/mechanism.py`), each body on a pivot at its pin (an empty, nested as the bodies ride on each other), and the Pose sliders turn, lift, slide or turn in 3D those pivots live as they drag. The shape sliders rebuild by themselves a moment after they stop.
- **Cameras hang from anchors:** each view (a `kit.Section` or `kit.Look`) names the anchor its subject hangs from and is written in the drawing's coordinates; `kit.make_cameras` moves it by that anchor's offset, as parts move, so a rebuild from a slider moves it with them. Never place a camera in moved coordinates (where the parts show at the defaults).
- **Self-test before handing over:** `uv run piano section --selftest` must pass after any change to the model or the Piano tab. When a change adds a slider, an operator, a view or a kind of part, extend `blender/selftest.py` to cover it. It checks every slider at its minimum and maximum builds valid parts, changes the drawing and puts every part where the model puts it, posed by its pivot, and renders every view as a thumbnail at the defaults, failing on any that is blank.
- **No test in a window:** the self-test is headless only, because a Blender window takes a place on the owner's screen. To see a problem only the window shows (a slider's feel, undo, a timer), write a throwaway script for that one problem (`--enable-event-simulate` and `Window.event_simulate`), run it once, and delete it; never commit one.
- **Check by rendering, not by reading:** `--render out.png --view <view>` (with `--set`) to look, before handing over. A new view goes in `blender/section.py`'s views and in `/model-guide`'s list.

## Why and sources
- Known features only (2026-12-09): the script is the only source of truth, so it must say exactly what each object is.
- The cut faces and the slab (step 3.3, 2026-12-12): one set of objects for both kinds of view ([model.md](model.md)).
- Each outline tessellated on its own (#121, 2026-12-15): the turned agraffe's cut parts into two outlines, the head above the middle hole and the rest, and given both at once the tessellation filled the hole between them (148 mm² for the model's 123); it also joined the collar's seat either side of the shank with flat triangles, which the self-test's check for collapsed faces caught.
- Pivots (steps 2.1 to 2.5, 1.4c): Blender turns a pivot as fast as a slider drags, where a rebuild can't; the general 3D turn came with the lid's opening (1.4c), the slide with the soft pedal (2.5).
- Anchored cameras and the blank-view check (#112, 2026-12-15): the cameras were fixed numbers while the parts moved with their anchors, so when step 1.5a set the Plate's default 22.3 mm below its drawn height the Agraffe view (24 mm wide) missed the hole and rendered blank, unnoticed. A render-based check covers whatever is drawn, prisms, rods or the meshes to come.
- No window: a test window takes a place on the owner's screen (the cabinet's self-test went headless for the same reason, PR #19).
