# The shell: what the sources give

What step 1.4 needs to draw the case around middle C's slice: the rim, the key bed, the beams, the belly rails, the lid and its prop. Searched 2026-12-13. The grading follows [Middle C's shopping list](c4-shopping-list.md): each value ends up **sourced**, **designed** (our choice within what the sources and the assembly allow, with the reason) or an **estimate**. Sources are graded:
- **A:** maker's specification, peer-reviewed
- **B:** technical book, patent, supplier's guide
- **C:** dealer, venue, forum or blog
- **D:** our own measurement from a photo

**Checked by hand:** the values marked ✔ were reread in the source itself after the search, not taken from a summary. Igrec's pages are his printed page numbers, read in the owner's copy of the book (which stays outside the repository).

Makers publish their pianos' size, rim thickness and braces, but no sections. The rim's height, the beams' and the belly rail's sections, and the lid's thickness and angles are found nowhere. So the shell is mostly designed around a few sourced numbers and a measured outline.

## Overall size

| # | Item | Status | Finding | Sources |
|---|---|---|---|---|
| O1 | Length and width | found | ✔ Steinway D: 274 × 156 cm (61¾ in). ✔ **Model M: 170 × 147 cm**, confirming the plan's figure. Others: Bösendorfer 280VC 280 × 161, 290 Imperial 290 × 168; Yamaha CFX 275 × 160 (snippet only); Shigeru Kawai SK-EX 278 × 158; Fazioli F278 278 × 157 (dealer). Dealers' widths for the D disagree (155.6 to 157 cm) | A: [Steinway D], [Steinway M], [Bösendorfer], [Kawai]; C: [Troy], [Royal] |
| O2 | Height | partial | Steinway publishes none for the D or the M. Concert grands are given at 100–103 cm (Bösendorfer 102, Yamaha CFX 103, Shigeru Kawai 102, Fazioli 100), most likely with the lid closed, though none says so. The model's highest point is the lid's hinge at 1008.7 mm, inside that range | A: [Bösendorfer], [Kawai]; C: [Royal] |
| O3 | Key tops above the floor | partial | 71.5 cm for the D and the M (dimensions.com); 73 cm "usually", in one forum post; 75 cm in a microphone maker's note. No standard. The model's 732.4 mm is inside the range | C: [dimensions], [Modartt], [DPA] |
| O4 | Weight | found | D 483 kg, M 274 kg (Steinway). Recorded for the plate's mass check later | A: [Steinway D], [Steinway M] |

## The rim

| # | Item | Status | Finding | Sources |
|---|---|---|---|---|
| R1 | Thickness | found | ✔ Steinway D 3¼ in (82.6 mm), 17 layers of hard rock maple, inner and outer bent together in one piece; ✔ M 2¼ in, 10 layers; B 2¾ in. Boston GP-163: inner rim 38 mm (17 laminations), outer 23 mm (11). 80–90 mm is typical for modern grands (Conklin) | A: [Steinway D], [Steinway M], [Boston]; B: [Conklin case] |
| R2 | Inner and outer split | design | no source gives the D's split. **Design:** outer 1¼ in (31.75 mm), inner 2 in (50.8 mm), near the Boston's proportions | A: [Boston] |
| R3 | Height, and how it meets the key bed | gap | the key bed is glued under the rim at the front; braces are mortised into the sides well below the soundboard and the plate. No height published. **Estimate:** the prototype's (its foot 692 mm above the floor, the outer rim's top 971 mm) | B: [PIO] p. 20; B: [Lutterworth] |
| R4 | Outline in plan | measured | no maker publishes one. **Measured** on a top-down photo of a D (below); the outline is a designed curve through twelve stations | D: [Yost] |

### The outline, measured
[Yost]'s full-resolution poster is 2700 × 4699 px. It shows a Steinway D from above, keys at the bottom and the spine on the left, against a plain grey background. Its edges were measured in the browser, without saving the image, by finding where the case leaves the grey on each row and column of pixels:
- **Scale:** 4332 px from the front of the key slip to the tail, so 0.632 mm/px, from the published 274 cm. The case's width at that scale is 1573 mm against the published 1560 (0.8% over, perspective), so widths are scaled to 1560.
- **Keyboard check:** 1229 mm across, about 52 white keys of 23.6 mm. Its bass end is 159 mm from the spine's outside; the model has 169.
- **Middle C's strings run straight back, parallel to the spine,** about 740 mm from its outside (the model's 721). C5 is the last agraffe, at the strut's foot. Counting agraffes back from there (about 22 px a note) and finding where middle C crosses the bridge gives a speaking length of about 600–640 mm, as in the shopping list.
- **Behind its hitch pin, middle C's line runs under the bass strings and the bass bridge to the tail.** It meets the rim's outside about 2,695 mm behind the key slip; the prototype, laid out from a Model M, had 1,702 mm.

