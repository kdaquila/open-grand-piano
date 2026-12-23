---
paths:
  - "model/shell.py"
  - "model/case.py"
  - "model/lid.py"
  - "model/prop.py"
---

# The shell, the lid and its prop

The rim, the beams and belly rails, the closed lid and its hinges, the lid's opening and its prop. Research: [shell.md](../../docs/research/shell.md).

- **Concert size: a Steinway D's 274 by 156 cm is the closed lid's outline,** length and width alike. The rim sits ¾ in (19.05 mm) inside the lid all round, 2,721 by 1,522 mm, so middle C's plane meets the rim 2,677 mm behind the key slip and the keyboard's bass end is 150 mm in from the spine's outside.
- **The rim's outline** is a designed curve through twelve stations measured on a top-down photo of a D, scaled to the rim's size, within about 10 mm of every reading. Middle C's strings run straight back, so its plane meets the rim at the tail.
- **The rim** is 3¼ in (82.6 mm) thick, an outer 1¼ in and an inner 2 in.
- **Five spruce beams under the soundboard,** with the D's volume: one straight back under middle C (the middle strut's nose bolt screws into it; two more of the five take the plate's other nose bolts), two fanning to each side, 3½ in wide, their tops 5 mm under the ribs, their feet at the rim's foot.
- **The belly rail,** spruce in front of birch, stands up to the soundboard's underside; the board's front edge is glued on it.
- **What carries the soundboard follows it:** the belly rails', inner rim's and beams' heights are worked out from the soundboard's, and follow the Plate anchor. The rim's foot, the beams' and the back bottom stand 22.3 mm lower than the prototype's, so the beams keep the D's volume (79 mm deep), the rim's foot 18 mm above the key bed's top; the rim's top and the lid stay.
- **The lid and its front flap** keep the prototype's 25.5 mm thickness and the flap its depth, the flap as wide as the lid. Its hinge: the sectional brass hinge sold for Steinway's front lid, eleven 5 in sections and one of 4 in on a 60⅝ in (1,540 mm) pin, centred. Three straight brass butt hinges on the spine, leaves 152.4 by 30 by 2.4 mm let into the rim's top and the lid's underside, a 9 mm knuckle at the rim's outside face round a .151 in pin; their axis is the lid's.
- **The lid opens with a pose parameter (`lidPose`)** (0 closed, 1 the short stick, 2 the long): the lid, its flap and hardware turn about the spine hinges' pin, 10° or 38°, the flap folded right back. The model draws the lid closed, where the collision check checks it; the open poses are 3D turns of Blender's pivots, checked by the prop's geometry. The spine hinges split: their rim leaves and knuckles stay (102D), their lid leaves turn (102E).
- **The lid hangs from the key bed's anchor,** with the rim, its hinges and its prop: there's no Lid anchor.
- **The prop is a Steinway-style two-stage prop near the front of the bent side,** folded along the rim on a felted rail under a catch, out of middle C's slice. **The angles decide, the foot follows:** the long stick is the uncut 33¾ in blank, so its pin stands about 90 mm in from the bent side's inside face (x = 850 mm), over the plate's edge; the short stick is set into the long one on the same pin, cut from the 22 in stock to 276 mm; the hinge swivels, then lifts. The gate checks each stick meets the lid square in its cup (within 0.5° and 1 mm) and that the folded prop is at least 15 mm from the rim and out of the slice.

## Why and sources
- Concert size (2026-12-13, the owner's choice), rather than the Model M (170 by 147 cm, confirmed) the prototype was laid out from. Size and rim thickness: Steinway.
- The closed lid's outline (2026-12-13, step 1.4b, the owner's choice): Yamaha measures a grand from the key slip to the lid's end, dealers to the tail with the lid closed; no maker says how width is measured, so it's taken the same way. The ¾ in overhang is a design within the ½-1 in a dealer and forum posts give.
- The photo's outline (2026-12-13, the owner's choice of method): the rim's real shape isn't published.
- The owner left step 1.4's detailed dimensions to the agent, to review in the model (2026-12-13): the beams', belly rails', hinges' and flap hinge's sizes are the agent's calls.
- The beams (2026-12-13): as many and as much wood as the D's; their sections are designs. The inner and outer rim split is a design.
- Following the soundboard (2026-12-13, and step 1.5a when the string plane came down to 7⅝ in): so the case's heights needn't be redrawn when the strings move.
- The lid's thickness: a design (a typical lid is about 17 mm, Hancock; a concert lid is larger); the lid's mass, about 36 kg at a poplar core's 455 kg/m³, against a grand's ordinary 40-50 kg (Kawai's patent). The spine hinges' count is an estimate (Steve's lists one for the D; a generic source gives grands two).
- The opening (2026-12-13, steps 1.4b and 1.4c): 38° and 10° are Robjohns' (*Sound On Sound*, 1999) for grands in general; sticks are trimmed to meet the lid square (Vintage Case Parts; DPA); props stand near the front of the bent side, as grands have them. The short stick set into the long and the hinge's swivel are Steinway-style, as Steve's sells them. None of the prop's place, hinge or angles is published for a D (#82). The open poses aren't collision-checked yet (#71).
- No Lid anchor (2026-12-13, the owner's choice from 1.4c's review): a Lid height anchor would pull the open lid off its knuckles and its sticks out of their cups.
