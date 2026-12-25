---
paths:
  - "strength/**"
  - "tests/test_strength.py"
  - "tests/test_pinblock_load.py"
  - "model/pinblock.py"
---

# The plate's strength: its struts as a frame

`uv run piano struts` works out what each of the plate's struts carries under the strings' pull (#452). How to run and read it is `/model-guide`; the struts themselves are [frame-soundboard.md](frame-soundboard.md)'s.

- **It reports; it never reshapes the plate,** and it isn't in `piano check`'s design checks: `plate.buckling`'s hand check still is. Its tests are (`tests/test_strength.py`).
- **Every dimension comes from `model/plate.py`.** Never copy one here. What isn't known is a field of `Assumed`, marked as an estimate, and gets a row in `VARIANTS` that shows how far the answers move with it.
- **Prove the solver before trusting the plate:** `strength/beams.py` and `strength/lattice.py` are held to textbook answers (a cantilever, a strut pushed off its centre, Euler's loads, a plate held at its edges, a strip pulled). A change to either needs them all to pass, and a new kind of element its own case.
- **Struts, bar, wall, front flange and agraffe ridge are beams along their sections' centres; the web and the hitch plate are a net of beams.** The strings pull below the struts' centres, so the heights matter as much as the plan: a beam laid at the wrong height loses the bending that governs the treble struts.
- **A note's pull is one straight line** from the pins to its hitch pin, equal and opposite at its ends. #65's strings replace `pulls`, and nothing else has to change.
- **The pinblock's joint is a second study on the same frame** (`strength/pinblock.py`, #466): the block a net of its own, which only presses, rubs and is screwed. The sums the design is held to are by hand (`model/pinblock.py`); this one says how the load shares out between the lip, the screws and the web. **Its peaks move with the net's size** (a net of 26 mm triangles reads the web a fifth lower than 20), so quote its web tension as "about", and never at a side coarser than `SIDE`. Leave out any triangle that spans a step in the web's height: it reads as hundreds of MPa that aren't there.
- **Never quote a strut's own buckling figure as the frame's.** The frame buckles first where its web's front edge lifts, not in a strut.
- **Never show the working limits and the breaking strength as one scale.** 207 MPa is where class 30 iron breaks in direct tension; 20.7 and 46 MPa are what two codes let any cast iron work at.

## Why and sources
- **Beams, not the CAD solid meshed** (the issue's recommendation, 2026-12-25): seconds to run, checked against known answers. The struts' sections were compared with cuts of the plate's STEP: the two treble struts' area, centre and stiffness agree within 2 %. Fillets, bolt holes, casting stresses and the flat iron's own stresses are left out.
- **Its own folder, in the repository's main project** (the agent's, #452): it needs numpy and SciPy, which `model/` may not import; and `fem-study/` is the owner's hands-on lane, built piece by piece with the owner, in another Python. Not taken: either of those, or `cad/`, which builds solids.
- **The working limits.** Tension 46 MPa and compression 154 MPa, from permanent load, or permanent and live load together: Highways Agency, *BD 21/97, The Assessment of Highway Bridges and Structures*, 1997, cl. 4.10 (superseded since; https://www.standardsforhighways.co.uk/tses/attachments/6ea33d54-3c11-4dd0-aa6f-ed17981d825d, read 2026-12-25). Tension 3,000 psi (20.7 MPa), direct or in bending: *New York City Building Code*, 1938, §C26-367.0 (https://up.codes/s/allowable-working-stresses-for-cast-iron, read 2026-12-25). Both are for buildings and bridges, in iron of no stated class; no source found gives a limit for a piano's plate. The stricter is 20.7, a tenth of what class 30 iron breaks at.
- **The breaking strength,** 207 MPa: what class 30 means, 30,000 psi in tension, as in [frame-soundboard.md](frame-soundboard.md).
- **The supports are estimates:** maple at 12,600 N/mm² along the grain (a usual handbook figure, not looked up), the pinblock's ends held at 50 kN/mm, each nose bolt as stiff as its beam's own bending, and no level help from the rim, which leaves the struts the whole pull. That errs high as far as the rim's help goes; it isn't a worst case, since other assumptions raise the figures (`VARIANTS`).
- **A fresh critique** by a subagent that hadn't seen the reasoning (2026-12-25) checked the treble struts by its own statics and agreed; it found that the lowest buckling load wasn't a strut's, and the bass strut's foot missing where it runs into the panel. Both are mended.
- Settled on 2026-12-25, #452.
