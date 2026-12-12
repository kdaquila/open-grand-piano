---
paths:
  - "blender/**"
  - "model/**"
  - "src/**"
  - "pyproject.toml"
---

# The model and its Blender drawing

Full guide: [README.md](../../README.md).

- **The script is the source of truth.** `model/` defines the piano (plain Python, no `bpy`, so the FEM studies and later the 3D model can import it); `blender/` only draws it. Never commit a `.blend`.
- **Units and axes:** the model is in millimetres, in the section's axes (x from the key slip's front face towards the tail, y up from the floor), and z across the keyboard from middle C's plane towards the treble. `kit.at` turns a section point into Blender's metres (x across the keyboard, y towards the tail, z up), `kit.at3` a point in 3D.
- **One model, seen two ways:** every part is one solid; the 3D views show the solids whole, and the section views cut them at middle C's plane (each solid carries a sealed face there, its cut, and the section cameras clip to a hair-thin slab round it). There's no flat drawing. A part's band across the keyboard is set in `model/placement.py` or on its shapes. No two solids may overlap unless `model/joins.py` declares them a join; `uv run piano check` fails otherwise.
- **Only Blender features whose result is known from the text:** meshes with their vertices and faces written out, collections, plain materials, named cameras, custom properties. No modifiers, Geometry Nodes, constraints or drivers.
- **A part made parametric** gets its shapes from functions of named parameters (each with its kind, sourced or designed, its `src` and its `note`), keeps its number and name, and is placed relative to an anchor (the string path, relative to the plate's). Keep connected parts fitting: if a measured anchor moves, the parts that touch it follow. A part the design no longer has is removed, and its number isn't reused.
- **Names are stable:** a part's object is `<number> <name>`, and its number never changes. New names come from [docs/glossary.md](../../docs/glossary.md); `uv run piano check` compares the glossary's parts tables with the data.
- **Self-test before handing over:** `uv run piano section --selftest` must pass after any change to the model or the Piano tab. When a change adds a slider, an operator or a kind of part, extend `blender/selftest.py` to cover it.
- **No test in a window:** the self-test is headless only, because a Blender window takes a place on the owner's screen. To see a problem only the window shows (a slider's feel, undo, a timer), write a throwaway script for that one problem (`--enable-event-simulate` and `Window.event_simulate`), run it once, and delete it; never commit one.
- **Check by rendering, not by reading:** `--render out.png --view <view>` (with `--set`) to look, before handing over.
- **Typed:** every function is annotated (mypy strict, against the fake-bpy-module stubs). Don't silence a stub error without a comment saying why the stubs are wrong there.
