# Milestone 1: Foundations

Before modelling real objects, the model gets the renderer and the materials they need: Cycles, whose physically traced light shows subtle surfaces truthfully, and a kit of procedural materials that every later milestone builds on.

## 1.1 Cycles, and the Checks panel folded
- **Cycles everywhere:** the window's scene renders with Cycles, with the viewport denoiser on, so the rendered viewport stays usable while sliders move. `--render` defaults to Cycles too (it already supports it: OptiX on the GPU, the CPU otherwise, denoised). `--engine eevee` stays, for quick previews.
- **The Checks panel starts folded** in the Piano tab, like the Derived panel. Its header already counts the failing checks, in red, so a failure still shows.
- The README's lines on the engine follow.

**Acceptance checks**
- The self-test checks that the scene's engine is Cycles with the viewport denoiser on, and that the Checks panel is registered folded.
- A render with no `--engine` comes out of Cycles; one with `--engine eevee` out of EEVEE.
- `uv run cabinet check` and `uv run cabinet grand --selftest` pass.

## 1.2 A procedural material kit
**Status (2026-12-09): merged unfinished.** The kit, the Materials panel and the two devices are in; the owner's photos and the tuning against them are still to do, whenever the work comes back to this step.

- **The rule widens:** the scripts may build shader node trees with Blender's procedural texture nodes (noise, Voronoi, gradients, colour ramps, maths, bump), still written out in the script, so the result is known from the text. `.claude/rules/blender-models.md` and the README's *Used* list say so.
- **Base materials from physical values:** colour, roughness and reflectivity as the real material has them (most plastics reflect about 4% of light head-on, for example).
- **Layers on top**, each a helper in the kit that any material can take, each with sliders for its strength, scale and where it sits:
  - **Smudges and fingerprints:** patches of oil that are rougher and scatter a faint grey haze, so on dark glass they show from most angles, and most where light glances off.
  - **Wear:** smoother, shinier spots where hands touch, along exposed edges.
  - **Dust:** a faint layer on upward faces, more in corners.
  - **Fine bump:** a surface's own texture, such as moulded plastic.
- **The sliders live in a Materials panel** in the Piano tab, a folder per material. They are parameters like the others (so the self-test, `--set` and `--inspect` cover them), but each sets a Value node inside its material, so the look changes live, with no rebuild.
- **First use: the phone and the tablet on the music desk,** whose plain bodies and screens are the simplest real things in the model. Decided with the owner:
  - **Real devices, at their published sizes:** the phone is a Motorola One 5G Ace (166.1 × 76.1 × 9.9 mm; plastic back and frame, the back clear-coated to look like frosted glass), the tablet an iPad, 9th generation (250.6 × 174.1 × 7.5 mm; aluminium back and frame). The owner owns both, so the photos show the same models.
  - **Still plain boxes,** each with a cover glass over its whole face and the real screen and bezel sizes behind it. Rounded corners, camera bumps and buttons wait for step 3.1's rounded edges.
  - **The screens are off:** dark glass, where fingerprints show best. Content on the screen is for later.
- **Reference photos, as a trial of the process later objects need:** the owner photographs both devices with a ruler in frame (front, back, an edge, the screen and back at a low angle, a worn corner). They are committed in `references/<object>/`, shrunk to about 2000 px with their metadata (such as GPS) removed, and each folder's README lists what each photo shows. Images found online are references only, linked, never committed. The layers are tuned against the photos once they arrive.

**Acceptance checks**
- The self-test sets every material slider to its minimum and maximum, as it does the other parameters.
- Close-up renders of the phone and the tablet, with each layer off and on.
- A full render's time is measured before and after, and stays reasonable; if a layer turns out costly, it gets a lighter form.
- `uv run cabinet check` and `uv run cabinet grand --selftest` pass.

## 1.3 The keys
- **The black keys and the white keys** get their own materials from the kit, tuned against the owner's close-up photos of a real keyboard: their plastics, the wear and shine where fingers land, and fingerprints.
- Their shapes are checked against the same photos (the key fronts' rounding, the black keys' taper), and corrected where they differ.

**Acceptance checks**
- Close-up renders of the keys beside the reference photos, from a matching angle.
- `uv run cabinet check` and `uv run cabinet grand --selftest` pass.

## Open questions
- **The photographed textures** (the wood veneers, the floor, the speaker fabric, the brass) are photo scans today. Whether each moves to procedural is decided when its part comes up: the floor in step 2.1, the wood in step 3.2, the brass in step 3.4, and the speaker fabric with the speakers in step 4.5.
