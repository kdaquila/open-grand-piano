---
name: model-guide
description: How to open, view, render, check and read the reference piano (the model, in Blender): the Piano tab's sliders, poses and views, the Measured report, the --render, --view, --set and --report options, the self-test, and what `piano check` and the overlap list say. Use when asked how to see, use, render or check the model, or what a view or a reported figure means.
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

## Check it
- `uv run piano check`: the quality gate: formatting, ruff, mypy (strict, against stubs of Blender's API), the rules and skills, the bake, the tests, and the model's data. The data check: unique part numbers, known systems, anchors and materials, real outlines at the defaults and at every parameter's minimum and maximum, a source on every part, a glossary that matches, and no two parts overlapping in 3D unless they're a declared join within its kind's depth, at rest and through every pose.
- **The bake** (its own stage, "Bake (Blender, headless)"): every mesh's cage has its recipe's modifiers applied in headless Blender at the defaults and every parameter's ends, and the applied meshes are cached in `.bake/<Blender's version>/` (git-ignored), keyed by the cage's hash: "Bake: 27 cages, 26 from the cache, 1 to bake" says what it did; an unchanged `model/` finds them all at once. Blender is found as for `piano section`; `BLENDER=off` hides it (`$env:BLENDER="off"; uv run piano check`) to see the gate without it. The gate's last line says **baked checks: ran (Blender 5.3.0)**, or, in a box of `!`, **baked checks: SKIPPED** with why: then the meshes with modifiers weren't checked, measured, cut or tested for overlaps (those with none were checked on their cages), and the gate hasn't passed. Delete `.bake/` to bake everything again.
- **Meshes** (the agraffe, part 63, so far): each is checked twice. Its cage, in plain Python: closed, manifold and wound outwards (with no recipe, its faces flat and convex too), and the owner's topology rules (`model/topology.py`): triangles at most 10% of its faces, n-gons at most 5%, poles (vertices not meeting 4 edges) at most 8 more than its shape needs, no fans (3 or more triangles at a vertex). The data check prints each cage's numbers at the defaults under "Mesh topology": its faces and the share that are triangles and n-gons, its poles ("needed" is what a closed quad cage of its shape must have: 8 for a shape with no hole through it, 0 for one hole, 8 more per further hole), its fans, and how many vertices meet 2, 3, 4 ... edges. The agraffe (#121's, its rounds real geometry) is allowed past the rules by name until it's rebuilt as a cage with a recipe ("[allowed: ...]"). Then its applied mesh, by `model/mesh_check.py`: an edge "with a face on one side only" (not closed), edges "run the same way in two faces" (a face wound the wrong way, or a non-manifold edge), a volume that's negative (wound inwards), a degenerate triangle, "pairs of triangles cross each other", and, on a mesh the FEM meshes, "a triangle's smallest angle" under 10°. "No applied mesh: the bake missed it" means the cache lacks a cage the bake should have made: run the gate again. The agraffe's measurements (hole spacing, axes, the wires' gap to their bearing lines, the outer walls, the bearing edges' radius) are taken from its landmarks on the applied mesh, fail by name, and are in the Measured report as "Agraffe: ..." rows.
- **From Python, without Blender:** `string_path.parts(string_path.defaults())["63"].shapes` holds the agraffe's one body (its cage); `model.bake.applied(body)` its applied mesh from the cache (once `piano check` has baked it), `body.landmark("1 bearing")` a landmark's points on the cage, and the applied mesh's `.landmark(...)` on it.
- **In Blender:** a mesh with a recipe is drawn as its part's object (holding its cut) and a child object, "<part> · cage 1", holding the cage with its modifiers live: select the child and press Tab to edit the cage, and toggle its modifiers' display in the Properties editor's wrench tab to see the cage against the applied form. The sample cages (`model/cages.py`: a box rounded by its Bevel, and a tube made round by a Subdivision with creased rims) show how one is built; the self-test draws them.
- `uv run python -m model.overlaps --list` names every overlapping pair at rest, with how deep it overlaps (the thinnest side of the smallest box round what the two share, in 3D) and its join's kind and how, or NOT A JOIN; `--notched` lists the joins in notches not yet cut. A solid that makes no closed mesh of its own size stops the check with a `MeshError` naming it.
- `uv run piano section --selftest`: the drawing and the Piano tab, tested in Blender headless (no window opens). Every slider at its ends must build valid parts, change the drawing and put every part where the model puts it, posed by its pivot.
- `uv run piano format`: formats the Python.
