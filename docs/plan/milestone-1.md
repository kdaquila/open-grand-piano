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
- **The hammer and its swing,** so the FEM studies can swing it: the owner's design of a soft-maple shank, square with a bridle-joint yoke at the centre pin and a tenon glued and pinned into the head; a rectangular soft-maple head, half-round at its end; and a strip of felt wrapped round that end in a U. The head and felt are children of the shank in Blender, so they swing with it. The section is cut through the hammer's middle; its width and the mortise are kept for the 3D step. Placed from the strike point, blow distance, the shank's length to the head and the bore. At the strike its head stands square to the string; at rest it has turned down about the flange's centre pin until the crown is the blow distance below the string (19.5° at the defaults then; 19.7° since 1.5a's 47.6 mm blow).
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
The case round middle C's slice, at concert size (the owner's choice): a Steinway D's 274 by 156 cm, the closed lid's outline (Steinway; Yamaha's way of measuring, settled in 1.4b; the Model M's 170 by 147 cm, which the prototype was laid out from, is confirmed but not used). **The research:** what the sources give, item by item, in [docs/research/shell.md](../research/shell.md): the size, the rim's thickness and the braces are published; sections and heights are not, so the rest is designed. In three parts, each its own PR.

### 1.4a The structure
- **The rim's outline,** a designed curve through stations measured on a top-down photo of a D (the owner's choice of method), scaled to Steinway's length and width. Middle C's strings run straight back, so its plane meets the rim at the tail, about 2,695 mm behind the key slip (2,677 since 1.4b put the rim inside the lid), not at the prototype's 1,702: the soundboard, the plate's tail flange, its dowel and bolt move back with it.
- **The rim,** 3¼ in (82.6 mm) thick (Steinway D), split into an outer 1¼ in and an inner 2 in (a design).
- **The beams:** five solid spruce braces (Steinway D), drawn in plan from the belly rail to the inner rim: one straight back under middle C, into which the nose bolt screws, and two fanning to each side; 3½ in wide, their tops under the ribs, so the five have the D's volume (designs).
- **The belly rail,** spruce in front of birch, standing up to the soundboard's underside so the board's front edge is glued on it; the ribs stop against it.
- **Kept from the prototype, for now:** the key bed's 38 mm (Steinway's 1¾ in waits for the lyre and trapwork under it to be refitted 6.5 mm lower), the string plane's 211.5 mm above the key bed (lowered to the D's 7⅝ in in step 1.5a), the rim's height, and the key slip's x of 5.9 mm.

**Drawn (1.4a):** the rim along a D's outline; five beams; the belly rails up to the board; a new view **3D: rim and beams**; the report gives where middle C's plane meets the rim, the beams' volume against the D's, and the plate dowel's room on the inner rim (27 mm, from 2.5).

