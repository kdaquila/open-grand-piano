# The plan

The reference piano is built in milestones, each a few steps, each step one branch and one PR. A step's acceptance checks say when it's done.

| Milestone | What it gives | Status |
|---|---|---|
| [1. The section, sourced](milestone-1.md) | The 2D section along middle C, ported from the prototype, then its string path, its frame and soundboard, its shell and its keys drawn from cited parameters: what the FEM studies need first | in progress |
| 2. The action and the dampers | The action's and the dampers' parts drawn from cited parameters, and the key's travel shown moving | later |
| 3. Into 3D | The section's parts extruded across the keyboard, then real solids, note by note | later |

## Decisions

- **2026-12-09: the project starts.** An open, cited reference grand piano, because a grand's details are scattered across trade secrets, a few books and rebuilders' experience. It starts as a 2D section and grows into 3D; its dimensions are shared with the owner's FEM studies and, later, a virtual instrument.
- **2026-12-09: public from day one,** with every value marked as sourced or estimate, so early drafts can't mislead.
- **2026-12-09: MIT for the code, CC BY 4.0 for the model** (its dimensions, drawings, renders and docs): open to anyone, makers included, with credit to the project. `model/` holds the definition, apart from the Blender code, so the license line is clear and other programs can read it.
- **2026-12-09: port everything first, then make it parametric system by system.** The prototype's 159 parts come over as they are, so the whole piano shows from the first step; each part then gets parameters when its system's step comes. Until then it hangs from an anchor and moves with it.
- **2026-12-09: the section is cut along middle C (C4),** the string the FEM studies model, so the drawing and the simulation share one string, strike point and speaking length. The note may become a parameter later, with the register's choices (damper felt, backscale) from a cited table.
- **2026-12-09: original drawings only.** The section follows the layout of the Steinway Model M section in Igrec's *Pianos Inside Out*, but nothing is traced from it; the owner's scan of it is never committed.
