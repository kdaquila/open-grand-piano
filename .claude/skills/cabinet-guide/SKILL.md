---
name: cabinet-guide
description: "How to open, view, change, render and check the cabinet's models (cabinet/): setup, the commands, the short grand's Piano tab (views, finishes, checks, derived dimensions, parameters, material sliders), showing Claude a change through a saved .blend and --inspect, the headless options (--report, --render, --set, --state, --save), what the self-test covers, and the upright's three.js page. Use when asked how to see, use, render or check the cabinet."
---

# Using the cabinet's models

Everything runs from `cabinet/`, its own uv project. The design decisions are the rules in `cabinet/.claude/rules/` (`short-grand.md`, `upright.md`, `materials.md`, `blender-models.md`).

## Setup (Windows)
- **uv**: `winget install --id astral-sh.uv --exact` (it fetches the Python it needs).
- **Blender** 5.3 or newer, found under `Program Files\Blender Foundation` (the newest version there) or wherever the `BLENDER` environment variable points. The quality check doesn't need it.

## Commands
| Command | What it does |
|---|---|
| `uv run cabinet grand` | Opens the short grand in Blender, built, with the **Piano** tab open in the sidebar (N if hidden); click the splash screen away |
| `uv run cabinet grand my-idea.blend` | Opens a saved file as it was saved, with the Piano tab, without rebuilding |
| `uv run cabinet grand --selftest` | Tests the model and its Piano tab, headless |
| `uv run cabinet check` | The gate: formatting (checked, never changed), ruff, mypy strict against Blender's stubs. No Blender needed |
| `uv run cabinet format` | Reformats the Python |

## The Piano tab
- **Rebuild** builds the model again from the parameters, replacing every part and any hand edits; changing a parameter doesn't rebuild by itself, so hand edits aren't lost by accident. **Reset parameters** puts every parameter back to its default (then Rebuild).
- **View:** the moving parts (**Fallboard** open or closed, **Lid** closed or open on its prop, **Music desk** up or folded), what stands **On the music desk** (nothing, a phone, a tablet, sheet music), the **Finish** (walnut, silver oak, polished black) and **Show wall**. They change the model at once, without a rebuild. Camera buttons: three-quarter, player, front, side, top, and a close look at the music desk.
- **Checks** turn the design rules into margins ("the tablet fits the music desk"): the margin, then the minimum wanted, then the rule. A failing check turns red and the heading counts failures, so the panel starts folded: open it to see which. **Derived** lists the dimensions that follow from the parameters. Both update on Rebuild.
- **The parameter folders** (Case, Bent side, Arms and keyslip, ...): every design dimension in centimetres and degrees. Right-click a value, *Reset to Default Value*, to put one back.
- **Materials:** a folder per layered material with its sliders; these change the material as they move, with no Rebuild: watch them in the Rendered view. To see where a layer lands, wire its mask to an Emission shader in a scratch render.
- Blender's own tools do the rest: X-ray (Alt+Z), Material Preview and Rendered views, F12 for a still, the Measure tool. On a CPU the Rendered view takes a few seconds to clear after each change; Material Preview stays quick. Wear needs Cycles (EEVEE has no Bevel node).

## Showing Claude a change
Change anything: parameters, or the parts themselves (move, rotate, scale, edit vertices, delete, add, even a rough box standing in for an idea). Save the file outside the repository (or in a git-ignored folder) and give Claude its path, with a screenshot if it helps. `uv run cabinet grand my-idea.blend --inspect` lists every parameter changed from its default (and any not yet rebuilt), then every part moved, turned, scaled, reshaped, deleted or added, with the numbers, against what the script builds. Claude folds them into the script.

## Headless (for agents)
`uv run cabinet grand [options]`, all listed in `models/main.py`:
- `--report`: the derived dimensions and the checks.
- `--render out.png --view player`: a still with Cycles (the default), or `--engine eevee` / `workbench` for a quick look; `--samples N`, `--size WxH`.
- `--set key=value` (a parameter in its panel units; repeatable), `--state lid=open` (a view switch; repeatable), `--save out.blend`.

## What the self-test covers
Headless, it fails on any failed check, or on any error or warning Blender prints:
- every view switch and finish, each checked by posing again (nothing may move);
- Cycles, denoised in stills and the Rendered view, and the Checks panel folded;
- every layered material's masks and a Value node per slider, its panel inside the folded Materials panel;
- every parameter at its minimum and maximum, each build with no mesh Blender had to repair, no non-numeric coordinates and no zero-area faces; a material slider must reach its material at once and still hold after a rebuild;
- Rebuild, Reset parameters and the camera buttons;
- every panel drawn against a stand-in layout that checks each property, operator, icon and argument against what Blender declares;
- an `--inspect` round trip: an unedited copy shows no differences, an edited one exactly its edits.

There's no test in a window. Not carried over from the three.js model, all cosmetic: the 1 mm rounding on box edges, the drawn plugin screen on the phone and tablet, and the staves on the sheet music.

## The upright's three.js page (paused)
`cabinet-model.html` loads its textures from `textures/`, which browsers block for local files: serve the folder over http (`uv run python -m http.server` from `cabinet/`) and open `http://localhost:8000/cabinet-model.html`. It needs an internet connection (pinned libraries from jsDelivr). Drag to orbit, scroll to zoom, right- or middle-drag to pan; orbiting turns round the surface point under the cursor. Its panel: **X-ray**, **Show wall**, **Finish**, **On the shelf**, **Frame** (75% or 50% of the window, fewer pixels to draw), **Path-traced still** (WebGPU, a recent Chrome or Edge: refines sample by sample up to **Samples**; with **Denoise**, OIDN cleans it at 4, 8, 16 … samples, each denoised frame swapped in whole; 16–64 samples already look finished; while it's on the mouse zooms and pans the picture, not the camera; *Save PNG* saves what's on screen), **Reset view**. The **Dimensions** panel has every design dimension as a slider (changed values highlighted, double-click a name to reset); the left panel's *Derived* and *Checks* sections mirror Blender's. *Copy changed values* puts them on the clipboard as JSON for Claude to commit as new defaults; *Paste values* loads a set back; *Reset to defaults* starts over. Settings and tweaks are kept in the browser across reloads; the path-traced still always starts off.