### 1.4b The closed lid
- **Whose outline is 274 by 156 cm:** the closed lid's (the owner's choice). Yamaha measures a grand from the key slip to the very end of the lid, and dealers measure to the tail with the lid closed; no maker says how width is measured, so it is taken the same way. The ported 19.4 mm overhang had made the closed piano about 2,765 by 1,599 mm.
- **The rim inside the lid:** the lid overhangs the rim by ¾ in (19.05 mm) all round, a design within the ½-1 in a dealer and forum posts give; the photo's stations are scaled to the rim's 2,721 by 1,522 mm. Everything worked out from the rim follows: middle C's plane meets it 2,677 mm behind the key slip, and the keyboard's bass end is 150 mm in from the spine's outside (the photo's 159).
- **The lid and its front flap,** drawn from the lid's outline, the flap as wide as the lid; both keep the prototype's 25.5 mm, a design (a typical lid is about 17 mm, Hancock; a concert lid is larger, and a grand's lid ordinarily weighs 40-50 kg, Kawai's patent). The flap's depth stays the prototype's.
- **The flap's hinge:** the sectional brass hinge sold for Steinway's front lid, eleven 5 in sections and one of 4 in on a 60⅝ in (1,540 mm) pin, centred, 10 mm short of each end of the 1,560 mm lid.
- **The spine hinges,** three straight-style brass butt hinges (Steve's lists one for the D; the count is an estimate, a generic source gives grands two), leaves 152.4 by 30 by 2.4 mm let into the rim's top and the lid's underside, a 9 mm knuckle at the rim's outside face round a .151 in pin. Its axis is the one the lid opens about in 1.4c.

**Drawn (1.4b):** the lid, the flap and its hinge at the lid's size; the spine hinges (102D); the lid button worked out from the rim's tail; a new view **3D: spine hinge**; the report gives the closed lid's length and width (2,740 by 1,560 mm), the rim's, the overhang and the lid's mass (36 kg at a poplar core's 455 kg/m³, against a grand's 40-50 kg).

### 1.4c The lid opening
Settled with the owner while planning 1.4b:
- **A Pose slider** with three positions, closed, the short stick and the long stick: the flap folds back onto the lid, and the lid, with the flap and its hinge, turns on a pivot about the spine hinges' pin (as the soft pedal's parts turn across the keyboard). The collision check stays on the closed piano; the open poses are checked by the props' geometry.
- **The props move to where a grand has them,** hinged near the front of the bent side and folded along the rim on their rail and catch, out of middle C's slice; the lid's cups above them, the short stick's nearest the lid's edge. A close-up view of the prop.
- **The angles and the sticks:** about 38° on the long stick and 10° on the short (Robjohns, *Sound On Sound*, 1999, for grands in general); each stick cut to meet the lid square, as Steinway-style sticks are trimmed (Vintage Case Parts; DPA), so its length follows from where its foot and cup are.

