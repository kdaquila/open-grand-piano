# piano-lab-cabinet plan

This folder holds the working plan for the cabinet: what gets built, in what order, and how we know each step works. The design decisions themselves live in the [README](../../README.md); these files turn the next ones into small, reviewable steps.

## How we work
- **One step at a time.** Each step is small enough to review in one sitting. We stop after each one so the owner can look at it in Blender and approve it before the next starts.
- **Every step has acceptance checks.** These are concrete things that must be true when the step is done: the model's own checks, the self-test, and renders an agent can look at.
- **One branch and one PR per step.** The PRs are the public record of what was done and why.
- **Real things are modelled from first principles.** Photos with a ruler in them are references, never textures wrapped onto a model: shapes come from measurements, as parameters, and surfaces from physically sensible materials with procedural layers on top (smudges, wear, dust), each with sliders to tune against the photo.
- **Plans change.** When a step teaches us something, we update the plan here instead of working around it.

## Milestones
All of this work is on the **short grand**. The upright is paused, not dropped: its three.js model stays as it is, and it can be revived later (see *Later* below).

| Milestone | Goal | Status |
|---|---|---|
| 0: The short grand's shape | The case, arms, legs and lyre, keyslip, fallboard, a one-piece lid and the music desk on it, built in Blender by a script, with its Piano tab and self-test (PRs [1](https://github.com/kdaquila/piano-lab-cabinet/pull/1) to [4](https://github.com/kdaquila/piano-lab-cabinet/pull/4)) | Done |
| [1: Foundations](milestone-1.md) | Cycles as the renderer, the Checks panel folded, and a kit of procedural materials (physically sensible bases with smudge, wear and dust layers, each with sliders), first used on the keys | Next |
| 2: What goes inside | The real computer, amplifier, audio interface and speakers, modelled from photos with rulers in them and placed in the case; then the cabinet fitted to them, with checks: mounts, clearances, airflow with the lid closed, cable runs, and getting each unit out with the lid on its prop. Settles the README's open question on which drivers | Not started |
| 3: The room | Walls with baseboards, a window with daylight and lamps; then furniture (a bench, a rug, a shelf), then decorations. Each piece is its own small model, sharing the kit | Not started |
| 4: Construction | Joinery for each pair of parts, where solid lumber goes and where plywood, and real board thicknesses with edge banding; then a cut list and layouts on 4×8 sheets and standard board lengths, with the saw's kerf, made by the script from the model's parts. Settles the README's open question on the wood | Not started |
| 5: The piano's own detail | Rounded edges, the grain running along each board, and wear on the finish where hands touch, on the boards as construction settled them | Not started |

### Later (unordered)
- **Revive the upright:** move its three.js model to Blender, onto the same kit, and retire the three.js page.
- **The treble-firing-down test** (README, *Open questions*): speakers about 60 cm up, facing down onto the real floor, playing rendered pieces. It's a test with real speakers, not a modelling step, so it can happen whenever the drivers are at hand.

Only the next milestone is planned in detail. Later ones get broken down when we reach them.

## History
- **2026-12-02: a roadmap.** Milestone 0 was the short grand's shape, settled in PRs 1 to 4. Next comes realism, both for fun and so the cabinet is designed around the real units inside it, then the room, then construction. The piano's own fine detail waits for construction, so its edges are modelled once, on the real boards.
- **2026-12-02: the upcoming work is on the short grand only.** The upright is paused, not dropped: its three.js model and its README section stay, so it can be revived.
- **2026-12-01: procedural materials, built as Blender shader nodes.** Materials start from physical values and gain procedural layers, written by the script as shader node trees (noise, Voronoi, gradients), not as generated images: no fixed resolution, no visible repeats, and sliders update the look live. The three.js page can't show them, which is fine while the upright is paused. The rule on Blender features widens in step 1.2.
- **2026-12-01: Cycles replaces EEVEE as the renderer.** Its light is physically traced, which the procedural materials and the room need.
