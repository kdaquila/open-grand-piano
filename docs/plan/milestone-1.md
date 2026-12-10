# Milestone 1: the section, sourced

The 2D section along middle C, first ported as it was from the prototype, then made parametric and cited where the FEM studies need it first: the string's path, the frame and soundboard that carry it, the shell around them, and the keys.

## 1.1 The port
- **The repository:** licenses, README, glossary, plan, rules, and the tooling (`uv run piano check`, `--selftest`, `--render`, `--report`).
- **All 159 parts,** with their shapes in millimetres exactly as the prototype drew them, as Python data in `model/section_parts.py`, each with its number, names, system, description, `src` ("estimate") and the anchor it hangs from.
- **Four anchors,** each a slider: the key bed above the floor, and the white keys, the strings and the lid above the key bed. The parts hanging from one move with it.
- **Blender draws each part flat,** in its material's colour, in its system's collection, with its facts as custom properties; the Piano tab shows the selected part's facts, the views and what the build measured.
- **The glossary** names every part (checked against the data), and the string-path research note is filed in `docs/research/`.

**Acceptance checks**
- A render of the whole piano matches the prototype part for part.
- The self-test builds every part, checks its collection, facts and materials, and moves each anchor to its minimum and maximum: exactly its parts move, by exactly its change.
- `uv run piano check` (with the model's data and the glossary) and `uv run piano section --selftest` pass.

## 1.2 The string path at C4
- **The string's line, from cited values:** the tuning pin, the counter-bearing (understring felt), the agraffe, the strike point, the damper, the bridge and its pins, the backscale bearing (duplex or felt) and the hitch pin, placed along C4's string from its speaking length, strike point and backscale, and its height from the plate.
- **C4's register, settled with sources:** its wire (plain steel, gauge), its unison (three strings), its front termination, its damper's felt (wedge or flat) and whether its backscale is duplexed on a Model M.
- The prototype's string looks foreshortened: about 370 mm from agraffe to bridge, where a grand's C4 commonly speaks over something like 600 to 650 mm (to be sourced in this step). So the bridge, the plate's struts and the soundboard's ribs move with the new lengths.

## 1.3 The frame and the soundboard
- The plate, its struts and bolts, the pinblock, the bridge, the soundboard and its ribs, drawn from cited thicknesses, heights and positions, joined to the string path of 1.2.

## 1.4 The shell
- The rim, the key bed, the beam, the belly rails, the lid and its prop, from cited dimensions: the piano's length (Model M: 170 cm, by Steinway's specification, to be confirmed) and height.

## 1.5 The keys
- The key's length, balance point, dip and heights, the key frame and its rails, from cited values; the white and black key tops.
