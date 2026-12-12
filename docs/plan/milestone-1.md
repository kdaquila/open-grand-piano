# Milestone 1: the section, sourced

The 2D section along middle C, first ported as it was from the prototype, then made parametric and cited where the FEM studies need it first: the string's path, the frame and soundboard that carry it, the shell around them, and the keys.

## 1.1 The port
- **The repository:** licenses, README, glossary, plan, rules, and the tooling (`uv run piano check`, `--selftest`, `--render`, `--report`).
- **All 159 parts,** with their shapes in millimetres exactly as the prototype drew them, as Python data in `model/section_parts.py`, each with its number, names, system, description, `src` ("estimate") and the anchor it hangs from.
- **Four anchors,** each a slider: the key bed above the floor, and the white keys, the strings (the plate, from step 1.2) and the lid above the key bed. The parts hanging from one move with it.
- **Blender draws each part** (flat until step 3.3, then as a solid cut at middle C's plane), in its material's colour, in its system's collection, with its facts as custom properties; the Piano tab shows the selected part's facts, the views and what the build measured.
- **The glossary** names every part (checked against the data), and the string-path research note is filed in `docs/research/`.

**Acceptance checks**
- A render of the whole piano matches the prototype part for part.
- The self-test builds every part, checks its collection, facts and materials, and moves each anchor to its minimum and maximum: exactly its parts move, by exactly its change.
- `uv run piano check` (with the model's data and the glossary) and `uv run piano section --selftest` pass.

## 1.2 The string path at C4
- **The research:** what can be found for C4's string path, item by item, with its sources, in [docs/research/c4-shopping-list.md](../research/c4-shopping-list.md): published values (Chabassier and Duruflé's RT-425 for the Steinway D's string; Igrec's *Pianos Inside Out*), makers' catalogues, and measured photos. The gaps are filled by designs, each with its reason.
- **The string's line, from parameters:** the tuning pins, the counter-bearing and the understring felt, the agraffe, the damper, the bridge and its pins, the rear felt and the hitch pin, placed along C4's string from its speaking length, front and rear segments, and its heights above the plate. 25 sliders in a String path folder, each sourced or designed; the build reports the angles and heights they work out to.
- **The plate's top along the string,** flat in front (the plate anchor) and under the hitch pin where the string path puts it; the rest of the plate stays ported until 1.3. The bridge moves to the new speaking length; the struts, the nose bolt and the soundboard's ribs stay where the prototype drew them until 1.3.
- **The hammer and its swing,** so the FEM studies can swing it: the owner's design of a soft-maple shank, square with a bridle-joint yoke at the centre pin and a tenon glued and pinned into the head; a rectangular soft-maple head, half-round at its end; and a strip of felt wrapped round that end in a U. The head and felt are children of the shank in Blender, so they swing with it. The section is cut through the hammer's middle; its width and the mortise are kept for the 3D step. Placed from the strike point, blow distance, the shank's length to the head and the bore. At the strike its head stands square to the string; at rest it has turned down about the flange's centre pin until the crown is the blow distance below the string (19.5° at the defaults).
- **Out of this step:** the rest of the action and the damper's lever (milestone 2): the ported repetition lever and jack don't yet meet the moved knuckle, and the ported damper wire stops short of the damper head, which now sits on the string.

**Acceptance checks**
- Renders of the string path and its two ends show the string resting on each contact point: the coil, the counter-bearing through its felt, the agraffe's hole, the bridge's cap and pins, the hitch pin on the plate.
- The model's data validates at every parameter's minimum and maximum, one parameter at a time (extreme combinations, such as a low bridge with a steep downbearing and a long rear segment, can put the hitch pin's plate below the soundboard); the self-test builds each and finds every part where the model puts it.
- `uv run piano check` and `uv run piano section --selftest` pass.

## 1.2c What the string touches
Asked for by the FEM studies, which mesh every part the string touches as an elastic body.
- **The agraffe's bearing side:** the counter-bearing holds the string 7 mm up, level with the agraffe's hole, so the wire bears on the hole's top (the first design's 9 mm pressed it onto the bottom). The build reports the wire's turn and its force there.
- **The agraffe's hole,** drawn: its diameter, its countersinks on both faces and its axis, with a close-up view.
- **The bridge pins:** their length, how far they stand above the cap and lean away from the bridge.
- **The hammer's mass:** the wood's and felt's densities from sources, the head and felt's mass in the report, and the owner's design trimmed to near the sources' mass.
- **Recorded in the shopping list:** the wire's size, how the speaking length is measured, how middle C's strings loop round the hitch pin.
- **Out of this step:** the plan view (side bearing, the strings' fan and spacing, the hammer across the strings) waits for milestone 3, and the hammer's flange, centre pin and bushings for milestone 2.

**Acceptance checks**
- The report shows the wire turning down onto the agraffe hole's top at the defaults, and the Agraffe view shows it.
- `uv run piano check` and `uv run piano section --selftest` pass.

## 1.3 The frame and the soundboard
- The plate, its struts and bolts, the pinblock, the bridge, the soundboard and its ribs, drawn from cited thicknesses, heights and positions, joined to the string path of 1.2.

## 1.4 The shell
- The rim, the key bed, the beam, the belly rails, the lid and its prop, from cited dimensions: the piano's length (Model M: 170 cm, by Steinway's specification, to be confirmed) and height.

## 1.5 The keys
- The key's length, balance point, dip and heights, the key frame and its rails, from cited values; the white and black key tops.
