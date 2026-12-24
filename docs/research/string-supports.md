# Middle C's string supports in 3D: research for step 3.4

What the FEM study's string model needs from the reference piano that steps 1.2 to 3.3 left open
([fem-supports.md](../../.claude/rules/fem-supports.md), the reference piano's geometry): the front segment's fan, the agraffe's hole
spacing, the bridge pins' sideways lean, the bridge cap's edges and graphite, and friction for each pair the
string touches. Two research passes, 2026-12-14, both by subagents and spot-checked (the Igrec quotes against
his free sample pages). **Read** means the source itself was opened; **excerpt** means only a search snippet
or a secondary reproduction was seen. Step 3.4a (PR #34) used the first three sections; step 3.4b ([#116](https://github.com/kdaquila/open-grand-piano/issues/116)) uses the rest.

## The tuning pins and the fan (step 3.4a)
- **Which side the string leaves:** on a grand the string comes round the tuning pin's right (treble) side,
  seen from above with the player in front, so turning the pin clockwise raises the pitch. [Chang] (read; a
  pianist's practice book, not a technician's manual; no technician's source found that says it).
- **How close tuning pins stand:** their centres "may typically be as small as" 0.75 in (19 mm) apart, or a
  little less [Conklin] (read; a patent's background). A forum rule of thumb, an octave over 13, gives about
  12.7 mm (forum, excerpt), which a trichord can't use.
- **So the pins stand in rows.** Three pins to a note's 13.9 mm (Steinway D poster, middle C) at about 19 mm
  apart can't stand in one or three rows that repeat note by note: a pin's twin one note along would be only
  13.9 mm away. At 19 mm in a close-packed lattice they need about 940 mm² a note, so about 65 mm of pin field
  along the string, which is what the poster shows (middle C's three pins 90-155 mm in front of the agraffe).
  No published drawing of a grand's pin field was found.
- **The fan:** no published angle in plan. A technician gives 20° as excessive for the "string approach
  angle" [Overs] (read; which plane he means isn't said), and a forum post up to 10° as fine (PTG archive,
  2012; forum, read).
- **Tuning hammer tips' outside diameter:** not found (only the socket sizes).
- **The poster's pin field, measured** (the Steinway D poster [Yost], 2026-12-23, in the browser without saving
  the image; the tenor's section between the crossing strut and the first treble one, six even-numbered and four
  odd-numbered columns). Each note's three pins stand in one column, 91.8 px apart on a view where a note is
  45.6 px, so **28.0 mm** by the 13.9 mm note share; each pin farther from the agraffe stands 5.7 px, **1.7 mm**, to
  the treble (the strings run within about 0.5° of the photo's vertical there, so that is a lean against the
  strings too). The next note's column stands half a pitch along, so the field reads as six staggered rows. Every
  string leaves its pin's treble side, the farthest pin's the treble string. About ±1 mm. In the bass and past the
  treble strut the layout wasn't measured.
- **Design (the owner's call, 2026-12-23, #448):** as the poster: columns of three at 28 mm, leaning 1.8 mm a pin,
  every other note's half a pitch farther out, six rows 14 mm apart over 70 mm. The columns are placed so their
  strings leave them 0.6 mm to the treble of their holes; with the lean, that keeps a string 0.65 mm from any other
  coil (0.34 with a 1.3 mm wire) and the pins 18.5 mm apart, a little under Conklin's 19. Middle C's pins stand 90,
  118 and 146 mm in front of the agraffe (bass, middle, treble), their fans +1.15°, +0.29° and −0.24° (towards the
  treble positive).
- **What it replaced (step 3.4a, 2026-12-14 to 2026-12-23):** a lattice of four rows 21.7 mm apart that repeated
  every four notes, its strings in groups of four lanes, middle C's pins at 155, 90 and 112 mm and its fans −2.7°,
  +1.6° and +0.7°. It came from the reasoning above that three pins a note can't stand in rows that repeat note by
  note, which overlooked rows repeating every other note. The FEM study still has its fans and loads.

## The agraffe's holes (step 3.4a)
- **Hole spacing:** no catalogue gives one. The Steinway D poster reads about 3 mm at the agraffe, widening
  to about 4.7 mm at the bridge ([c4-shopping-list.md](c4-shopping-list.md), item 4); the owner's photo of a
  three-hole agraffe reads 3.0 mm (±0.3). A seller's listing gives a metric three-hole agraffe's head as about
  10 mm wide (excerpt only).
- **Design (step 3.4a):** holes 3.0 mm apart in the 10.5 mm head (Bolduc photo), so each outer countersink
  leaves 1.25 mm of wall; the unison widens straight from 3.0 mm at the agraffe to 4.6 mm at the front bridge
  pin, 0.14° per outer string. Each hole's axis in plan halves its wire's sideways turn, as in the section.
- **What it did in step 3.4a** (the fans and the loads since: `piano report`): with the fan, the outer strings turned 2.8° (bass) and 0.9° (treble) sideways at the agraffe
  and the middle one 1.6°; with the 1.48° turn down onto the hole's top, the holes carry 41, 28 and 22 N at
  741 N (the vertical turn alone, 19.2 N). At the strike point the unison is 3.19 mm apart, so the soft pedal's
  shift, which centres the 12 mm hammer between middle C's left string and C sharp's, grows from 2.35 to
  3.76 mm (its clearances stay 0.45 mm each side).

## The bridge pins (step 3.4b)
- **Lean:** Igrec gives 20-30° sideways and 5-10° away from the bridge's middle ([PIO] p. 477, the owner's
  copy; not readable online). Technicians give 15-20°: about 15°, elsewhere 15-20° [Dain] (read); 15-20°
  with about 10° offset, 15-18°, 15° (PTG thread, 2008; forum, read); 17°, giving a 7° side bearing
  [Chupp's] (read).
- **Why, and which way:** pins are angled "to keep the strings in firm contact with the bridge" even as they
  move up ([PIO] p. 41, read); the string "tends to slide down the pin" and press the cap [Dain]. So the pin's
  top leans over the side the string bears on. Technicians aim the lean to bisect the string's wrap (PTG
  thread, 2008; forum). That's our reading of the statics; no source says it in those words.
- **The force it makes (our estimate):** at 13° side bearing each pin pushes the string sideways with about
  2·741·sin 6.5° ≈ 168 N; a pin leaning α turns that into about 168·tan α down on the cap: 45 N at 15°, 61 N
  at 20°, 97 N at 30°, against about 13 N from the 1° downbearing.
- **Material:** steel, brass-plated to cut the friction with the string; titanium as an option ([PIO] p. 41,
  read). Wessell, Nickel & Gross sell polished stainless pins and say plain steel ones rust [WNG pins] (read).
  No nickel-plated bridge pins found.
- **Tops:** traditionally filed flat after driving, some left rounded ([PIO] p. 41, read).
- Technicians blame the side force for loosening pins and for false beats (forum).

## The bridge cap (step 3.4b)
- **Notches:** each starts on the line through the pins' centres (a new cap's slightly nearer the bridge's
  middle, for the groove the string wears); notches "should be deep" with an "almost vertical edge at the
  bridge pins" ([PIO] p. 41, read). One shop's depths, neither note naming the piano: 3 mm in the treble and
  5 mm in the bass, sawn square to the pin line [Yun notching] (read); 2-2.5 mm, the corner cut at about 45°
  [Yun practice] (read).
- **The edge's radius:** not found. Igrec's "almost vertical edge" means a sharp one; the wire wears a groove
  into the cap over time ([PIO] p. 41).
- **Graphite:** Steinway's Model D: the treble bridge "graphite coated, drilled, and notched by hand"
  [Troy D] (read; Steinway's own spec pages say the same, excerpt). It lets the strings render in tuning
  [Chupp's] (read); rebuilders lay a graphite slip coat over polyurethane [Overs] (read). Bösendorfer's and
  Yamaha's practice: not found.

## Friction (step 3.4b)
No source gives a measured coefficient for music wire on an agraffe, a bridge pin or a bridge cap. The one
piano-specific value is fitted, not measured: μ ≈ 0.08 at an upright's V-bar, fitted to pitch shifts after
test blows on one Heintzmann upright, with vibration lowering it further [van den Doel] (read; an unpublished
manuscript). Everything else is a handbook pair standing in for the real contact.

| Pair | Handbook values | Central | Range |
|---|---|---|---|
| Steel on brass (agraffe) | brass on mild steel 0.51 static, 0.44 sliding, dry [Marks] | 0.25 | 0.10-0.50 |
| Steel on the bridge pin (brass-plated steel) | as brass on steel; hard steel on steel 0.78/0.42 dry, 0.11-0.23 oiled [Marks] | 0.25 | 0.10-0.60 |
| Steel on maple, bare | smooth dry wood on hard smooth surfaces 0.3-0.5 sliding [Wood Handbook 2010] (read); air-dry wood on steel about 0.65 static [McKenzie] (summary only); polished steel on softwoods 0.10-0.30, falling with pressure [Koubek] (read) | 0.35 | 0.20-0.60 |
| Steel on maple, graphited | hard steel on graphite 0.21 static, dry [Marks]; nothing on graphite on wood | 0.20 | 0.10-0.30 |
| Steel on felt | dry felt on steel about 0.22 (felt seals) [Machine Design] (read) | 0.22 | 0.15-0.40 |
| Steel on cast iron | mild steel on cast iron 0.23 sliding, dry; 0.13-0.18 oiled [Marks] | 0.25 | 0.15-0.45 |

**Caveats:** a 1 mm wire bearing 20-170 N on radii of a millimetre or so presses harder than brass or maple
can bear, so the wire ploughs a groove (Igrec: hex-core strings "cut into" agraffes, p. 36; the cap's groove,
p. 41); handbook values come from flat sliders at low pressure. Wire carries an oil film from the mill, and
lubricated pairs read 3-10 times lower than dry ones. Where the string wraps a curved bearing, the capstan
form applies (T₂/T₁ = e^{μθ}). So friction is a range for the FEM, not a fit.

**Not read:** McKenzie & Karpovich in full, Guan et al. on wood against steel, Morton & Hearle on wool
fibres (all behind publishers' logins); the scanned table in NASA RP-1228 (Marks' values were read from a text
reproduction that credits it); the ASM Handbook vol. 18, Bhushan and Reblitz.

## Sources
- [Chang]: C. C. Chang, *Fundamentals of Piano Practice*, ch. 2.5, "Setting the pin".
  https://fundamentals-of-piano-practice.readthedocs.io/chapter2/CH2.5.html (read 2026-12-14).
- [Conklin]: H. A. Conklin Jr., US patent 4,920,847, *Tuning pin for pianos*, 1990, background.
  https://patents.google.com/patent/US4920847A/en (read 2026-12-14).
- [Yost]: D. Yost, *Steinway master poster*, 2010.
  https://yost.com/art/steinway/Steinway-master2010-poster-fullrez.jpg (measured 2026-12-23; linked, not saved).
- [Overs]: R. Overs, 1998 lecture. https://overspianos.com.au/98lect.html (read 2026-12-14).
- [PIO]: M. Igrec, *Pianos Inside Out*, 2013: pp. 36, 41 and 48 from the author's free sample,
  https://www.pianosinsideout.com/constbig.pdf (read 2026-12-14); p. 477 from the owner's copy.
- [Dain]: R. J. Dain, US patent 7,884,271, 2011, background (read 2026-12-14).
- [Chupp's]: Chupp's Pianos, *Piano bridge*. https://www.chuppspianos.com/services/piano-bridge/ (read 2026-12-14).
- [WNG pins]: Wessell, Nickel & Gross, *Bridge pins*.
  https://technicians.wessellnickelandgross.com/other-parts/bridge-pins (read 2026-12-14).
- [Yun notching]: Yun's Piano Tuning & Repair, *Bridge notching note*, 30 November 2025.
  https://www.yunspianoservice.com/shop-notes/bridge-notching-note (read 2026-12-22).
- [Yun practice]: Yun's Piano Tuning & Repair, *Bridge notching practice 2024-10*, 10 November 2024.
  https://www.yunspianoservice.com/shop-notes/bridge-notching-practice (read 2026-12-22).
- [Troy D]: Troy University, Davis Theatre, *Steinway & Sons concert grand Model D*, technical details,
  reproducing Steinway's specification.
  https://troy.edu/student-life-resources/arts-culture/davis-theatre/technical-details/steinway-sons-concert-grand-model-d.html
  (read 2026-12-14).
- [van den Doel]: K. van den Doel, *Physical model of piano tuning*, unpublished manuscript, 2013, Table 1.
  persianney.com/misc/pinmodel.pdf (read 2026-12-14).
- [Marks]: *Marks' Standard Handbook for Mechanical Engineers*, 8th ed., McGraw-Hill, 1978, as reproduced in
  R. T. Barrett, *Fastener Design Manual*, NASA RP-1228, 1990, Table IV (read from a text reproduction,
  engineeringlibrary.org, 2026-12-14; the original table not seen).
- [Wood Handbook 2010]: S. V. Glass, S. L. Zelinka, "Moisture relations and physical properties of wood",
  *Wood Handbook*, FPL-GTR-190, USDA FPL, 2010, pp. 4-17 to 4-18 (read 2026-12-14).
- [McKenzie]: W. M. McKenzie, H. Karpovich, "The frictional behaviour of wood", *Wood Sci. Technol.* 2,
  1968, pp. 139-152 (summary only).
- [Koubek]: R. Koubek, K. Dedicova, *Friction of wood on steel*, master's thesis, Linnaeus University, 2014,
  Table 5.1 (read 2026-12-14).
- [Machine Design]: "Felt seals", *Machine Design*, 15 Nov 2002. https://www.machinedesign.com/news/felt-seals
  (read 2026-12-14).
