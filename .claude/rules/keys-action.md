---
paths:
  - "model/keys.py"
  - "model/action.py"
  - "model/mechanism.py"
  - "cad/backcheck.py"
---

# The key and the action

Middle C's key and action, drawn at rest and posed through a slow press. Research: [keys.md](../../docs/research/keys.md). The damper and the pedals the key works are in [dampers-pedals.md](dampers-pedals.md).

## The mechanism
- **A pose is a chain of contacts, worked out in Python** (`model/`, no Blender): the key pressed slowly from rest to some depth, each part falling or pushed until it meets what holds it. It's the same every time, a pose parameter drives it like any other, and the check can press the key through its stroke. Never a flying hammer.
- **Every moving part rides rigidly on one body** (`model/mechanism.py`: key, wippen, jack, repetition lever, hammer; the damper's and pedals' bodies too), which turns, lifts, slides or turns in 3D about its own pin. A posed part must be its rest shape moved with its body.
- **The chain:** the key rocks on the balance rail's bearing; its capstan lifts the wippen; the wippen carries the jack and the repetition lever, whose cloth the knuckle rests on at rest; the drop screw stops the repetition lever near the end, the jack lifts the hammer alone until its tender meets the let-off button and it trips; the hammer drops back onto the repetition lever, and the key goes on to the front rail punching.

