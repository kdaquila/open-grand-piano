# The cabinet

> The cabinet of [open-grand-piano](../README.md), in `cabinet/` since 2026-12-13 (it was the [piano-lab-cabinet](https://github.com/kdaquila/piano-lab-cabinet) repository, whose links to its pull requests still work). It's the chain's last link: an exquisite virtual piano still needs a home that looks like furniture, not a studio. Every command below runs from `cabinet/`.

Furniture for a digital piano: a cabinet that holds a MIDI keyboard, a small PC, an amplifier, an audio interface and speakers, and looks like a piano in a living room, not like a studio. It was made for [piano-lab](../engine/README.md), the physically modelled piano in `engine/`, but nothing in it depends on piano-lab: it suits any piano software, or a keyboard's own sound played through the cabinet's speakers.

The designs are 3D models built by scripts: **the script is the source of truth**. Claude writes and changes the scripts; the owner looks at the model, changes it and points at things in Blender itself, and Claude folds those changes back into the scripts.

There are two concepts: a **short grand**, the front half of a baby grand cut off short at the back, built in Blender ([models/grand.py](models/grand.py)), where the work now goes; and the **upright**, paused, kept as an interactive three.js page ([cabinet-model.html](cabinet-model.html)) so it can be revived.

| The upright, closed | X-ray (front panels see-through) |
|---|---|
| ![The cabinet, closed, in walnut with sheet music on the shelf](cabinet-closed.jpg) | ![The same view with the fabric and upper panel see-through, showing the gear inside](cabinet-xray.jpg) |

## Working on it
- **Setup** (Windows): [uv](https://docs.astral.sh/uv/) (`winget install --id astral-sh.uv --exact`) and [Blender](https://www.blender.org/) 5.3 or newer.
- **Open the short grand:** `uv run cabinet grand`. Check: `uv run cabinet check` (no Blender needed) and `uv run cabinet grand --selftest`.
- **The upright's three.js page** loads its textures over http: run `uv run python -m http.server` from `cabinet/` and open `http://localhost:8000/cabinet-model.html` (it needs an internet connection for its pinned libraries).
- **How to use the models** (the Piano tab, showing Claude a change, rendering, the self-test, the three.js page) is the `/cabinet-guide` skill: open the repository in [Claude Code](https://claude.com/claude-code) and ask.
- **The decisions**, with their reasons and sources, are the topic rules in [.claude/rules/](.claude/rules/); **the work** is [the issues labelled `piano-furniture`](https://github.com/kdaquila/open-grand-piano/issues?q=is%3Aissue+is%3Aopen+label%3Apiano-furniture).

## Textures
All in [textures/](textures/), used by the Blender models and the three.js model alike, all **CC0** (public domain, no attribution needed; listed here anyway). The ambientCG maps and the veneer scans were re-encoded smaller.

| Files | Used for | Source |
|---|---|---|
| `walnut_veneer_02_*_2k.jpg` | Walnut finish | [Walnut Veneer 02](https://polyhaven.com/a/walnut_veneer_02), Poly Haven |
| `silver_oak_veneer_01_*_2k.jpg` | Silver oak finish | [Silver Oak Veneer 01](https://polyhaven.com/a/silver_oak_veneer_01), Poly Haven |
| `laminate_floor_02_*_1k.jpg` | Floor | [Laminate Floor 02](https://polyhaven.com/a/laminate_floor_02), Poly Haven |
| `fabric030_*_1k.jpg` | Speaker fabric | [Fabric 030](https://ambientcg.com/a/Fabric030), ambientCG |
| `metal009_*_1k.jpg` | Brushed brass (bumps and glossiness; the colour is the material's) | [Metal 009](https://ambientcg.com/a/Metal009), ambientCG |
| `lebombo_2k.exr` | Room light and reflections | [Lebombo](https://polyhaven.com/a/lebombo), Poly Haven |
