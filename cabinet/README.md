# The cabinet

> The cabinet of [open-grand-piano](../README.md), in `cabinet/` since 2026-12-13 (it was the [piano-lab-cabinet](https://github.com/kdaquila/piano-lab-cabinet) repository, whose links to its pull requests still work). It's the chain's last link: an exquisite virtual piano still needs a home that looks like furniture, not a studio. Every command below runs from `cabinet/`. Its piano-lab links point at the real-time engine's old repository, which moves to `engine/` in this one.

Furniture for a digital piano: a cabinet that holds a MIDI keyboard, a small PC, an amplifier, an audio interface and speakers, and looks like a piano in a living room, not like a studio. It was made for [piano-lab](https://github.com/kdaquila/piano-lab), a physically modelled piano, but nothing in it depends on piano-lab: it suits any piano software, or a keyboard's own sound played through the cabinet's speakers.

The designs are 3D models built by scripts: **the script is the source of truth**. Claude writes and changes the scripts; the owner looks at the model, changes it and points at things in Blender itself, and Claude folds those changes back into the scripts.

There are two concepts: the **upright**, and a **short grand**, a newer candidate that is still being shaped. Neither has replaced the other, but the work now goes into the short grand; the upright is paused, kept as it is so it can be revived. What comes next is in the [plan](docs/plan/README.md).

## Setup
On Windows:
- **uv**, which runs the command line and the checks (it fetches the Python it needs by itself):
  ```powershell
  winget install --id astral-sh.uv --exact
  ```
- **Blender** 5.3 or newer, to open the models. The quality check doesn't need it.

## Commands
Everything runs through uv, from any folder in the repository:

| Command | What it does |
|---|---|
| `uv run cabinet grand` | Opens the short grand in Blender (see [The Blender models](#the-blender-models)) |
| `uv run cabinet grand --selftest` | Tests the model and its Piano tab in Blender, headless and in a window driven by simulated input (see [The self-test](#the-self-test)) |
| `uv run cabinet check` | The quality gate: formatting (checked, never changed), lint (ruff) and a strict type check (mypy) against stubs of Blender's API. Blender isn't needed |
| `uv run cabinet format` | Reformats the Python with ruff |

## The short grand concept (candidate)
The front half of a baby grand, cut off short at the back: the elegance of a grand or a modern upright, with what a digital piano needs built in. A closed, solid-wood front and no visible fabric, so it reads as a piano in a living room, not as a speaker cabinet. Its model is built in Blender by a script, [models/grand.py](models/grand.py): see [The Blender models](#the-blender-models).

At 76 cm deep it is roughly the front half of a baby grand: on a 155 cm (5'1") grand the treble side runs straight for about 61 cm before it bends, and the front legs stand about 35 cm behind the front. So the treble side here runs straight for about 34 cm and then rounds in one convex bend to the back, and the legs stand further forward than a grand's.

### The idea so far
- **Shape:** the front of a grand: a straight bass side, and a treble side that runs straight and then rounds in one bend into a straight back. A grand's S-shaped bent side and tail were set aside: this short a case has no room for both curves. Total depth 76 cm (30"), and 91 cm (36") at most.
- **Grand proportions:** the key tops at 72 cm, as on a Yamaha GB1K (its spec sheet gives 99 cm high, 146 cm wide, 151 cm deep). The case is a little lower than a grand's: its top is 21 cm above the keys, 95.5 cm overall with the lid closed.
- **Arms and keyslip:** the arms reach out about 17.5 cm in front of the case at key level, rounded at the front, and rise to the case top in one S-shaped scroll, as on a grand: a long, shallow hollow sweeping up from the front rounding to a deepest point just in front of the open fallboard (hiding its ends), then a swell leaning back toward the player to the case top. Sliders set the deepest point, the hollow's sweep, the top's lean and where the scroll meets the case top. A keyslip along the front of the keys, its top edge rounded, hides the keyboard's front edge; it lifts off, as on a real piano, to slide the keyboard out. The arms are narrower than a grand's (6.5 cm, not about 12), because the keyboard's body is wider than its keys.
- **A one-piece fallboard,** hinged along its back edge: open, it stands behind the keys against the case front, flush with the case top, hiding the keyboard's back and buttons, which slide in under it. Closed, it lies over the keys and its nose, a thicker front edge rounded on top, hangs down in front of the keys. A thin finger catch under the nose's back edge drops between the key fronts and the keyslip, to lift the fallboard by; open, it sticks out towards the player. Under the case top, a wooden panel closes off the inside, where a grand would show its action.
- **A one-piece lid, meant to stay closed:** this piano has no strings to show, only electronics, and it looks more like a piece of furniture with the lid down. The lid is hinged along the bass side as on a grand and opens on a prop that stands on the treble side of the rim (up to 60°: any steeper and the folded music desk would no longer stay put), to reach the computer and speakers. A front rail behind the fallboard carries its front edge.
- **A large, sturdy music desk on the lid** (84 × 20.5 cm) for music, a phone or a tablet, hinged to the lid along the back edge of its foot and leaning back 24° on a support; its top is about 114 cm off the floor. What stands on it rests on the lid. It folds back, lying face up on the lid with whatever is on it, and rides along when the lid is propped open: at the prop's angle its own weight holds it down, so it needs no catch.
- **Three legs and a lyre:** tapered square legs under leg blocks that flare out into the case like corbels (front and back under the arms, to the sides at the back), two under the arms and one at the back, each on a brass twin-wheel caster (so the upright's caster mounting question doesn't arise). The front legs stand about 15 cm behind the arm fronts. A modern, simple lyre: two straight posts, a pedal box and one brace back to the case.
- **Speakers fire down** through fabric-covered openings in the case bottom, hidden, and independent of the room: the floor is always the same distance away, set by the legs, where a wall behind could be anywhere. A grand's soundboard radiates downwards too, so this is how a grand sounds with its lid closed.
- **Inside:** the PC on its long edge against the back; the speakers, the amplifier and the interface in front of it, just behind the keyboard's body. The treble side can only bend in behind the keyboard, which the checks enforce. The speakers sit 56 cm either side of the middle.

### Open questions
- **Treble firing down** arrives mostly by reflection off the floor, so it will be softer than the bass and mids, and a rug would soak up some of it. A quick test before any wood: speakers about 60 cm up, facing down onto the real floor, playing rendered pieces. EQ tuned for the fixed height, and maybe a small hidden path towards the player, can make up for it.
- **Which drivers**, and whether this means four amplified channels and a crossover, perhaps in piano-lab itself. The speakers in the model are placeholder boxes.
- **Wood:** solid wood, as traditional pianos are built, rather than the upright's sheet plywood.

## The cabinet concept
The upright: a piece of living-room furniture that looks like an upright piano. Inside it are a PC running piano-lab, an amplifier, an audio interface and speakers, and a shelf holds a MIDI keyboard. Nothing in it should look like a studio.

| Closed | X-ray (front panels see-through) |
|---|---|
| ![The cabinet, closed, in walnut with sheet music on the shelf](cabinet-closed.jpg) | ![The same view with the fabric and upper panel see-through, showing the gear inside](cabinet-xray.jpg) |

### Decisions so far
- **Shape:** an upright piano, always against a wall, with an open back. The open back lets the speakers and the electronics breathe, and gives access from behind.
- **Built from plywood:** one sheet thickness (18 mm plywood) for every panel, shelf and frame part, with flush, square edges and no overhangs, so it can be cut from sheets and butt-jointed.
- **Size:** compact: 143.1 cm wide, 28 cm deep (54.3 cm including the cheek blocks), 1.00 m tall to under the lid. The speakers set the depth: their setback behind the front, their own depth and 2 cm behind them.
- **Upper panel:** slanted back 15 degrees, one seamless panel that lifts off (hidden clips or magnets), as on a real upright.
- **Upper section:** 21.4 cm tall, sized for a tablet in landscape to clear the lid. Sheet music may stand taller than the lid.
- **No built-in screen.** A phone or tablet running the web UI rests on the music shelf, where sheet music would go. It reaches piano-lab over the local network, not `localhost`, so this cabinet needs [network mode](https://github.com/kdaquila/piano-lab/blob/main/docs/plan/milestone-0.md#09-network-mode-and-pairing) (piano-lab plan step 0.9).
- **Electronics:** a Mini-ITX PC (about 7.6 × 25 × 36 cm) stands on its long edge on the plinth, between the speakers and against the back frame. A Fosi amplifier and a Focusrite Scarlett audio interface sit behind the slanted upper panel, on the music shelf, which is one board running through to the open back.
- **Speakers:** Polk ES15s in the lower corners, facing straight forward (not tilted) behind acoustically transparent fabric. The knee board is fabric except a narrow wooden panel (about 5 cm) above the pedals, like a grand piano's pedal lyre. Rear-only speakers were set aside: aimed into the wall, the treble would likely be dull and uneven.
- **Keyboard:** a sturdy shelf takes a range of 88-key keyboards. Their own buttons are ignored except power, which is reached under the overhang. There is no fallboard: the music shelf floats above the back ends of the keys, 1.6 cm above the black keys, so the keyboard slides in and out underneath.
- **Style:** curved cheek blocks inspired by a Boston upright, flush with the top of the shelf; straight legs; brass pedals, and brass twin-wheel casters (1¾" wheels, 2" across the pair) that stand the cabinet 5.1 cm off the floor; a walnut veneer finish (silver oak and polished black are the alternatives).

### Not decided yet
- **Component sizes other than the PC are placeholders.** The speakers, amplifier, audio interface and keyboard are rough guesses, not checked against spec sheets. Measure them before designing any wood around them.
- How the speakers are damped and decoupled inside the cabinet.
- One-button power (turning everything on and off in order) is left for a later version.

## The Blender models
The cabinet models are moving from three.js to Blender, so that the design can be worked on in both directions: Claude writes the scripts that build a model, and the owner looks at it, changes it and points at things in Blender itself. The short grand has moved. The upright is paused: its three.js model (below) stays as it is until the upright is revived.

**The script is the source of truth.** Everything in the scene is built by [models/](models/): [kit.py](models/kit.py), the toolbox the models share (parameters, the Piano tab, geometry, materials, the room), and one file per model ([grand.py](models/grand.py)). A saved `.blend` file is never the design, only a way to show a change: Claude reads what changed and folds it into the script, as parameters or new parts.

### Opening it
Blender 5.3 or newer, found under `Program Files\Blender Foundation` (the newest version there), or wherever the `BLENDER` environment variable points.

```powershell
uv run cabinet grand
```

Blender opens with the model built and the **Piano** tab open in the sidebar (press N if the sidebar is hidden). Blender's splash screen shows first; click anywhere to close it. A saved file opens as it was saved, with the Piano tab, without rebuilding:

```powershell
uv run cabinet grand D:\designs\my-idea.blend
```

### The Piano tab
- **Rebuild** builds the model again from the parameters, replacing every part (and any hand edits to them). Changing a parameter doesn't rebuild by itself, so hand edits aren't lost by accident. **Reset parameters** puts every parameter back to its default (then Rebuild).
- **View:** the moving parts (**Fallboard** open or closed, **Lid** closed or open on its prop, **Music desk** up or folded down), what stands **On the music desk** (nothing, a phone, a tablet or sheet music), the **Finish** (walnut, silver oak or polished black) and **Show wall**. These change the model at once, without a rebuild. The camera buttons look through the named cameras: three-quarter, player, front, side, top, and a close look at the music desk.
- **Checks** turn the design rules into margins, such as "the tablet fits the music desk": the margin first, then the minimum wanted, then the rule. A failing check turns red, and the heading counts the failures, so the panel starts folded: open it to see which. **Derived** lists the dimensions that follow from the parameters. Both update on Rebuild.
- **The parameter folders** (Case, Bent side, Arms and keyslip, ...): every design dimension, in the scene's units (centimetres) and degrees. Right-click a value and choose *Reset to Default Value* to put one back.
- **Materials:** a folder per layered material (below), with its sliders. Unlike the dimensions, these change the material as they move, with no Rebuild; watch them in the Rendered view.

Blender's own tools do the rest: X-ray (Alt+Z) to see inside, the Material Preview and Rendered views, F12 to render a still, and measuring with the Measure tool.

The scene renders with **Cycles**, Blender's path tracer, whose physically traced light shows surfaces truthfully: the Rendered view and F12 alike, both denoised (the Rendered view stops refining at 64 samples, a still takes 128). It uses a GPU if Blender finds one it supports (NVIDIA, AMD, Intel Arc or Apple), picking it in Blender's preferences unless they already name one, and the CPU otherwise. On the CPU the Rendered view takes a few seconds to clear after each change; Material Preview stays quick.

### Layered materials
Some materials are built from first principles rather than photos: a physical base (colour, roughness, metal, a clear coat, as the real material has them) with procedural layers on top, each made from Blender's texture nodes and each with sliders in the Piano tab's **Materials** panel:
- **Roughness:** the base's own.
- **Smudges:** fingerprints (ovals with faint ridges, often only partly pressed) and larger smears of the same oil, which make the surface rougher where they are, so they show mostly where light glances off. *Smudges* sets how many, *Smudge strength* how much rougher, *Fingerprint size* how big.
- **Wear:** rubbed, smoother patches along the edges, found by Cycles' Bevel node, within *Wear width* of an edge.
- **Dust:** a faint haze and specks on faces that look up, more in inside corners.
- **Bump:** the surface's own fine grain (moulding, bead blasting), its depth and size.

So far they are the phone (a Motorola One 5G Ace: glossy, clear-coated plastic, Frosted Silver), the tablet (an iPad, 9th generation: bead-blasted silver aluminium) and their screens (black glass, switched off). They are tuned against the owner's photos of the real things, in [references/](references/README.md). Wear needs Cycles: EEVEE doesn't support the Bevel node, so it shows no wear.

### Showing Claude a change
Change anything: parameters, or the parts themselves (move, rotate or scale a part, edit its vertices, delete it, add a new one, even a rough box standing in for an idea). Then save the file anywhere (outside the repository, or in a folder git ignores) and give Claude its path, with a screenshot if it helps. Claude runs `--inspect` on it (below), which lists every parameter changed from its default (and any not yet rebuilt), then every part that was moved, turned, scaled, reshaped, deleted or added, with the numbers, compared with what the script builds.

### How the scripts are written
The scripts keep to the parts of Blender whose result Claude can know exactly from the text:
- **Used:** meshes whose vertices and faces the script writes out (boxes, outlines extruded into flat parts, profiles extruded sideways, solids of revolution, rods), empties as hinges with the moving parts parented to them, collections to group the parts, Principled BSDF materials with image textures or with procedural node trees written out in the script (Blender's texture nodes: noise, Voronoi, wave; maths, map range, mix, bump, bevel and ambient occlusion), named cameras, custom properties for the parameters, and the Piano tab's panels and operators.
- **Not used:** modifiers (bevel, boolean, subdivision, array, mirror ...), Geometry Nodes, constraints and drivers. Their result depends on evaluation the script can't see.
- **Type-checked:** `uv run cabinet check` checks the scripts with ruff and with mypy in strict mode, against [fake-bpy-module](https://github.com/nutti/fake-bpy-module)'s stubs of Blender's Python API (pinned in [pyproject.toml](pyproject.toml); `uv run cabinet format` formats them). A misspelled or misused Blender API call fails the gate without Blender being installed. There is no 5.3-specific stub package yet, so the stubs come from a Blender daily build close to 5.3; the headless runs remain the final word on what 5.3 accepts. Where the stubs can't know a value (enums Blender fills at runtime, such as colour spaces and render engines), the scripts say so in a comment.
- Every part's origin is the middle of its bounding box, and its faces shade smooth except where they meet at more than 30 degrees, which become sharp edges: set in the mesh data, not by a modifier.

The models are written in the three.js models' coordinates (x across, y up, z towards the player); `kit.bv` turns them into Blender's, where z is up and the player stands on the -y side, so Blender's Front view (numpad 1) looks at the keys.

For agents, the same command runs headless (the options are listed in [main.py](models/main.py)): `--report` prints the derived dimensions and the checks, `--render out.png --view player` renders a still (with Cycles, or `--engine eevee` for a quick preview), `--set key=value` and `--state lid=open` set parameters and switches, `--save out.blend` saves the scene, and `uv run cabinet grand my-idea.blend --inspect` lists a saved file's changes. Blender isn't part of `uv run cabinet check`; the self-test (below) is the check that needs it.

### The self-test
`uv run cabinet grand --selftest` runs Blender twice and fails on any failed check, or on any error or warning Blender prints (Blender reports a broken callback or a panel naming a missing property in its console and carries on):
- **Headless:**
  - Every view switch and finish, each checked by posing again: nothing may move.
  - The scene renders with Cycles, denoised in stills and in the Rendered view, and the Checks panel starts folded.
  - Every layered material has its layers' masks and a Value node for each of its sliders, and its panel sits inside the folded Materials panel.
  - Every parameter at its minimum and at its maximum. Each build must finish with no mesh Blender had to repair, no coordinates that aren't numbers and no faces of no area. A material slider must also reach its material at once, before any rebuild, and still hold after one.
  - Rebuild, Reset parameters and the camera buttons.
  - Every panel drawn against a stand-in layout that checks each property, operator, icon and argument against what Blender declares.
  - An `--inspect` round trip through a saved file: an unedited copy shows no differences, and an edited one exactly its edits.
- **In a window, driven by simulated input** (`--enable-event-simulate`, as Blender's own UI tests do; the window opens for about 20 seconds and closes itself):
  - Each switch is found in the Piano tab (`WindowManager.try_activate_rna_button`), turned through all its choices with Ctrl+wheel and reset with Backspace.
  - Show wall is clicked, then undone with Ctrl+Z.
  - Rebuild and Reset parameters run from the F3 search, and the Rebuild is undone.
  - The camera buttons look through each camera.
  - Ctrl+Z, pressed 30 times, must still leave the piano there.
  - Screenshots go to `%TEMP%\piano-lab-cabinet-selftest`.

The panels' folded parameter sections aren't opened in the window test (Blender has no handle on a panel's header), so their sliders are covered by the headless half.

Not carried over from the three.js model, all cosmetic: the 1 mm rounding on box edges, the drawn plugin screen on the phone and tablet (now switched off: dark glass) and the staves on the sheet music (now plain pages).

## The upright's three.js model
[cabinet-model.html](cabinet-model.html) is an interactive three.js model of the upright concept, until it moves to Blender. It keeps its own settings in the browser. Drag to orbit, scroll to zoom, right- or middle-drag to pan. Like Blender's *Auto Depth*, orbiting turns around the surface point under the cursor, and zooming heads towards it. Its panel switches:
- **X-ray:** makes the fabric and front panels see-through, to show the gear inside.
- **Show wall:** shows or hides the wall behind the piano.
- **Finish:** walnut, silver oak or polished black.
- **On the shelf:** nothing, a phone, a tablet or sheet music. The phone and tablet show a mock-up of a piano plugin screen.
- **Frame:** shrinks the view to 75% or 50% of the window, centred, at the same sharpness. Fewer pixels draw faster, which matters most for the path-traced still (50% is a quarter of the pixels); *Save PNG* then saves the smaller image.
- **Path-traced still:** switches from the real-time view to a path tracer, which refines the same view sample by sample, with soft shadows, true reflections and light bouncing between surfaces, up to the chosen number of **Samples**. With **Denoise** on, it works like Blender's viewport denoising: [Open Image Denoise](https://github.com/RenderKit/oidn) (OIDN), guided by albedo and normal passes, cleans the image at 4, 8, 16 … samples up to the chosen count. The real-time view stays up until the first denoised frame is ready; each one is then swapped in whole and stays on screen while the next batch renders, so the picture never shows grain or a half-finished denoise, and only gets sharper; 16 to 64 samples already look finished. The status shows the samples so far and the time since the render started (compiling included); with denoising on, a second line says which denoised frame is on screen, when it arrived, and when the next one is being denoised. *Save PNG* downloads the image on screen (the latest denoised frame, when denoising). While it is on, the view is locked so the render isn't disturbed: the mouse zooms and pans the picture on screen instead of moving the camera (scroll zooms towards the cursor, up to 32×, with crisp square pixels from 2× up to judge noise and fine detail; drag pans; double-click fits it back). To look from somewhere else, switch it off, orbit, and switch it on again. Changing a setting starts it over.
- **Reset view:** the view (where the camera is and what it orbits around) is kept in the browser across reloads. This button goes back to the default view.

The panel's settings (X-ray, wall, finish, what is on the shelf, the frame size, and the still's samples and denoising) are kept across reloads too. The path-traced still itself always starts off, because switching it on loads and compiles a lot.

### Parametric: every dimension is a slider
The model is built entirely from named parameters, so it can be tweaked without touching the code. The way of working: Claude builds the geometry from reference photos or descriptions, and the owner fine-tunes it with the sliders.
- **Dimensions panel** (top right): every design dimension in centimetres or degrees, in folders by part (cabinet, lid, upper section, cheek blocks, pedals, gear, ...). Moving a slider rebuilds the model at once. Changed values are highlighted, and double-clicking a value's name puts it back to its default.
- **What has no slider:** derived dimensions, which follow from the others (the upper section's height, for example, comes from the overall height and the music shelf height), and cosmetic numbers such as edge rounding and bevels.
- **Left panel:** a fixed-width panel in folding sections (View, Path-traced still, Derived, Checks); which ones are open is kept across reloads. *Derived* lists the derived dimensions, read-only; *Checks* turns the design rules into margins, such as "the tablet clears the lid by at least 1 cm". A failing check turns red, and the Checks heading counts the failures, so they show even with the section folded.
- **Values:** *Copy changed values* puts the changed values on the clipboard as JSON, to paste into a chat or an issue. *Paste values* loads a set back (anything not in it returns to its default), and *Reset to defaults* starts over. Tweaks are also kept in the browser across reloads, unless a new version of the file changes that value's default.

The defaults in the file are the current design. To adopt a set of tweaks, paste the changed values to Claude, who commits them as the new defaults.

### Materials and light
The wood, floor, speaker fabric and brass use photographed textures (colour, surface bumps and glossiness), mapped at their real size, and the room light and reflections come from an HDRI photo of a living room. The wood scans are raw, unfinished veneer, so each finish tints them darker, the way oil and lacquer darken real wood. The black finish is plain polished lacquer, with no visible grain.

The path-traced still runs on **WebGPU**, so it needs a browser that has it (a recent Chrome or Edge). Where WebGPU is missing, as on many phones, the switch is hidden; the real-time view works anywhere. The first switch loads the path tracer and the denoiser's weights (about 2 MB) and compiles them, which takes some seconds; on integrated Intel graphics, 16 denoised samples take about 20 seconds in all.

### Textures
All in [textures/](textures/), used by the Blender models and the three.js model alike, all **CC0** (public domain, no attribution needed; listed here anyway). The ambientCG maps and the veneer scans were re-encoded smaller.

| Files | Used for | Source |
|---|---|---|
| `walnut_veneer_02_*_2k.jpg` | Walnut finish | [Walnut Veneer 02](https://polyhaven.com/a/walnut_veneer_02), Poly Haven |
| `silver_oak_veneer_01_*_2k.jpg` | Silver oak finish | [Silver Oak Veneer 01](https://polyhaven.com/a/silver_oak_veneer_01), Poly Haven |
| `laminate_floor_02_*_1k.jpg` | Floor | [Laminate Floor 02](https://polyhaven.com/a/laminate_floor_02), Poly Haven |
| `fabric030_*_1k.jpg` | Speaker fabric | [Fabric 030](https://ambientcg.com/a/Fabric030), ambientCG |
| `metal009_*_1k.jpg` | Brushed brass (bumps and glossiness; the colour is the material's) | [Metal 009](https://ambientcg.com/a/Metal009), ambientCG |
| `lebombo_2k.exr` | Room light and reflections | [Lebombo](https://polyhaven.com/a/lebombo), Poly Haven |

### Opening it
The page loads its textures from the `textures` folder, which browsers block for pages opened as local files. Serve the repository folder with any static file server, for example `uv run python -m http.server` from the repository root, and open `http://localhost:8000/cabinet-model.html`.

It loads **three.js 0.187.0**, **three-gpu-pathtracer 0.0.28** (its WebGPU path tracer, with **three-mesh-bvh 0.9.18**, the version it was built against) and **oidn-webgpu 0.6.1** from the jsDelivr CDN, pinned to those exact versions, plus OIDN's `rt_hdr_alb_nrm` weights from the [oidn-webgpu repository](https://github.com/pissang/oidn-webgpu) at the same version (Apache 2.0). So it needs an internet connection. It's a design sketch: nothing builds or tests it.
