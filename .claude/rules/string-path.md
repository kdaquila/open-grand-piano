---
paths:
  - "model/string_path.py"
---

# Middle C's string path and its hammer

The string from its tuning pin to its hitch pin, the parts it touches, and the hammer that strikes it, drawn from the String path parameters (each sourced or designed, with its `src`). The research behind every value: [c4-shopping-list.md](../../docs/research/c4-shopping-list.md). The plate's sections and the pinblock are in [frame-soundboard.md](frame-soundboard.md); the bridge pins' side bearing too.

- **A concert-size string:** 657 mm speaking length, Steinway D's middle C (RT-425); the heights are measured from the plate's flat top along the string's front, the Plate anchor.
- **The strings 7⅝ in (193.7 mm) above the key bed,** to their underside at middle C's strike point. The Plate anchor keeps its drawn 211.5 mm and defaults to 189.2 mm, which puts the string there; its range is 184-215 mm (below 184 the key meets the wippen's heel felt; above 215 the action no longer fits under the strings and the music desk the pinblock).
- **Both segments muted:** the front by understring felt over a counter-bearing, the rear by felt woven through it. No tuned duplex.
- **The rear segment is 130 mm** (a design).
- **The agraffe seats on its collar,** so the string bears about 7 mm above the plate and climbs from the coil (4-6 mm up) over the counter-bearing. **The counter-bearing holds the string 7 mm above the plate,** level with the agraffe's hole, so the wire bears on the hole's top (about 19 N at the defaults); the hole is drawn with its countersinks and axis, and the report gives the wire's turn and force there.
- **Every string ties to its own hitch pin,** ending in an eye; no string is double strung.
- **The plate's top along the string is flat** in front (the Plate anchor), and under the hitch pin where the string path puts it.
- **The hammer is the owner's design,** not a commercial teardrop: a rectangular soft-maple head, half-round at its striking end, a U of felt wrapped round it (no underfelt, 9.5 mm thick), on a square soft-maple shank with a bridle-joint yoke at the centre pin and a tenon glued and pinned into the head. The head and felt are children of the shank, so they swing with it.
- **Its sizes:** the head 9.5 mm thick, 54 mm long and 12 mm wide across the strings (the soft pedal's room: [dampers-pedals.md](dampers-pedals.md)), the felt cut 42 mm long, about 8.4 g of head and felt (8.9 g before the head narrowed to 12 mm); the bore 54 mm (Steinway's C and D use about 49, which leaves its centre pin 3 mm under Steinway's 146 mm) and the shank 131.5 mm to the head, both sourced. Its knuckle is placed by its knuckle distance ([keys-action.md](keys-action.md)).
- **The hammer is drawn on its swing:** square to the string at the strike, turned down about the flange's centre pin until its crown is the blow distance (47.6 mm, [keys-action.md](keys-action.md)) below the string at rest (19.7° at the defaults). The FEM study swings it along that arc.

## Why and sources
- Concert size, middle C (2026-12-10): [model.md](model.md). RT-425: Chabassier and Duruflé's Steinway D string data, in the shopping list.
- 7⅝ in (step 1.5a, 2026-12-13; the owner left the geometry to the agent): Steinway's figure for the C and D, measured where technicians measure it, to the string at the strike point, rather than the plate's top (the prototype's 211.5 mm). Research: [keys.md](../../docs/research/keys.md).
- Both segments muted (2026-12-10): no tuned duplex keeps the early models simple.
- The rear segment (2026-12-10): a design between a Yamaha S7's muted 100 mm and a Steinway D's tuned 180 mm.
- The agraffe on its collar (2026-12-10): as Igrec describes replacing them (*Pianos Inside Out*). The counter-bearing's 7 mm (2026-12-11, step 1.2c, asked for by the FEM study): the first design's 9 mm pressed the wire onto the hole's bottom.
- Own hitch pins (2026-12-11): the Bösendorfer and Grotrian way (Igrec p. 224), not Steinway's double stringing; each string shares no wire, which keeps the early models simple.
- The hammer (2026-12-11, the owner's design): its sizes keep the sourced bore and shank length; trimmed to about 8.9 g (near the sources' 8.3-8.7 g), and 8.4 g once the owner narrowed it to 12 mm (2026-12-12, [c4-shopping-list.md](../../docs/research/c4-shopping-list.md) row 13) keeping the felt's 9.5 mm; the wood's and felt's densities are cited in the code. The bore kept at 54 mm in step 1.5a.
- The hammer on its swing first (2026-12-10, step 1.2): the FEM study swings it, so it came ahead of the rest of the action.
