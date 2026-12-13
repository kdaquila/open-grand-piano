---
paths:
  - "models/**"
  - "src/**"
  - "pyproject.toml"
---

# The Blender cabinet models

Full guide: [README.md](../../README.md), *The Blender models*.

- **The script is the source of truth.** A `.blend` the owner sends is a proposal: run `uv run cabinet <model> <file.blend> --inspect`, read what changed, and fold it into the script as parameters or new parts. Never commit a `.blend`.
- **Only Blender features whose result is known from the text:** meshes with their vertices and faces written out (the `kit.py` shapes), empties as hinges, collections, Principled BSDF materials (with image textures, or procedural shader node trees written out in the script: texture nodes, maths, map range, mix, bump, bevel, ambient occlusion), named cameras, custom properties. No modifiers, Geometry Nodes, constraints or drivers.
- **Materials from first principles:** a new material starts from the real material's physical values and takes its look from `kit.py`'s layers (smudges, wear, dust, bump), not from photos wrapped onto it. Photos are references, in `references/` (see its README); never commit an image found online (the CC0 textures in `textures/` are the one exception; see the root `sources.md`).
- **Look at a layer on its own:** each layered material names its masks ("smudge mask", "wear mask", "dust mask"); wiring one to an Emission shader in a scratch render shows exactly where the layer lands.
- **Model coordinates:** write parts in the three.js axes (x across, y up, z towards the player, metres) and let `kit.bv` convert. Rotate hinges with `kit.set_rotation`.
- **Object names are unique and stable:** `--inspect` matches parts by name. A hinge empty is `<part> hinge`.
- **Self-test before handing over:** `uv run cabinet <model> --selftest` must pass after any change to the scripts or the Piano tab. It also catches errors Blender only prints. A failure is a bug to fix, not to work around. When a change adds a switch, an operator or a kind of part, extend `selftest.py` to cover it.
- **No test in a window:** the self-test is headless only, because a Blender window takes a place on the owner's screen. To see a problem only the window shows (a switch's feel, undo, a timer), write a throwaway script for that one problem (`--enable-event-simulate` and `Window.event_simulate`), run it once, and delete it; never commit one.
- **Check by rendering, not by reading:** `--report` for the checks, `--render out.png --view <camera>` (with `--state` and `--set`) to look, before handing over.
- **Typed:** every function is annotated (mypy strict, against the fake-bpy-module stubs). `uv run cabinet check` runs ruff and mypy without Blender; `uv run cabinet format` formats. Don't silence a stub error without a comment saying why the stubs are wrong there.
