# The plan

The reference piano is built in milestones, each a few steps, each step one branch and one PR. A step's acceptance checks say when it's done.

| Milestone | What it gives | Status |
|---|---|---|
| [1. The section, sourced](milestone-1.md) | The 2D section along middle C, ported from the prototype, then its string path, its frame and soundboard, its shell and its keys drawn from cited parameters: what the FEM studies need first | in progress |
| [2. The key, working](milestone-2.md) | Middle C's key, action, damper and pedals as one mechanism pressed slowly (never a flying hammer), with poses for the key's depth and the pedals, and the collision check run through the whole stroke | 2.1 in review |
| [3. Into 3D](milestone-3.md) | The piano in 3D: first a placeholder case with middle C's slice inside it, every overlap resolved (3.1, 3.2, pulled forward); later real solids, note by note | 3.1 and 3.2 done; 3.3 in review; the rest later |

## Decisions

- **2026-12-09: the project starts.** An open, cited reference grand piano, because a grand's details are scattered across trade secrets, a few books and rebuilders' experience. It starts as a 2D section and grows into 3D; its dimensions are shared with the owner's FEM studies and, later, a virtual instrument.
- **2026-12-09: public from day one,** with every value marked as sourced or estimate, so early drafts can't mislead.
- **2026-12-09: MIT for the code, CC BY 4.0 for the model** (its dimensions, drawings, renders and docs): open to anyone, makers included, with credit to the project. `model/` holds the definition, apart from the Blender code, so the license line is clear and other programs can read it.
- **2026-12-09: port everything first, then make it parametric system by system.** The prototype's 159 parts come over as they are, so the whole piano shows from the first step; each part then gets parameters when its system's step comes. Until then it hangs from an anchor and moves with it.
- **2026-12-09: the section is cut along middle C (C4),** the string the FEM studies model, so the drawing and the simulation share one string, strike point and speaking length. The note may become a parameter later, with the register's choices (damper felt, backscale) from a cited table.
- **2026-12-10: the reference piano is its own design, not any maker's.** No maker publishes a full schematic, so makers' measurements are starting points, and the 3D model and the FEM balance the rest; every value is sourced or designed, and says which.
- **2026-12-10: it starts from a concert-size grand** (about 2.7 m; middle C speaks over 657 mm, as on a Steinway D). Everything is parametric, so this only chooses the starting point.
- **2026-12-10: both of middle C's segments are muted,** the front by understring felt over a counter-bearing, the rear by felt woven through it: no tuned duplex.
- **2026-12-10: middle C only, for a while.** Once enough of its geometry is pinned down, the work shifts back to the FEM studies.
- **2026-12-10: the agraffe seats on its collar** (as Igrec describes replacing them), so the string bears about 7 mm above the plate, and climbs from the coil (4-6 mm up) over the counter-bearing.
- **2026-12-10: the plate's top along the string is drawn flat from the string path in step 1.2;** the rest of the plate waits for 1.3.
- **2026-12-10: middle C's rear segment is 130 mm,** a design between a Yamaha S7's muted 100 mm and a Steinway D's tuned 180 mm.
- **2026-12-11: the counter-bearing holds the string 7 mm above the plate,** level with the agraffe's hole, so the wire bears on the hole's top (about 19 N); the first design's 9 mm pressed it onto the hole's bottom.
- **2026-12-11: the hammer is the owner's own design,** not a commercial teardrop: a rectangular soft-maple head, half-round at its striking end, a U of felt wrapped round it (no underfelt), on a square soft-maple shank. Its sizes keep the sourced bore (54 mm) and shank length to the head (131.5 mm).
- **2026-12-11: the hammer is trimmed to about 8.9 g** of head and felt, near the sources' 8.3-8.7 g, keeping the felt's 9.5 mm: the head 9.5 mm thick and 54 mm long, the felt cut 42 mm long.
- **2026-12-11: every string is tied to its own hitch pin,** the Bösendorfer and Grotrian way (Igrec p. 224), not double strung as on a Steinway: each of middle C's strings ends in an eye on its own pin and shares no wire, which keeps the early models simple.
- **2026-12-11: plausible working mechanisms, not a copy of one piano.** The model needs the parts every grand has, working, rather than any one piano to the millimetre; the more of it moves, the better the unpublished sizes can be estimated from what has to fit. The key is pressed slowly through its stroke, never thrown, to prove its parts move and clear each other.
- **2026-12-12: into 3D before the moving parts (steps 3.1 and 3.2 pulled forward).** A flat section can't tell parts that sit side by side from parts that collide, so the collision check needs depth first: a placeholder case and legs in 3D, with middle C's slice inside it, each part given a band across the keyboard. Step 3.1 builds it and reports overlaps; step 3.2 resolves every one, after which any overlap fails the check. Milestone 2 then makes the key work.
- **2026-12-12: overlaps are either joins or failures.** Parts meant to share space (a pin in its rail, a hinge on its centre pin) are declared as joins, each saying how they meet; any other overlap fails the check. Parts that real pianos put between notes (brackets, props, the plate's strut) move beside middle C's note rather than having holes cut for them.
- **2026-12-12: the mechanism is a chain of contacts in Python.** A pose is the key pressed slowly from rest to some depth: each part falls, or is pushed, until it meets what holds it, worked out in `model/` without Blender. It's the same every time, a slider drives it like any other parameter, and the collision check can press the key through its stroke.
- **2026-12-12: the regulation is hardcoded, not a set of sliders.** Key dip, let-off, drop and aftertouch are Igrec's figures, and the parts that set them (the front rail, the capstan's place, the let-off button, the drop screw, the backcheck) are placed to meet them whatever the string path's parameters. The only slider in step 2.1 is the key's depth; the pedals get theirs in 2.3.
- **2026-12-12: the damper gets its own step (2.2)** after the key and action (2.1), and the pedals follow (2.3).
- **2026-12-12: one model, no flat drawing (step 3.3).** The section views look at the 3D solids, cut at middle C's plane, rather than at a second, flat drawing: one set of objects to build, pose and select, and orbiting away from a section view shows the real model. The cut is the true one (the owner's choice): parts standing beside middle C's note, like the action's bracket, show only in the 3D views.
- **2026-12-12: the case is a labelled placeholder** at a Steinway D's published size (274 by 156 cm), its bent side drawn to meet the section's tail; its real shape waits for step 1.4.
- **2026-12-10: the hammer is drawn on its swing in step 1.2,** ahead of the rest of the action, because the FEM studies swing it: square to the string at the strike, turned down about the flange's centre pin to the blow distance at rest.
- **2026-12-09: original drawings only.** The section follows the layout of the Steinway Model M section in Igrec's *Pianos Inside Out*, but nothing is traced from it; the owner's scan of it is never committed.
