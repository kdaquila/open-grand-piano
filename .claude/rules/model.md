---
paths:
  - "model/**"
  - "blender/**"
  - "src/**"
  - "pyproject.toml"
---

# The reference piano: scope and ground rules

How to use the model: `/model-guide`. Each system's decisions are in its own rule: [string-path.md](string-path.md), [frame-soundboard.md](frame-soundboard.md), [shell-lid.md](shell-lid.md), [keys-action.md](keys-action.md), [dampers-pedals.md](dampers-pedals.md), [overlaps-joins.md](overlaps-joins.md); the drawing's in [blender.md](blender.md).

- **The script is the source of truth.** `model/` defines the piano in plain Python, with no `bpy`, so the FEM study and any other program can import it and the license line stays clear (`model/` CC BY 4.0, the code MIT); `blender/` only draws it. Never commit a `.blend`.
- **Units and axes:** millimetres, in the section's axes: x from the key slip's front face towards the tail, y up from the floor, z across the keyboard from middle C's plane (its middle string) towards the treble. `kit.at` turns a section point into Blender's metres (x across the keyboard, y towards the tail, z up), `kit.at3` a point in 3D.
- **Middle C only, for a while.** The section is cut along middle C (C4), the string the FEM study models, so the drawing and the simulation share one string, strike point and speaking length (the note as a parameter, #66; the whole keyboard, #65).
- **No two solids overlap unless `model/joins.py` declares them a join;** `uv run piano check` fails otherwise, at rest and through every pose ([overlaps-joins.md](overlaps-joins.md)).
- **A concert grand of its own design.** The starting size is a concert grand's (about 2.7 m, a Steinway D's 274 by 156 cm), but no maker's piano is copied: makers' measurements are starting points ([sources.md](sources.md)). Everything is parametric, so the size only picks the starting point.
- **Plausible working mechanisms, not a copy of one piano.** Every part a grand has, working, rather than any one piano to the millimetre: the more of it moves, the better unpublished sizes can be estimated from what has to fit. The key is pressed slowly through its stroke, never thrown ([keys-action.md](keys-action.md)).
- **One model, solids in 3D, seen two ways.** Every part is one solid; the 3D views show them whole, and the section views cut them at middle C's plane. There's no flat drawing, and the cut is the true one: a part beside middle C's note (the action's bracket, the black key top, the plate's strut) shows only in the 3D views.
- **Rods for what runs straight in 3D:** a wire or pin that runs neither along a shape's sweep across the keyboard nor in one plane (middle C's front segments fanning to the agraffe) is a `Rod` (`model/shapes.py`), straight between two points in 3D with its width.
- **Bands across the keyboard:** each part is swept across a band, set in `model/placement.py` or on its shapes: middle C's moving parts one note's share (13.9 mm, less 1 mm clearance); its white key top a white key's (23.5 mm) and C sharp's top beside it; the hammer as wide as its head; the frame, rails, soundboard and pedal works three notes wide; the case's cross members the inside of the case. Parts that stand between notes in a real piano (brackets, props, the strut) stand beside middle C's note.
- **Anchors:** each part hangs from an anchor (the key bed above the floor; the white keys and the plate above the key bed) and moves with it. A parametric part is placed relative to its anchor or to the string path. An anchor's default may differ from its drawn height (the Plate's does, [string-path.md](string-path.md)). Moving an anchor before its neighbours are parametric opens gaps; that's expected.
- **Port first, then parametric, system by system.** Parts still from the prototype keep its shapes, `src` "estimate", and hang from an anchor. A part made parametric gets its shapes from functions of named parameters (each with its kind, sourced or designed, its `src` and its `note`), keeps its number and name, and keeps connected parts fitting: if a measured anchor moves, the parts that touch it follow. A part the design no longer has is removed, and its number isn't reused.
- **Names are stable:** a part's object is `<number> <name>`, its number never changes, and new names come from [the glossary](../../docs/glossary.md); `uv run piano check` compares the glossary's parts tables with the data.
- **The model validates at every parameter's minimum and maximum,** one at a time; extreme combinations aren't promised to work (a low bridge with a steep downbearing and a long rear segment can put the hitch pin's plate below the soundboard).
- **Typed:** every function is annotated (mypy strict, against the fake-bpy-module stubs). Don't silence a stub error without a comment saying why the stubs are wrong there.

## Why and sources
- The project started 2026-12-09 as an open, cited reference grand, public from the first day with every value marked as sourced or estimate, so early drafts can't mislead. The section's layout follows the Steinway Model M section in Igrec's *Pianos Inside Out*, though nothing is traced from it ([sources.md](sources.md)).
- Port first (2026-12-09): the prototype's 159 parts came over as they were, so the whole piano showed from the first step; each system gets its parameters in its own step.
- Middle C (2026-12-09, 2026-12-10): the FEM study models C4, and once enough of its geometry is pinned down the work goes back to the FEM study. The note may become a parameter later, with the register's choices (damper felt, backscale) from a cited table.
- Concert size and its own design (2026-12-10): no maker publishes a full schematic, so the 3D model and the FEM study balance what the sources leave open; middle C speaks over 657 mm, as on a Steinway D.
- Working mechanisms (2026-12-11): fitting moving parts is how the unpublished sizes get estimated.
- 3D before the moving parts (2026-12-12): a flat section can't tell parts side by side from parts that collide, so the collision check needed depth first; the parts between notes moved beside middle C's note rather than having holes cut for them.
- One model (2026-12-12, step 3.3, the owner's choice of the true cut): one set of objects to build, pose and select, and orbiting away from a section view shows the real model.
- Rods (step 3.4a, PR #34, 2026-12-14): the fan needed the front segments to run at an angle in plan, which no sweep across the keyboard can draw.
- The bands (step 3.1): the keyboard's 52 white keys of 23.5 mm; a note's share of 13.9 mm.