Settled with the owner while planning 1.4c:
- **The angles decide, the foot follows:** 38° and 10° kept. Square to the lid at 38°, the longest blank found (the two-stage prop's 33¾ in, uncut) needs its pin about 1,340 mm across from the spine hinges' pin, so the prop's hinge stands some 90 mm in from the bent side's inside face, over the plate's edge, rather than on the rim. The short stick is cut from the 22 in stock stick to meet the lid square at 10°.
- **The short stick is set into the long one** (Steinway-style, as Steve's sells it), on the same pin, not side by side.
- **The hinge swivels, then lifts,** as a real two-way prop hinge does: the model's posing gained a general 3D turn (a point, an axis and an angle) for it, which the lid and the flap use too.

**Drawn (1.4c):**
- **The Lid slider** (Pose folder): 0 closed, 1 on the short stick, 2 on the long. The lid, with its button, the flap's hinge, the spine hinges' lid leaves and the cups, turns about the spine hinges' pin, 10° or 38°; the flap folds right back onto it. The model draws the lid closed, where the collision check checks it; the open poses are 3D turns that Blender's pivots make, the self-test following them part by part.
- **The prop** (108, 108A to 108D, 103 to 103B, all designs within the sources): the long stick the 33¾ in blank, 2½ by ⅞ in, with a 3 mm felt end, slotted for the short stick (1¼ by ⅞ in, cut to 276 mm). Its pin at x = 850 mm, 40 mm under the rim's top; a brass bracket screwed to the outer rim's inside face. Folded, the sticks lie at 42° from x, towards the tail, 18 mm from the bent side's inside face at the nearest, on a felted rail under a catch. On the short stick the hinge swivels 48° and the long stick lies flat across the plate while the short one lifts 80°; on the long stick, the long one lifts 52°, carrying the short one. Two brass cups, 1 5/32 in, let into the lid's underside where each stick meets it.
- **The fit, checked:** the gate checks that each stick, posed by the same turns Blender uses, meets the lid square in its cup (within 0.5° and 1 mm; both come to 0.0), and that the folded prop is at least 15 mm from the rim and out of middle C's slice. The report gives these, and the lid's treble edge at full stick, 1,943 mm above the floor.
- **The spine hinges split:** 102D (the rim leaves and knuckles) stays on the case; 102E (the lid leaves) turns with the lid.
- **The Lid anchor retired** (the owner's choice, from the review): the lid, the flap, their hardware and the cups hang from the key bed's anchor, as the rim and the prop do, since 1.4b works the lid's heights out from the rim's top. A Lid height slider would have pulled the open lid off its hinges' knuckles and its sticks out of their cups.
- **Views:** **3D: lid open** (from the treble front) and **3D: prop** (a close-up inside the bent side, the lid hidden). Parts wholly out of middle C's cut (the prop's, the lid leaves) are now allowed by name.

**Acceptance checks (each part)**
- Renders show the shell's parts resting on what carries them: the soundboard on the belly rail and the inner rim, the beams between the belly rail and the inner rim, the plate's tail on its dowel in the inner rim.
- The report gives where middle C's plane meets the rim and the beams' volume (1.4a).
- The collision check passes: nothing overlaps but declared joins.
- `uv run piano check` and `uv run piano section --selftest` pass.

## 1.5 The keys
In two parts (the owner's choice, 2026-12-13): the stack first, since it sets how high the key sits. What the sources give is in [docs/research/keys.md](../research/keys.md).

### 1.5a The string plane and the action stack
- The string plane lowered to the D's 194 mm above the key bed (from the prototype's 211.5), and the action stack refitted under it to Steinway's figures where they're given: the strings 114 mm above the wippen's centre pin, a 47.6 mm blow, an action spread of about 112 mm. The key stays the prototype's.

**Drawn (1.5a):**
- **The strings 7⅝ in (193.7 mm) above the key bed,** to their underside at middle C's strike point, where Steinway's figure is measured (the prototype's 211.5 mm was the plate's top). The Plate anchor keeps its drawn 211.5 and gains a default of 189.2 mm, which puts the string there; an anchor's default can now differ from its drawn height. Its range narrows from 150-300 to 180-215 mm, where the action fits under the strings and the music desk clears the pinblock; the White keys anchor's top comes down from 120 to 100 mm with them.
- **The case follows the soundboard:** the inner rim's top, the belly rails' and the beams' now follow the Plate slider (they had followed only the board's drawn height), and the front belly rail, the damper guide rail on it, the damper stop rail's top and the sostenuto bracket's come down with it. The rim's foot, the beams' feet and the back bottom come down 22.3 mm too, and the tail leg is that much shorter, so the beams keep their depth (79 mm) and the D's volume; the rim's foot is now 18 mm above the key bed's top (40 before), nearer a real grand's, whose key bed is glued under the rim.
- **The stack, refitted:** the wippen's centre pin 63.4 mm below the hammer's (Steinway's 146 and 82.6 mm, relayed by a technician) and 112 mm behind it along the action (Igrec's 112-114, Erwin's 111.5-114, Steinway's 111.5). Its pins now come out 143.1 and 79.7 mm above the key bed, a few millimetres under Steinway's, because the hammer keeps the owner's 54 mm bore (Steinway's C and D: about 49). The research's "strings 114 mm above the wippen's centre pin" turned out to be measured to the repetition's centre and isn't used; the model's strings are 114 mm above its wippen's pin anyway.
- **The stack, redrawn round the new defaults:** the hammer came down 22 mm towards the wippen, so the wippen's back is thinner (12 mm under the repetition lever's tail and the shank rest rail), its flange and rail sit beside and under its pin, clear of the hammer's head and of the key's rise, the shank rest rail stands between the repetition lever's tail and the flange, the let-off rail sits under the hammer rail, the spoon hangs under the wippen (unused: the key's tail lifts the damper), and the backcheck wire bends back under the head's lowest corner. If the sliders move the hammer, the drawing stretches between the knuckle and the wippen's pin (the jack and the repetition lever's posts take up the height).
- **The blow, 1⅞ in (47.6 mm),** Steinway's for the C and D (its regulation guide, from a search excerpt). The regulation is met as before: let-off and drop 1.5 mm, aftertouch 1.0 mm; the action's ratio is 5.12.
- **The report** gives the strings' height at the strike, the hammer's and wippen's centre pins above the key bed, the strings to the hammer's pin, the spread, the wippen's pin to the capstan (96 mm against Erwin's 66) and the key's ratio (0.45, against about 0.50): the last two are the key's to settle in 1.5b, which places the balance rail and the capstan.

### 1.5b The key
- Middle C's key redrawn under the stack: its length, a key ratio of about 0.50, its balance and front pins; the key frame and its rails; the white key top and the sharps beside it. Most of the key isn't published: the owner's Igrec and Reblitz are the next sources to read.

