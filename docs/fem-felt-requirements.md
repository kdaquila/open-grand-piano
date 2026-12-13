# FEM study: what the felt model must do

*Adopted 2026-12-13 ([the plan](fem-study-plan.md)'s decisions). Rows change as sources arrive; a row's status changes as the model does.*

The felt matters to the sound only through what it does to the string. This page lists what the felt model must do so that the strike runs can be trusted, and what is left open on purpose, bounded, for the sensitivity runs and listening to settle. It replaces "match Stulov within his accuracy" as the felt's only exit test: the calibration is done when every **hard bound** and **target** passes, every **trend** points the right way, and each miss is recorded with its likely bias. The rows that can be checked without a strike run become a test suite (see [The test suite](#the-test-suite) below).

**Four tiers:**
1. **Hard bounds:** the sanity envelope. Leaving it means the model is wrong, whatever it fits.
2. **Targets:** numbers to match, with a tolerance (Stulov's drops).
3. **Trends:** directions and signs that real hammers show, with no exact number.
4. **Sound-facing checks:** what the string should show in the strike runs.

**How each row was read:** *primary* (the source itself), *figure* (read by eye from a figure in the source), *secondary* (another source's citation of it), *excerpt* (a search excerpt or an abstract), *ours* (our own estimate or calculation). Rows marked "(agent)" were read by a research subagent and not rechecked by hand; the KTH lecture rows were rechecked by a second fetch. **Status** is today's model: the mapped law (n = 3.8, E_d = 1.60e13 Pa) and its wire-stiffened start (E_d × 4.8).

## 1. Hard bounds

| # | Bound | Basis | How read | Status today |
|---|---|---|---|---|
| H1 | **Slow-press stress against strain within 10× either way of measured hammer felt**, at strains up to about 15%. Measured: Stamm's hammer felt reaches about 0.31 MPa at about 14% strain, starting at about 0.4 MPa per unit strain; felt pads from hammers give a static modulus of 0.06–0.6 MPa | Masoudi & McPhee, Multibody Syst. Dyn. 37(3), 325–343 (2016), Fig. 6, from Stamm's diploma thesis (Waterloo, 2004); Kartofelev & Stulov, Forum Acusticum 2014, eq. (12) and Acta Mech. 225, 3103–3113 (2014); Stulov, Vienna Talk 2015, eq. (7). The 10× band is a design choice: the two pad values already differ tenfold | figure (agent), secondary; primary (agent); primary (agent) | **Fails by a lot.** The law's slow stress, (1 − γ)·E_d·εⁿ, is 1.3 MPa at 5% strain (about the crown's centre at 0.46 mm) for the mapped law and 6.2 MPa for the wire start, against roughly 0.02–0.1 MPa for measured felt at that strain (ours, from the slopes above): 10–300× too stiff. At 1% strain it is 0.003 MPa, about the same as felt: the curve is far too steep (n = 3.8 against pad fits of 1.5–2.5) |
| H2 | **Fast-press stress within 10× of felt pads' dynamic law**: E_d of 5–60 MPa with an exponent of 1.5–2.5 (0.003–0.7 MPa at 5% strain) | Kartofelev & Stulov 2014; Stulov 2015 (as H1). Their γ and τ₀ were chosen, not measured | primary (agent) | **Fails for the wire start.** What the strike sees is roughly 1% of the instant stress (the memory's effective stiffness, 2026-12-13): about 1.8 MPa (mapped) and 8.7 MPa (wire start) at 5% strain, 2.6× and 12× the band's top. Within 10×, the mapped law passes and the wire start fails; the felt is fitted against the wire, so the wire start is the one that counts |
| H3 | **Never stiffer than the maple behind it.** Felt's tangent stiffness stays below soft maple across the grain: E_T ≈ 0.8 GPa, E_R ≈ 1.6 GPa | USDA Wood Handbook, FPL-GTR-190 (2010), Tables 5-1 and 5-3a, red maple; the ratios times the bending modulus | primary (agent) | **Fails at the instant modulus**: 14 GPa (mapped) and 66 GPa (wire start) at 5% strain. Only felt for squeezes much faster than τ₀ = 2 µs, so the string never feels it, but the solver steps through it: a likely part of the drop's 18 s per step |
| H4 | **Density 300–1000 kg/m³**, and the meshed head within 10% of the measured hammer masses (8.27–8.71 g), so 7.4–9.6 g. The 10% is a design choice: two measured masses are a small sample, and our head's mass comes from its geometry, not a fit | Stulov's 10³ (measured on pads); a fibre fraction of 0.389 (Masoudi & McPhee, from Stamm) gives about 510 with wool fibre at 1.31 g/cm³ (the fibre density is not from a source read); a technician's 760 (forum); a replica maker's 300–380 (excerpt) | mixed, mostly weak | **Passes**, the density at the top edge: 1000 kg/m³ gives our head 8.9 g (above the measured 8.71 g, inside the 10% band). At 510 kg/m³ the head would be about 1–2 g lighter (ours, not yet computed). Worth one sensitivity run |
| H5 | **The hammer rebounds slower than it arrived**; it never gains energy | conservation; no measured restitution coefficient for a piano hammer was found | — | **Passes.** Stulov's law on a rigid face gives a rebound of 0.36 of the strike velocity at 0.69 m/s and 0.12 at 5 m/s (ours, `stulov_hammer_drop`, 36 g) |

## 2. Targets

Stulov's key 40 law (Acta Acust. 91, 1086–1097, 2005; p = 4.30, ε = 0.9929, τ₀ = 2.06 µs, F₀ = 1.64e5 N/mm^p), dropped on a rigid face with the moving mass of the 2026-12-13 decision. Tolerances: his measurement accuracy, ±6% on force and ±3% on compression; contact time is held to ±3% here, the same as compression (a design choice: it carries the same information as the force's peak and the momentum).

