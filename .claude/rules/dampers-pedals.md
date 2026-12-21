---
paths:
  - "model/damper.py"
  - "model/pedals.py"
  - "model/sostenuto.py"
  - "model/shift.py"
---

# The damper and the pedals

Middle C's damper and the three pedals, each a chain of contacts pressed slowly, like the key ([keys-action.md](keys-action.md)). Each regulation figure is hardcoded: the parts that set it are placed to meet it, and their proportions are designs.

## The damper
- **A Steinway-style backaction** (Igrec p. 74): the underlever hinged on a flange on the underlever tray (itself hinged to the belly rail), reaching over the key's tail; its top flange carries the wire straight up through the guide rail (on the front belly rail), between middle C's unison and the next note's, off middle C's plane, to a head with trichord wedge felts. The head is a plain block over its felt, the agent's design.
- **It rises straight up,** so a body can lift as well as turn.
- **Its regulation:** lifting starts at half the hammer's blow (pp. 74, 181); with the key held down, 2 mm of free play before the underlever meets the stop rail (1-3 mm, p. 178); the idle tray 1.5 mm under the underlever (1-1.5 mm, p. 186); the wedges' tips just below the strings (p. 183); the felt 9.5 mm wide (Renner). The key held down lifts it about 5.5 mm. **The two wedges between the three strings** clear each by 0.4 mm where the strings are closest, at the felt's front, since the unison narrows towards the agraffe ([string-path.md](string-path.md)).

## The lyre
- **The lyre stands under the middle of the keyboard,** between E4 and F4, its three pedals 60 mm apart (a design): the soft pedal on the left, about under middle C, so the cut at middle C shows it; the sostenuto beside it; the sustain on the right, whose chain shows only in the 3D views.

## The sustain pedal
- **The chain:** the pedal turns on its pin in the lyre box; its rod's nut pushes up the trapwork lever, hinged at its back under the key bed; the lever lifts the pitman dowel (12 mm, p. 408) through the key bed, which turns the underlever tray up; the tray's felt lifts every underlever. The underlever rests on the key's end felt or the tray's felt, whichever lifts it more, or else hangs from the damper on the strings.
- **Its travel is derived, not set:** 3.5 mm of free play at the pedal's front (3-4 mm, p. 179) places the rod's nut; held down, the pedal lifts the dampers as far as the key does (p. 180), which places the lever's stop felt and so the travel (9.3 mm at the defaults). The wedges then clear the strings by about 4 mm (at least 1.5 mm, p. 180).

## The sostenuto
- **The rod on a bracket on the front belly rail** (the usual grand design, p. 186; New York Steinways hang it on the action frame). Its blade points almost straight down at rest and turns horizontal at full travel (p. 187), its tip under the dampers' tabs, which are pinned and sprung so they fold down (p. 325).
- **The hold is remembered, read only:** whether the blade holds a damper depends on the order things happened, so the model remembers it (`sostenutoHeld`, worked out by `section.remember` from the order the pose parameters move in; `poses.played` plays an order), which nothing else sets. It turns yes when the blade comes round under a raised tab (raised by the key or the sustain pedal), and no when the blade swings back out, about 60% of the way down the pedal's travel. A pose is still worked out from its values alone, the memory being one of them; the rule that updates it is in `model/sostenuto.py`. There is no second key pose parameter.
- **Its regulation:** 0.5 mm of lost motion at the pedal (p. 188); the blade horizontal at full travel, which places the rocker's stop felt (travel 8.3 mm); the blade's tip 1.4 mm over an idle tab as it turns (just under 1.5 mm, p. 188); the blade under half the tab's length (p. 188). The rod, blade, tab and lever are as small as the damper's 5.5 mm lift leaves room for.
- **The check plays the orders that matter:** key, pedal, key up, pedal up; pedal first, then the key; the sustain pedal, then the sostenuto, then the sustain up.

## The soft pedal
- **It shifts the whole key frame,** keys and action together, towards the treble (pp. 74-75, 178): a lever under the key bed, hinged at the bass end, works a crank whose arm comes up through the key bed and pushes the frame's left end; a sprung arm at the treble end (the key frame return spring, p. 155) pushes it back, and a capstan over the lever stops it (p. 180). The dags stay put (p. 152).
- **The shifted hammer misses middle C's left string,** centred between it and C♯'s left string: the shift is half a note's share less the unison's spacing where the hammer strikes, whatever the wire (3.76 mm, the unison 3.19 mm apart there), with about 0.45 mm to spare each side. It's regulated once, at the defaults (`string_path.soft_shift`): moving the speaking length or the strike point parts the two clearances (about 0.26 and 0.64 mm at their parameters' far ends), as a real piano would need regulating again. This is why the hammer head is 12 mm wide: only a head narrower than about 12.4 mm can miss middle C's left string without striking C♯'s.
- **Its regulation:** 0.5 mm of free play at the pedal (p. 180); the capstan where the frame has slid that far (the pedal's travel, 13.1 mm at the defaults).

## Why and sources
- Page numbers are Igrec's *Pianos Inside Out*. The damper designed round his regulation (2026-12-12, step 2.2; the owner left the head and felts to the agent).
- The lyre's place (2026-12-12, the owner's choice): as in a real grand, rather than moved so the sustain pedal sits under middle C.
- The sustain's travel (2026-12-12, step 2.3): no source gives a grand pedal's travel.
- The sostenuto's memory (2026-12-12, the owner's choice, replacing a second key slider chosen earlier that day).
- The soft pedal (2026-12-12, the owner's choices): the whole frame shifts, as a real grand's does, rather than only middle C's hammer; the hammer misses the left string, the traditional setting (Igrec pp. 75, 178), rather than striking it with a softer part of its felt; the head 12 mm, not 12.7 (concert hammers are up to 12 mm, Igrec p. 73). The chain is a design after p. 137.
- The shift's 3.76 mm (step 3.4a, PR #34, 2026-12-14): the agraffe's holes 3.0 mm apart narrow the unison at the strike from 4.6 to 3.19 mm, so the shift that keeps the head centred between middle C's left string and C♯'s grows from 2.35 mm, and the pedal's travel from 8.3 mm. Regulating it once at the defaults (rather than following the parameters) came from that PR's review: the strut was placed for a shift that varied with the sliders.