**Drawn (1.5b; the owner left every geometry call to the agent, listed for review):**
- **1.5a's spread, corrected:** Igrec measures the spread as a straight line between the two centre pins (p. 282, Figure 465), not along the action. The wippen's centre pin is now 112 mm from the hammer's in a straight line, 63.4 mm below it, so 92.3 mm behind it (from 112). The stack's drawing is re-based round the new pin, so its stretch at the defaults is 1.000: the parts near the pin (the wippen's back, its flange and rail, the shank rest rail, the repetition lever's tail, the spoon, the bracket's back) moved 19.7 mm forward with it, and the repetition lever's pin, its post and the regulating button's seat about 10-16 mm, so they still fit between the jack and the rest rail. The report's spread is the straight line.
- **The key's top, 62 mm above the key bed at its front** (the White keys anchor; the prototype's 80.8 put the key's top level with the wippen's centre pin, so its top stepped down 21 mm behind the key top to leave the capstan room). A design between the 60 mm the Model M section in Igrec (pp. 22-23) shows, read off the drawing and scaled by its hammer's centre pin, and the forum's "about 64 mm standard" (an excerpt); a uniform stick could not otherwise fit a capstan under Steinway's wippen height. The anchor's range is now 40-65 mm (from 40-100): above 65 the key at its dip meets the wippen's rail and spoon.
- **The key:** one straight top from the front to the prototype's tail, so it thins from 28.5 to 16.4 mm as the Model M's does; the prototype's length (476 mm), underside and balance point kept, so the damper, which is designed round the tail, is unchanged. Middle C's key length on a D isn't published.
- **The balance point and the capstan:** the balance point stays 219.9 mm behind the touch point; the regulation puts the capstan 102.2 mm behind it, a key ratio of 0.465 from the touch point (Igrec's model action: 0.47; 250 and 117.5 mm there, a longer key). The capstan lands 77.6 mm in front of the wippen's centre pin, not Igrec's 63 or Erwin's 66: moving the balance rail to get 66 would drop the key ratio to about 0.40. The gap is the hammer's knuckle, which pushes on the jack only 11.5 mm in front of the hammer's centre pin at rest (Igrec's model: 19 mm), so the action needs less leverage from the key and the wippen. (Corrected in 1.5c: that compared a distance along the action with Igrec's straight one; see below.)
- **The magic line:** the wippen's heel lowered 9.4 mm (to 21 mm below its centre pin, Igrec's model about 20) so the balance point, the capstan's contact and the wippen's centre pin lie on one line at half the dip, 0.1 mm off (Igrec: within 2 mm). The line rises at 15.7° (Igrec's model: 19°). The wippen's rail is shorter and its back rises over it; the spoon hangs under the heel's back, 3 mm tall.
- **The key tops:** the white key top one piece with its front, a 50 mm head the key's whole width (Steingraeber's and Steve's), then C's tail between the sharps, 6 in overall (Steve's); 2 mm thick, an estimate (no source gives it). C sharp's top is Steve's grand sharp, 3¾ in long and 0.595 in (15.1 mm) tall, its front 1.5 mm behind the heads and slanted back 8 mm (designs): 13.1 mm above the naturals. Held down 10 mm at its touch point, its key on middle C's balance rail, its front still stands 2.2 mm above the naturals, where Igrec asks about 1.5 mm or slightly more (p. 165); the 0.550 in sharp would leave 1.1 mm.
- **On the key and the frame:** the balance pin the American standard 3.71 by 54 mm (WNG), driven through the balance rail into the key frame (a new join); its bushings at the top of the balance hole, 1.2 mm clear of the pin each side so the key can rock; the key button on the key's top over the pin; the felt strip on the balance rail behind the bearing (it hung in front of the rail); the key stop rail behind the key tops, 3 mm over the keys at rest (Igrec p. 166), on its prop's felt washer.
- **The key frame and its rails** keep the prototype's sizes (laid out like the Model M's), now marked as designs: no source gives their sections, and they carry the redrawn key.
- **The Plate anchor's floor rises from 180 to 184 mm:** with the heel lowered, the capstan stands 7.4 mm above the key, and below 184 the key meets the heel felt.
- **The report** adds the magic line's miss and slope, the key ratio from the touch point (Igrec's way), the white key's height, C sharp's height above the naturals and its clearance held down. A new view, **3D: keys**, shows the key tops and C sharp, which the cut at middle C doesn't.