| # | Velocity | Mass | Contact | Peak force | Peak compression | Role |
|---|---|---|---|---|---|---|
| T-a | 0.69 m/s | 36 g | 1.67 ms | 57.3 N | 0.458 mm | the fit |
| T-b | 1.0 m/s | 36 g | 1.30 ms | 103.6 N | 0.513 mm | a check |
| T-c | 1.3 m/s | 36 g | 1.08 ms | 158.5 N | 0.554 mm | a check |
| T-d | 5.0 m/s | 36 g | 0.43 ms | 1515 N | 0.808 mm | prediction only (beyond his device's 1.5 m/s); not in the test suite |

All computed by us from his law (`stulov_hammer_drop`, 20 ns steps). The 36 g is read from his Fig. 9, not stated (plan, 2026-12-13). **Status:** not yet run on the meshed hammer (rungs b–d). The decision of 2026-12-13 runs them against a 1 mm wire.

## 3. Trends

| # | Trend | Basis | How read | Status today |
|---|---|---|---|---|
| R1 | **Hardening:** force grows faster than compression. Whole hammers: p ≈ 2.2–3.5 static, about 2 (bass) to 4 (treble) dynamic, 4.3 for Stulov's key 40 | Russell, "The piano hammer as a nonlinear spring" (web, 1997), summarising Hall & Askenfelt (JASA 83, 1988); Stulov 2005 | secondary (agent); primary | **Passes** (by construction) |
| R2 | **Harder blows: shorter contact, peak force growing faster than velocity.** On a rigid face, Stulov's law gives contact falling 3.9× and force rising as about v^1.65 from 0.69 to 5 m/s. **On a string the contact changes far less**: about ±20% around mezzo forte across p–ff at C4, since the string's own give dominates | Askenfelt & Jansson, "From touch to string vibrations", *Five Lectures on the Acoustics of the Piano* (Royal Swedish Academy of Music, 1990), text and Fig. 6; Russell & Rossing, Acustica 84, 967–975 (1998), rigid face | primary (rechecked); primary (agent) | **Passes** for the law; the string's version is a strike-run check (S1) |
| R3 | **Hysteresis:** unloading runs below loading, and the loss grows with velocity | Stulov 1995 (JASA 97, 2577–2585); the asymmetry of Russell & Rossing's force pulses | excerpt; primary (agent), qualitative | **Passes** (the memory law). No measured loss per cycle was found to set a band |
| R4 | **A wire carries about the same force as a flat face** at the same compression (ratio ≤ 1, close to 1) | Stulov 2005, section 5 and Fig. 5 (1, 2, 5 mm dummies); Russell & Rossing 1998, section 4.1: a short length of piano wire in place of their flat target made "no noticeable difference" | primary; primary (agent), qualitative | **Fails, recorded:** 0.21 at the instant modulus, 0.28–0.40 at the strike's effective stiffness. The felt is fitted to the wire, so the flat face is the known mismatch (2026-12-13) |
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

## The test suite
*Designed 2026-12-13 ([the plan](fem-study-plan.md)'s decisions); not yet built.* The rows above that need no strike run, each written as a few points rather than a rule about a whole curve or pulse.

- **Marker and budget:** `@pytest.mark.felt`, left out of the fast bin like the dormant tests; run from `fem-study/` with `uv run pytest -m felt`, within **10 minutes**, with a timer check that reports when it runs over.
- **What it tests:** the felt law of record, one named law. Until the wire fit (rung c) that is today's mapped law, so the targets start as known misses.
- **Known misses** are marked `xfail(strict=True)`, each with its row and its recorded bias as the reason: the suite stays green while listing every miss, and a miss that starts passing turns it red so its record is updated. The suite also prints a **scorecard**: each row's value, bound and margin, so candidate laws can be compared.
- **The mesh:** the graded mesh of rung (a2), (8, 2, 4, 6) with a width grading of 2, 6281 unknowns. A coarser one (8, 2, 2, 4) reads 4.9% stiff against the wire at 0.46 mm, most of the ±6% force band.
- **One shared press:** the 1 mm wire at 5 travels spaced evenly in log from 0.05 to 0.6 mm (for the stand-in), and the flat face at 0.25 and 0.46 mm (for R4); about 2 minutes, estimated from timed 3-point presses. The wire hasn't yet been pressed past 0.46 mm; the build checks it settles.
- **The stand-in for the targets:** the meshed felt's instant force against travel, read from the wire press (a smooth curve through the 5 points), with Stulov's memory applied to the whole force and the 36 g mass behind it: his whole-hammer drop (`stulov_hammer_drop`) with our curve in place of F₀·uᵖ. It holds while the felt is quasi-static (a wave crosses it in about 70 µs, ours, against a 1.1–1.7 ms contact) and while its memory factors out of the sum (the same γ and τ₀ at every point, and load spreading that doesn't depend on history). One full meshed drop checks it (dormant, below); a structurally new law (layers, pre-stress) gets its own.

| Row | Test, as points | Kind | Today |
|---|---|---|---|
| H1 | Slow stress (1 − γ)·E_d·εⁿ at 5% and 14% strain, within 10× either way of 0.05 MPa and 0.31 MPa (the middle of H1's 0.02–0.1 MPa, ours from Stamm's slopes; and Stamm's 0.31 MPa at about 14%). 14% is the one measured point; the crown's centre is at about 5% at the target squeeze | material point | xfail |
| H2 | Stress at 5% strain at the end of a ramp to 5% over 0.85 ms (half a contact), memory on, within 10× of 0.003–0.7 MPa | material point | xfail for a wire-fitted law |
| H3 | Instant tangent n·E_d·εⁿ⁻¹ at 5%, 10% and 15% strain, each below 0.8 GPa | material point | xfail |
| H4 | Density within 300–1000 kg/m³; the meshed head's mass within 7.4–9.6 g | geometry | passes |
| H5 | The stand-in's rebound speed below its arrival speed at 0.69, 1.0 and 1.3 m/s | stand-in | passes |
| T-a–T-c | The stand-in at 0.69, 1.0 and 1.3 m/s with 36 g: contact ±3%, peak force ±6%, peak compression ±3% | stand-in | xfail until the fit |
| R1 | The local exponent d ln F / d ln u between the wire's press points above 1 at every travel | press | passes |
| R2 | Across T-a to T-c: contact time falls as velocity rises, and peak force grows faster than velocity (log–log slope above 1) | stand-in | passes (expected) |
| R3 | A material point loaded and unloaded: energy lost above 0, and more for a faster ramp (a 0.43 ms cycle against 1.7 ms) | material point | passes |
| R4 | The wire's force over the flat face's at 0.25 and 0.46 mm, within 0.8–1.0. The 0.8 floor is a design choice: Stulov gives no tolerance for "about the same" | press | xfail (0.21–0.40) |

**Not in the suite:**
- T-d: prediction only, beyond Stulov's device, and the stand-in's weakest case.
- R5 and R6: later variations.
- R7: no layered felt yet.
- S1 and S2: checks on strike-run outputs.
- S3: it sets the tolerances; it isn't a test.
- S4 and S5: our own estimates, testable as unit tests of their estimate functions.

**Dormant** (`-m dormant`):
- One full meshed drop at 0.69 m/s against the wire, checking the stand-in. It passes when the two agree within half the targets' tolerances: ±1.5% on contact and compression, ±3% on force. About 2 hours as the drop stands.
- The shared press on the mesh finer across, (8, 2, 4, 10), as a convergence check.

## Bracketed, for the sensitivity runs and listening

Each of these is held inside a range rather than pinned down: the sideways moduli (tension, shear, E₀), Poisson coupling (out, per 2026-12-13), a soft skin over a stiffer core (out), the felt's density (H4), the moving mass of Stulov's device (36 g read from a figure; 18 g for his Renner hammer), and the felt's state (new and unvoiced first; humid and voiced later, R5 and R6).

## Sources still worth getting
The measured C4 numbers this page reads off figures or lacks are in papers we couldn't reach: Askenfelt & Jansson (JASA 88, 52–63, 1990; 90, 2383–2393, 1991; 93, 2181–2196, 1993), Hall & Askenfelt (JASA 83, 1988), Chaigne & Askenfelt part II (JASA 95, 1631–1640, 1994, with measured C4 hammer forces), Boutillon (JASA 83, 746–754, 1988, dynamic compression), Giordano & Winans (JASA 107, 2248–2255, 2000) and Stamm's thesis (Waterloo, 2004). Not found anywhere yet: a hammer's coefficient of restitution, a measured Poisson's ratio for felt, a felt lock-up strain and the pre-stress from pressing the felt on.
