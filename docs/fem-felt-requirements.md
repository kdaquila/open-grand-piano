# FEM study: what the felt model must do

*Adopted 2026-12-13 ([the plan](fem-study-plan.md)'s decisions). Rows change as sources arrive; a row's status changes as the model does.*

The felt matters to the sound only through what it does to the string. This page lists what the felt model must do so that the strike runs can be trusted, and what is left open on purpose, bounded, for the sensitivity runs and listening to settle. **Two roles (2026-12-13, second revision).** The felt's **gate** is narrow: it only rules out a hammer whose behaviour is grossly wrong or out of range, and it judges the hammer's predictions, not the material ([The gate](#the-gate-one-recorded-drop) below). The four tiers that follow are the **full requirements matrix**: kept as a guide for a future, more physical felt model (fibre micromechanics), and shown on the gate's scorecard, but not the gate itself. Our felt is an effective law for our hammer's geometry (plan, 2026-12-13), so as a material it is allowed to miss them; each miss stays recorded with its likely bias.

**Four tiers:**
1. **Hard bounds:** the sanity envelope for a material felt. H1–H3 are scorecard lines (our felt is effective, not material); H4 is a gate.
2. **Targets:** numbers to match, with a tolerance (Stulov's drops).
3. **Trends:** directions and signs that real hammers show, with no exact number.
4. **Sound-facing checks:** what the string should show in the strike runs.

**How each row was read:** *primary* (the source itself), *figure* (read by eye from a figure in the source), *secondary* (another source's citation of it), *excerpt* (a search excerpt or an abstract), *ours* (our own estimate or calculation). Rows marked "(agent)" were read by a research subagent and not rechecked by hand; the KTH lecture rows were rechecked by a second fetch. **Status** is today's model.

**The law** (rebuilt and admitted 2026-12-14; [the plan](fem-study-plan.md)'s decisions): one isotropic energy in the principal log strains εᵢ, W = k/(m+1)·Q^((m+1)/2) + ½E₀|ε|², with Q = Σf(εᵢ) + b·f(tr ε), f ≈ ε² in squeeze and κε² plus a small linear tail in tension (a blend convex by construction, s = 0.005). Its factor Q^((m−1)/2) stiffens the felt in every direction as it squeezes, which keeps it strongly elliptic. The damper is Kelvin–Voigt on the whole energy, S + τ_d·dS/dt, stepped by backward Euler, so damping stays proportional to stiffness; in one dimension it is the hammer law of Chabassier, Chaigne & Joly (ESAIM: M2AN 48, 2014, eqs. 4.6, 4.12), and Stulov's hereditary law in the limit τ₀ → 0. **Pinned by data:** k = 2.017e11 Pa and m = 3.476, fitted to the gate's column curve (Stulov's key 40 law mapped onto the meshed felt and stiffened × 4.8 for the wire; worst misfit 3.1% over 2–15%), and τ_d = 289 µs from the same column law's η/E_r; session 2 refits k, m and τ_d to the drop. **Free for listening** (design values, since nobody has measured hammer felt sideways): κ = 0.05, E₀ = 0.6 MPa, b = 0, inside the admitted box κ 0.03–0.3, E₀ 0.1–3 MPa, b 0–1 (k 3e10–1e12 Pa and m 2–5 admitted too). **Its admission:** over the whole box, strongly elliptic from rest and along stepped histories (each step's strain rate bounded by 4000/s), convex in Green strain, the damper's work never negative, blind to turns, derivatives matching finite differences at equal stretches, and a squeeze to 30% beside stretched sides elliptic at every corner (`tests/felt/test_felt_stability_fuzz.py`); a solved state is scanned point by point by `runs/check_felt_ellipticity.py`. The law before (2026-12-13, nonlinear Kelvin–Voigt along each principal squeeze with rate-free springs for tension, shear and E₀) lost strong ellipticity at 9.9% squeeze slowly and 4.3–4.8% at strike rate from rest; its numbers below (the mapped law n = 3.8, E_r = 1.13e11 Pa, η = 3.27e7 Pa·s; the gate's law × 4.8) are the column curve the new law is fitted to.

## 1. Hard bounds

| # | Bound | Basis | How read | Status today |
|---|---|---|---|---|
| H1 | **Slow-press stress against strain within 10× either way of measured hammer felt**, at strains up to about 15%. Measured: Stamm's hammer felt reaches about 0.31 MPa at about 14% strain, starting at about 0.4 MPa per unit strain; felt pads from hammers give a static modulus of 0.06–0.6 MPa | Masoudi & McPhee, Multibody Syst. Dyn. 37(3), 325–343 (2016), Fig. 6, from Stamm's diploma thesis (Waterloo, 2004); Kartofelev & Stulov, Forum Acusticum 2014, eq. (12) and Acta Mech. 225, 3103–3113 (2014); Stulov, Vienna Talk 2015, eq. (7). The 10× band is a design choice: the two pad values already differ tenfold | figure (agent), secondary; primary (agent); primary (agent) | **Fails by a lot.** The law's slow stress, its spring E_r·εⁿ, is 1.3 MPa at 5% strain (about the crown's centre at 0.46 mm) for the mapped law and 6.2 MPa for the wire start, against roughly 0.02–0.1 MPa for measured felt at that strain (ours, from the slopes above): 10–300× too stiff. At 1% strain it is 0.003 MPa, about the same as felt: the curve is far too steep (n = 3.8 against pad fits of 1.5–2.5) |
| H2 | **Fast-press stress within 10× of felt pads' dynamic law**: E_d of 5–60 MPa with an exponent of 1.5–2.5 (0.003–0.7 MPa at 5% strain) | Kartofelev & Stulov 2014; Stulov 2015 (as H1). Their γ and τ₀ were chosen, not measured | primary (agent) | **Fails by 100–500×.** The band is the pads' instant stress, E_d·εᵖ; ours must be compared like for like. Through the same strike-rate ramp (to 5% over 0.85 ms, damper on; E_r·εⁿ + η·n·εⁿ/T for ours, exactly) the pads' law (γ 0.99, τ₀ 20 µs) gives 0.0002–0.03 MPa, the mapped law 2.95 MPa (the same as its hereditary form) and the gate's law 14.2 MPa (the suite review, 2026-12-13, agent; it corrects a comparison of unlike stresses in an earlier version of this row). Only the pads' static modulus was measured; their γ and τ₀ were chosen, so H2 is mostly H1 divided by a chosen 1 − γ. Kartofelev & Stulov's companion texts use γ 0.96, τ₀ 10 µs and E_d 15 MPa instead (secondary, agent; not checked against eq. (20)) |
| H3 | **Never stiffer than the maple behind it.** Felt's tangent stiffness stays below soft maple across the grain: E_T ≈ 0.8 GPa, E_R ≈ 1.6 GPa | USDA Wood Handbook, FPL-GTR-190 (2010), Tables 5-1 and 5-3a, red maple; the ratios times the bending modulus | primary (agent) | **Passes at 5%, read on the relaxed tangent** n·E_r·εⁿ⁻¹ (the owner's choice, 2026-12-13): 0.47 GPa for the gate's law. The Kelvin–Voigt law has no instant modulus (the hereditary law's was 14 GPa mapped, 66 GPa for the wire start); the step tangent the solver meets grows as 1/Δt, 27.6 GPa at 5 µs, and is shown in the line's note as solver cost. **Still fails under the wire:** slow presses squeeze 11–14% there (mesh-dependent) and the relaxed tangent reaches 4–8 GPa; near 14% the law of 2026-12-13 also lost strong ellipticity (the law, above), which may be why that field doesn't converge as the mesh refines (a hypothesis, untested) |
| H4 | **Density 300–1000 kg/m³**, and the meshed head within 10% of the measured hammer masses (8.27–8.71 g), so 7.4–9.6 g. The 10% is a design choice: two measured masses are a small sample, and our head's mass comes from its geometry, not a fit | Stulov's 10³ (measured on pads); a fibre fraction of 0.389 (Masoudi & McPhee, from Stamm) gives about 510 with wool fibre at 1.31 g/cm³ (the fibre density is not from a source read); a technician's 760 (forum); a replica maker's 300–380 (excerpt) | mixed, mostly weak | **Passes**, the density at the top edge: at 1000 kg/m³ the meshed felt and the maple head weigh 8.41 g, the design's own figure (`felt_gate/meshed_head_mass.py`; `model/string_path.py`, `hammer_mass`; an earlier 8.9 g was wrong). **At 510 kg/m³ the head weighs 6.07 g, below the band's 7.4 g** (ours): a lighter felt would fail H4 unless the head's wood or size changed. Worth one sensitivity run |
| H5 | **The hammer rebounds slower than it arrived**; it never gains energy | conservation; no measured restitution coefficient for a piano hammer was found | — | **Passes.** The meshed drop on the wire (medium mesh, 2026-12-13) rebounds at 0.312 of its arrival speed. Stulov's law on a rigid face gives a rebound of 0.36 of the strike velocity at 0.69 m/s and 0.12 at 5 m/s (ours, `stulov_hammer_drop`, 36 g) |

