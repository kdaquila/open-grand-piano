---
paths:
  - "models/**"
  - "src/**"
  - "pyproject.toml"
---

# The Blender cabinet models

How to open, view, render and check the models: the `/cabinet-guide` skill. The short grand's design: [short-grand.md](short-grand.md); materials and rendering: [materials.md](materials.md).

- **The script is the source of truth.** A `.blend` the owner sends is a proposal: run `uv run cabinet <model> <file.blend> --inspect`, read what changed, and fold it into the script as parameters or new parts. Never commit a `.blend`.
- **Only Blender features whose result is known from the text:** meshes with their vertices and faces written out (the `kit.py` shapes), empties as hinges, collections, Principled BSDF materials (with image textures, or procedural shader node trees written out in the script: texture nodes, maths, map range, mix, bump, bevel, ambient occlusion), named cameras, custom properties. No modifiers, Geometry Nodes, constraints or drivers.
- **Materials from first principles:** a new material starts from the real material's physical values and takes its look from `kit.py`'s layers (smudges, wear, dust, bump), not from photos wrapped onto it. Photos are references, in `references/` (see its README); never commit an image found online (the CC0 textures in `textures/` are the one exception; see the root `sources.md`).
- **Look at a layer on its own:** each layered material names its masks ("smudge mask", "wear mask", "dust mask"); wiring one to an Emission shader in a scratch render shows exactly where the layer lands.
- **Model coordinates:** write parts in the three.js axes (x across, y up, z towards the player, metres) and let `kit.bv` convert (Blender's z is up and the player stands on the −y side, so its Front view looks at the keys). Rotate hinges with `kit.set_rotation`.
- **Every part's origin is the middle of its bounding box,** and its faces shade smooth except where they meet at more than 30°, which become sharp edges: set in the mesh data, not by a modifier.
- **The parameters are the design:** every design dimension is a parameter in centimetres or degrees, in folders by part; derived dimensions follow from them and are listed, not set. A design rule becomes a check (a margin, the minimum wanted, the rule).
- **Object names are unique and stable:** `--inspect` matches parts by name. A hinge empty is `<part> hinge`.
- **Self-test before handing over:** `uv run cabinet <model> --selftest` must pass after any change to the scripts or the Piano tab. It also catches errors Blender only prints. A failure is a bug to fix, not to work around. When a change adds a switch, an operator or a kind of part, extend `selftest.py` to cover it.
- **No test in a window:** the self-test is headless only, because a Blender window takes a place on the owner's screen. To see a problem only the window shows (a switch's feel, undo, a timer), write a throwaway script for that one problem (`--enable-event-simulate` and `Window.event_simulate`), run it once, and delete it; never commit one.
- **Check by rendering, not by reading:** `--report` for the checks, `--render out.png --view <camera>` (with `--state` and `--set`) to look, before handing over.
- **Typed:** every function is annotated (mypy strict, against the fake-bpy-module stubs). `uv run cabinet check` runs ruff and mypy without Blender; `uv run cabinet format` formats. Don't silence a stub error without a comment saying why the stubs are wrong there; where the stubs can't know a value (enums Blender fills at runtime, such as colour spaces and render engines), say so in a comment.

## Why and sources
- **Only features whose result is known from the text:** modifiers, Geometry Nodes, constraints and drivers depend on evaluation the script can't see, so Claude couldn't know what the scene holds.
- **The script is the source of truth, both ways:** the owner looks at the model, changes it and points at things in Blender itself, and Claude folds those changes back into the script (`--inspect`).
- **Stubs:** there is no Blender 5.3 stub package yet, so the pinned fake-bpy-module stubs come from a daily build close to 5.3; the headless runs remain the final word on what 5.3 accepts.
- **Headless self-test** (2026-12-13, as the reference piano's since 2026-12-12): its window half opened Blender on the owner's screen.
- **Moved to Blender from three.js** so the design can be worked on in both directions; the short grand has moved, the upright waits ([upright.md](upright.md)).