| Station | Behind the key slip (mm) | In from the spine's outside (mm, on the photo) |
|---|---|---|
| The spine's straight run ends | 2600 | 0 |
| | 2680 | 55 |
| The tail's furthest point | 2738 | 409 |
| | 2659 | 813 |
| | 2547 | 908 |
| | 2130 | 980 |
| The bent side, nearly straight from here to the tail | 1523 | 1059 |
| | 1220 | 1169 |
| | 1068 | 1306 |
| | 992 | 1412 |
| | 841 | 1562 |
| The treble side's straight run starts | 765 | 1573 |

Readings are good to about ±10 mm. The case's sides start about 140 mm behind the key slip, with the cheeks in front of them; the model runs the rim to the key slip, as the placeholder did. The spine bulges about 15–25 mm outwards near the tail, probably perspective; the model draws it straight. A centripetal Catmull-Rom spline through the stations comes within 10.6 mm of the 50 rows and columns it was checked against (every 76 mm along the bent side and every 100 mm round the tail). Where the rim bends tighter than it is thick (the treble corner's outside bends at about 90 mm), the inner face's offset is cut where it crosses itself.

## The beams

| # | Item | Status | Finding | Sources |
|---|---|---|---|---|
| E1 | How many, and their wood | found | ✔ Steinway D: 5 solid spruce braces, 2,907 cu in (47,637 cm³) together (a venue's spec page gives 4,052 cu in; Steinway's own is preferred). B: 4, 1,995 cu in. M: 3, 1,196 cu in. Technically braces (Kirkland, of Steinway, in Igrec) | A: [Steinway D], [Steinway M]; B: [PIO] p. 27; C: [Troy] |
| E2 | Layout and joints | partial | jointed to the rim and to the belly rail; in longer grands they converge on a metal shoe behind the belly rail, joined to the plate's horn (Igrec). Some are parallel (Steinway O). Yamaha's patent: four radial and one treble brace, 65 mm wide. Maple dowels to the rim (Steinway; snippet) | B: [PIO] pp. 21, 27–29; B: [US 3,415,151] |
| E3 | Section | gap | none published. **Design:** 88.9 × 78.6 mm (3½ in wide; deep from the rim's foot to 5 mm under the ribs), so the five come to 47,784 cm³, Steinway's volume | |

**Design (layout):**
- One beam runs straight back under middle C to the tail, where the nose bolt under the plate's strut screws into it.
- Two fan to the spine (ending at 1600 and 2450 mm) and two to the bent side (2000 and 1150 mm).
- At the belly rail they are 100 mm apart, side by side rather than converging on a shoe.
- The bent side runs nearly straight back, so the two beams ending on it meet it at a slant, their ends cut along it.

## The belly rail and the key bed

| # | Item | Status | Finding | Sources |
|---|---|---|---|---|
| B1 | Belly rail | partial | the soundboard is glued all round to the rim and the belly rail; nose bolts pass through holes in it; the beams converge on a shoe behind it (Igrec). Steinway's M section names belly rails of spruce and birch (snippet only). No section size anywhere. **Design:** the prototype's two laminations, spruce in front of birch, now standing up to the soundboard's underside, so the board's front edge is glued down on them; their thicknesses stay the prototype's | B: [PIO] pp. 20–21; A: [Steinway UK M] (snippet) |
| B2 | Key bed | found | ✔ 1¾ in (44.5 mm), quarter-sawn spruce planks, on the D, B and M; Boston 42 mm. Steinway's key beds are hollowed from front to back and arched across the front (Igrec) | A: [Steinway D]; B: [PIO] p. 141; C: [Steinert] |

**The key bed stays 38 mm thick for now.** At 44.5 mm it runs into the lyre's top block, its braces, the trapwork block and the soft pedal's lever below it. Those would all have to move 6.5 mm lower, so the change waits for the pedals' trapwork to be refitted.

## The lid and its prop (step 1.4b)

| # | Item | Status | Finding | Sources |
|---|---|---|---|---|
| L1 | Props | partial | a Steinway-style prop with a short stick set in, 31 in; stock props 30 × 2½ × ⅞ in (long) and 22 × 2 × ⅞ in (short), maple. The stick should stand square to the lid | B: [Steve's props]; C: [DPA] |
| L2 | Lid hinge | partial | Steinway-style sectional hinge, eleven 5 in sections and one of 4 in, on a 60⅝ in pin (probably the D's) | B: [Steve's hardware] |
| L3 | Lid's thickness, opening angles | gap | none found. Steingraeber says its concert lid is over 45% lighter than a conventional one | A: [Steingraeber] |

## The string plane's height
A D's strings are 194 mm above the key bed, quoted as Steinway's figure (some Ds measured 197 mm) ([c4-shopping-list.md](c4-shopping-list.md), item 21). The prototype has 211.5 mm. Lowering it moves the plate anchor's drawn height, and with it 27 parts, several of them with fixed coordinates. That's left to step 1.5, where the key's height and the action's stack are settled. The new shell draws its heights from the soundboard (the belly rail's top, the inner rim's, the beams'), so it will follow.

## Sources
- [Steinway D]: Steinway & Sons, *Model D*, specifications. https://www.steinway.com/pianos/steinway/grand/model-d (read 2026-12-13).
- [Steinway M]: Steinway & Sons, *Model M*, specifications. https://www.steinway.com/pianos/steinway/grand/model-m (read 2026-12-13).
- [Steinway UK M]: Steinway & Sons UK, *Model M-170*, its section's legend; read from a search excerpt only (2026-12-13).
- [Boston]: Steinway & Sons UK, *Boston GP-163*. https://steinway.co.uk/?p=1786 (read 2026-12-13).
- [Bösendorfer]: Bösendorfer, *Concert Grand 280VC* and *290 Imperial*. https://www.boesendorfer.com/en/pianos/pianos (read 2026-12-13).
- [Kawai]: Kawai, *Shigeru Kawai SK-EX*. https://kawaius.com/shigeru/models/sk-ex (read 2026-12-13).
- [Royal]: Royal Pianos, *Fazioli F278* (dealer). https://royalpianos.com/en/shop/new-pianos/fazioli-f278 (read 2026-12-13).
- [Troy]: Troy University, Davis Theatre, *Steinway D* specification (venue). troy.edu (read 2026-12-13).
- [dimensions]: dimensions.com, *Steinway Grand Piano Model D*. https://www.dimensions.com/element/steinway-grand-piano-model-d (read 2026-12-13).
- [Modartt]: Modartt forum, thread 7245, key height (forum; read 2026-12-13).
- [DPA]: DPA Microphones, *Fast facts about the piano* (read 2026-12-13).
- [Conklin case]: H. A. Conklin, *The piano case*, in A. Askenfelt (ed.), *Five Lectures on the Acoustics of the Piano*, KTH, 1990. https://www.speech.kth.se/music/5_lectures/conklin/thepianocase.html (read 2026-12-13).
- [PIO]: M. Igrec, *Pianos Inside Out*, Mountain Thunder Publishing, 2013 (the owner's copy).
- [Lutterworth]: *Pianos*, chapter 3 (sample), Lutterworth Press, 2024. https://www.lutterworth.com/wp-content/uploads/extracts/pianos-ch3.pdf (read 2026-12-13).
- [US 3,415,151]: Nippon Gakki, grand piano frame, US patent 3,415,151, 1968.
- [Steinert]: M. Steinert & Sons, *Boston GP-163* (dealer; read 2026-12-13).
- [Steve's props], [Steve's hardware]: Steve's Piano Service, *piano music desks* and *piano cabinet hardware*. https://www.stevespianoservice.com (read 2026-12-13).
- [Steingraeber]: Steingraeber & Söhne. https://www.steingraeber.de (read 2026-12-13).
- [Yost]: D. Yost, *Steinway master poster*, 2010. https://yost.com/art/steinway/Steinway-master2010-poster-fullrez.jpg (measured 2026-12-13; linked, not saved).