## 2. Targets

Stulov's key 40 law (Acta Acust. 91, 1086–1097, 2005, eqs. 11–16; primary, read in full; p = 4.30, ε = 0.9929, τ₀ = 2.06 µs, F₀ = 1.64e5 N/mm^p), dropped on a rigid face with the moving mass of the 2026-12-13 decision. Tolerances: his measurement accuracy, ±6% on force and ±3% on compression; contact time is held to ±3% here, the same as compression (a design choice: it carries the same information as the force's peak and the momentum).

| # | Velocity | Mass | Contact | Peak force | Peak compression | Role |
|---|---|---|---|---|---|---|
| T-a | 0.69 m/s | 36 g | 1.67 ms | 57.3 N | 0.458 mm | the fit |
| T-b | 1.0 m/s | 36 g | 1.30 ms | 103.6 N | 0.513 mm | a check |
| T-c | 1.3 m/s | 36 g | 1.08 ms | 158.5 N | 0.554 mm | a check |
| T-d | 5.0 m/s | 36 g | 0.43 ms | 1515 N | 0.808 mm | prediction only (beyond his device's 1.5 m/s); not in the test suite |

All computed by us from his law (`stulov_hammer_drop`, 20 ns steps), with contact counted from first to last nonzero force. The 36 g is read from his Fig. 9, not stated (plan, 2026-12-13). **Status:** T-c is run on the medium mesh (1317 unknowns, 2026-12-13): every gate line in band (the gate, below); not yet on the gate's mesh. The gate uses T-c only, with wide bands ([The gate](#the-gate-one-recorded-drop)); T-a, T-b and T-d are scorecard and reference lines.

**Checked against the paper** (2026-12-13; primary, read in full from the owner's copy, which stays outside the repository): our F₀ = 15,500·e^(0.059·N) N/mm^p is Stulov 2005's own eq. (16) for the unvoiced Abel set (section 9), in the same unit, and his eqs. (11)–(15) for Vₕ, m₀, p, ε and τ₀ give at N = 40 exactly the values in `materials/middle_c_hammer.py` (0.689 m/s, 8.27 g, 4.30, 0.99292, 2.064 µs). The secondary quote of Stulov & Kartofelev 2009 (eq. 9, Q₀ = 183·e^(0.045·N)) doesn't describe this set and is set aside. His accuracies are as used above: force calibration ±6% (section 3.1), compression ±3% (section 3.2), contact time within about 21 µs (section 3.1); and section 2 finds the hammer's parameters essentially independent of velocity, which supports using the law at 1.3 m/s. The paper doesn't state his device's moving mass (his eq. (7) is written with m₀), but his law run with 36 g reproduces Fig. 9 in both peak force and compression: key 32, 57.4 N at 0.47 mm (figure: about 57 N at about 0.48 mm; 18.2 N with m₀); key 45, 56.7 N at 0.41 mm (figure: about 0.43 mm; 16.5 N with m₀); key 40, 57.1 N at 0.43 mm. With p fixed, force and compression together pin F₀ and the mass separately, so the targets rest on his measured key 40 behaviour (interpolated between keys 32 and 45), not only on the formula. The Fig. 4 Renner hammer's 18 g stays unexplained.

## 3. Trends

| # | Trend | Basis | How read | Status today |
|---|---|---|---|---|
| R1 | **Hardening:** force grows faster than compression. Whole hammers: p ≈ 1.5–2.8 static for unused hammers (2.2–3.5 for hammers taken from pianos), about 2 (bass) to 4 (treble) dynamic, 4.3 for Stulov's key 40 | Russell, "The piano hammer as a nonlinear spring" (web, 1997), summarising Hall & Askenfelt (JASA 83, 1988); Stulov 2005 | secondary (agent; the unused-hammer range rechecked by a second agent, 2026-12-13); primary | **Passes** (by construction) |
| R2 | **Harder blows: shorter contact, peak force growing faster than velocity.** On a rigid face, Stulov's law gives contact falling 3.9× and force rising as about v^1.65 from 0.69 to 5 m/s. **On a string the contact changes far less**: about ±20% around mezzo forte across p–ff at C4, since the string's own give dominates | Askenfelt & Jansson, "From touch to string vibrations", *Five Lectures on the Acoustics of the Piano* (Royal Swedish Academy of Music, 1990), text and Fig. 6; Russell & Rossing, Acustica 84, 967–975 (1998), rigid face | primary (rechecked); primary (agent) | **Passes** for the law; the string's version is a strike-run check (S1) |
| R3 | **Hysteresis:** unloading runs below loading, and the loss grows with velocity | Stulov 1995 (JASA 97, 2577–2585); the asymmetry of Russell & Rossing's force pulses | excerpt; primary (agent), qualitative | **Passes** (the damper: its loss over a squeeze grows with rate). No measured loss per cycle was found to set a band |
| R4 | **A wire carries about the same force as a flat face** at the same compression (ratio ≤ 1, close to 1) | Stulov 2005, section 5 and Fig. 5 (1, 2, 5 mm dummies); Russell & Rossing 1998, section 4.1: a short length of wire in place of their flat target made "no noticeable difference"; it was a 1 cm thick double-wound wire, in preliminary tests, so weaker support than a plain piano wire | primary; primary (agent, rechecked by a second agent), qualitative | **Fails, recorded:** 0.21 at Stulov's instant modulus, 0.28–0.40 at the strike's effective stiffness, the spring E_r (the slow press the scorecard's R4 runs). The felt is fitted to the wire, so the flat face is the known mismatch (2026-12-13) |
| R5 | **Humidity softens the hammer, reversibly:** F₀ falls about 3.4× from 0% to 100%, p stays, τ₀ rises from 2.7 to 3.1 µs | Stulov 2005, Table 2 (one Renner hammer) | primary (agent; table checked) | a later variation |
| R6 | **Needling softens it for good:** F₀ falls about 20% after settling, p from 4.0 to 3.74 | Stulov 2005, Table 3 | primary (agent) | a later variation |
| R7 | **The surface is softer than the core** | Stulov 2005; Conklin, "Piano design factors: the hammers", *Five Lectures* (1990) | primary; excerpt | **Not modelled:** a two-layer felt is out of scope (2026-12-13) |

## 4. Sound-facing checks (strike runs)

| # | Check | Basis | How read |
|---|---|---|---|
| S1 | **C4 contact on the string about 1.7–3 ms across p–ff**, about half the string's period (1.9 ms) at mezzo forte. Our whole hammer on one string carries about three strings' worth of hammer, so read it as long-leaning | Askenfelt & Jansson 1990, Fig. 6 (about 3.0 ms at 0.6 m/s, 2.5 at about 1.3, 2.0 at about 5.5, 1.65 at about 9.3) and the ±20% in the text; Hall, "The hammer and the string", *Five Lectures* | figure (agent), text rechecked; primary (rechecked) |
| S2 | **The tone brightens with velocity**, more than it changes between hammers or with voicing | Askenfelt & Jansson 1990 (Fig. 20 and text); Hall 1990, Fig. 16 | primary (agent) |
| S3 | **How accurate the felt must be: a working target of ±10% on contact time.** No published threshold for hammer changes was found. A spectral centroid's just-noticeable difference is about 4.5% to 15% for synthetic tones, against C4's ±20% contact swing over its whole dynamic range | Allen & Oxenham, JASA 135, 1371–1379 (2014); Kendall & Carterette, ASA meeting 1997, 4pPP5 (unit unconfirmed) | excerpt; an inference, ours. Our own sensitivity runs settle it |
| S4 | **The contact's width along the string doesn't matter at C4.** It spreads over 5–10 mm, which filters only far above the partials that matter | Hall 1990, "Complications"; ours: a 10 mm patch at 340 m/s costs about 1 dB at 10 kHz | primary (rechecked); ours |
| S5 | **The far-end reflection returns after the hammer has left** (below about G4); the near-end reflection, from the agraffe, returns within the contact | Conklin 1990 ("the first major reflection from the far end", G4–G6); ours: at about 80 mm from the agraffe, 0.5 ms out and back, against 3.3 ms from the bridge | primary (rechecked); ours |

## The gate: one recorded drop
*Decided 2026-12-13, second revision ([the plan](fem-study-plan.md)'s decisions); built (`fem_study/felt_gate/`, `runs/felt_gate_drop.py`). It replaces a suite of point checks built on a one-degree-of-freedom stand-in, which an independent review found doesn't represent this law at strike rate: only the squeeze carries memory, while tension, shear and E₀ are rate-free springs (`felt/step_energy_density.py`), so the stand-in was off by 1.6–3× in force.*

The gate only rules out a hammer that is grossly wrong or out of range, judged on what the hammer does, not on the material.

**One meshed drop:**
- 1.3 m/s with 36 g, against the rigid 1 mm wire.
- The 6281-unknown graded mesh, (8, 2, 4, 6) with a width grading of 2.
- 5 µs steps by generalized-α at ρ∞ = 0.8, which damps the lightest felt nodes' MHz ringing that average acceleration kept alive (decided 2026-12-13; [the plan](fem-study-plan.md)'s decisions). The medium mesh now drops in about 80 s (3 Newton updates a step); the gate mesh's time is to be measured (once estimated at 1.3 hours).
- No stand-in, no speed-up work, no coarser mesh.

**Run once, score many times:**
- The drop writes its full record to disk: time, force, compression, hammer speed and energy at every step, with the law and the mesh it ran with.
- The scoring tests read the record in seconds.
- A new drop is needed only when the law or the mesh changes.
- The dormant bin (`-m dormant`) runs the drop and writes the record. The felt set (`-m felt`) reads it.

**Stop rules:** the drop stops itself, saying what tripped, when:
- the force passes 3× Stulov's peak;
- one step takes more than 60 Newton updates (a handful is normal; a loud blow's first steps can take about 50);
- the hammer's energy (kinetic and stored) rises more than 0.5% above its arrival energy (below);
- a surface node sits more than 20 µm into the wire, or more than 1 µm past the quarter model's y = 0 symmetry plane: the step's answer isn't physical, whatever Newton says (added 2026-12-13, below);
- as backstops, the head travels past 1.2 mm or the drop runs past 5 ms.

A stopped drop writes its end line, leaves a **diagnosis bundle** beside its record (`<record>.diagnosis.npz`, the state the failing step started from, which `hammer/drop_advance.py` replays exactly; and `<record>.diagnosis.json`, the reason, step, commit and the failing step's report) and exits with an error, so a session waiting on it in the background is told. Agents diagnose from it and propose; the owner decides.

**Checkpoint and resume** (decided and built 2026-12-13; [the plan](fem-study-plan.md)'s decisions): every 20 steps the drop's whole state (`hammer/types/drop_state.py`: q, v, a, the forces ∂Π/∂q, the felt's strains, squeeze stress Sₙ and damper stress, both losses, the let-go count) is saved beside the record (`<record>.checkpoint.npz`, written to a temporary file and renamed over the last, so a kill mid-write leaves the previous one whole). `--resume <record>` carries a killed run on from there, and only under the commit it was started with, from a clean tree, with today's settings (`felt_gate/resume_refusal.py`): it cuts the record back to the checkpoint's step and appends a `resume` line (from step, commit, time), which the readers skip. A resumed drop steps bit for bit as an uninterrupted one (`tests/hammer/test_felt_drop_resume.py`). The gate accepts only records made under one clean commit, resumes included. Automatic recovery (roll back, halve the step, retry) is left out until a real failure asks for it.

**The hammer's energy** (revised 2026-12-13, with the Kelvin–Voigt law): the felt's damper stores nothing, so the hammer's energy is exact: the **total** (kinetic + contact + the felt's stored energy W; before 2026-12-14, the squeeze spring's ψ plus the rate-free springs). The record also tallies the **felt's loss**, the damper's work counted by the same trapezoid as the integrator's loss (`felt/damper_step_work.py`), so the balance closes: arrival = total + the felt's loss + the integrator's loss, up to the trapezoid's error on the spring. The stop rule and the gate's energy metric use the total. (Under the hereditary law the stored energy was ambiguous and the record carried two bounds, the relaxed and instant energies; older records still read, their relaxed energy taken as the total.)

**Live reporting:** the owner can watch the run as it goes.
- The record is appended and flushed as the drop steps, not written at the end, so a partial record is always readable. It is JSON Lines: a header (the law, the mesh, the step and its ρ∞, speed and mass, the arrival energy, Stulov's peak, the git commit), one line per step (time, travel, speed, force, kinetic and total energy, the felt's loss so far, Newton updates, wall time, the contact's deepest overlap and symmetry crossing, and the integrator's loss so far and the step's number), a `resume` line for each resume, and a last line saying how it ended. A run writes to `fem-study/results/` (git-ignored); only a drop on the gate's own mesh, from a clean commit, that ends by letting go is copied to `fem-study/records/`, the gate's committed record. `--mesh A L T W --name LABEL` runs a smaller smoke drop, never copied. The felt tests call a record stale when its law or mesh differs from today's, or when it wasn't made under one clean commit.
- A viewer reads the partial record and redraws on refresh: force against time, force against compression, energy, Newton iterations and seconds per step.
- The viewer is a local web page (decided 2026-12-13): `uv run python -m fem_study.runs.view_felt_gate`, from `fem-study/`, serves it on http://127.0.0.1:8765/ (read-only, this machine only). It polls the records every few seconds, overlays any of them (the live run, the gate's record, earlier tries kept in `results/` under their start times) against Stulov's drop at the record's speed and mass with the gate's bands shaded, and shows each run's state, wall time and a rough time left. The plots are Plotly's, loaded from its CDN (so the page needs internet), with hover readouts, zoom and legend toggles.

**The bands,** against Stulov's key 40 law at 1.3 m/s with 36 g (T-c). The anchor is S1: middle C's contact changes about ±20% across p–ff, so missing by more is gross.

| Metric | Target | Gate band |
|---|---|---|
| Contact time, counted above 1% of peak force on both sides | 0.941 ms (ours, from his law; 1.084 ms counted from zero force) | ±20% |
| Peak force | 158.4 N | ±25% |
| Maximum compression (reached after the peak force, as the memory relaxes; 0.511 mm at the peak force) | 0.554 mm | ±20% |
| Exponent p of the rising force: a straight-line fit of log force against log compression, from 10% to 90% of the peak force, up to the peak force | 3.13 (ours, from his law; 3.19 at the drop's 5 µs step) | 1.5–4.5 |
| Rebound ratio (outgoing over arrival speed) | 0.264 | 0.1–0.6, and strictly below 1 |
| Energy gain at any step, of the total energy (above) | — | at most 0.5% of the arrival energy |
| H4: density, and the meshed head's mass | — | 300–1000 kg/m³; 7.4–9.6 g |

**How p is read** (decided 2026-12-13). The fit stops at the peak force. Between the peak force (0.447 ms, 0.511 mm) and the maximum compression (0.608 ms, 0.554 mm) the force falls from 158 to 93 N while the felt is still squeezed: that is the memory relaxing, not the felt hardening. Fits run on to the maximum compression gave 2.07 (10–90%) and 1.51 (20–80%), recorded here earlier as the spread of p; stopped at the peak force they give 3.13 and 3.09, and 3.31 for 10–50% (ours, 20 ns steps), so the window hardly matters. The local slope falls smoothly from about 3.4 at 10% of the peak force to 1.9 at 90%. The 10% floor (about 16 N) skips the first contact nodes stepping onto the wire. Reading p from a slow press at strike stiffness (his law's 4.3) measures the material, not the drop, and was not chosen. The scorecard also shows the 10–50% fit and the local slopes at 10% and 90%.

**The scorecard,** printed with the gate and not gating:
- each gate metric's margin to ±10% (S3's "good" level);
- H1–H3 against their bounds;
- R4: the wire's force over the flat face's, from slow presses of both at strike stiffness (about 2 minutes);
- the step tangent, as solver cost, in H3's note;
- **the felt's loss and what the balance leaves unaccounted** (added 2026-12-13): the damper's work as a share of the arrival energy, and arrival − (total + both losses) at the end, shown against ±0.5%. On the medium mesh: 85.9% and 0.0045%;
- **the integrator's loss** (added 2026-12-13): the energy the time step removed beyond what average-acceleration Newmark's own scheme would, −ΔT − Δq·½(fₙ + fₙ₊₁) summed over the steps (`hammer/drop_integrator_loss.py`), as a share of the arrival energy, shown against 1%. It is zero at ρ∞ = 1 and, for a linear spring, the whole numerical loss; it tells the integrator's share of the falling energy from the felt's. On the medium mesh: 0.0005% with the hereditary law, 0.0006% with the Kelvin–Voigt law.

**The medium-mesh drop with the Kelvin–Voigt law** (1317 unknowns, 2026-12-13; stale for the gate, whose mesh is finer): it let go in 81 s, every gate line in band, no re-fit. Contact 0.992 ms (+5.3%), peak 159.6 N (+0.8%), maximum compression 0.516 mm (−6.9%), p 2.84, rebound 0.312 (+18.5%, from +40% with the hereditary law, whose +28% came from its own time step); deepest overlap 3.8 µm. In one mass the law matches Stulov's rebound exactly, so the +18.5% left is the mesh's, likely the rate-free sideways springs giving back what the damper never sees (ours, untested). The gate's drop (6281 unknowns) hasn't been run.

**Scoring:** `uv run pytest -m felt`, from `fem-study/`, scores the gate's record line by line (`tests/felt_gate/test_felt_gate.py`). Without a record, or with one that didn't let go or ran with another law, mesh, step, speed or mass, every line **skips** and says why (decided 2026-12-13: the agent reads the skips). `uv run python -m fem_study.runs.score_felt_gate [record] [--presses]` prints the scorecard for any record, a stale or unfinished one under a warning in capitals; `--presses` adds R4 (about two minutes).

**Known misses** in gated rows are marked `xfail(strict=True)`, with the row and its recorded bias as the reason. A miss that starts passing turns the set red, so its record is updated.

**Out of the gate:**
- R2, the velocity trend: it mostly follows from p > 1, and the strike runs test velocity (S1, S2).
- T-a, T-b and T-d.
- The trends R3 and R5–R7.
- The sound-facing checks, which are for the strike runs.

**The fit (rung c) becomes "land in the bands":**
- Start from the wire-stiffened law (E_r and η × 4.8), and adjust E_r and η over a couple of drops at most.
- A screen of new laws comes back only if the drop misses the bands.

## Bracketed, for the sensitivity runs and listening

Each of these is held inside a range rather than pinned down: the sideways behaviour (since 2026-12-14 the rebuilt law's tension softening κ, its base E₀ and its Poisson lever b, all design values within the admitted box κ 0.03–0.3, E₀ 0.1–3 MPa, b 0–1, since no measurement of hammer felt's sideways, shear or Poisson behaviour was found; before, the moduli for tension, shear and E₀), Poisson coupling (b = 0 to start; b up to 1 is admitted, a Poisson ratio up to about 1/3), a soft skin over a stiffer core (out), the felt's density (H4), the moving mass of Stulov's device (36 g read from a figure; 18 g for his Renner hammer), and the felt's state (new and unvoiced first; humid and voiced later, R5 and R6).

## Sources still worth getting
The measured C4 numbers this page reads off figures or lacks are in papers we couldn't reach: Askenfelt & Jansson (JASA 88, 52–63, 1990; 90, 2383–2393, 1991; 93, 2181–2196, 1993), Hall & Askenfelt (JASA 83, 1988), Chaigne & Askenfelt part II (JASA 95, 1631–1640, 1994, with measured C4 hammer forces), Boutillon (JASA 83, 746–754, 1988, dynamic compression), Giordano & Winans (JASA 107, 2248–2255, 2000) and Stamm's thesis (Waterloo, 2004). Not found anywhere yet: a hammer's coefficient of restitution, a measured Poisson's ratio for felt, a felt lock-up strain and the pre-stress from pressing the felt on.
