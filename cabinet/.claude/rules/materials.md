---
paths:
  - "models/kit.py"
  - "textures/**"
  - "references/**"
---

# Materials, rendering and reference photos

- **Cycles is the renderer:** the window's scene, the Rendered view and stills, all denoised (the Rendered view stops refining at 64 samples, a still takes 128). It uses a GPU Blender supports (NVIDIA, AMD, Intel Arc or Apple), picking it in Blender's preferences unless they already name one, and the CPU otherwise. `--engine eevee` stays for quick previews only.
- **Materials from first principles:** a new material starts from the real material's physical values (colour, roughness, metal, a clear coat; most plastics reflect about 4% of light head-on) and takes its look from the kit's procedural layers, never from a photo wrapped onto it.
- **The layers** are helpers in `kit.py` that any material can take, each built as a shader node tree written out in the script (noise, Voronoi, wave, maths, map range, mix, bump, bevel, ambient occlusion), not as generated images: **roughness** (the base's own); **smudges** (fingerprints, ovals with faint ridges often only partly pressed, and larger smears of the same oil, rougher where they are, so they show mostly where light glances off; sliders *Smudges*, *Smudge strength*, *Fingerprint size*); **wear** (rubbed, smoother patches within *Wear width* of an edge, found by Cycles' Bevel node; EEVEE shows no wear); **dust** (a faint haze and specks on upward faces, more in inside corners); **bump** (the surface's own fine grain: moulding, bead blasting).
- **Each layered material names its masks** ("smudge mask", "wear mask", "dust mask") and has a folder of sliders in the Piano tab's Materials panel. They are parameters like the others (so the self-test, `--set` and `--inspect` cover them), but each sets a Value node inside its material, so the look changes live, with no Rebuild.
- **Real objects are modelled on real, named products** at their published sizes, and tuned against the owner's own photos with a ruler in frame, in `references/<object>/`, shrunk to about 2000 px with their metadata (such as GPS) removed, each folder's README listing what each photo shows ([references/README.md](../../references/README.md)). Images found online are linked, never committed.
- **The devices so far:** the phone is a Motorola One 5G Ace (166.1 × 76.1 × 9.9 mm; glossy, clear-coated plastic back and frame, Frosted Silver), the tablet an iPad, 9th generation (250.6 × 174.1 × 7.5 mm; bead-blasted silver aluminium); their screens are off, black glass, where fingerprints show best. They are still plain boxes, each with a cover glass over its whole face and the real screen and bezel sizes behind it; rounded corners, camera bumps and buttons wait for rounded edges. Screen content is for later. Their photos and the tuning against them are still to do (an issue).
- **The photographed textures** in `textures/` (the wood veneers, the floor, the speaker fabric, the brass) are CC0 scans, each listed with its source in `cabinet/README.md`'s Textures table; they are the one exception to "never commit an online image" (the root `sources.md`). Whether each moves to procedural is decided when its part comes up (the floor with the room's walls and floor, the wood with its grain, the brass with the pedals and casters, the fabric with the speakers).
- **A layer must stay affordable:** measure a full render's time before and after adding one; a costly layer gets a lighter form.

## Why and sources
- **Cycles** (2026-12-01, replacing EEVEE): its light is physically traced, which shows subtle surfaces truthfully, as the procedural materials and the room need.
- **Procedural node trees, not generated images** (2026-12-01): no fixed resolution, no visible repeats, and sliders update the look live. The three.js page can't show them, which is fine while the upright is paused. The rule on Blender features widened to shader node trees in step 1.2 ([blender-models.md](blender-models.md)).
- **First principles, real products, the owner's photos** (2026-12-03): shapes come from measurements, as parameters, and surfaces from physically sensible materials with layers tuned against a photo, so the model stays the source of truth and every value can be traced. The owner owns both devices, so the photos show the same models.
- Moved from `cabinet/README.md` (*Layered materials*, *Textures*) and the cabinet's plan (*How we work*, *History*, milestone 1) by #37 (2026-12-15).
