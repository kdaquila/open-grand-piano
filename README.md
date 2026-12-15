# open-grand-piano

An open, cited, parametric model of a grand piano.

The grand piano is more than three centuries old, yet the details of how one is built are surprisingly hard to find. Makers keep their scale designs as trade secrets, published sources each cover one corner of the instrument, and most of the know-how lives with a small community of rebuilders and technicians. This project gathers what can be found into one open reference piano. Every part is drawn, every dimension says where it comes from, and anyone can use it, check it and improve it.

It starts as a 2D section (a slice through the piano along one string) and grows into a 3D model. The same dimensions feed physical simulations of the instrument (finite-element models of its strings and soundboard) and, one day, a virtual instrument built from them.

## Why: four links of one chain
A grand piano sounds exquisite, but it's too big and too expensive for most people ever to own. A mid-range digital piano is a fair compromise, but its sound is the maker's, and so are its limits. This project aims at the alternative: a virtual instrument good enough to stand in for a grand, and a way to live with it at home.

1. **The reference piano** (`model/`, `blender/`) pins down the geometry, every dimension cited or designed.
2. **The FEM study** (`fem-study/`) turns that geometry into a ground truth: the frequency structure a real string, hammer and supports produce.
3. **The real-time engine** (`engine/`) is refined against that ground truth, where a wide parameter space alone couldn't pin it down.
4. **The cabinet** (`cabinet/`) gives the instrument a home: a digital piano, a PC, speakers and audio gear that look like a piano in a living room rather than a cluttered studio, with visualizations now and build instructions later.

## Where it stands

