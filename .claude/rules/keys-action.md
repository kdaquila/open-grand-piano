---
paths:
  - "model/keys.py"
  - "model/action.py"
  - "model/mechanism.py"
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

## The stack and the key
- **The stack from Steinway's centre-pin heights and Igrec's spread:** the wippen's centre pin 63.4 mm under the hammer's, the spread 112 mm in a straight line between the two pins (so 92.3 mm behind it). With the 54 mm bore ([string-path.md](string-path.md)) the pins come out 3 mm under Steinway's 146 and 82.6 mm. If the parameters move the hammer, the stack's drawing stretches between the knuckle and the wippen's pin.
- **The key's top is 62 mm above the key bed at its front** (the White keys anchor, range 40-65 mm: above 65 the key at its dip meets the wippen's rail and spoon), one straight top to the prototype's tail (476 mm long, an estimate), thinning from 28.5 to 16.4 mm.
- **The knuckle is placed by its knuckle distance,** straight from the hammer's centre pin to its core: 17.75 mm (`string_path.KNUCKLE_DISTANCE`), which keeps it 16 mm out along the shank; its covering is 10 mm across and touches the shank's underside ([string-path.md](string-path.md)). Keep the 16 mm: it gives Igrec's shank stage (5.82 against his 5.78).
- **The key ratio is Igrec's 0.47, measured his way,** straight along the magic line at half the dip; the balance point sits at x = 271.0 mm (`keys.BALANCE`, 2.5 mm behind the prototype's) to give it. **The capstan's distance gives:** it lands 79.2 mm from the wippen's centre pin, straight along the magic line (Igrec's 63, Erwin's 66). Measure the key ratio, the capstan's distance and the knuckle as Igrec does; the report does.
- **The wippen's heel is on Igrec's magic line:** the balance point, the capstan's contact and the wippen's centre pin on one line at half the dip (within 2 mm; 0.13 mm at the defaults).
- **The key tops:** the white key top one piece with its front, a 50 mm head the key's whole width, 6 in overall, 2 mm thick (an estimate). C sharp's top is Steve's grand sharp, 3¾ in long and 0.595 in (15.1 mm) tall, so held down it still stands 2.2 mm above the naturals.
- **On the key and the frame:** the balance pin the American standard 3.71 by 54 mm (WNG), driven through the balance rail into the key frame; its bushings 1.2 mm clear each side so the key can rock; the key stop rail 3 mm over the keys at rest (Igrec p. 166). The key frame and its rails keep the prototype's sizes, marked as designs.

## Why and sources
- The chain of contacts (2026-12-12): plausible working mechanisms, pressed slowly ([model.md](model.md)); Igrec's *Pianos Inside Out* for how the action works (p. 177: the knuckle sits on the repetition lever, not the jack).
- Hardcoded regulation (2026-12-12): the figures are Igrec's; the parts that meet them are designs.
- The blow (step 1.5a): Steinway's regulation guide, read from a search excerpt only.
- The stack (1.5a, 2026-12-13): Steinway's 146 and 82.6 mm centre-pin heights relayed by a technician; Igrec's 112-114 mm spread, Erwin's 111.5-114, Steinway's 111.5. The research's "strings 114 mm above the wippen's centre pin" is to the repetition's centre and isn't used. The spread corrected to a straight line in 1.5b (2026-12-14): Igrec draws it so (p. 282, Figure 465).
- The key's top (1.5b, 2026-12-14, the owner left the geometry to the agent): between the 60 mm the Model M section in Igrec shows (pp. 22-23, read off the drawing) and a forum's "about 64 mm standard" (a search excerpt); a straight key couldn't otherwise carry a capstan under Steinway's wippen height. Middle C's key length on a D isn't published.
- The knuckle and the key ratio (1.5c, 2026-12-14, the owner's choice of option B): in a rigid model Igrec's knuckle distance, key ratio and capstan can't hold together with the regulation. A 10 mm dip with 1 mm of aftertouch lets off at 9 mm of key travel, which allows about 5.3 of leverage at rest; Igrec's model has 6.0, and only adds up with some lost motion in felts and cloth. Keeping the key ratio puts the difference in the wippen stage. Not taken: the knuckle 20 mm from the pin to meet his capstan too (option A, outside the 15-19 mm WNG's shanks allow), or a lost-motion allowance (option C, its own modelling step, #74). Tried and dropped: a jack leaning towards the tail (Igrec's Figure 466) moves the capstan the wrong way; Igrec's 11.1 mm dip likewise; the knuckle at Steinway's 17 mm or Igrec's 16 (they need more leverage taken out elsewhere; at that balance point Steinway's 17 breaks the aftertouch). Igrec's knuckle distance 16.0, key ratio and capstan: his Table 6 and Eq. 41-42.
- The knuckle at 17.75 mm (#431, 2026-12-22, the agent's call): the owner's 5.5 mm shank and 10 mm knuckle put the core 7.75 mm under the shank's axis, not 9.35, so the old 18.5 mm would have carried it 0.8 mm further out along the shank, dropped the shank stage to 5.48, raised the key ratio to 0.485 and moved the capstan 3.6 mm. Holding it 16 mm out along the shank keeps the stage, with the key ratio at 0.473 and the capstan 0.8 mm from where it was. Renner USA's *Piano Action Parts & Tools Catalog 2025* sells shanks at 15.5, 16.2 and 17 mm (p. 8) and calls 18 mm an extreme (p. 6).
- Step 1.5b's geometry (the heel on the magic line, the key tops, C sharp's 0.595 in, the balance pin, bushings and key stop rail, the key frame) are the agent's calls, which the owner left to it, listed for review.
- The magic line (1.5b): Igrec's alignment, within 2 mm.
- The key tops (1.5b): Steingraeber's and Steve's sizes; C sharp per Igrec (p. 165: about 1.5 mm or more above the naturals held down); the 0.550 in sharp would leave 1.1 mm.