### 1.5c The knuckle and the key ratio (follow-up to 1.5b)
- Asked: refit the hammer's knuckle so the knuckle distance, the capstan's distance (63-66 mm), the key ratio (about 0.47) and the magic line (within 2 mm) all match Igrec's model action at once, with the regulation met. They can't all hold in a rigid model; the owner chose to keep the knuckle where it gives Igrec's shank stage and let the capstan's distance give (option B).

**What the step found (the agent's analysis, read in the owner's Igrec, checked in the solver and by a second agent):**
- **The knuckle wasn't too close.** 1.5b compared the knuckle's 11.5 mm in front of the centre pin, measured along the action, with Igrec's 19 mm (his 3A), which is a straight line from the pin to the contact, about 60° down (his Figure 464). Measured his way the model's knuckle is a little further out than his: 18.5 mm to its core (his knuckle distance 16.0, Table 6) and 22.9 to the contact (his 19).
- **The shank stage already matches Igrec's.** At rest the repetition lever's cloth, square to the shank, lifts the knuckle (Igrec p. 177: the knuckle sits on the repetition lever, not the jack), and the hammer turns 5.81 times as far as the wippen; Igrec's model gives 5.78 (3B over 3A cos alpha, Eq. 41-42).
- **The capstan's distance comes from the total leverage.** The model is rigid: a 10 mm dip with 1 mm of aftertouch lets off at 9 mm of key travel, which allows about 5.3 of leverage at rest, where Igrec's model has 6.0 (5.4 at 6 mm). His figures only add up with some lost motion in felts and cloth (6.0 over his 9.8 mm of key travel would lift the hammer more than its blow), so in a rigid model a 12 % lower leverage has to come from somewhere. Keeping the key ratio puts it in the wippen stage: the capstan further from the wippen's pin.
- **The report measured the key ratio and the capstan along the action;** Igrec measures them straight, along the magic line (Table 6, Eq. 41). His way, 1.5b's key was 0.480 (not 0.465) and its capstan 81.3 mm from the wippen's pin (not 77.6).
- **Tried and dropped:** a jack leaning its top towards the tail, square to the wippen's arm (Igrec's Figure 466; built with its trip and let-off solved): it adds leverage, so it moves the capstan the wrong way; Igrec's 11.1 mm dip (it too); the knuckle at Steinway's 17 mm or Igrec's 16 (they need more leverage taken out elsewhere: at today's balance point Steinway's 17 breaks the aftertouch). Igrec's capstan and key ratio together, as he measures them, need the knuckle 20 mm from the pin, let 4 mm into the shank, outside the 15-19 mm WNG's shanks allow (option A, not taken).

**Drawn (1.5c; the agent's geometry calls, listed for review):**
- **The knuckle** is placed by its knuckle distance, straight from the centre pin to its core (`string_path.KNUCKLE_DISTANCE`), as Igrec measures it: 18.5 mm, a design within WNG's 15-19 mm and where the prototype's stood, so the shank stage stays Igrec's. Its diameter is Igrec's 10.5 mm (Table 6; 10-11 mm work in most actions, p. 313), from the prototype's 10.6. It still hangs 3 mm under the shank (an estimate).
- **The balance point 2.5 mm back** (271.0 mm, from the prototype's 268.5), so the key ratio is Igrec's 0.47 measured his way (0.470); the balance rail, its bearing, felt strip and glide, the balance pin, the bushings and the key button move with it. The capstan lands 79.9 mm from the wippen's pin, straight along the magic line, at half the dip (Igrec's 63, Erwin's 66), 76.2 mm along the action.
- **The magic line** holds without moving the heel: 0.01 mm off (Igrec: within 2 mm), rising at 15.9°.
- **The regulation is unchanged:** let-off 1.5, drop 1.5, aftertouch 1.0 mm; the leverage 5.34 at rest, 5.28 at 6 mm.
- **The report** gives the knuckle distance, the capstan's distance and the key ratio straight along the magic line at half the dip (Igrec's way), and the shank stage at rest.