- **The section:** the parts of a grand piano, from the key slip to the tail and from the floor to the lid, built as solids in Blender and seen in section where middle C's plane cuts them. Most still come from a first prototype, laid out like the Steinway Model M section in Mario Igrec's *Pianos Inside Out*, and are estimates.
- **Middle C's string path, from parameters:** the string from its tuning pin to its hitch pin, and the parts it touches (the pins, the counter-bearing and felts, the agraffe, the damper, the bridge), and the hammer that strikes it, drawn from 26 parameters, each sourced or designed. The hammer is drawn at rest on the arc it swings through to the string, so the FEM studies can follow its swing. It's a concert-size string (657 mm speaking length) for a piano of its own design, with both its front and rear segments muted. The research behind every value is in [docs/research/c4-shopping-list.md](docs/research/c4-shopping-list.md).
- **The soundboard, its ribs and the bridge (step 1.3a):** the board 9 mm thick, thinning to 6 mm at its edges, and its ribs drawn in plan, diagonal under the strings, from published Steinway D values; the bridge a laminated body under a maple cap; middle C's strings turning 13° round each staggered bridge pin (the side bearing, a design with a slider). The research is in [docs/research/frame-soundboard.md](docs/research/frame-soundboard.md).
- **The plate and the pinblock (step 1.3b):** designed to fit, since no source gives their sections: the plate in three pieces along middle C (the front web, the hitch-pin rail, the tail flange), 10 mm over the soundboard, tied by a strut beside middle C sized against buckling under a third of the strings' 210 kN; a nose bolt into the beam, the plate bolt down its support dowel into the rim; the pinblock in 7 maple plies. The report gives the plate's clearance and the strut's margin.
- **The shell's structure (step 1.4a):** the case at concert size, a Steinway D's 274 by 156 cm: its rim 3¼ in (82.6 mm) thick as Steinway gives it, its outline a designed curve through stations measured on a photo of a D from above. Middle C's strings run straight back, so its section now reaches the rim at the tail, not at the prototype's 1,702 mm. Five spruce braces (the beams) from the belly rail to the rim, as many and as much wood as the D's; the belly rails carry the soundboard's front edge. The research is in [docs/research/shell.md](docs/research/shell.md).
- **The closed lid (step 1.4b):** Steinway's 274 by 156 cm is the closed lid's outline (Yamaha measures a grand to the lid's end), so the rim sits ¾ in inside it all round, 2,721 by 1,522 mm, and middle C's section meets it 2,677 mm behind the key slip. The lid and its front flap at that size, the flap on a 60⅝ in sectional hinge sold for Steinway's, and three brass butt hinges on the spine.
- **The lid opening (step 1.4c):** a Lid slider opens the lid on its spine hinges to the short stick (10°) or the long (38°), the flap folded back. A Steinway-style two-stage prop stands near the front of the bent side, placed so each stick meets the lid square in its cup, and folds along the rim.
- **The keys (step 1.5):** the strings lowered to Steinway's 7⅝ in above the key bed and the action stack refitted under them, its wippen 112 mm from the hammer's centre pin in a straight line (1.5a, corrected in 1.5b); middle C's key redrawn under it, its top 62 mm above the key bed, its wippen's heel on Igrec's magic line, a key ratio of 0.47 measured as Igrec measures it, straight along the magic line, the knuckle 18.5 mm from the hammer's centre pin (1.5c), the white key top and C sharp from parts suppliers' sizes, C sharp standing 2.2 mm above the naturals when held down. The research is in [docs/research/keys.md](docs/research/keys.md).
- **Next:** the owner's choice of the next milestone. See [the plan](docs/plan/README.md).

## What's in the repository

| Folder | What it holds | License |
|---|---|---|
| `model/` | The piano's definition: its parts, their shapes in millimetres, the anchors they hang from, and where each value comes from. Plain Python with no Blender, so anything can read it. | CC BY 4.0 |
| `blender/` | Draws the model in Blender, with a Piano tab of sliders, and tests it. | MIT |
| `src/grandpiano/` | The command line, `uv run piano ...`. | MIT |
| `fem-study/` | The FEM study: a slow, high-accuracy finite-element simulation of middle C's string, its supports and hammer, built hands-on with the owner. Its own uv project (Python 3.15, JAX); its plan is [docs/fem-study-plan.md](docs/fem-study-plan.md). | MIT |
| `engine/` | The real-time engine (piano-lab): a physically modelled piano in C++, with its audio service, web server and touch-first web UI. On hold until the model and the FEM study give it targets. Its own build and gate (`npm run check`, from `engine/`); see [its README](engine/README.md). | MIT |
| `cabinet/` | The cabinet: furniture that holds a MIDI keyboard, a PC, an amplifier, an audio interface and speakers, modelled in Blender by script. Its own uv project and gate (`uv run cabinet check`, from `cabinet/`); see [its README](cabinet/README.md). | MIT; its textures are CC0 |
| `docs/` | The [glossary](docs/glossary.md), the [plan](docs/plan/README.md), and [research notes](docs/research/). | CC BY 4.0 |
| `references/` | The owner's own reference photos (see its README). | CC BY 4.0 |

**Licensing:** the code is MIT ([LICENSE](LICENSE)). The model itself (its dimensions, drawings, renders and docs) is [CC BY 4.0](LICENSE-MODEL.txt): use it for anything, commercial work included, as long as you credit this project. Bare measurements are facts and belong to no one; the license covers the drawings and the way the model is put together.

## Sources and honesty

- **Every part has a source:** a citation (title, publisher, page or URL), the word *design* (chosen for this piano within what the sources allow, the reason in its note), or the word *estimate*. A note gives the caveats, such as "Model M only" or "a typical range". Estimates are fine; unmarked guesses are not.
- **Its own design.** The reference piano isn't any maker's piano. Makers' published measurements are starting points; where none is published, the value is designed, and the FEM studies test the ones that matter.
- **Original drawings only.** The parts are drawn from dimensions, never traced from a book's or a maker's illustration. Books and online pictures are references: they're cited or linked, never copied into the repository. Only the owner's own photos are committed (see [references/README.md](references/README.md)).
- **One name per part.** The [glossary](docs/glossary.md) sets the names, with the other names each part goes by.

## The section

A slice along middle C (C4), the string the FEM studies model, seen from the bass side with the keyboard on the right.

- **Axes:** millimetres; x from the front face of the key slip towards the tail, y up from the floor. In Blender (metres) the section lies in the plane x = 0, with y towards the tail and z up, so the 3D model can grow around it.
- **Systems:** case, lid and desk, keys, action, dampers, strings and soundboard, pedals, legs. Each is a collection in Blender's Outliner, so it can be hidden on its own.
- **Anchors:** each part hangs from an anchor (the key bed, the white keys or the plate, each measured from the one below, or the floor) and moves with it. The string path is drawn from its parameters relative to the plate anchor, the plate's flat top along the string's front; its default puts middle C's strings 7⅝ in above the key bed (Steinway's figure), and what carries the soundboard (the belly rails, the inner rim, the beams) follows it. Moving an anchor before its neighbours are parametric opens gaps in the drawing; that's expected, and it shows what still has to be tied together.

