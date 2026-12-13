# FEM study: plan

The FEM study (`fem-study/`) is the owner's hands-on lane of the offline finite-element work: a slow, high-accuracy simulation of piano strings, built together so the owner learns from it and shapes it. Its code follows [fem-study-style.md](fem-study-style.md); what the felt model must do is in [fem-felt-requirements.md](fem-felt-requirements.md). This file holds its goals, the decisions taken so far and why, and what we expect to learn.

## Current state
*Updated at each session's wrap-up ([constitution](../.claude/rules/constitution.md)): done, open, next. Last updated 2026-12-13, mid felt calibration (branch `felt-calibration`, not pushed, no PR yet), after the felt's gate was built and its solver guarded, before the gate's first long run.*
- **Done:** milestone 1's first two steps: the wire's mesh and the speed benchmark (explicit and implicit stepping, mixed precision), and stringing (supports, contact and settling, by a static Newton solve with a banded direct solve). Ahead of the strikes: the hammer's hinge meshed, and a felt law with Stulov's hereditary memory, kept stable with Simo's, with a drop solver and fuzz tests. Felt calibration, rungs (a) and (a2): Stulov's key 40 law mapped onto the meshed felt (n = 3.8, E_d = 1.60e13 Pa) and pressed slowly on two meshes (converged to 0.2%); the string-dummy check failed (a 1 mm wire carries about 0.21 of the flat face's force, and stiffer sideways moduli don't close it), so the felt is calibrated against a 1 mm wire (decision of 2026-12-13). The felt's requirements ([fem-felt-requirements.md](fem-felt-requirements.md)) and **its gate, built**: `runs/felt_gate_drop.py` drops the meshed hammer at 1.3 m/s with 36 g on the 1 mm wire with today's law (`felt_gate/gate_felt_law.py`, E_d × 4.8), appending a JSON Lines record every step (speed, relaxed and instant energy, Newton updates, wall time, the contact's deepest overlap and symmetry crossing) and stopping itself on seven rules; a live local viewer (`runs/view_felt_gate.py`, http://127.0.0.1:8765/) overlays records against Stulov's drop with the bands; `uv run pytest -m felt` scores the gate's record (skipping, with the reason, when there is none or it is stale) and `runs/score_felt_gate.py` prints the scorecard for any record. Decided: p is fitted from 10% to 90% of the peak force up to the peak (Stulov: 3.13); the gate's energy is the relaxed lower bound. The drop's solver is guarded against false solutions (decision of 2026-12-13): a symmetry contact for the quarter model, a downhill fallback that is never negative, a 25 µm cap on each Newton update and a monotone line search. On a medium mesh (1317 unknowns) the drop now stays physical (8.4 µm deepest, no crossing, no energy gain) and its partial record lands near Stulov (peak 161 N before the guards, maximum compression −6%, rebound +1%).
- **Open:** the guarded medium-mesh drop stops at 0.32 ms on the 60-update Newton rule: Newton updates alternate hard and easy (25, 16, 27, 16 …, then 93), as average-acceleration Newmark leaves the felt's stiffest modes ringing and the predictor q̃ = q + Δt·v + Δt²/4·a lands far off every other step. The gate's drop (6281 unknowns, about 18 s per step before the guards, about 1.3 hours) hasn't been run. Stulov's F₀ formula against the paper (the requirements page). The fast bin ran in 116.5 s (104 tests), just under its 2-minute budget. H4: at 510 kg/m³ the head would weigh 6.07 g, below the band (7.4–9.6 g), so the density sensitivity run matters; the design's head weighs 8.41 g, not the 8.9 g recorded before. The string model still waits for the reference piano's 3D layout (decision of 2026-12-11).
- **Recorded, from the requirements:** today's felt law misses three hard bounds for a material felt; since the second revision of 2026-12-13 they are scorecard lines, not gates. As a material it is 10–300× stiffer than measured hammer felt at 5% strain in a slow press (H1), about 100× above felt pads' dynamic band, compared like for like (H2), and its instant modulus (14 GPa, 66 GPa with the wire stiffening) is stiffer than the maple behind it (H3), which is part of the drop's cost (the ringing above). Its exponent, n = 3.8, is far steeper than felt pads' 1.5–2.5. A hypothesis, untested: the steep whole-hammer curve partly comes from the hammer's structure (a soft skin over a harder core, the pressing's pre-stress, sideways load-spreading), which the column mapping forced into the material, the same root as the failed wire check.
- **Next:** a fresh session: (1) Newton starts each drop step from q + Δt·v instead of q̃ (the owner's choice of 2026-12-13; the step's equations are unchanged), then the medium-mesh drop is rerun to let-go; only if hard steps still crowd 60, the Newton stop rule rises to about 150. (2) Checkpoint and resume for long runs (the owner's ask): every 20 steps the drop's full state (q, v, a, the felt's memory and instant stress, the step); on a stop rule, a diagnosis bundle with the failing step's inputs, so analysis starts without a rerun; a tripped run writes its footer and exits, and the waiting session is notified. Guardrails: deterministic recovery (roll back, halve Δt, retry at most k times, each logged) is code, not an agent's judgement, and comes only after the real fixes; a code fix means a new record; a resume only from a checkpoint made under the same commit, named in the header, and joining seamlessly; the gate accepts only records made under one commit; agents diagnose and propose, the owner decides. (3) The gate's drop, run once from the wire-stiffened law with the owner watching in the viewer, scored, and rung (c) begun: adjust E_d over a couple of drops at most to land in the bands; a screen of new felt laws returns only if the drop misses them. Then the gates, /code-review and the PR. Also open: Stulov's F₀ formula, the density sensitivity run (H4).

## Two lanes of offline FEM work
- **The reference model** ([the engine's plan](../engine/docs/plan/README.md), after its MVP) checks the real-time engine (`engine/`). It's a baseline, never a sound to listen to.
- **This study** is the interactive lane. It aims as close to ground truth as is practical, and **listening is in scope**: one of its goals is to hear which modelling choices are audible through the signal chain. What it teaches may later feed the reference model or the engine; it isn't bound by the reference model's constraints (library, run time, the owner's machine).

## How we work
- **Top-down.** We talk through the whole solution first; the owner chooses where to drill into the derivations. Textbook derivations aren't walked step by step unless the owner asks.
- **Estimate before modelling.** Physics a simple estimate shows to have no meaningful effect is left out, with the estimate recorded. "Meaningful" includes indirect effects: a detail too small to hear directly can still break a symmetry and seed hard-to-predict behaviour, such as the splitting and coupling of the two polarisations. So an effect is compared against the scale of what it feeds (mode splittings of hundredths of a hertz), not only against pitch thresholds.
- **Include rather than simplify.** Simplifying a simulation can deviate from reality in unexpected ways (frictionless contact once detuned the horizontal polarisation by about 7 cents), so the first version includes as much real physics as we can, balanced against run time and complexity. Pieces can still be switched off in comparison runs, as experiments rather than as simplifications.
- **The owner makes the model and product decisions**; implementation details are the agent's, explained when they matter.
- **Never build ahead.** Each piece is proposed, built, shown, and checked in on.

## Milestone 1: middle C, struck
A single middle C string (C4), struck by its hammer, gently and hard, so its nonlinear effects show: pitch glide, phantom partials, both polarisations.

**Scope (2026-12-09):** the string, its supports, and its hammer, with gravity, air resistance, the steel's internal damping and friction at every contact from the start. The supports are rigid: no bridge or soundboard motion yet, so losses into them are still missing. Decay is partly a result (air, steel, friction), no longer a fade we choose.

**Geometry sources:** the owner is building a digital scale model of a grand piano's cross-section from published measurements, which will supply the plate, agraffe, tuning-pin, bridge and soundboard positions.

**String data:** Chabassier and Duruflé, INRIA RT-0425 (2012), appendix A, column C4: speaking length 0.657 m, diameter 1.006 mm, tension 741 N, steel E = 2.02e11 Pa, G = 8e10 Pa, ρ = 7850 kg/m³. Derived: f0 = 262.26 Hz, B = 3.13e-4, first longitudinal mode 3.86 kHz (`fem_study/theory/`).

**Steps, each checked in on with the owner:**
1. **Mesh and speed benchmark.** The wire meshed as a straight, slack cylinder; timing explicit and implicit time stepping on coarse meshes to measure the cost per second of sound, and 32-bit against 64-bit precision.
2. **Stringing.** The tuning pin's clamp draws the wire in, in small steps, each a static solve, pulling the slack wire up to tension against its supports. With friction the strung state depends on that history, as in a real piano. The bends at the agraffe and the bridge come out of contact, not out of the mesh.
3. **Modes.** The tuned string's linear modes. First with idealised supports (sharp edges, no back lengths), which must converge to the stiff-string formula; then with the realistic geometry, measuring what changes.
4. **Strikes.** Gentle and hard hammer strikes stepped in time, recording what's listed below.
5. **Analysis.** The views and checks below, and the hypotheses tested.

## Model decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-08 | Started as a geometrically exact beam (Simo–Reissner) | a rod with rigid cross-sections; estimates showed the cross-section's own deformation is inaudible for wire |
| 2026-12-09 | Beam became a Kirchhoff rod (no shear) | shear moves partial 30 by about 1 cent at 8.9 kHz, and the stiff-string formula we check against is the no-shear result |
| 2026-12-09 | **Rod replaced by a 3D elastic solid** | fewest assumptions, as close to ground truth as practical; no rotation or director machinery to derive; the slow lane can afford it, and it becomes the reference other models are judged against |
| 2026-12-09 | **Our own solver**, not an existing FEM package | a package hides the same choices (element, prestress, time integrator) and its default integrators damp or detune high partials; correctness rests on independent checks instead |
| 2026-12-09 | **Realistic supports** | the wire continues past the agraffe and the bridge to the tuning and hitch pins, pressing on rigid shapes (agraffe edge, bridge top, bridge pins) with contact. Pinned or clamped ends are only used as idealised geometry in the same code, to check against the formula |
| 2026-12-09 | **The agraffe becomes an elastic brass solid**, meshed like the wire: only its head (the block with the holes), held where it meets the collar; the collar and threaded shank are left out | brass is about half as stiff as the steel, and its give differs by direction (pressing, sliding, the thin walls between holes). That difference sets the polarisations' splitting, so it matters even though its direct effect on pitch is about 0.2 cents. A contact law alone would capture only the pressing direction |
| 2026-12-09 | **Middle C's wire goes through the agraffe's middle hole first**; an outer hole later, as a comparison | the middle hole is the cleanest baseline (brass on both sides); an outer hole adds a one-sided wall and probably a bigger sideways fan, a deliberate test of how much those asymmetries change the polarisations |
| 2026-12-09 | **The wire bears on the top of the agraffe hole** | the hammer strikes upward, driving the string into its bearing rather than off it (PTG forum discussion; old agraffe patents). The first stringing code had it on the bottom |
| 2026-12-09 | **Stringing by a static Newton solve with a banded direct solve**, replacing dynamic relaxation | settling by time stepping takes hours and its slowest parts barely converge (see Stringing below). The wire is long and thin and numbered slice by slice, so its stiffness matrix is banded (about 509 wide out of 235,000) and can be factorised directly in about a minute. The same matrix serves the modes step |
| 2026-12-09 | **Include more real physics from the start: gravity, air resistance, the steel's internal damping, friction at every contact, and the hammer** | simplifications can deviate from reality in unexpected ways; the first version should be as realistic as run time and complexity allow (see How we work) |
| 2026-12-09 | **Gravity** on the wire and the hammer | negligible next to 741 N, but it breaks the up-down symmetry and loads the supports one way; it drives the hammer's fall after the strike |
| 2026-12-09 | **Air resistance** on the wire's surface, from its velocity | a main damping source for the low partials; the formula (Stokes's oscillating cylinder, as adapted by string-damping papers such as Valette's) is to be confirmed |
| 2026-12-09 | **The steel's internal damping as a loss factor**, built from a few relaxation terms (a generalised Maxwell or Zener model) tuned to a near-constant loss over the audio band | a damping force proportional to strain rate (Kelvin–Voigt) would damp the 25 MHz numerical mode hardest and shrink the explicit time step; relaxation terms don't. η for piano wire is to be found (of order 1e-4) |
| 2026-12-09 | **Nothing frictionless:** every contact gets a material pair and a Coulomb friction coefficient, by a regularised stick–slip law that remembers each contact node's stick point | frictionless contact detuned the horizontal polarisation; and friction makes the strung state depend on how the wire was tensioned (hypothesis 2), so stringing becomes a loading history |
| 2026-12-09 | **The hammer replaces the pluck:** felt, head and shank, starting in free flight just before contact | the jack escapes before the strike, so free flight with a measured velocity is the real starting state, not an artificial push. Felt is nonlinear and hysteretic (Stulov's model is the usual reference); the shank flexes on its flange's pivot. How finely to model each is open until the owner's research. Middle C has three strings under one hammer, so how much hammer one string gets is also open |
| 2026-12-09 | **Support geometry and materials wait for the owner's research**; work that doesn't depend on them (the static solver) goes ahead | Igrec's "Pianos Inside Out" (2013) covered only part of it; the owner is piecing the rest together from several sources and the scale model |
| 2026-12-11 | **Every part the string touches becomes an elastic FEM body**, together with a block of what holds it (a bridge pin with bridge maple around it, the agraffe head in the plate), fixed at the block's far faces. This replaces the rigid shapes of "Realistic supports" and widens the agraffe decision to all supports. Where two meshes touch, a Hertz spring from the two materials fills in the contact patch the meshes can't resolve (about 60 µm across). A part far above the audio band may be reduced in advance to its contact stiffness, once a test shows that matches its full mesh | the string is what we model, so what it touches should be modelled accurately too. An estimate for a bridge pin (6 mm free length and 50 N side force, both assumed) gives its bending stiffness as about 5e6 N/m, softer than the contact patch's Hertz stiffness (about 1.4e7 N/m), and the wood around it is probably softer still. Rigid shapes with Hertz springs would keep the smallest give and leave out the largest. The pin's first bending mode, about 48 kHz, is above audio, so it acts as a spring, not a resonator. Until the soundboard is modelled, the bridge's fixed base stands in for its motion |
| 2026-12-11 | **The three felts are meshed FEM bodies:** the hammer felt, the understring felt and the rear felt. They share one felt material law, nonlinear and lossy, calibrated so that a meshed hammer reproduces published measurements of hammer force against compression. Felt stress–strain data, if any is found, comes first | a lumped law (Stulov's) gives only the total force, so how it spreads along the string would have to be assumed. That spread filters the high partials, which is much of the difference between soft and hard blows. The felt is 9.5 mm thick and compresses by about a millimetre, which a mesh handles comfortably |
| 2026-12-11 | **The hammer's head and shank are meshed as orthotropic maple**, joined to a fixed flange by a hinge at the centre pin with friction torque. The flange itself is not meshed | the shank flexes during the 1–4 ms contact and changes how the felt meets the string. Wood is much stiffer along the grain (about 10 GPa) than across it (under 1 GPa). The flange is off the string's path and much stiffer than the shank. Maple's constants come from wood handbooks; the centre-pin friction comes from technicians' published torques |
| 2026-12-11 | **Milestone 1 strikes one string with the whole hammer, centred on it.** All three unison strings follow soon after | a whole hammer on one string is a real physical system, and cheaper for the first test. It carries about three strings' worth of hammer, so the blow is heavier and the contact longer than middle C's normal strike: results are read with that in mind. It is close to the historical una corda (a modern grand's soft pedal strikes two strings) and needs no unison spacing |
| 2026-12-11 | **The hammer's hinge is meshed as real parts**, superseding "the flange itself is not meshed" above. They are: the flange's two cheeks (maple, fixed where the flange is screwed to the rail), the centre pin (about 1.3 mm, steel or nickel silver), and the wool cloth bushings (the felt law, with values fitted or tested for sensitivity). The shank's hub meets them through contact with friction | the hammer is in free flight at the strike, so the joint is its only "grip". The bushing friction is tiny next to the strike: technicians set 2–5 g at 23 mm, about 0.5–1 mN·m, against several N·m from the felt force. The cloth's give, though, lets the hub shift under load, and that may change how the hammer's momentum reaches the string. The bushing cloth is uncertain, so the strike is run at a couple of bushing stiffnesses |
| 2026-12-11 | **The first hammer is new and unvoiced, at ordinary room humidity**: the felt is calibrated directly to Stulov's middle C fit (key 40 of his Abel set). Voiced or humid hammers come later, as variations | it's the only state with measured middle C data, so the calibration target needs no guessed adjustment. Humidity can soften the felt more than threefold and voicing softens it for good, so each is a separate test. A voiced hammer, as in a concert grand, is the natural second test |
| 2026-12-11 | **The string model waits for open-grand-piano's milestone 3 (the 3D layout)** rather than being built in-plane from step 1.2c first. Work that doesn't depend on the layout can go ahead | side bearing turns the bridge pins into real sideways supports, which feeds the polarisation splitting, one of the main questions. An in-plane model would leave that out, and filling the gap with FEM-side angles would break the rule that geometry comes from the reference model |
| 2026-12-11 | **The wire's two ends are clamped, not wrapped.** Each passes through a hole in its meshed pin (the tuning pin in a pinblock block, the hitch pin in a plate block) and is held there as if by a set screw: the end's nodes are tied to the hole's surface. Stringing draws the tuning pin's clamp back along the wire, like a turnbuckle, instead of turning the pin. At the hitch end the real string ends in an eye round its own pin (open-grand-piano's choice), so the clamp there stands in for a loop that shares no wire with another string | a three-turn coil or a 180° wrap is almost a separate simulation (wire on a shaft) and would need a much finer mesh. A clamped end is a valid way to mount a string. Friction around a wrap multiplies quickly (the capstan effect), so a real wrap almost certainly doesn't slip during a note either. Stringing still builds up history through friction at the agraffe and the bridge. The wraps can be checked later by modelling one in full |
| 2026-12-12 | **The FEM study moves into open-grand-piano**, with its history, from piano-lab's `reference-model` branch | it already takes its geometry from this repository (step 1.2c's string path, the hammer), so one repository keeps the dimensions and the simulation together. It stays its own uv project (Python 3.15, JAX), apart from the Blender tooling's Python 3.13 |
| 2026-12-13 | **Its working constitution becomes the repository's**: the session's life, diligence and subagents move to `.claude/rules/constitution.md`, loaded in every session; the admission checks, run ladder and test bins stay the FEM study's own, in `.claude/rules/fem-study.md` | they apply to every part of the chain, not only here; the FEM-only parts load whenever FEM files are touched, so they still come back after compaction |
| 2026-12-13 | **The felt calibration matches behaviour; it doesn't identify a material.** The fitted felt values are effective properties for open-grand-piano's hammer geometry, chosen so our hammer behaves like a typical new, unvoiced middle C hammer. They aren't presented as wool felt's material data | Stulov 2005 gives no hammer geometry (only similar sizes and masses, m₀ = 9 ± 0.2 g, and one or two layers of pressed felt), so no material can be read off his curves. His section 6 finds hammers from different makers behave alike, which makes "a typical hammer" a fair target |
| 2026-12-13 | **The target is Stulov's key 40 law at 0.69 m/s, with his device's moving mass of about 36 g** (an estimate, not m₀ = 8.27 g). The fit matches contact time, peak force and peak compression (or the whole force–compression loop), with τ₀ held at his 2.06 µs. 1.0 and 1.3 m/s are checks inside his measured range; 5 m/s is a prediction only. The fitted law doesn't depend on the mass, so it then goes onto our 8.3 g hammer | his formulas run with m₀ give peaks about 3× below his own Fig. 9; a moving mass of about 36–38 g (hammer, titanium shank and flag) reproduces Fig. 9's peaks and compressions for keys 1–60, so it's read from that figure. His Fig. 4 Renner hammer needs about 18 g instead, unexplained; the device paper (Stulov and Mägi, Proc. Estonian Acad. Sci. Engin. 6, 259–267, 2000) may say. His device covers 0.3–1.5 m/s only. Force against time alone can't separate F₀, p and τ₀ (its area is fixed by momentum), so the compression goes into the fit; and when τ₀ is far shorter than the contact only p, the static stiffness (1 − γ)·E_d and the loss γ·τ₀·E_d can be told apart |
| 2026-12-13 | **A second check: string dummies.** The meshed hammer pressed into a 1 mm wire should give about the same force–compression curve as the flat face, as Stulov measured. It's a relative check, a slow press with no time stepping | Stulov 2005, section 5 and Fig. 5: a Renner key 16 hammer at 1.31 m/s gave essentially one curve against his flat facing and steel dummies of 1, 2 and 5 mm (a thin wire sinks in more easily, a broad face reaches more of the softer outside). It tests what the flat face can't, and what the strike depends on most: a 1 mm wire meets about 1 mm of a 12 mm head. Measured on one Renner hammer at C2, not the Abel set or middle C |
| 2026-12-13 | **The felt's sideways behaviour is bounded, then bracketed.** Shear, tension and E₀ are parameters with ranges, not fixed guesses. Order: fit the flat face; bound the sideways coupling with the string-dummy check; pick two or three laws across that band, each re-fitted to the flat face; strike the string with each and compare. Poisson coupling joins only if shear and tension can't pass the string-dummy check, and only after the admission checks. A two-layer felt (soft skin, stiffer core) is out of scope for now | with sideways coupling the flat face's curve depends on it too, so each law in the bracket must be re-fitted. Under the column estimate (uniform felt, no sideways coupling) the flat face's curve fixes the felt's stress against squeeze uniquely, as cⁿ with n = p − 1/2, up to the deepest squeeze reached; that breaks with sideways coupling, with a depth gradient (Stulov says the outer layers are softer) and with his power law being a hand-fitted approximation |
| 2026-12-13 | **A reasonable effort, not perfection: the calibration has a stop rule.** It's done when the flat-face fit matches contact time, peak force and peak compression at 0.69 m/s (36 g) within Stulov's measurement accuracy (about ±6% for force, ±3% for compression), the 1.0 and 1.3 m/s checks land within the same band, and the string-dummy check passes within it. A target the existing knobs (shear, tension, E₀) can't meet is recorded with its likely bias (for example, "reads X% soft against a wire"), and the work moves on. What's left is carried by the bracket of re-fitted laws in the strike runs, read as "within the range felt like this allows". The calibration stays able to take new targets (our own felt tests, the device paper, Stamm's thesis) without starting over | without our own experiments or wider access to papers, the felt model is limited by its sources. Poisson coupling or a two-layer felt come back only if the strike results show the felt is what limits them |
| 2026-12-13 | **The felt is calibrated against a 1 mm wire, not the flat face**, superseding the flat face as the fit's face in the three rows above. The drops run against a rigid 1 mm rod in place of Stulov's flat facing; the targets (his key 40 law at 0.69 m/s with 36 g, the checks at 1.0 and 1.3 m/s) and the stop rule stay. The flat face becomes the known mismatch: our hammer reads about 5× stiff against it. The bracket's laws are each re-fitted against the wire. Poisson coupling stays out, as the stop rule says: it comes back only if the strike results show the felt is what limits them | the string-dummy check failed: pressed slowly with the mapped law, a 1 mm wire carried about 0.21 of the flat face's force at 0.46 mm (0.29 at 0.05 mm; 0.22 for 2 mm, 0.25 for 5 mm; the same on a mesh twice as fine across), and tension and shear raised 125-fold only reached 0.26. With no Poisson coupling and no pre-stress the felt can't spread a wire's load across the 12 mm head. A felt fitted on the flat face would strike the string about 5× soft: roughly 34% longer contact and 25% lower peak force. Stulov measured the same curve on both faces, and the strike meets a 1.006 mm wire, so the wire is the behaviour that matters (`runs/check_string_dummies.py`, `runs/check_sideways_bound.py`) |
| 2026-12-13 | **The felt has written requirements** ([fem-felt-requirements.md](fem-felt-requirements.md)) in four tiers: hard bounds (a sanity envelope from measured felt and the maple behind it), targets (Stulov's key 40 drops), trends (directions real hammers show) and sound-facing checks for the strike runs. They become the felt's exit test, with the stop rule above: done when the bounds and targets pass and the trends point the right way, each miss recorded with its likely bias. What they leave open is bracketed for the sensitivity runs and listening | matching Stulov alone says nothing about whether the felt is right enough for the sound, or when to stop. No published audibility threshold for hammer changes was found, so the accuracy target (about ±10% on contact time) is our inference until our own sensitivity runs settle it |
| 2026-12-13 | **The felt's gate is one recorded meshed drop, judged on the hammer's predictions**, superseding the same day's stand-in suite (point checks, with the targets through a one-degree-of-freedom stand-in). The drop: 1.3 m/s with 36 g against the rigid 1 mm wire, on the 6281-unknown mesh at 5 µs steps, about 1.3 hours; run once in the dormant bin, its full record written to disk as it steps and scored many times by the `-m felt` set, with a live viewer. Gate bands against Stulov's key 40 law at 1.3 m/s: contact time ±20% (counted above 1% of peak force), peak force ±25%, peak compression ±20%, the loading branch's exponent 1.5–4.5, the rebound ratio 0.1–0.6, an energy gain of at most 0.5%, and H4. H1–H3 and R4 become scorecard lines; R2, T-a, T-b and T-d leave the gate. Known misses stay strict xfails. The fit becomes landing in the bands; the screen of new laws, and the question of accepting H1–H3, close this way unless the drop misses. The requirements matrix stays, as a guide for a future fibre-micromechanics felt | an independent review found the stand-in doesn't represent this law: only the squeeze carries memory, while tension, shear and E₀ are rate-free (`felt/step_energy_density.py`), so at strike rate the stand-in misread the wire force by 1.6–3×. The gate's purpose narrowed to ruling out grossly wrong or out-of-range behaviour, which one real drop does without a model of the model. The anchor is S1: middle C's contact changes about ±20% across p–ff, so a larger miss is gross; the scorecard shows each margin to ±10% (S3). Our felt is effective, not material (2026-12-13), so the material bounds inform rather than gate. 1.3 m/s is the fastest of the three target speeds, all inside Stulov's measured 0.3–1.5 m/s |
| 2026-12-13 | **The gate reads p from the rising force, and its energy from a lower bound.** p is a straight-line fit of log force against log compression from 10% to 90% of the peak force, stopping at the peak force (Stulov's drop at 1.3 m/s: 3.13), band 1.5–4.5. The hammer's energy for the stop rule and the gate metric is the relaxed energy (kinetic + contact + (1 − γ)·ψ + the rate-free springs), a lower bound; the instant energy (the whole ψ), an upper bound, is recorded beside it | the earlier spread of p (3.31, 2.07, 1.51) came from fits running past the peak force to the maximum compression, where the force falls as the memory relaxes; stopped at the peak force the window hardly matters (3.09–3.31). A slow press's 4.3 reads the material, not the drop. The felt's stored energy is ambiguous with its memory; the lower bound can't raise a false alarm, while the upper bound overcounts the squeeze up to about 140× (1 / (1 − γ)) and would trip on a healthy drop (docs/fem-felt-requirements.md, the gate) |
| 2026-12-13 | **The drop's solver is guarded against false solutions.** The quarter model's y = 0 symmetry plane gets a penalty contact for every surface node (the mirror half of the felt); each Newton update is scaled so no unknown moves more than 25 µm; the line search's "residual halved" acceptance applies only if the step's potential hasn't risen beyond roundoff; and the downhill fallback leaves out the wire contact's softening round the wire, so it is never negative. Two stop rules check each step's answer: no node more than 20 µm into the wire or 1 µm past the symmetry plane | a medium-mesh wire drop (1317 unknowns) stalled while unloading: the fallback had a negative eigenvalue (−1.1e5 N/m) from the wire contact's softening. With that removed, it converged at 0.2 ms into a false solution: a felt node 109 µm into the wire's side and 384 µm past the symmetry plane, the crown lifted off, 1050 N against 36 N. A replay showed contact nodes moving 100–450 µm per update (the head moves 6.5 µm per step), nodes crossing y = 0 with nothing pushing back, and the potential rising twice through the "residual halved" rule. An independent critique ranked the same remedies. Each changes only Newton's path, except the symmetry contact, which closes a gap in the model |

### The 3D model
- **Material:** St Venant–Kirchhoff (Hooke's law with exact geometry); strains stay under 1%.
- **Mesh:** 27-node quadratic bricks (positive lumped masses, unlike the 20-node kind) on an O-grid cross-section, about 12 elements per slice; about 0.2 mm long near contacts and 1–2 mm elsewhere, graded smoothly. Generated by our own code. The supports are exact rigid shapes, not meshed, except the agraffe's head, which becomes a meshed brass solid (decisions above).
- **Energy in, forces out:** the stored energy is written as a function; JAX differentiates it for the forces and stiffness.
- **Time stepping:** explicit central differences (velocity Verlet). The benchmark (2026-12-09, owner's CPU, `fem_study/runs/benchmark_stepping.py`) measured it against implicit Newmark:
  - **Explicit:** the step is about 1e-8 s, 100 million steps per second of sound, set by a 25.6 MHz mode inside the cross-section's core, the same along the whole wire. So local time stepping would save only about 5%, and a bigger core only moves the limit into the ring. The one cross-section lever left is fewer, larger elements, to be judged by the convergence tests in the modes step.
  - **Implicit** steps 130 times longer but needs about 2,200 conjugate-gradient iterations per step with a diagonal preconditioner: about 30 times slower overall. Only a much better preconditioner (multigrid) could change that.
  - **Implicit with a stored banded factor** (2026-12-10, `fem_study/runs/benchmark_banded_implicit.py`, the full straight wire plucked, 64-bit): the static solver's banded Cholesky replaces conjugate gradients. Factorising 4M/Δt² + K takes 9 s; each solve with the factor 0.21 s; reusing one factor across steps (modified Newton) takes 3–4 solves per 1.3 µs step, 1.0 s per step in all: **about 9 days per second of sound**, against 58 for explicit in 64-bit, the precision the strung state needs. Not yet counted: refactorising when contact or friction changes, and the speed-ups still open (a better first guess, a looser tolerance, a 32-bit factor with 64-bit residuals).
  - **Mixed precision:** the state is kept as displacements in 64-bit and the forces are worked out in 32-bit, which halves the cost and tracks the all-64-bit run to a few parts per million. Pure 32-bit fails: absolute positions round away the motion of a step.
  - **Mixed precision fails from the strung state as built:** stringing found that once the displacements are millimetres (the far end moves about 4 mm), rounding them to 32-bit adds strain noise of about 1e-6. That acts as a small random force, and fast vibrations that are barely damped soak it up and grow like a random walk. Before the plucks, displacements will be measured from the strung state, so the 32-bit arithmetic only sees the micrometre-sized pluck motion.
  - **Cost:** about 30 days per second of sound on the owner's CPU in mixed precision (58 in 64-bit).
- **Stringing** (`fem_study/stringing/`, `fem_study/runs/string_middle_c.py`):
  - **Supports** are exact rigid shapes: the agraffe's hole with rounded edges, the bridge top as a bar with rounded front and back edges, two upright bridge pins. They're placed so the strung path bends 2° at the agraffe (placeholder), 8° sideways at each bridge pin (side bearing) and 1° down leaving the bridge (downbearing), with the speaking length level at 0.657 m. The back lengths are 50 mm and 120 mm (placeholders).
  - **Contact** is a frictionless penalty energy, ½·k·A·d² for a surface node of area share A sunk d into a support, with k = E/r. JAX differentiates it like the steel's energy. Friction comes later, if the modes or plucks show it matters.
  - **Settling**, as first built, is dynamic relaxation: the real explicit stepper with a drag on every node, which critically damps the slowest motion settling needs, the speaking length's sideways fundamental (c = 2·2π·262 Hz). It keeps the real masses, and the drag comes from the physics, not a setting. Every mode then decays at least e-fold per 70,000 steps, so settling takes hours on the owner's CPU. Two cheaper versions failed:
    - Kinetic damping (zeroing every velocity at each kinetic-energy peak) stalled at 0.2 N: the wire's fast inner vibrations set the peaks, so the slow sliding around the supports kept restarting from rest.
    - A drag tuned to the slowest stretching mode overdamped the sideways shapes, which then crept.

    It starts from the wire laid along the bent path, each bend rounded over 7 mm (2·√(EI/T)) and stretched to the tension the St Venant–Kirchhoff steel needs, ε = 0.4584% for 741 N. The tuning pin is the knob: after each settle, the tuning-pin end is pulled along the wire by ΔT·L/(EA), and the wire settles again until it carries 741 N within 0.2 N.
  - **What settling showed:**
    - It needs 64-bit forces (the mixed-precision finding above).
    - Pulling only the tuning pin's end struck the wire with a ±50 N stretching wave. The pull is now shared along the wire, as a slow turn would be, and after a start or a turn a heavier drag first critically damps the stretching waves (c = 2π·√(E/ρ)/L, for about 42,000 steps).
    - After 4 hours the speaking length was within 0.6 N of 741 N and the sideways imbalance near the bridge had fallen from ±11 N to about 1 N. But the run behind the bridge still carried about 2 N more than the speaking length and was closing only slowly, about 12 more hours at that rate. A frictionless support can't hold a tension difference, so the wire wasn't at rest yet.
    - That led to the static Newton solve (decisions above). The dynamic relaxation code stays as an independent check: settled and solved answers should agree.
  - **Frictionless contact in a loose hole is unphysical sideways:** with the placeholder hole (1.2 mm for a 1.006 mm wire), nothing but the hole's curvature centres the wire sideways, a spring about 40 times softer than vertically. That would detune the horizontal polarisation by about 7 cents. Real static friction (about 0.3 × the bearing load) probably holds the wire, so friction at the agraffe is needed before the modes, not later.
- **Computing:** short clips and coarse meshes on the owner's PC; long runs on a cloud GPU (JAX's GPU support needs Linux). Mixed precision makes consumer-class GPUs usable, since only the force arithmetic is 32-bit.
- **Watch for:** bending locking (checked by convergence to the stiff-string formula), and aliasing when the output is thinned to audio rate (filtered first).

### Support geometry
**From open-grand-piano, step 1.2c (PR 4).** These supersede the placeholders below wherever they overlap; sources are in [research/c4-shopping-list.md](research/c4-shopping-list.md).
- **Agraffe:**
  - The counter-bearing is 7 mm above the plate, level with the hole, so the wire turns 1.48° down onto the hole's **top**, about 19.2 N at 741 N.
  - The hole is 1.4 mm across (a design; a 1.40 mm cleaning cord is sold), countersunk at 90° to 2.0 mm on both faces, and 10.5 mm long along the string (an estimate).
  - The hole's axis is at −0.74°, halfway between the wire's two directions, so the wire bears at the hole's middle and clears both faces.
  - The speaking length starts at that bearing point.
- **Speaking length:** from the agraffe bearing point to the front bridge pin's centre line, horizontally. Along the string it's about 0.2 mm longer.
- **Wire:** 1.006 mm (RT-425).
- **Pins:**
  - Bridge pins are No. 8 (2.44 mm), 25 mm long, 4 mm above the cap and 21 mm deep. They lean 7.5° in the section.
  - In plan, bridge pins lean 20–30° sideways and 5–10° away from the bridge (Igrec p. 477).
  - The hitch pin stands 4.5 mm above the plate (an estimate).
  - The tuning pin stands 20 mm above the plate (an estimate), with the coil 5 mm up.
- **Bridge-pin estimate revisited:** with 4 mm above the cap instead of the assumed 6 mm, the pin's bending stiffness rises about (6/4)³ ≈ 3.4 times, to about 1.7e7 N/m. That's comparable to the Hertz stiffness rather than softer than it, and the first bending mode rises to roughly 100 kHz. The wood around the pin is still unestimated. Meshing the pin with its wood stands.
- **Hammer:**
  - Head 9.5 mm thick, 54 mm long and 12.7 mm wide; felt 9.5 mm thick, cut 42 mm long; crown radius 14.2 mm.
  - With soft maple at 0.60 g/cm³ and felt at 1.0 g/cm³, that gives 8.9 g. It agrees with Stulov's 8.27 g and RT-425's 8.71 g. Igrec's 7.3 g is a strike weight, not a head mass.
- **Middle C's stringing:**
  - Every string is tied to its own hitch pin by an eye in the wire's end, the Bösendorfer and Grotrian way (Igrec p. 224). This is the owner's decision; Steinway double-strings instead.
  - Middle C's three strings share no wire with each other or with a neighbour.
  - Each has the same hitch-pin contact and the same overall length.
- **Waiting for OGP milestone 3:**
  - side bearing, the fan, plan positions, the unison's spacing, and the hammer's sideways position.
- **Waiting for OGP milestone 2:**
  - the flange and centre pin.

**Earlier placeholders.** No source gives one piano's middle C hardware, so typical published values are used, labelled as such:

| Quantity | Value | Source |
|---|---|---|
| Downbearing at the bridge | about 1° (0.5–1.5° across the scale) | construction texts and technicians |
| Side bearing at the bridge pins | about 7–10° | technician sources |
| Bridge pin diameter | about 1.85–2.15 mm | pin size tables |
| Speaking length starts | about 1.5 mm inside the agraffe | technician guidance |

**The agraffe head**, measured from an owner's photo of a three-hole agraffe beside a ruler (about ±0.3 mm):

| Quantity | Value |
|---|---|
| Head width, across the holes | about 8.1 mm |
| Head height, top to collar | about 6 mm |
| Hole spacing, centre to centre | about 3.0 mm |
| Hole centres below the top | about 3.6 mm |
| Hole opening on the face | about 1.4 mm, funnelled (countersunk) to about 2 mm |
| Collar diameter | about 8.3 mm |
| Depth along the string | not seen; 5 mm placeholder |
| Bore behind the funnel; funnel on the back face | not seen |

Brass: E about 97–125 GPa, ν about 0.31–0.37, ρ about 8,500 kg/m³ (handbook ranges; the alloy isn't known).

**Open, waiting for "Pianos Inside Out":**
- **The front length's direction:** how steeply it comes down from the tuning-pin coil onto the agraffe, and how far it fans sideways (photos of grands show clear fans). Placeholders if nothing is found: 5° down and 4° sideways, giving about 65 N down and 50 N sideways on the agraffe.
- **A counterbearing:** the book describes a front duplex segment in grands, from the agraffe to a counterbearing, which may add a support between the agraffe and the tuning pin.
- **The understring felt** woven through the front lengths to mute them: a soft, lossy contact.
- **Friction** at the agraffe and the bridge pins.
- The bridge's edges, and the back lengths to the tuning and hitch pins (50 mm and 120 mm placeholders).

Each placeholder gets a sensitivity test; only values the polarisations or the sound turn out to depend on get a closer search (Conklin's papers, scale-design texts).

### Felt data
**The law.** Stulov's hereditary law, written for felt as a material (Kartofelev & Stulov, Acta Mech. 225, 3103–3113, 2014):

σ(t) = E_d [ε^p(t) − (γ/τ₀) ∫ ε^p(ξ) e^((ξ−t)/τ₀) dξ], for compression only (ε ≥ 0).

- Under fast loading it is E_d·ε^p; under slow loading E_s·ε^p, with E_s = (1−γ)·E_d.
- The kernel is printed as "γτ₀"; only γ/τ₀ makes the units work.
- It is a nonlinear relaxation term, the same mechanism as the steel's internal damping.

**Material values:**

| Source | Material | E_s (static) | γ | τ₀ | E_d (fast) | ρ |
|---|---|---|---|---|---|---|
| Kartofelev & Stulov 2014 | pads of hammer felt | 0.6 MPa, measured | 0.99, chosen | 20 µs, chosen | 60 MPa | 10³ kg/m³, measured |
| Stulov, Vienna Talk 2015 | felt pads | 0.06 MPa measured (0.05 used) | 0.99, chosen | 14 µs, chosen | 5 MPa | 10³ kg/m³ |

- The two static moduli differ tenfold, and neither paper explains why.
- p = 1.5 appears only in illustrative wave examples.
- Neither paper gives sideways behaviour (Poisson's ratio), tension behaviour, anisotropy, or the pre-stress of felt glued onto the molding.

**Whole-hammer values** (Stulov, Acta Acust. 91, 1086–1097, 2005). A fit across a set of unvoiced Abel hammers, from drop tests onto a rigid face:
- F = F₀[u^p − (ε/τ₀) ∫ …], with F₀ in N/mm^p.
- At key N = 40 (middle C) the set's fit gives:
  - p = 4.30, ε = 0.9929, τ₀ = 2.06 µs, F₀ = 15,500·e^(0.059·40) ≈ 1.64e5 N/mm^p;
  - hammer mass m₀ = 8.27 g.
- Other findings:
  - String dummies of 1, 2 and 5 mm gave the same curve as the flat face (one Renner hammer, key 16, at 1.31 m/s).
  - Humidity from 0% to 100% cut F₀ from 16.0 to 4.7 kN/mm^p, with τ₀ rising from 2.7 to 3.1 µs (one Renner hammer, key 20).
  - Voicing softens a hammer for good.
  - Hammers from different makers were similar.

**Calibration plan.**
- Fit the material law so that a meshed middle C hammer, dropped on a rigid 1 mm wire in place of the flat face of Stulov's device, behaves like his N = 40 whole hammer (the decisions of 2026-12-13 above: the target, the second check, the bracket and the stop rule).
- The whole-hammer p (about 4.3) is larger than a material p because the contact area grows as the crown flattens. The mesh supplies that growth. A column (Winkler) estimate gives n = p − 1/2 and E_d from F₀ (`hammer/winkler_instant_modulus.py`), the fit's starting point.
- The ladder: (a) a slow press of the mapped law on two meshes, against the flat face (`runs/check_slow_press.py`); (a2) the same against string dummies (`runs/check_string_dummies.py`); (b) one recorded drop at 1.3 m/s with 36 g against a 1 mm wire (`runs/felt_gate_drop.py`), the felt's gate; (c) the fit, landing that drop in the gate's bands; (d) drops at 0.69 and 1.0 m/s only if a later question needs them; (e) the values stored with their sources, a dormant test of drops against Stulov.
- Still to find: felt's sideways behaviour and tension stiffness. Wool felt in tension starts at roughly 10 MPa (Textile Research Journal, doi 10.1177/0040517520915836), far above its static compression modulus.
- Supporting data: Masoudi & McPhee (Multibody Syst. Dyn., doi 10.1007/s11044-015-9483-6) plot quasi-static loading and unloading of hammer felt (Stamm's thesis), reaching about 3e5 Pa at about 14% strain.

### Hammer and action data
**Soft (red) maple, at about 12% moisture**, the hammer wood open-grand-piano uses (USDA Wood Handbook, FPL-GTR-190, 2010, chapter 5):
- From Table 5–3a:
  - specific gravity 0.54 (oven-dry weight, volume at 12%), so a density of about 600 kg/m³;
  - bending modulus 11.3 GPa.
- E_L is about 1.1 × 11.3 = 12.4 GPa, as Table 5–1's note advises.
- Elastic ratios from Table 5–1:

| Quantity | Ratio to E_L | Value |
|---|---|---|
| E_T | 0.067 | 0.83 GPa |
| E_R | 0.140 | 1.74 GPa |
| G_LR | 0.133 | 1.65 GPa |
| G_LT | 0.074 | 0.92 GPa |
| G_RT | not given (nor for sugar maple) | still to find |

- Poisson's ratios from Table 5–2:
  - μLR 0.434, μLT 0.509, μRT 0.762, μTR 0.354, μRL 0.063, μTL 0.044;
  - the table's column order is LR, LT, RT, TR, RL, TL.
- Sugar (hard) maple, as an alternative: specific gravity 0.63, E_L about 13.9 GPa, ratios 0.065, 0.132, 0.111, 0.063, and Poisson's ratios 0.424, 0.476, 0.774, 0.349, 0.065, 0.037.
- Which way the grain runs in the shank and the molding is still to find.

**Strike velocities.** Askenfelt & Jansson (JASA 90, 2383–2393, 1991), as cited by Goebl (JASA 2001):
- the hammer's final velocity is about 1 m/s for piano and about 5 m/s for forte;
- key travel takes 160 ms and 25 ms respectively.
- Goebl's Bösendorfer measurements of melody notes were around 1.0–1.3 m/s.
- The pp and ff extremes need the 1991 paper itself.
- Askenfelt & Jansson's KTH lecture "The motions of the key and the hammer" (speech.kth.se/music/5_lectures/askenflt/motions.html) adds:
  - a forte C4 hammer reaches about 5 m/s, near the fastest they observed;
  - key velocities are 0.3–0.5 m/s at mezzo forte and seldom above 1 m/s in forte;
  - the hammer travels about five times as far as the key.
- **Velocities at p, mf and f for C4:** Sato & Samejima (Acoust. Sci. & Tech. 44(3), 2023, Fig. 5) reprint Askenfelt & Jansson 1991's Fig. 3.
  - Read by eye from that reprint, the final hammer velocities are about 1 m/s at p, about 2 m/s at mf and about 5 m/s at f.
  - The hammer's travel to the string is about 48 mm, which agrees with OGP's 47 mm blow distance.
  - pp and ff are still not covered.
- **Sato & Samejima also strike one C4 string with a whole hammer** (8.71 g, from RT-425), as we chose. They give two reasons: it's a first stage, and they want the shank's motion as it really is.
  - Their table gives a 0.126 m shank (Yamaha C7X, measured) and a wood density of 720 kg/m³.
  - It also gives the shank's modulus as 1.0e11 Pa, which can't be maple and is probably a typo.
- **A check for the meshed hammer:** the lecture reports the hammer vibrating on its flexible shank in two motions. One is a slow "backwash" at about 50 Hz, stronger with gentle touch. The other is a "ripple" at about 400 Hz, typical of vigorous touch. These come from a mezzo forte B3, measured while the hammer is still driven by the action. Our free hammer on its meshed hinge should show a shank mode near 400 Hz. The 50 Hz motion probably involves the key and the action, which we don't model.

## What a run records
- **At audio rate (48 kHz):** the forces on each support; kinetic, strain and total energy; tension (the speaking length's average and about 6 cuts, including the back lengths); a few probe points; the amplitude of each linear mode. About a gigabyte per second of sound at most. Each signal is low-pass filtered before it's thinned to audio rate.
- **Full-wire snapshots:** a few hundred, for animation and debugging, plus a rolling buffer of recent states that's saved when a watchdog fires (energy appearing from nothing, NaN, a contact force dropping to zero, a node moving implausibly far).
- **Where:** `fem-study/results/<run>/` (git-ignored), with a manifest (settings, git commit, date), the mesh and snapshots for ParaView (VTU, XDMF), the bridge force as WAV, and the traces as NumPy files. Pictures are made from these files, never by re-running.

## How results are read

### Tools
- **ParaView** on the owner's PC for 3D (snapshots, debugging); a published three.js page for quick looks on a phone.
- **The spectra overlay:** spectra from several times, zoomable, against reference stick ladders (harmonic, stiff-string, longitudinal, and sums of partials for phantoms), with A − B between runs and a window-length slider. The owner's preferred view, read the way diffraction patterns are read against a reference card.
- **Compact derived views:** energy per mode over time (best as a residual against the chosen fade, so only transferred energy shows), the polarisation ellipse's tilt and ellipticity every period, tension summaries, total energy.
- **The engine's sound analysis, [`engine/analysis/`](../engine/analysis/)** (`npm run analyze`, run from `engine/`), for spectrograms and per-note measurements, so FEM runs and the engine's renders are measured alike.

### Rules
- **Mechanical outputs are automatic; judgement is on demand.** Anything that needs pattern recognition (which peak is which partial, glide or inharmonicity curves built from peaks) is done by the owner or an agent looking at the raw spectra, not plotted automatically. A robust automatic tracker would be a project of its own.
- **Modes are identified by their shape** (projection onto the computed modes), not by frequency.
- **Every headline number is measured two independent ways,** for example inharmonicity from the eigenvalue solve and from spectral peaks, or glide predicted from the recorded tension and measured from the modes' phases. Agreement confirms it; disagreement is a finding.
- **The analysis is tested on dummy data with known answers,** including hard cases (close peaks, beating, a phantom on a partial, a partial at a node), before it's trusted on real runs.

A tour of these views with dummy data, which is a cartoon string and not predictions, was published for the owner as an artifact on 2026-12-09.

## Hypotheses to test
1. **Pitch glide and phantom partials grow as amplitude squared.**
2. **The supports decide how much the wire stretches:** if the wire slides at the agraffe and the bridge, the back lengths share the stretch and the glide is smaller; if it sticks, they don't. Readable from the back lengths' tension, and from the glide.
3. **Realistic supports split the two polarisations,** with eigen-polarisations tilted from vertical; hard plucks also precess (whirl) beyond what the split explains.
4. **The pluck-point gaps fill in** for hard plucks (energy transferred between modes), not for gentle ones.
5. **Phantoms land between the harmonic and stiff-string ladders,** and the strongest are pairs whose spatial patterns match a longitudinal mode (m − n = k) near its frequency, such as f7 + f8 near 3.9 kHz.
6. **The back lengths add faint lines** off the partial ladder.
7. **Torsion stays nearly empty**; if not, contact at the bridge pins is the likely cause.
8. **Audibility at middle C is open:** a glide of a few cents and phantoms 40–60 dB down may be at the edge of hearing. Settling that is part of the point.

## Later
- **One measuring tool for the chain:** `engine/analysis/` becomes the sound analysis the FEM study and the engine share, so the ground truth and what it's compared with are measured by the same code (named when the engine moved in, 2026-12-12). Where it lives and how the FEM study calls it are open.
- **Wound strings:** the instrument model stays a string with effective properties; a small slow 3D study of a few turns of core and winding, with contact, gives its stiffnesses, rotary inertia and losses. A whole wound string in 3D is out of reach. Whether that study uses our solver or a package (contact is where packages help most) is open.
- **The bridge and the soundboard,** moving, and the losses into them.
- **All three unison strings** under one hammer, coupled through the agraffe and the hammer.
- **Which model differences are audible** through the signal chain, compared against the 3D results.
