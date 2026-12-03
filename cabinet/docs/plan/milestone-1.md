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

## 1.2 A procedural material kit, first on the keys
- **The rule widens:** the scripts may build shader node trees with Blender's procedural texture nodes (noise, Voronoi, gradients, colour ramps, maths, bump), still written out in the script, so the result is known from the text. `.claude/rules/blender-models.md` and the README's *Used* list say so.
- **Base materials from physical values:** colour, roughness and reflectivity as the real material has them (most plastics reflect about 4% of light head-on, for example), starting with the keys' plastics.
- **Layers on top**, each a helper in the kit that any material can take, each with sliders for its strength, scale and where it sits:
  - **Smudges and fingerprints:** patches where the roughness changes, which show only where light glances off.
  - **Wear:** smoother, shinier spots where hands touch, along exposed edges.
  - **Dust:** a faint layer on upward faces, more in corners.
  - **Fine bump:** a surface's own texture, such as moulded plastic.
- **First use: the keys.** The black keys and the white keys, tuned against the owner's photos of a real keyboard, close up.

**Acceptance checks**
- The self-test sets every material slider to its minimum and maximum, as it does the other parameters.
- Close-up renders of the keys beside the reference photos, from a matching angle.
- A full render's time is measured before and after, and stays reasonable; if a layer turns out costly, it gets a lighter form.
- `uv run cabinet check` and `uv run cabinet grand --selftest` pass.

## Open questions
- **The photographed textures** (the wood veneers, the floor, the speaker fabric, the brass) are photo scans today. Whether each moves to procedural is decided when its part comes up: the brass and the fabric with the hardware in milestone 2, the floor with the room in milestone 3, and the wood with the piano's own detail in milestone 5.
