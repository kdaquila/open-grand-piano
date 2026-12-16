# The views and the Measured report

The views are defined in `blender/section.py` (`CAMERAS`); pass a name to `--view` exactly as written here. Each view hangs from the anchor its subject hangs from (the string and plate close-ups from the Plate, the keys, action and damper views from the Keyboard, the case and lid views from the Key bed, the whole piano and the pedals from the floor), so it follows the Key bed and Plate sliders. A new view names its anchor and is written in the drawing's coordinates, as drawn before any anchor moves; the self-test fails on any view that renders blank.

## Section views
They look at the solids from the bass side, the keyboard on the right, cut at middle C's plane. Only what that plane cuts shows: parts standing beside middle C's note (the action's bracket, the black key top, the plate's strut, a bridge pin, the props) are in the 3D views.

| View | Shows |
|---|---|
| Whole piano | the whole section |
| Keys and action | the key and the action stack |
| Action | a close-up of the action |
| String path | the string from its tuning pin to its hitch pin |
| String's front | the front end: the tuning pin, the counter-bearing and its felt, the agraffe; the front segments run at an angle to the cut, so only the middle string's first 20 mm or so shows |
| Agraffe | the agraffe's hole close up, the wire bearing on it |
| Bridge and hitch pin | the rear end: the bridge, its pins, the rear felt and the hitch pin |
| Pinblock | the pinblock and the plate's front web |
| Plate's tail | the plate's tail flange on its dowel at the rim |
| Hammer and string | the hammer at rest under the string |
| String path and hammer | only the string path's parts and the hammer (the rest are hidden until another view is picked) |
| Damper | the damper, its underlever and the key's tail |
| Pedals | the lyre and the pedal the cut passes through (the soft pedal) |
| Sostenuto rod | the rod, its blade and the damper's tab |

## 3D views
| View | Shows |
|---|---|
| 3D: whole piano | the case with middle C's slice inside it |
| 3D: middle C's slice | the slice, without the lid |
| 3D: hammer and strings | the hammer and middle C's three strings, without the lid |
| 3D: pin field and agraffe | middle C's strings fanning from their tuning pins into the agraffe's three holes, from above |
| 3D: agraffe | the agraffe close up, middle C's three wires running through its head |
| 3D: rim and beams | the rim, belly rails and beams from above |
| 3D: keys | the key with its white key top, and C sharp's top beside it (only 3D shows the sharp) |
| 3D: damper | the damper with the key, hammer and strings it works with (its wire and wedge felts lie off middle C's plane) |
| 3D: pedals | the lyre and the sustain pedal's chain up to the dampers (the lyre stands under the middle of the keyboard, so the cut at middle C passes through its left pedal) |
| 3D: soft pedal | the soft pedal's chain from the bass end, under the key bed |
| 3D: bridge pins | the strings wrapping their bridge pins, from above (the side bearing) |
| 3D: soundboard and ribs | the board and its ribs from below |
| 3D: plate and strut | the plate and its strut over the soundboard |
| 3D: spine hinge | a spine hinge on the rim and lid |
| 3D: lid open | the lid on its prop, from the treble front |
| 3D: prop | the prop close up inside the bent side, the lid hidden |

## Measured
What `--report` prints and the Measured panel shows:
- **The anchors:** their heights above the floor; the overall length and height.
- **The string path:** what its parameters work out to: its angles, the string's height over the soundboard and above the key bed at the strike, the plate's drop to the hitch pin, the wire's turn and force at the agraffe, each string's tuning pin, fan, turns and force on its agraffe hole, the unison's spacing at the agraffe, the strike and the bridge, the pin field's tightest clearances (a string to another's coil, pin to pin), the side bearing and the bridge pins' stagger, the hammer's swing and centre pin, its head's mass, the tuning pin's end in the pinblock, the plate's clearance over the soundboard and the strut's margin against buckling.
- **The action:** its regulation (let-off, drop, aftertouch, its leverage, the capstan's place) and its stack against Steinway's and Igrec's figures: the hammer's and wippen's centre pins, the spread, the knuckle distance, the key ratio and the capstan's distance straight along the magic line, the magic line's miss and slope, the key tops' heights and C sharp's clearance held down.
- **The damper:** where it starts lifting, its lift, its free play to the stop rail.
- **The sustain pedal:** its free play and travel, the tray's free play, the damper's lift with the pedal held down, the wedges' clearance over the strings.
- **The sostenuto:** its pedal's free play and travel, the blade's clearance over an idle tab and under a held one, a held damper's lift, where the dampers drop as the pedal comes up.
- **The soft pedal:** its free play and travel, the shift, and the hammer's clearance to middle C's left string and to C♯'s.
- **The shell and lid:** where middle C's plane meets the rim, the beams' volume against the D's, the plate dowel's room on the inner rim, the closed lid's and the rim's size, the overhang, the lid's mass; the prop's fit in its cups and its folded clearance, and the lid's treble edge at full stick.
