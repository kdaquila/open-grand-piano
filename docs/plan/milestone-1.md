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
The plate, its struts and bolts, the pinblock, the bridge, the soundboard and its ribs, along middle C's slice, joined to the string path of 1.2. Their full outlines (the plate's shape, the soundboard's edge) wait for the rim's real shape (1.4) and milestone 3. **The research:** what the sources give, item by item, in [docs/research/frame-soundboard.md](../research/frame-soundboard.md): the soundboard is well sourced, the bridge partly, the plate and pinblock hardly at all, so those are designed to fit the assembly. In two parts, each its own PR.

### 1.3a The soundboard, its ribs and the bridge
- **The soundboard,** flat (its crown, about 8 mm unloaded and half that under the strings, is recorded as a design and drawn with the board's real outline later): 9 mm thick where the bridge stands, thinning to 6 mm at the rim (Steinway D), Sitka spruce, its grain along the long bridge.
- **The ribs,** drawn in plan as diagonal bars across the board's grain, 25 mm wide and about 20 mm high (lower towards the treble), 127 mm apart (the Steinway D's mean), one passing under the bridge where middle C's string crosses it. The section shows where middle C's plane cuts them, on the slant. Their angle to the string, 50°, is a design (square to a grain about 40° off the spine); they stop at the inner rim's face.
- **The bridge,** at its 1.2c width and height, now drawn as a vertically laminated maple body under a maple cap, notched at the pins.
- **Side bearing,** asked for by the FEM study: middle C's three strings' front and back pins staggered across the band so each string turns 13° at each pin (a design: the accounts give 8-15°), with a slider, the angle and the stagger in the report, and a close-up **3D: bridge pins** view from above (and **3D: soundboard and ribs** from below).

### 1.3b The plate and the pinblock
- **The plate** along middle C's slice, designed to fit: its web at the front over the pinblock, the hitch-pin rail, its underside at least 6.4 mm above the soundboard everywhere (the retrofit guide's threshold), the strut beside middle C sized against buckling under its share of the 210 kN string load (Conklin) with a 1.25 margin (Strand7), its mass compared with the sources' 160-180 kg once its outline exists.
- **How it sits:** support dowels in the rim cut to the plate's height, perimeter bolts (about 8 mm), and the nose bolt through the soundboard into the beam under the strut.
- **The pinblock:** 7 plies of hard maple, 35-41 mm thick (sold blanks), fitted under the plate's flange, its bottom clear of the action; the tuning pin's length chosen so it stays in the block.

**Drawn (1.3b):** the plate in middle C's plane in three pieces (the front web with a flange down the pinblock's front, a T-section hitch-pin rail, the tail flange), all 10 mm above the soundboard; a solid strut beside middle C, 26 × 35 mm, sized for 70 kN (a third of 210 kN) with a buckling margin of 1.36 against Strand7's 1.25, arching over the bridge; a 3/8 in nose bolt into the beam between two ribs; the tail flange on a 5/8 in dowel with the 8 mm plate bolt down its middle into the inner rim; the pinblock in 7 hard-maple plies, 39.2 mm thick. New views: **Pinblock**, **Plate's tail** and **3D: plate and strut**. Waiting for the rim and the plan view: the plate's outline and mass, the strings' break round the strut.

**Acceptance checks (each part)**
- Renders of middle C's slice show each new part resting on what carries it: the bridge on the board, the board on its ribs and the inner rim, the plate on its dowels, the pinblock under the plate's flange; 1.3a's Bridge pins view shows each string wrapping its two pins.
- The report gives the side-bearing angle and the pins' stagger (1.3a), and the plate's clearance to the soundboard and its strut's margin against buckling (1.3b).
- The collision check passes with the new solids: nothing overlaps but declared joins, through the key's stroke and every pedal.
- `uv run piano check` and `uv run piano section --selftest` pass.

## 1.4 The shell
The case round middle C's slice, at concert size (the owner's choice): a Steinway D's 274 by 156 cm (Steinway; the Model M's 170 by 147 cm, which the prototype was laid out from, is confirmed but not used). **The research:** what the sources give, item by item, in [docs/research/shell.md](../research/shell.md): the size, the rim's thickness and the braces are published; sections and heights are not, so the rest is designed. In two parts, each its own PR.

### 1.4a The structure
- **The rim's outline,** a designed curve through stations measured on a top-down photo of a D (the owner's choice of method), scaled to Steinway's length and width. Middle C's strings run straight back, so its plane meets the rim at the tail, about 2,695 mm behind the key slip, not at the prototype's 1,702: the soundboard, the plate's tail flange, its dowel and bolt move back with it.
- **The rim,** 3¼ in (82.6 mm) thick (Steinway D), split into an outer 1¼ in and an inner 2 in (a design).
- **The beams:** five solid spruce braces (Steinway D), drawn in plan from the belly rail to the inner rim: one straight back under middle C, into which the nose bolt screws, and two fanning to each side; 3½ in wide, their tops under the ribs, so the five have the D's volume (designs).
- **The belly rail,** spruce in front of birch, standing up to the soundboard's underside so the board's front edge is glued on it; the ribs stop against it.
- **Kept from the prototype, for now:** the key bed's 38 mm (Steinway's 1¾ in waits for the lyre and trapwork under it to be refitted 6.5 mm lower), the string plane's 211.5 mm above the key bed (the D's 194 mm waits for step 1.5), the rim's height, and the key slip's x of 5.9 mm.

**Drawn (1.4a):** the rim along a D's outline; five beams; the belly rails up to the board; a new view **3D: rim and beams**; the report gives where middle C's plane meets the rim, the beams' volume against the D's, and the plate dowel's room on the inner rim (27 mm, from 2.5).

### 1.4b The lid and its prop
- The lid, its front flap and hinge, and its prop (long and short sticks), from what can be found (stock props, Steinway-style hinges); the lid's thickness and its opening angle, designed.
- The lid's overhang: it is the ported lid's 19.4 mm all round, which makes the closed piano about 2,765 by 1,599 mm against Steinway's 274 by 156 cm; settle whether the published size is the rim's or the lid's and fit the overhang to it.

**Acceptance checks (each part)**
- Renders show the shell's parts resting on what carries them: the soundboard on the belly rail and the inner rim, the beams between the belly rail and the inner rim, the plate's tail on its dowel in the inner rim.
- The report gives where middle C's plane meets the rim and the beams' volume (1.4a).
- The collision check passes: nothing overlaps but declared joins.
- `uv run piano check` and `uv run piano section --selftest` pass.

## 1.5 The keys
- The key's length, balance point, dip and heights, the key frame and its rails, from cited values; the white and black key tops.
