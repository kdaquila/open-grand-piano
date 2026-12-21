---
name: model-guide
description: "How to use, render, check and read the reference piano: the CAD parts (cad/, the agraffe so far), exporting their STEP and glTF, opening the STEP in a CAD viewer, rendering a part in Blender and its dressing self-test (piano render), drawing exact 2D sections cut from the CAD solids (piano drawing, the named cuts, --frame), the assembly scene and its Piano tab with the Hide/show the case button (piano open), what the model measures (piano report, --set), the poses and joins, the knowledge snapshot (piano snapshot) and what piano check says. Use when asked how to see, export, render or check the model or a CAD part, or what a reported figure means."
---

# Using the reference piano

The decisions behind the model are topic rules ([model.md](../../rules/model.md) and the rules it links); this is how to use it. You need [uv](https://docs.astral.sh/uv/), and [Blender](https://www.blender.org/) 5.3 or newer to render. The model is its data in `model/` (parts, profiles, parameters, anchors, mechanism, poses, joins) and its CAD parts in `cad/`; Blender only dresses and renders what CAD exports.

## The CAD parts (the agraffe so far)
Parts built as CAD solids in code (`cad/`), exported to `artifacts/` (made locally, git-ignored, never committed) and rendered in Blender; the decisions are in [cad.md](../../rules/cad.md).
```powershell
uv run piano export
```
```powershell
uv run piano render 63 --render agraffe.png
```
- `uv run piano export`: builds every CAD part and writes its STEP (`artifacts/step/`), its glTF (`artifacts/mesh/`) and `artifacts/manifest.json`, printing each file's full path, its size, the triangles, the part's chord and the time. You rarely need it by hand: `piano render` and its self-test re-export any stale part first (0.4 s each). It fails on a glTF over the 4 MB budget, naming the part: give that part a coarser chord (`Part.chord` in `cad/artifacts.py`, chosen from its size as [cad.md](../../rules/cad.md) says). Never commit what it writes.
- `uv run piano render <part> --render out.png`: imports the part's glTF into Blender headless, dresses it (its script in `blender/cad_parts/`), lights it and renders a Cycles still; `--samples N` (256), `--size WxH` (1600x1200), `--report` (what the dressing did, checked), `--save out.blend` (to open the dressed scene in Blender; never commit it).
- `uv run piano open`: the assembly scene in Blender's window: every CAD part dressed and in its place in the piano (the agraffe alone so far, about 860 mm up), in a collection per system, on a floor, with the sidebar open on its **Piano** tab (N toggles the sidebar). Its one button, **Hide the case** / **Show the case**, hides or shows the systems Case, Lid and desk and Legs and the floor, to look inside; the Outliner's eyes show the same. `--screenshot out.png` opens it, saves a screenshot of the window and quits (for an agent, which can't see the window). It re-exports stale parts first, as `piano render` does; nothing is saved.
- **A CAD viewer:** run `uv run piano export`, then open `artifacts/step/63-agraffe.step` in FreeCAD (File, Import), Onshape (upload) or SolidCraft. It's z-up, in Blender's frame: X towards the treble, Y towards the tail, Z up, in millimetres, in its place in the piano (so it sits about 860 mm up). FreeCAD reports it in its Part workbench as one valid closed solid.
- **Parts of several solids** (#412; none in the piano yet): each solid is named `<number> <name> [k]`, bass first, and is its own body in the STEP, its own node in the glTF, its own object in Blender, and an entry in the manifest's `solids` (a copy with its shape and placement). The test-only part, `T1 Sample` (a block and three copies of a pin, the last mirrored), shows it: `uv run piano render T1 --render sample.png`; its files are in `artifacts/test/` (`uv run python -m cad.artifacts --write-test`). From Python, `from cad import artifacts; artifacts.TEST_PARTS[0].bodies()` gives each solid's name and `Body` (its `solid`, its faces' names `faces`, and `copy`, its shape and placement, or None).
- **From Python, without Blender:** `from cad import artifacts; artifacts.PARTS[0].bodies()` gives each part's solids with their names; `from cad import agraffe; i = agraffe.inputs(string_path.defaults()); body = agraffe.solid(i)` gives the build123d solid; `agraffe.measure(body, i, agraffe.wires(v), string_path.geometry(v).r)` what it measures; `agraffe.feature(face, i)` a face's feature name.

## The 2D sections (piano drawing)
Exact sections cut from the CAD solids, headless and in seconds: how an agent sees a part, and what goes on a PR beside the Blender still. The decisions are in [cad.md](../../rules/cad.md) ("The 2D sections").
```powershell
uv run piano drawing --cut "middle C"
```
```powershell
uv run piano drawing --list
```
- `--cut "<name>"`: a named cut, case aside: "middle C" (along middle C's middle string, seen from the treble: the keyboard left, the tail right, the drawing's x and y the model's) or "across the agraffe" (square to the strings through the agraffe's axis, seen from the keyboard: the bass left, the drawing's x the model's z). `--list` lists them.
- `--frame 63,strings`: draw round these parts or systems (a part number, a part's label, or a system's key or name); its window is their box with a margin, and every solid in it is drawn too. Part 62 frames the strings' lines; a part not yet in CAD is named in a note and skipped. By default the window is round the solids the cut meets.
- `--depth 25`: how far beyond the plane (mm) a solid the plane doesn't cut is still drawn. `--width 1600`: the PNG's width in pixels. `--out path.svg`: where the SVG goes (the PNG beside it); by default `artifacts/drawings/<cut>.svg`, git-ignored. Publish them on the PR; never commit them.
- **Reading one:** the cut faces are filled with their material's colour and outlined in black; what lies beyond the plane is drawn in black where it's seen and in grey dashes where it's hidden (over the cut faces too); the strings are blue dash-dot centre lines where they run along the plane, and blue circles the wire's size where they cross it. The caption says the cut, where it's seen from and what's drawn beyond; the bar is to scale. It prints what it cut, what lies beyond, the window and the time.
- **From Python, to measure:** `from cad.drawing import draw; d = draw.draw("middle C")` gives the geometry in the plane's frame (mm): `d.faces("63 Agraffe")` the cut faces (a solid of several, by its own name, e.g. `"T1 Sample [2]"`; `--frame T1` takes all of a part's), `d.visible` and `d.hidden` the edges beyond, `d.strings[k].edges` and `.crossings` string k's line and crossings (bass first), `d.wire` the wire's diameter. For example, the middle string's clearance to its hole is `min(f.distance_to(e) for f in d.faces("63 Agraffe") for e in d.strings[1].edges) - d.wire / 2`. `picture.svg(d)` and `picture.png(svg)` picture it.
- It fails with a message on an unknown cut or frame entry, a cut that meets nothing, or a cut face whose outline didn't close (which would break its fill).

## What the model measures
```powershell
uv run piano report --set keyBed=660 --set keyDepth=5
```
- `--set key=value`: a parameter in its units (millimetres or degrees), repeatable: an anchor (`keyBed`, `keyboard`, `plate`), a string path parameter (`speakingLength`, ...; `model/string_path.py`'s `PARAMS`) or a pose parameter (`keyDepth`, `sustainDepth`, `sostenutoDepth`, `softDepth`, `lidPose`; `model/poses.py`'s `POSE_PARAMS`). Headless and fast; no Blender.
- From Python: `from model import report; report.rows({"keyBed": 660})`; the parts at any values: `from model import section; section.parts({"keyDepth": 5})`, each part's `shapes` its profiles.

## What the report says
`uv run piano report` prints, as `label: value unit` lines:
- **The anchors:** their heights above the floor; the overall length and height.
- **The string path:** what its parameters work out to: its angles, the string's height over the soundboard and above the key bed at the strike, the plate's drop to the hitch pin, the wire's turn and force at the agraffe, each string's tuning pin, fan, turns and force on its agraffe hole, the unison's spacing at the agraffe, the strike and the bridge, the pin field's tightest clearances (a string to another's coil, pin to pin), the side bearing and the bridge pins' stagger, the hammer's swing and centre pin, its head's mass, the tuning pin's end in the pinblock, the plate's clearance over the soundboard and the strut's margin against buckling.
- **The action:** its regulation (let-off, drop, aftertouch, its leverage, the capstan's place) and its stack against Steinway's and Igrec's figures: the hammer's and wippen's centre pins, the spread, the knuckle distance, the key ratio and the capstan's distance straight along the magic line, the magic line's miss and slope, the key tops' heights and C sharp's clearance held down.
- **The damper:** where it starts lifting, its lift, its free play to the stop rail.
- **The sustain pedal:** its free play and travel, the tray's free play, the damper's lift with the pedal held down, the wedges' clearance over the strings.
- **The sostenuto:** its pedal's free play and travel, the blade's clearance over an idle tab and under a held one, a held damper's lift, where the dampers drop as the pedal comes up.
- **The soft pedal:** its free play and travel, the shift, and the hammer's clearance to middle C's left string and to C♯'s.
- **The shell and lid:** where middle C's plane meets the rim, the beams' volume against the D's, the plate dowel's room on the inner rim, the closed lid's and the rim's size, the overhang, the lid's mass; the prop's fit in its cups and its folded clearance, and the lid's treble edge at full stick.

## The poses and the joins
- `model/poses.py`: the poses the mechanisms press to (`poses()`, `anchored_poses()`, `sequences()`, `lid_poses()`, `string_ends()`), and `label(values)` for a pose in words. `model/mechanism.py` gives each body's moves at a pose (`body_moves`, `body_turns`, `body_lifts`, `slides`, `side_turns`, `turns`).
- `model/joins.py`: which parts meet and how (`JOINS`, each with its kind, and `FIT`: how close each kind's parts must come and how deep they may overlap).
- `cad/posing.py`: a CAD solid posed (`Frame(values).part(number)`, the transform from rest; `placed(solid, t)`), or a spring rebuilt between its seats (`Spring`, declared on its part in `cad/artifacts.py`).

## Check it
- `uv run piano check`: the quality gate, without Blender: formatting, ruff, mypy (strict, against stubs of Blender's API), the rules and skills, the tests (the 2D sections' among them), the model's data, the CAD parts' solids, and their overlaps and joins. The data check: unique part numbers, known systems, anchors and materials, real outlines at the defaults and at every parameter's minimum and maximum, a source on every part, a glossary that matches, and every posed part its rest shapes moved rigidly with its body, through every pose ("isn't its rest shape moved with the ..." names the part and the pose).
- The CAD parts (`cad/check.py`, the last stage of `piano check`), whose last line lists each part with its count of solids (`63 (1), T1 (4)`): each part built with as many solids as it says ("part T1 Sample: 3 solids, not 4"), listed bass first, and each copy the same shape as its shape's first ("solid T1 Sample [2] (a copy of pin, as T1 Sample [1] is): its volume is ..."); then each solid valid, closed and measuring its design at the defaults and every parameter's ends: a failure names the part, the setting ("with agraffeHeight=12") and the feature ("hole 1's axis in plan (radians) measures ..., not ..."). For the agraffe that's the hole spacing, the axes, the wires' gap to their bores, the outer walls and the bearing edges' radius.
- Overlaps and joins (`cad/overlaps.py`, after the solids): every pair of CAD solids within 1 mm, at rest and in each of the 122 poses. A failure names the pose and the two solids: "the key at 5.00 mm: 15 Key overlaps 9 Balance Rail Bearing (0.3 mm³, 0.120 mm deep), and they aren't a join", "... deeper than join ... allows (0.5 mm)", or "join 8-6 (inserted, ...): its parts don't meet (1.200 mm apart, more than 1 mm)". The depth is the overlap's volume over the smaller of the two areas bounding it, one on each solid, so a pin sunk 4 mm reads 4 mm. Its last line counts the solids, pairs, poses and seconds, with the five slowest pairs and each spring's rebuilds; `uv run python -m cad.overlaps --times` lists every pair's time. Past 2 minutes it stops itself and fails.
- `uv run piano render --selftest`: each CAD part dressed in Blender headless (no window opens): every polygon tagged with its feature, the mesh closed once joined, seams marked and a UV map, in every solid, the test part T1's too; then the assembly scene built headless with T1's four solids filed in Case as stand-ins: every part in its system's collection, every solid dressed, and the case button hiding exactly the case systems and the floor, then showing them again.
- `uv run piano snapshot before.json`, then after a change `uv run piano snapshot after.json` and `uv run piano snapshot --compare before.json after.json`: everything the model knows, and what the change lost or changed (a moved constant or comment counts as kept). About 10 s each; the files are scratch, never committed.
- `uv run piano format`: formats the Python.
