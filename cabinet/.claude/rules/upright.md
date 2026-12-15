---
paths:
  - "cabinet-model.html"
  - "cabinet-closed.jpg"
  - "cabinet-xray.jpg"
---

# The upright (paused)

A piece of living-room furniture that looks like an upright piano. Inside are a PC running piano-lab, an amplifier, an audio interface and speakers, and a shelf holds a MIDI keyboard. Nothing in it should look like a studio. **It is paused, not dropped:** its three.js model (`cabinet-model.html`) stays as it is until the upright is revived (an issue), moved to Blender onto the short grand's kit. Don't extend the three.js page meanwhile.

- **Shape:** an upright piano, always against a wall, with an open back.
- **Built from plywood:** one sheet thickness (18 mm) for every panel, shelf and frame part, with flush, square edges and no overhangs, so it can be cut from sheets and butt-jointed.
- **Size:** 143.1 cm wide, 28 cm deep (54.3 cm with the cheek blocks), 1.00 m tall to under the lid. The speakers set the depth: their setback behind the front, their own depth and 2 cm behind them.
- **Upper panel:** slanted back 15°, one seamless panel that lifts off (hidden clips or magnets), as on a real upright.
- **Upper section:** 21.4 cm tall, sized for a tablet in landscape to clear the lid. Sheet music may stand taller than the lid.
- **No built-in screen.** A phone or tablet running the web UI rests on the music shelf, where sheet music would go, and reaches piano-lab over the local network, not `localhost`: this cabinet needs the engine's network mode (its plan's step 0.9, network mode and pairing).
- **Electronics:** a Mini-ITX PC (about 7.6 × 25 × 36 cm) on its long edge on the plinth, between the speakers and against the back frame. A Fosi amplifier and a Focusrite Scarlett audio interface behind the slanted upper panel, on the music shelf, one board running through to the open back.
- **Speakers:** Polk ES15s in the lower corners, facing straight forward (not tilted) behind acoustically transparent fabric. The knee board is fabric except a narrow wooden panel (about 5 cm) above the pedals, like a grand's pedal lyre.
- **Keyboard:** a sturdy shelf takes a range of 88-key keyboards; their own buttons are ignored except power, reached under the overhang. No fallboard: the music shelf floats above the keys' back ends, 1.6 cm above the black keys, so the keyboard slides in and out underneath.
- **Style:** curved cheek blocks inspired by a Boston upright, flush with the top of the shelf; straight legs; brass pedals and brass twin-wheel casters (1¾" wheels, 2" across the pair) standing the cabinet 5.1 cm off the floor; a walnut veneer finish (silver oak and polished black the alternatives).
- **Not decided:** component sizes other than the PC are placeholders (the speakers, amplifier, interface and keyboard are rough guesses, not checked against spec sheets: measure them before designing wood around them); how the speakers are damped and decoupled; one-button power (everything on and off in order), left for a later version.
- **The three.js page's look:** photographed CC0 textures (colour, surface bumps and glossiness) mapped at their real size, and the room light and reflections from an HDRI photo of a living room. The wood scans are raw, unfinished veneer, so each finish tints them darker, the way oil and lacquer darken real wood; the black finish is plain polished lacquer with no visible grain. The path-traced still runs on WebGPU (a recent Chrome or Edge); where it's missing, as on many phones, its switch is hidden and the real-time view works anywhere. Its first switch loads and compiles the path tracer and the denoiser's weights (about 2 MB); on integrated Intel graphics, 16 denoised samples take about 20 seconds.
- **The three.js page** is a design sketch: nothing builds or tests it. It pins three.js 0.187.0, three-gpu-pathtracer 0.0.28 (with three-mesh-bvh 0.9.18, the version it was built against) and oidn-webgpu 0.6.1 from the jsDelivr CDN, plus OIDN's `rt_hdr_alb_nrm` weights from the oidn-webgpu repository at the same version (Apache 2.0). The defaults in the file are the current design; tweaks are adopted by committing pasted values as the new defaults. Derived dimensions and cosmetic numbers (edge rounding, bevels) have no slider.

## Why and sources
- **The open back** lets the speakers and electronics breathe, and gives access from behind.
- **One plywood thickness** so it can be cut from sheets and butt-jointed.
- **Rear-only speakers were set aside:** aimed into the wall, the treble would likely be dull and uneven.
- **Paused** (2026-12-02): the work went to the short grand ([short-grand.md](short-grand.md)); the upright's model and decisions stay so it can be revived.
- Moved from `cabinet/README.md`, *The cabinet concept*, by #37 (2026-12-15).