## The regulation, hardcoded
- **Not parameters.** The parts that set it (the front rail, the capstan's place, the let-off button, the drop screw, the backcheck) are placed to meet Igrec's figures whatever the string path's parameters: key dip 10 mm at the touch point, 13 mm in from the key's front (pp. 165, 280); let-off 1.5 mm (p. 171); drop 1.5 mm (p. 173); aftertouch 1.0 mm (p. 173); the jack 0.1 mm under the knuckle at rest (p. 177); the shank rest felt 3 mm under the shank (p. 178); the backcheck 3 mm behind the hammer's tail at let-off (p. 368). Where the capstan runs out of room at a parameter's end, the aftertouch grows instead.
- **The blow is 1⅞ in (47.6 mm),** Steinway's for the C and D, inside Igrec's 45-48 mm.

## The backcheck and its wire
Parts 22 and 23, CAD solids (`cad/backcheck.py`, #432) drawn from `action.backcheck` and the `BACKCHECK_` constants, riding the key:
- **The catching face sets the rest:** 3 mm behind the hammer's tail as the jack trips, square to the tail's path there, from 16 mm below where it meets it to 2 mm above. The tail is the head's rear corner before its 1 mm round. The block and its covering go back from it, so changing the covering never moves the regulation.
- **Two solids:** the covering, 2.5 mm of leather over felt as one piece, and a maple block behind it, 7.5 mm (10 mm in all, 18 mm high, one note's share wide).
- **The wire,** 1.8 mm steel: up from the key at x = 482, bent back at a knee under the hammer's head, bent again 2.5 mm below the block into line with it, and 11 mm up the middle of the maple (2 mm past halfway). Its bends are 5 mm (`BACKCHECK_BEND`, of the centre line), or less where there's no room: only at `strikePoint` = 50, where the upper one is 4.1 mm.
- **The knee stands 2 mm under the head's lowest corner at rest,** or lower where the run back needs it to keep the wire's surface 2 mm off the head, and never within 3 mm of the key's top. At `strikePoint` = 120 there's no such place: the head stands past the damper wire (#434).
- **The key's hole, for #328 to cut:** upright at x = 482 in the middle of the key, the wire's own 1.8 mm across, 15 mm deep from the key's top there (y = 695.75, so down to 680.75), with 2.2 mm of wood under it.

## The stack and the key
- **The stack from Steinway's centre-pin heights and Igrec's spread:** the wippen's centre pin 63.4 mm under the hammer's, the spread 112 mm in a straight line between the two pins (so 92.3 mm behind it). With the 54 mm bore ([string-path.md](string-path.md)) the pins come out 3 mm under Steinway's 146 and 82.6 mm. If the parameters move the hammer, the stack's drawing stretches between the knuckle and the wippen's pin.
- **The key's top is 62 mm above the key bed at its front** (the White keys anchor, range 40-65 mm: above 65 the key at its dip meets the wippen's rail and spoon), one straight top to the prototype's tail (476 mm long, an estimate), thinning from 28.5 to 16.4 mm.
- **The knuckle is placed by its knuckle distance,** straight from the hammer's centre pin to its core: 18.5 mm (`string_path.KNUCKLE_DISTANCE`), Igrec's 10.5 mm across, 3 mm under the shank (an estimate). Keep it: it gives Igrec's shank stage (5.81 against his 5.78).
- **The key ratio is Igrec's 0.47, measured his way,** straight along the magic line at half the dip; the balance point sits at x = 271.0 mm (`keys.BALANCE`, 2.5 mm behind the prototype's) to give it. **The capstan's distance gives:** it lands 79.9 mm from the wippen's centre pin, straight along the magic line (Igrec's 63, Erwin's 66). Measure the key ratio, the capstan's distance and the knuckle as Igrec does; the report does.
- **The wippen's heel is on Igrec's magic line:** the balance point, the capstan's contact and the wippen's centre pin on one line at half the dip (within 2 mm; 0.01 mm at the defaults).
- **The key tops:** the white key top one piece with its front, a 50 mm head the key's whole width, 6 in overall, 2 mm thick (an estimate). C sharp's top is Steve's grand sharp, 3¾ in long and 0.595 in (15.1 mm) tall, so held down it still stands 2.2 mm above the naturals.
- **On the key and the frame:** the balance pin the American standard 3.71 by 54 mm (WNG), driven through the balance rail into the key frame; its bushings 1.2 mm clear each side so the key can rock; the key stop rail 3 mm over the keys at rest (Igrec p. 166). The key frame and its rails keep the prototype's sizes, marked as designs.

## Why and sources
- The backcheck (#432, 2026-12-22, batch mode: the agent's calls, for the owner's review; its place, its 10 mm and the wire's 1.8 mm and foot are the owner's design). The covering's materials are sourced, its 2.5 mm a design: buckskin over dense felt on WNG's (https://technicians.wessellnickelandgross.com/action-parts/back-checks), leather over an under-felt on older grands (PTG forum, https://my.ptg.org/discussion/gluing-backcheck-leather), the leather about 1.8 mm as sold (https://www.howardpianoindustries.com/piano-action-leather-buckskin/) or 1.0-1.5 mm (a hobbyist's advice, https://www.mmdigest.com/archives/Digests/199812/1998.12.26.09.html); all read 2026-12-22. The wire's 15 mm in the key follows WNG's practice, a hole stopping 1/16 in (1.5 mm) short of the key's underside (*How to install backchecks*, rev. 7, 2009, pp. 19-20, https://technicians.wessellnickelandgross.com/media/pdfs/install_backchecks.pdf, read 2026-12-22); their hole is 3.0 mm across, so the wire's diameter is in question (#435). The second bend is the agent's: the drawing's wire ran 2 mm into the block's lower edge at a slant, which held nothing.
- The chain of contacts (2026-12-12): plausible working mechanisms, pressed slowly ([model.md](model.md)); Igrec's *Pianos Inside Out* for how the action works (p. 177: the knuckle sits on the repetition lever, not the jack).
- Hardcoded regulation (2026-12-12): the figures are Igrec's; the parts that meet them are designs.
- The blow (step 1.5a): Steinway's regulation guide, read from a search excerpt only.
- The stack (1.5a, 2026-12-13): Steinway's 146 and 82.6 mm centre-pin heights relayed by a technician; Igrec's 112-114 mm spread, Erwin's 111.5-114, Steinway's 111.5. The research's "strings 114 mm above the wippen's centre pin" is to the repetition's centre and isn't used. The spread corrected to a straight line in 1.5b (2026-12-14): Igrec draws it so (p. 282, Figure 465).
- The key's top (1.5b, 2026-12-14, the owner left the geometry to the agent): between the 60 mm the Model M section in Igrec shows (pp. 22-23, read off the drawing) and a forum's "about 64 mm standard" (a search excerpt); a straight key couldn't otherwise carry a capstan under Steinway's wippen height. Middle C's key length on a D isn't published.
- The knuckle and the key ratio (1.5c, 2026-12-14, the owner's choice of option B): in a rigid model Igrec's knuckle distance, key ratio and capstan can't hold together with the regulation. A 10 mm dip with 1 mm of aftertouch lets off at 9 mm of key travel, which allows about 5.3 of leverage at rest; Igrec's model has 6.0, and only adds up with some lost motion in felts and cloth. Keeping the key ratio puts the difference in the wippen stage. Not taken: the knuckle 20 mm from the pin to meet his capstan too (option A, outside the 15-19 mm WNG's shanks allow), or a lost-motion allowance (option C, its own modelling step, #74). Tried and dropped: a jack leaning towards the tail (Igrec's Figure 466) moves the capstan the wrong way; Igrec's 11.1 mm dip likewise; the knuckle at Steinway's 17 mm or Igrec's 16 (they need more leverage taken out elsewhere; at that balance point Steinway's 17 breaks the aftertouch). Igrec's knuckle distance 16.0, key ratio and capstan: his Table 6 and Eq. 41-42.
- Step 1.5b's geometry (the heel on the magic line, the key tops, C sharp's 0.595 in, the balance pin, bushings and key stop rail, the key frame) are the agent's calls, which the owner left to it, listed for review.
- The magic line (1.5b): Igrec's alignment, within 2 mm.
- The key tops (1.5b): Steingraeber's and Steve's sizes; C sharp per Igrec (p. 165: about 1.5 mm or more above the naturals held down); the 0.550 in sharp would leave 1.1 mm.
