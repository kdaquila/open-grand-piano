---
name: model-guide
description: How to open, view, render, check and read the reference piano (the model, in Blender): the Piano tab's sliders, poses and views, the Measured report, the --render, --view, --set and --report options, the self-test, and what `piano check` and the overlap list say; and the CAD parts (cad/, the agraffe so far): exporting their STEP and glTF, opening the STEP in a CAD viewer, rendering a part in Blender, and what their checks say. Use when asked how to see, use, render, export or check the model or a CAD part, or what a view or a reported figure means.
---

# Using the reference piano

The decisions behind the model are topic rules ([model.md](../../rules/model.md) and the rules it links); this is how to use it. You need [Blender](https://www.blender.org/) 5.3 or newer and [uv](https://docs.astral.sh/uv/).

## Open it
```powershell
uv run piano section
```
Blender opens with the section built and the **Piano tab** in the sidebar (press N if it's hidden). Blender is found through the `BLENDER` environment variable, or as the newest "Blender x.y" folder under Program Files. Given a `.blend` file (`uv run piano section file.blend`) it opens as saved, with the Piano tab.

## The Piano tab
- **Rebuild** and **Reset parameters**, and how many parts have a cited source and how many are designed. The drawing rebuilds itself a moment after a shape slider stops; Rebuild puts back parts edited by hand.
- **Pose:** the mechanisms are in `model/action.py`, `damper.py`, `pedals.py`, `sostenuto.py` and `shift.py`; their bars pose live as they drag (nothing rebuilds; each moving body turns on its own pivot):
  - **Key depth** at the touch point, 0 to 10 mm: the action follows, the hammer tripping 1.5 mm from the string; from half the hammer's blow the key's tail lifts the damper.
  - **Sustain pedal** depth at its front: the pedal, rod, trapwork lever and pitman dowel turn the underlever tray up, lifting the damper.
  - **Sostenuto pedal** depth: the middle pedal, rod, rocker and sostenuto dowel turn the rod, whose blade comes round under the dampers' tabs. Under the bars, **Held by sostenuto: yes / no**, set only by the order things move in: hold the key down, press the sostenuto, let the key up, and the damper stays up on the blade until the sostenuto comes up; press the sostenuto first and the damper follows the key as usual.
  - **Soft pedal** depth: the key frame, keys and action shift towards the treble, so the hammer misses middle C's left string; a spring at the treble end pushes them back.
  - **Lid:** 0 closed, 1 on the short stick, 2 on the long.
- **Anchors:** the key bed above the floor, the white keys and the plate above the key bed, in millimetres. Moving an anchor before its neighbours are parametric opens gaps; that's expected, and shows what still has to be tied together.
- **The Outliner:** each system is a collection, so it can be hidden on its own.
- **String path (C4):** the string path's parameters (lengths in millimetres, the downbearing and side bearing in degrees).
- **Selected part:** click a part to see its number, names, system, anchor, source and what it does.
- **Views:** **Hide the case, lid, legs and floor** clears the view onto the action and strings in any view; then the views themselves, listed with what each shows in [views.md](views.md). Section views cut the solids at middle C's plane, so only what that plane cuts shows; the **3D** views show the solids whole.
- **Measured:** what the build measured, explained in [views.md](views.md#measured).

## Headless: a picture or the numbers
```powershell
uv run piano section --render out.png --view "String path"
```
```powershell
uv run piano section --report --set keyBed=660
```
- `--render out.png --view <view>`: a still of a view (its name as the Piano tab shows it); `--engine workbench` (the default, flat colours) or `eevee`, `--samples N`, `--size WxH` (1600x1000).
- `--set key=value`: a parameter in its panel units (millimetres or degrees), repeatable; the keys are the parameters' names in `model/` (`keyBed`, `speakingLength`, ...).
- `--report`: prints the Measured figures. `--save out.blend` saves the built scene.
- The options are listed in [blender/main.py](../../../blender/main.py). Agents can't see Blender's window: render to look.

## The CAD parts (the agraffe so far)
Parts built as CAD solids in code (`cad/`), exported to `artifacts/` and rendered in Blender; the decisions are in [cad.md](../../rules/cad.md).
```powershell
uv run piano export
```
```powershell
uv run piano render 63 --render agraffe.png
```
- `uv run piano export`: builds every CAD part and writes its STEP (`artifacts/step/`), its glTF (`artifacts/mesh/`) and `artifacts/manifest.json`, printing each file's size, the triangles and the time. Run it whenever `piano check` says a file is stale, and commit what it writes.
- `uv run piano render <part> --render out.png`: imports the part's glTF into Blender headless, dresses it (its script in `blender/cad_parts/`), lights it and renders a Cycles still; `--samples N` (256), `--size WxH` (1600x1200), `--report` (what the dressing did, checked), `--save out.blend` (to open the dressed scene in Blender; never commit it).
- **A CAD viewer:** open `artifacts/step/63-agraffe.step` in FreeCAD (File, Import), Onshape (upload) or SolidCraft. It's in the model's axes, y up, so it lies on its side in a z-up viewer. FreeCAD reports it in its Part workbench as one valid closed solid.
- **From Python, without Blender:** `from cad import agraffe; i = agraffe.inputs(string_path.defaults()); body = agraffe.solid(i)` gives the build123d solid; `agraffe.measure(body, i, agraffe.wires(v), string_path.geometry(v).r)` what it measures; `agraffe.feature(face, i)` a face's feature name.
- A mesh in `artifacts/mesh/` that reads as a few lines of text is a Git LFS pointer: `git lfs pull` fetches it (and `git lfs install`, once per clone, lets a push upload one).

## Check it
- `uv run piano check`: the quality gate, without Blender: formatting, ruff, mypy (strict, against stubs of Blender's API), the rules and skills, the tests, and the model's data. The data check: unique part numbers, known systems, anchors and materials, real outlines at the defaults and at every parameter's minimum and maximum, a source on every part, a glossary that matches, and no two parts overlapping in 3D unless they're a declared join within its kind's depth, at rest and through every pose.
- Meshes (the agraffe, part 63, so far): the data check runs `model/mesh_check.py` on each, at the defaults and at every parameter's ends, and names what fails: an edge "with a face on one side only" (not closed), edges "run the same way in two faces" (a face wound the wrong way, or a non-manifold edge), a volume that's negative (wound inwards), a face not flat or not convex, a degenerate triangle, "pairs of triangles cross each other", and, on a mesh the FEM meshes, "a triangle's smallest angle" under 10°. The agraffe's measurements (hole spacing, axes, the wires' gap to their bearing lines, the outer walls, the bearing edges' radius) fail by name too, and are in the Measured report as "Agraffe: ..." rows. From Python, without Blender: `string_path.parts(string_path.defaults())["63"].shapes` holds its one body; `body.landmark("1 bearing")` gives a landmark's points.
- `uv run python -m model.overlaps --list` names every overlapping pair at rest, with how deep it overlaps (the thinnest side of the smallest box round what the two share, in 3D) and its join's kind and how, or NOT A JOIN; `--notched` lists the joins in notches not yet cut. A solid that makes no closed mesh of its own size stops the check with a `MeshError` naming it.
- The CAD parts (`cad/check.py`, the last stage of `piano check`): each part's files current against `artifacts/manifest.json` ("... is stale (its inputs changed); run `uv run piano export`", "doesn't match the manifest", "is a Git LFS pointer"), and each solid valid, closed and measuring its design at the defaults and every parameter's ends: a failure names the part, the setting ("with agraffeHeight=12") and the feature ("hole 1's axis in plan (radians) measures ..., not ...").
- `uv run piano section --selftest`: the drawing and the Piano tab, tested in Blender headless (no window opens). Every slider at its ends must build valid parts, change the drawing and put every part where the model puts it, posed by its pivot. Then each CAD part is dressed in Blender: every polygon tagged with its feature, the mesh closed once joined, seams marked and a UV map.
- `uv run piano format`: formats the Python.
