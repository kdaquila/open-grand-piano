# Glossary

One name for each thing, used everywhere: in the model's data, the Blender panels, the code and the docs. Other names a thing goes by are listed with it, so a source that uses them can still be matched.

**How a name is chosen.** Part names follow the first prototype's, which follow Igrec's *Pianos Inside Out* (Steinway's usage, for the Model M). Where makers or countries use another word, it goes under *Also called* (pinblock, *also* wrest plank). When this repo uses a term of its own, it's defined below.

## Terms of this project

- **Section:** the piano cut along one string and seen from the bass side, keyboard on the right; the parts' numbering and profiles are laid out in it. Its axes are in millimetres: x from the front face of the key slip towards the tail, y up from the floor.
- **The cut:** the string the section follows, middle C (C4, note 40 of 88), the same string the FEM studies model. Lengths along the string (speaking length, strike point, backscale) are true for this note only.
- **Anchor:** a height that a group of parts hangs from, measured from its parent anchor (or the floor), such as the key bed above the floor. Every part moves with its anchor; a part drawn from parameters is placed relative to it (the string path, relative to the plate's flat top).
- **Source:** where a value comes from: a citation (title, publisher, page or URL); *design* when it's chosen for this piano within what the sources allow, the reason in its note; or *estimate* when it has neither yet. A **note** gives the caveats, such as "Model M only" or "a typical range".
- **Parameter:** a named dimension a part is drawn from, with one nominal value; each is *sourced* (cited) or *designed* (chosen, with its reason). A **pose parameter** says how far a key or pedal is pressed, or where the lid stands.
- **Profile:** a part's 2D outline with a material (`model/shapes.py`), drawn in the section, in plan or from the side, or a rod between two points in 3D, which its CAD script extrudes, revolves or sweeps into a solid; the part's dimensions live in its coordinates.
- **CAD part:** a part built as an exact solid in code (`cad/`, build123d), exported as STEP and glTF.
- **Pose:** the mechanisms at some setting of the pose parameters; every moving part rides rigidly on a **body** that turns, lifts or slides.
- **Feature:** a named face of a CAD part's solid (an agraffe hole's bore, its countersinks), which checks measure and Blender's scripts dress by name.
- **System:** the group a part belongs to: case, lid and desk, keys, action, dampers, strings and soundboard, pedals, legs.

## Along a string

From the keyboard end to the tail; [research/string-path.md](research/string-path.md) has the detail and its sources.

- **Speaking length:** the part of the string that sounds, from the front termination to the bridge.
- **Front termination:** where the speaking length starts: an **agraffe** (a brass stud screwed into the plate, the string passing through its hole) or the **capo d'astro bar** (*also* capo bar: a ridge on the underside of the plate that the string presses up against).
- **Front segment:** the string between the tuning pin and the front termination. **Muted** by understring felt, or **tuned** to ring (*also* front duplex).
- **Pin field:** the tuning pins in the pinblock. Each note's three stand in a **column**, one behind the other, and every other note's column stands half a step farther out, so the field reads as six staggered rows; every string leaves its pin's treble side and runs down past the nearer pins to its agraffe. **Coil:** the turns of wire round a tuning pin.
- **Counter-bearing:** a raised ridge or bar of the plate between the tuning pin and the front termination that the front segment bears on (through felt, when it's muted). Here it's a feature of the plate (73), not a part of its own (no 73B since #409): the rounded top edge of the bank where the plate rises from the agraffe's level to the raised flat under the tuning pins; the string comes down from it into the agraffe.
- **Strike point:** where the hammer meets the string. The **strike line** is the line of strike points across the keyboard.
- **Hammer:** a felt-covered wooden **head** (*also* molding), glued on a **shank** that swings on its **flange's centre pin**. Commercial hammers have a teardrop of **top felt** over a firmer **underfelt**; this piano's is a thin core, half-round at its end, in one pear-shaped felt, with no underfelt. The felt's top is the hammer's **crown** (not the soundboard's). Its **bore** is how far the crown is from the shank's centre; the **blow distance** is how far the crown rests below the string.
- **String height** (*also* string plane): the strings' height above the key bed, measured to their underside at the strike point (7⅝ in on a Steinway C or D). The Plate anchor measures the plate's top, a little lower.
- **Action spread** (*also* spread): the distance between the hammer flange's centre pin and the wippen's, in a straight line (about 112 mm; Igrec, p. 282). The **stack** is the action's rails and parts between the key and the hammer.
- **Touch point:** where the key's dip and leverage are measured, 13 mm in from the key's front. The **key ratio** is the balance point to the capstan over the touch point to the balance point (about 0.5).
- **Magic line:** the line through the key's balance point and the wippen's centre pin; at half the key's travel the capstan's contact with the wippen's heel should lie on it, or the heel felt rubs (Igrec, pp. 314, 378).
- **Bridge:** the hardwood rail on the soundboard where the speaking length ends; the string is bent sideways round its **bridge pins**. Here one board of solid maple, its top notched where the strings leave it; many makers glue a separate **bridge cap** on top (no part of its own here, and 80A no longer used, since #408).
- **Plate** (*also* frame, harp): the one iron casting that carries the strings' pull (73). Its features, front to back: the **web**, thin iron over the pinblock, with the **front flange** up along its front edge; the **bar** across the whole plate over the strings, which is the capo bar in the treble; the **struts** (*also* crossbars), from the bar back over the soundboard; the **hitch plate**, where the strings are hitched; the **tail panel**, raised, for the overstrung bass strings; and the **rim flange** round the edge, on its dowels. (A strut was once a part of its own, 73A; the number isn't used again, since #67.) A **boss** is a thickened pad with a flat seat and a hole, where a bolt or screw passes through. A strut is a slim **rib** on a wider **foot**, which runs into the bar with flared corners and out on the casting behind in a rounded **nose**; its **heel** is where its underside comes down to the web; its **landing** is where its foot comes down flush onto the hitch plate, in one arch over the plate's front edge. The **step** is the one diagonal wall from the hitch plate up to the tail panel, the middle strut's rib its upper edge. The **shoulder** is the broad round by which the panel comes down to the rim flange. The **lip** is the bass strut's foot run on past the bar to the plate's front corner, over the pinblock's bass end. The **pinblock lip** (*also* pinblock flange, plate flange) is the rib cast under the web along the pinblock's rear, on the tail side, which the block presses on and which so takes the strings' pull; it isn't the front flange, nor the bass strut's lip. The **ridge** is the thicker iron under the web along the agraffes.
- **Rear segment** (*also* backscale, rear duplex): the string behind the bridge, up to the hitch pin. **Muted** by felt woven through it, or **tuned** by a bearing (a duplex bar or aliquot) that sets a ringing length.
- **Coil:** the string's turns round its tuning pin; its end goes into the **becket**, the hole through the pin (its **eye** in the CAD, where "becket" names the wire's end in it).
- **Hitch pin:** the pin in the plate that the string's far end is looped round or tied to.
- **Eye:** the loop in a tied string's end, round its hitch pin. The **twist** is the wire's tail wound round the string itself in front of the eye, which holds it closed; the string inside it and on to the bridge is the **standing wire**. The eye and twist together are the **tie**.
- **Downbearing:** how hard the strings press down on the bridge, set by the small angle they bend through over it; the **composite** downbearing adds the front and rear bends.
- **Knuckle:** the leather-covered roller under the hammer shank that the jack and the repetition lever push. Three parts here (47A its core, 47B its covering, 47C the strip that glues it into the shank); 47, the knuckle as one, no longer used (#431).
- **Backcheck** (*also* back check): the padded block on a wire at the back of the key that catches the hammer's **tail** as it falls back from the string (the hammer is then *in check*). Part 22 is three solids: the maple **block**, round on top; its **cushion**, red felt on the side the tail meets; and its **leather**, one strip up that side (the **catching face**), over the top and a little way down the back. Its wire is 23.
- **Yoke:** the hammer shank's wide end, forked round its flange, narrowing to the slender shank behind the knuckle.
- **Crown:** the soundboard's upward arch (and, on a hammer, the top of its felt).

## Registers

The same contact points run the length of the keyboard, but four of them change character between the bass and the top treble ([research/string-path.md](research/string-path.md), *Variation by register*):

- **Bass:** copper-wound strings, one or two per note, on a separate bass bridge.
- **Tenor:** plain steel, three strings per note (the lowest few sometimes wound pairs), on the long bridge.
- **Treble:** plain steel, three per note; agraffes in the lower treble, the capo bar above.
- **Top treble:** plain steel under the capo bar, with no dampers.

Where the boundaries fall depends on the piano's design, so the notes at each boundary (and C4's own register details, such as its damper's felt and whether its rear segment is muted or tuned) are cited per piano.

## Parts

Each part's name, other names and number in the section's numbering (from Igrec's Model M section; a letter marks a part split out of it; -M and -L mark the middle and left pedals' copies of the damper pedal's parts, and the parts of the middle and left pedals' trapwork that stand in for them). This list must match the model's data (`model/section_parts.py` and the modules that draw parts from parameters: `string_path.py`, `action.py`, `damper.py`, `pedals.py`, `sostenuto.py`, `shift.py`, `soundboard.py`, `frame.py`, `case.py`); `uv run piano check` compares them.

### Case

| No. | Name | Also called |
|---|---|---|
| 1 | Key bed |  |
| 67 | Key slip |  |
| 68 | End block | Key block, cheek block |
| 69 | Fallboard | Key lid |
| 69A | Fallboard pivot pin |  |
| 69B | Fallboard pivot flange |  |
| 70 | Stretcher | Cornice |
| 70A | Stretcher top |  |
| 83 | Front belly rail |  |
| 84 | Belly rail, spruce |  |
| 85 | Belly rail, birch |  |
| 99 | Back bottom |  |
| 100 | Outer rim | Case |
| 100A | Inner rim |  |
| 101 | Beam | Brace |

### Lid and desk

| No. | Name | Also called |
|---|---|---|
| 102 | Lid |  |
| 102A | Lid button |  |
| 102B | Lid hinge |  |
| 102C | Front lid |  |
| 102D | Spine hinge | Lid butt hinge |
| 102E | Spine hinge lid leaf |  |
| 103 | Lid prop rail |  |
| 103A | Lid prop rail felt |  |
| 103B | Lid catch |  |
| 104 | Lock bar |  |
| 104A | Lock bar felt |  |
| 104B | Lock bar buttons |  |
| 105 | Music rack slide |  |
| 106 | Music rack frame |  |
| 106A | Music rack frame stop |  |
| 107 | Music rack | Music desk |
| 107A | Music rack button |  |
| 107B | Music rack hinge |  |
| 107C | Music rack prop hinge |  |
| 108 | Lid prop | Long stick |
| 108A | Short lid prop |  |
| 108B | Lid prop hinge |  |
| 108C | Lid prop button |  |
| 108D | Lid prop cup |  |

### Keys

| No. | Name | Also called |
|---|---|---|
| 2 | Key frame |  |
| 2A | Key frame return spring |  |
| 2B | Key frame return spring bracket |  |
| 3 | Front rail |  |
| 4 | Front key pin |  |
| 5 | Front rail cloth punching |  |
| 5A | Front rail paper punchings |  |
| 6 | Balance rail |  |
| 7 | Glide | Balance rail glide |
| 8 | Balance pin |  |
| 9 | Balance rail bearing | Half-round dowel; balance rail punching in other brands |
| 9A | Balance rail felt strip | only in Steinways |
| 10 | Back rail |  |
| 11 | Back rail cloth | Key rest cloth |
| 11A | Back rail cloth underfelt |  |
| 12 | Key stop rail prop |  |
| 12A | Key stop rail prop block |  |
| 13 | Key stop rail |  |
| 14 | Key frame stop | Dag |
| 15 | Key |  |
| 15A | Key lead |  |
| 16 | White key top |  |
| 17 | Black key top |  |
| 18 | Front key bushing |  |
| 19 | Key button |  |
| 20 | Balance key bushing |  |

### Action

| No. | Name | Also called |
|---|---|---|
| 21 | Capstan screw |  |
| 22 | Backcheck |  |
| 23 | Backcheck wire |  |
| 24 | Key end felt |  |
| 25 | Action bracket |  |
| 26 | Wippen rail |  |
| 27 | Wippen flange |  |
| 28 | Wippen | Repetition |
| 29 | Wippen heel felt |  |
| 30 | Jack | Fly |
| 31 | Jack tender |  |
| 32 | Jack regulating screw |  |
| 32A | Jack regulating button |  |
| 33 | Wippen spoon |  |
| 34 | Repetition lever post |  |
| 35 | Repetition lever | Balancier |
| 36 | Repetition lever regulating screw |  |
| 36A | Repetition lever regulating button |  |
| 37 | Repetition spring |  |
| 38 | Repetition felt block |  |
| 39 | Repetition end covering |  |
| 40 | Shank rest felt | Shank rest cloth in pianos with a shank rest rail |
| 41 | Let off rail |  |
| 42 | Let off screw |  |
| 42A | Let off button |  |
| 43 | Hammer rail |  |
| 44 | Hammer shank flange |  |
| 44A | Hammer centre pin |  |
| 44B | Hammer flange screw |  |
| 45 | Drop screw |  |
| 46 | Hammer shank |  |
| 46A | Hammer shank bushing |  |
| 47A | Knuckle core |  |
| 47B | Knuckle covering |  |
| 47C | Knuckle strip |  |
| 48 | Hammer head |  |
| 48A | Hammer felt |  |
| 48B | Hammer head pin |  |

### Dampers

| No. | Name | Also called |
|---|---|---|
| 49 | Underlever tray |  |
| 49A | Underlever tray end pin | Pivot pin |
| 49B | Underlever tray felt |  |
| 50 | Underlever tray spring |  |
| 50A | Underlever tray spring punching |  |
| 51 | Underlever tray cushion |  |
| 52 | Underlever flange |  |
| 53 | Underlever |  |
| 53A | Underlever lead |  |
| 54 | Underlever top flange |  |
| 55 | Damper wire screw |  |
| 56 | Sostenuto tab |  |
| 57 | Damper stop rail |  |
| 58 | Damper wire |  |
| 59 | Damper guide rail |  |
| 60 | Damper head |  |
| 61 | Damper felts |  |
| 65 | Sostenuto rod |  |
| 65A | Sostenuto rod blade |  |
| 65B | Sostenuto lever |  |
| 66 | Sostenuto bracket |  |

### Strings and soundboard

| No. | Name | Also called |
|---|---|---|
| 62 | String |  |
| 62A | Understring felt |  |
| 62B | Rear felt |  |
| 63 | Agraffe |  |
| 64 | Tuning pin |  |
| 71 | Pinblock | Wrest plank |
| 72 | Bellymen felt |  |
| 73 | Plate |  |
| 74 | Nose bolt |  |
| 75 | Plate bolt |  |
| 75A | Front edge bolt |  |
| 75B | Web screw |  |
| 76 | Plate support dowel |  |
| 77 | Hitch pin |  |
| 79 | Bridge pin |  |
| 80 | Bridge |  |
| 81 | Soundboard |  |
| 82 | Soundboard rib |  |

### Pedals

| No. | Name | Also called |
|---|---|---|
| 86 | Lyre support beam |  |
| 87 | Lyre top block |  |
| 87A | Lyre post |  |
| 87B | Lyre box |  |
| 87C | Lyre bottom board |  |
| 87D | Lyre brace |  |
| 87E | Pedal rod guide rail |  |
| 88 | Pedal plate |  |
| 88A | Damper pedal | Sustain pedal, right pedal |
| 88A-M | Sostenuto pedal | Middle pedal |
| 88A-L | Soft pedal | Una corda pedal, left pedal |
| 88B | Pedal rest felt |  |
| 88C | Pedal cup rubber boot |  |
| 88C-M | Pedal cup rubber boot |  |
| 88C-L | Pedal cup rubber boot |  |
| 88D | Pedal pin |  |
| 89 | Pedal rod |  |
| 89-M | Pedal rod |  |
| 89-L | Pedal rod |  |
| 89A | Pedal rod nut |  |
| 89A-M | Pedal rod nut |  |
| 89A-L | Pedal rod nut |  |
| 90 | Trapwork lever |  |
| 90-M | Sostenuto rocker |  |
| 90-L | Soft pedal lever | Shift lever |
| 90A | Trapwork spring |  |
| 90B | Trapwork leather punching |  |
| 90B-M | Trapwork leather punching |  |
| 90B-L | Trapwork leather punching |  |
| 90C | Pitman dowel cushion leather |  |
| 90C-L | Soft pedal lever tip felt |  |
| 90D | Trapwork lever stop felt |  |
| 90D-M | Trapwork lever stop felt |  |
| 90D-L | Soft pedal lever stop capstan |  |
| 91 | Trapwork hook |  |
| 92 | Trapwork block |  |
| 92-M | Sostenuto rocker bracket |  |
| 92-L | Soft pedal lever block |  |
| 92A | Trapwork pivot pin |  |
| 92B | Trapwork washer |  |
| 93 | Pitman dowel | Trapwork link |
| 93-M | Sostenuto dowel | Sostenuto linking dowel |
| 93-L | Key frame shift crank |  |
| 93A-L | Key frame shift crank bracket |  |

### Legs

| No. | Name | Also called |
|---|---|---|
| 94 | Caster |  |
| 94A | Caster socket |  |
| 95 | Leg |  |
| 95A | Leg top |  |
| 95B | Leg-top block |  |
| 96 | Leg plate |  |
| 96A | Leg plate wedge |  |
| 97 | Leg locking cam |  |
| 98 | Leg support block |  |
