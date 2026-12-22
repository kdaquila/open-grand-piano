---
paths:
  - "model/frame.py"
  - "model/soundboard.py"
  - "model/string_path.py"
---

# The frame and the soundboard

The plate, its strut and bolts, the pinblock, the bridge, the soundboard and its ribs, along middle C's slice. The pinblock, the plate's front web and the side bearing are drawn in `model/string_path.py`. Research: [frame-soundboard.md](../../docs/research/frame-soundboard.md). Their full outlines (the plate's shape and mass, the soundboard's edge and crown) wait for the plan view (#67, #69).

- **The soundboard is drawn flat,** 9 mm thick where the bridge stands, thinning to 6 mm at the rim, Sitka spruce with its grain along the long bridge. Its crown (about 8 mm unloaded, half that under the strings) is recorded, not drawn.
- **The ribs are drawn in plan, diagonal under the strings,** at 50° to middle C's string (square to a grain about 40° off the spine), 25 mm wide, about 20 mm high (lower towards the treble), 127 mm apart, one under the bridge where middle C crosses it; they stop at the inner rim's face and against the belly rail.
- **The bridge** is a vertically laminated maple body under a maple cap, notched at the pins.
- **Side bearing:** middle C's strings turn 13° round each staggered bridge pin (a parameter), passing the front pin on its treble side and the rear on its bass side, so behind the bridge the string runs 4.5 mm to the bass of its speaking length.
- **The plate and the pinblock are designed to fit:** no published source gives their sections.
- **In middle C's plane the plate is three pieces,** open over the soundboard between them: the front web over the pinblock (with a flange down its front face), a T-section hitch-pin rail, and the tail flange, tied by the strut beside middle C.
- **The plate's underside is 10 mm above the drawn soundboard** everywhere. The tail flange rests on a 5/8 in maple dowel cut to that height, with the 8 mm plate bolt down its middle into the inner rim; a 3/8 in nose bolt goes down through the strut, halfway along its span and between two ribs, through the board into the beam.
- **The strut beside middle C is sized for 70 kN** (a third of the strings' 210 kN): a straight bar pinned at the web and the rail, grey iron class 30 (14 Mpsi), 26 mm wide and 35 mm deep, a buckling margin of 1.36 against a target of 1.25 at the defaults, arching over the bridge 3 mm above the pins. The margin follows the span (about 0.94 at an 800 mm speaking length); the report shows it, and the check runs at the defaults. It stands beside the note, from z = 10.76 to 36.76 mm: 1 mm beyond whichever reaches furthest of the soft pedal's shifted hammer, the note's share and its tuning pins (`string_path.note_side`; the shifted hammer, at the defaults).
- **The counter-bearing** (part 73B, a CAD solid in `cad/counter_bearing.py`) is a ridge of the plate's casting: a cosine hump 24 mm wide (`RIDGE`, an estimate) whose crest the understring felt lies over (`counter_bearing`), across the slice (three notes), its crest one B-spline through the cosine (`cad/hump.py`, shared with the felt's underside) and **a 2 mm root below the plate's top** (`COUNTER_BEARING_ROOT`, a design), the hump's width, so its outline closes square. It's its own solid until the plate is (#323), which decides whether it stays one on a seat in the plate or becomes a feature of the casting; meanwhile its root sits in the plate as a declared `inlaid` join.
- **The hitch-pin rail's top is level under the hitch pins,** so the staggered outer pins (16 mm nearer the bridge, [string-path.md](string-path.md)) stand on it as the middle one does; their ties (eye and twist) lie on it, at least 10 mm inside its faces at the defaults.
- **The pinblock** is 39.2 mm thick, 7 hard-maple plies, behind the plate's flange; the 64 mm tuning pin ends 7 mm above its bottom.

## Why and sources
- In middle C's slice, in two steps (2026-12-13, the owner's choice): the soundboard, ribs and bridge first (1.3a, mostly sourced, and what the FEM study waits on), then the plate and pinblock (1.3b, mostly designed).
- The board's thickness: Steinway D values; the ribs' size and spacing: the Steinway D's mean. All in the research note.
- The ribs in plan, diagonal under the strings (2026-12-13, the owner's choice); their 50° to the string is a design, square to a grain about 40° off the spine (a technician's figure for the D).
- Flat board (2026-12-13, the owner's choice): the crown, a few millimetres over the whole board, needs the board's real outline.
- Side bearing (2026-12-13, the owner's choice): the middle of the 8-15° that technicians and a patent give; none is measured.
- Designed to fit (2026-12-13, the owner's choice): rather than waiting for a scan. The three pieces and the strut's 70 kN share are the owner's choices too (2026-12-13); the owner left the strut's section, the dowel and the bolts to the agent.
- The strut's place (step 3.4a, PR #34, 2026-12-14): its old rule, 1 mm past middle C's treble tuning pin (the strut from z = 9.15 mm), fails once the pins leave the strings' line for the pin field ([string-path.md](string-path.md)), and the soft pedal's longer shift (3.76 mm) carries the hammer to 9.76 mm.
- The strut: 210 kN from Conklin; the 1.25 margin from Strand7's study of a Stuart & Sons plate, whose three struts each take a third; as if this one took all of its third, which overstates the load since the plate's rim takes much of it. The hand check leaves out the bending from the strings' pull above the strut; that's for the FEM study.
- 10 mm: the retrofit guide's 6.4 mm minimum, plus room for the crown not drawn. The dowel and bolt as the prototype drew them.
- The pinblock: the prototype's 39.2 mm, within the 35-41 mm of sold blanks; 7 plies as Steinway's Hexagrip; the tuning pin's 64 mm from Igrec (p. 421).
- The plate's mass is to be compared with the sources' 160-180 kg once its outline exists.
- The counter-bearing's root (#409, epic #321's decision 12): the hump alone ends tangent to the plate in two knife edges of zero thickness, an unsound solid; merging it into the plate now would wait on #323. 2 mm is the agent's design: deep enough for square corners the FEM can mesh, shallow beside the plate's casting.