## Opening it

You need [Blender](https://www.blender.org/) 5.3 or newer and [uv](https://docs.astral.sh/uv/). From the repository:

```powershell
uv run piano section
```

Blender opens with the section built and the **Piano tab** in the sidebar (press N if it's hidden):

- **Rebuild** and **Reset parameters**, and how many parts have a cited source and how many are designed. The drawing rebuilds by itself a moment after a slider stops moving; Rebuild is for putting back parts you've edited by hand.
- **Pose:** the key's depth at its touch point, 0 to 10 mm, a bar across the panel: the action follows live as you drag, pressed slowly (`model/action.py`), the hammer tripping 1.5 mm from the string; from half the hammer's blow the key's tail lifts the damper off the strings (`model/damper.py`). And the sustain pedal's depth at its front, a second bar: the pedal, its rod, the trapwork lever and the pitman dowel turn the underlever tray up, which lifts the damper too (`model/pedals.py`). And the sostenuto pedal's depth, a third bar: the middle pedal, its rod, a rocker under the key bed and the sostenuto dowel turn the sostenuto rod, whose blade comes round under the dampers' tabs (`model/sostenuto.py`). Under the bars, **Held by sostenuto: yes / no**, which only the order you move them in sets: hold the key down, press the sostenuto, let the key up, and the damper stays up on the blade until the sostenuto comes up; press the sostenuto first and the damper follows the key as usual. And the soft pedal's depth, a fourth bar: the left pedal, its rod, a lever under the key bed and a crank through it shift the key frame, the keys and the action 3.76 mm towards the treble, so the hammer misses middle C's left string (`model/shift.py`); a spring at the treble end pushes them back. Each moving body turns on its own pivot (the damper, the rods and the dowels rise straight up), so posing rebuilds nothing.
- **Anchors:** the sliders, in millimetres.
- **String path (C4):** the string path's parameters (lengths in millimetres, the downbearing in degrees).
- **Selected part:** click a part in the drawing to see its number, names, system, anchor, source and what it does.
- **Views:** **Hide the case, lid, legs and floor**, to see the action and strings inside in any view; then the section views, which look at the solids from the bass side, cut at middle C's plane (only what that plane cuts shows: parts standing beside middle C's note, like the action's bracket, are in the 3D views): the whole piano, the keys and action, a close-up of the action, the string path and close-ups of its two ends, the pinblock, the plate's tail on its dowel at the rim, the agraffe and the hammer, the damper, the pedals, the sostenuto rod; and **String path and hammer**, which shows only those parts (the others are hidden until you pick another view). The **3D** views show the same solids whole: the case with middle C's slice inside it (the whole piano; middle C's slice and the hammer and strings, without the lid), the rim, belly rails and beams from above, the key with its white key top and C sharp's top beside it (only the 3D views show the sharp), the damper with the key, hammer and strings it works with (its wire and wedge felts lie off middle C's plane, so only the 3D views show them), the plate and its strut over the soundboard, middle C's strings fanning from their tuning pins into the agraffe's three holes, from above, and the agraffe close up, and the pedals: the lyre and the sustain pedal's chain up to the dampers (the lyre stands under the middle of the keyboard, so the cut at middle C passes through its left pedal, not the sustain pedal's chain).
- **Measured:** what the build measured: the anchors' heights above the floor, what the string path's parameters work out to (its angles, the string's height over the soundboard, the plate's drop to the hitch pin, the hammer's swing and centre pin, the tuning pin's end in the pinblock, the plate's clearance over the soundboard and its strut's margin against buckling), the action's regulation (let-off, drop, aftertouch, its ratio, the capstan's place) and its stack against Steinway's figures (the strings' height, the hammer's and wippen's centre pins, the spread, the key's ratio, the magic line, the key tops' heights and C sharp's clearance held down), the damper's (where it starts lifting, its lift, its free play to the stop rail), the sustain pedal's (its free play and travel, the tray's free play, the damper's lift with the pedal held down and the wedges' clearance over the strings), the sostenuto's (its pedal's free play and travel, the blade's clearance over an idle tab and under a held one, a held damper's lift, where the dampers drop as the pedal comes up), the soft pedal's (its free play and travel, the shift, and the hammer's clearance to middle C's left string and to C♯'s), the shell's (where middle C's plane meets the rim, the beams' volume against the D's, the plate dowel's room on the inner rim), and the overall length and height.

