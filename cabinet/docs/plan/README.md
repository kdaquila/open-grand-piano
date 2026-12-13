# piano-lab-cabinet plan

This folder holds the working plan for the cabinet: what gets built, in what order, and how we know each step works. The design decisions themselves live in the [README](../../README.md); these files turn the next ones into small, reviewable steps.

## Current state
*Updated at each session's wrap-up ([constitution](../../../.claude/rules/constitution.md)): done, open, next.*
- **Done (2026-12-13):** milestone 0, the short grand's shape; 1.1, Cycles and the Checks panel folded; 1.2, the procedural material kit, merged unfinished.
- **Open:** 1.2's photos and the tuning against them; the speakers are placeholder boxes.
- **Next:** step 1.3, the keys.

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
| [1: Foundations](milestone-1.md) | Cycles as the renderer and the Checks panel folded; a kit of procedural materials (physically sensible bases with smudge, wear and dust layers, each with sliders); then the keys | In progress |
| 2: The room | The room the piano stands in, one step each: 2.1 the walls and the floor, with baseboards; 2.2 a window, with daylight through it; 2.3 lamps; 2.4 a piano bench, its height adjustable; 2.5 a person seated at the piano, shown or hidden by a view switch: a figure built from body proportions, with a slider for their height, sitting on the bench with hands on the keys and a foot on the sustain pedal, and checks on how the piano fits them (knee room under the keyboard, forearms level with the keys, eyes to the music desk, reach to the pedals); 2.6 a rug; 2.7 a shelf; 2.8 decorations (plants, framed pictures). Each piece of furniture and decoration is its own small model, sharing the kit | Not started |
| 3: The piano's own detail | One step each: 3.1 rounded edges on every part; 3.2 the wood, its grain running along each part; 3.3 wear on the finish where hands touch (the arms, the fallboard's nose, the keyslip); 3.4 the brass, on the pedals and the casters | Not started |
| 4: What goes inside | Each unit modelled from photos with rulers in them, placed in the case, and the cabinet fitted to it with checks (its mount, clearances, and getting it out with the lid on its prop), one step each: 4.1 the digital piano itself, the MIDI keyboard the case is shaped around (its body, the buttons and controls on top, the ports at the back; built on the keys from step 1.3), with checks that the keyslip covers its front edge, the open fallboard clears its buttons, and it slides out with the keyslip off; 4.2 the computer; 4.3 the amplifier; 4.4 the audio interface; 4.5 the speakers (settling the README's open question on which drivers). Then 4.6, what they share: airflow with the lid closed, and the cable runs between them | Not started |
| 5: Construction | Joinery for each pair of parts, where solid lumber goes and where plywood, and real board thicknesses with edge banding; then a cut list and layouts on 4×8 sheets and standard board lengths, with the saw's kerf, made by the script from the model's parts. Settles the README's open question on the wood. Where it changes a part's edges or its boards, the piano's detail from milestone 3 follows | Not started |

### Later (unordered)
- **Revive the upright:** move its three.js model to Blender, onto the same kit, and retire the three.js page.
- **The treble-firing-down test** (README, *Open questions*): speakers about 60 cm up, facing down onto the real floor, playing rendered pieces. It's a test with real speakers, not a modelling step, so it can happen whenever the drivers are at hand.

Only the next milestone is planned in detail. Later ones get broken down when we reach them.

## History
- **2026-12-13: the self-test runs headless only,** as the reference piano's has since 2026-12-12: its window half opened Blender on the owner's screen. What only a window could check (switches by the mouse wheel, Show wall by a click, the F3 search, undo) gets a throwaway script when a problem calls for one.
- **2026-12-13: the cabinet moves into open-grand-piano, under `cabinet/`,** with its history. It's the chain's fourth link: the reference piano's geometry feeds the FEM study, the FEM study gives the real-time engine its targets, and the cabinet lets that engine live in a home, connected to a PC, speakers and audio gear, looking like a piano rather than a cluttered studio. Its visualizations, and later its build instructions, are part of the project's purpose.
- **2026-12-03: reference photos are committed, from real objects.** Objects are modelled on real, named products where there are some, at their published sizes, and tuned against the owner's own photos (with a ruler in frame), kept in `references/` (shrunk, metadata removed). Images found online are only linked, never committed. The phone and tablet in step 1.2 are the first.
- **2026-12-02: a roadmap.** Milestone 0 was the short grand's shape, settled in PRs 1 to 4. Next comes realism, both for fun and so the cabinet is designed around the real units inside it: first the renderer and the materials, then the room the piano stands in, the piano's own detail, and the units inside, one at a time. Construction comes last, and the detail follows it where it changes a part's boards or edges.
- **2026-12-02: the upcoming work is on the short grand only.** The upright is paused, not dropped: its three.js model and its README section stay, so it can be revived.
- **2026-12-01: procedural materials, built as Blender shader nodes.** Materials start from physical values and gain procedural layers, written by the script as shader node trees (noise, Voronoi, gradients), not as generated images: no fixed resolution, no visible repeats, and sliders update the look live. The three.js page can't show them, which is fine while the upright is paused. The rule on Blender features widens in step 1.2.
- **2026-12-01: Cycles replaces EEVEE as the renderer.** Its light is physically traced, which the procedural materials and the room need.
