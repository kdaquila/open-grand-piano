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
- **Units and axes:** the model is in millimetres, in the section's axes (x from the key slip's front face towards the tail, y up from the floor). `kit.at` turns a section point into Blender's metres (x across the keyboard, y towards the tail, z up).
- **Only Blender features whose result is known from the text:** meshes with their vertices and faces written out, collections, plain materials, named cameras, custom properties. No modifiers, Geometry Nodes, constraints or drivers.
- **A part made parametric** gets its shapes from functions of named parameters (with `src` and `note` on each parameter), keeps its number and name, and stops hanging from an anchor. Keep connected parts fitting: if a measured anchor moves, the parts that touch it follow.
- **Names are stable:** a part's object is `<number> <name>`, and its number never changes. New names come from [docs/glossary.md](../../docs/glossary.md); `uv run piano check` compares the glossary's parts tables with the data.
- **Self-test before handing over:** `uv run piano section --selftest` must pass after any change to the model or the Piano tab. When a change adds a slider, an operator or a kind of part, extend `blender/selftest.py` to cover it.
- **Check by rendering, not by reading:** `--render out.png --view <view>` (with `--set`) to look, before handing over.
- **Typed:** every function is annotated (mypy strict, against the fake-bpy-module stubs). Don't silence a stub error without a comment saying why the stubs are wrong there.