Headless, for a picture or the numbers:

```powershell
uv run piano section --render out.png --view "String path"
```

```powershell
uv run piano section --report --set keyBed=660
```

The options are listed in [blender/main.py](blender/main.py). Blender is found under Program Files, or through the `BLENDER` environment variable.

## Checking it

- `uv run piano check`: the quality gate, without Blender. It checks the formatting, lints with ruff, type-checks with mypy (strict, against stubs of Blender's API), and validates the model's data: unique part numbers, known systems, anchors and materials, real outlines (at the defaults and at every parameter's minimum and maximum), a source on every part, and a glossary that matches. It also fails if any two parts overlap in 3D, unless they're a declared join (`model/joins.py`: a pin in its rail, a hinge on its centre pin), or if a join's parts overlap more than its kind allows (a contact more than 0.5 mm deep, a pin swallowing its rail), with the key at rest and pressed through its stroke, the sustain pedal pressed through its travel, alone and with the key held down, the sostenuto played in the orders that matter, and the soft pedal pressed through its travel, alone, with the key held down and with the sustain pedal, and with the key pressed through its stroke, and at the keyboard anchor's lowest and highest; `uv run python -m model.overlaps --list` names every overlapping pair at rest, and `--notched` the joins in notches not yet cut.
- `uv run piano section --selftest`: tests the drawing and its Piano tab in Blender, headless (no window opens). Every slider at its minimum and maximum must build valid parts, change the drawing, and put every part where the model puts it, posed by its pivot; the Pose sliders must pose the drawing live.
- `uv run piano format`: formats the Python.
- The FEM study has its own checks, run from `fem-study/`: `uv run pytest` (the fast bin, about two minutes; `-m dormant` for the slow checks), `uv run pyrefly check`, and ruff, which `piano check` also runs over it.
- The real-time engine has its own gate, `npm run check`, run from `engine/` (it needs Visual Studio, LLVM and Node; see [engine/README.md](engine/README.md)).
- The cabinet has its own gate, `uv run cabinet check`, and self-test, `uv run cabinet grand --selftest`, run from `cabinet/` (see [cabinet/README.md](cabinet/README.md)).

## Used and not used in Blender

The script is the only source of truth: every part is a mesh whose vertices it writes out. No modifiers, Geometry Nodes, constraints or drivers, so the script says exactly what each object is. A `.blend` file is never committed.
