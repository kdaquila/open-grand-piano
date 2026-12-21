---
name: model-guide
description: "How to use, render, check and read the reference piano: the CAD parts (cad/, the agraffe so far), exporting their STEP and glTF, opening the STEP in a CAD viewer, rendering a part in Blender and its dressing self-test (piano render), what the model measures (piano report, --set), the poses and joins, the knowledge snapshot (piano snapshot) and what piano check says. Use when asked how to see, export, render or check the model or a CAD part, or what a reported figure means."
---

# Using the reference piano

The decisions behind the model are topic rules ([model.md](../../rules/model.md) and the rules it links); this is how to use it. You need [uv](https://docs.astral.sh/uv/), and [Blender](https://www.blender.org/) 5.3 or newer to render. The model is its data in `model/` (parts, profiles, parameters, anchors, mechanism, poses, joins) and its CAD parts in `cad/`; Blender only dresses and renders what CAD exports. The parts' assembly scene in Blender is #404's, the 2D section drawings #405's.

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
- **A CAD viewer:** run `uv run piano export`, then open `artifacts/step/63-agraffe.step` in FreeCAD (File, Import), Onshape (upload) or SolidCraft. It's z-up, in Blender's frame: X towards the treble, Y towards the tail, Z up, in millimetres, in its place in the piano (so it sits about 860 mm up). FreeCAD reports it in its Part workbench as one valid closed solid.
- **Parts of several solids** (#412; none in the piano yet): each solid is named `<number> <name> [k]`, bass first, and is its own body in the STEP, its own node in the glTF, its own object in Blender, and an entry in the manifest's `solids` (a copy with its shape and placement). The test-only part, `T1 Sample` (a block and three copies of a pin, the last mirrored), shows it: `uv run piano render T1 --render sample.png`; its files are in `artifacts/test/` (`uv run python -m cad.artifacts --write-test`). From Python, `from cad import artifacts; artifacts.TEST_PARTS[0].bodies()` gives each solid's name and `Body` (its `solid`, its faces' names `faces`, and `copy`, its shape and placement, or None).
- **From Python, without Blender:** `from cad import artifacts; artifacts.PARTS[0].bodies()` gives each part's solids with their names; `from cad import agraffe; i = agraffe.inputs(string_path.defaults()); body = agraffe.solid(i)` gives the build123d solid; `agraffe.measure(body, i, agraffe.wires(v), string_path.geometry(v).r)` what it measures; `agraffe.feature(face, i)` a face's feature name.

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
- `model/joins.py`: which parts meet and how (`JOINS`, each with its kind); the exact check on the CAD solids is #406's.

## Check it
- `uv run piano check`: the quality gate, without Blender: formatting, ruff, mypy (strict, against stubs of Blender's API), the rules and skills, the tests, the model's data, and the CAD parts' solids. The data check: unique part numbers, known systems, anchors and materials, real outlines at the defaults and at every parameter's minimum and maximum, a source on every part, a glossary that matches, and every posed part its rest shapes moved rigidly with its body, through every pose ("isn't its rest shape moved with the ..." names the part and the pose).
- The CAD parts (`cad/check.py`, the last stage of `piano check`), whose last line lists each part with its count of solids (`63 (1), T1 (4)`): each part built with as many solids as it says ("part T1 Sample: 3 solids, not 4"), listed bass first, and each copy the same shape as its shape's first ("solid T1 Sample [2] (a copy of pin, as T1 Sample [1] is): its volume is ..."); then each solid valid, closed and measuring its design at the defaults and every parameter's ends: a failure names the part, the setting ("with agraffeHeight=12") and the feature ("hole 1's axis in plan (radians) measures ..., not ..."). For the agraffe that's the hole spacing, the axes, the wires' gap to their bores, the outer walls and the bearing edges' radius.
- `uv run piano render --selftest`: each CAD part dressed in Blender headless (no window opens): every polygon tagged with its feature, the mesh closed once joined, seams marked and a UV map.
- `uv run piano snapshot before.json`, then after a change `uv run piano snapshot after.json` and `uv run piano snapshot --compare before.json after.json`: everything the model knows, and what the change lost or changed (a moved constant or comment counts as kept). About 10 s each; the files are scratch, never committed.
- `uv run piano format`: formats the Python.
