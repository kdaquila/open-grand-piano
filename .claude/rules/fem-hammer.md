---
paths:
  - "fem-study/fem_study/hammer/**"
  - "fem-study/fem_study/materials/middle_c_hammer.py"
---

# FEM study: the hammer and its hinge

The felt on the hammer is [fem-felt-law.md](fem-felt-law.md); its drop and gate, [fem-felt-gate.md](fem-felt-gate.md).

- **The hammer replaces the pluck:** felt, head and shank, starting in free flight just before contact, with a measured velocity.
- **The head and shank are meshed as orthotropic maple:** soft (red) maple at about 12% moisture, the hammer wood the reference model uses. Values below; G_RT and which way the grain runs in the shank and the molding are still to find.
- **The hinge is meshed as real parts:** the flange's two cheeks (maple, fixed where the flange is screwed to the rail), the centre pin (about 1.3 mm, steel or nickel silver) and the wool cloth bushings (the felt law, with values fitted or tested for sensitivity). The shank's hub meets them through contact with friction. Run the strike at a couple of bushing stiffnesses.
- **One string, the whole hammer, centred on it,** in milestone 1; all three unison strings follow. Read results knowing the blow is heavier and the contact longer than middle C's normal strike.
- **The first hammer is new and unvoiced, at ordinary room humidity.** Voiced (as in a concert grand, the natural second test) or humid hammers come later, as variations.
- **Its geometry comes from the reference model:** head 9.5 mm thick, 54 mm long and 12 mm wide (`HEAD_WIDTH` in `model/string_path.py`; the FEM plan's 12.7 mm predates the head's narrowing on 2026-12-12); felt 9.5 mm thick, cut 42 mm long; crown radius 14.2 mm. At 1000 kg/m³ felt the meshed felt and maple head weigh 8.41 g (`felt_gate/meshed_head_mass.py`; the model's `hammer_mass`), between Stulov's 8.27 g and RT-0425's 8.71 g.
- **Strike speeds for middle C:** about 1 m/s at p, 2 m/s at mf and 5 m/s at f; pp and ff are not yet sourced.
- **A check for the meshed hammer:** its free shank on its meshed hinge should show a mode near 400 Hz.

## Maple's constants
USDA Wood Handbook, FPL-GTR-190 (2010), chapter 5, soft (red) maple at 12%: specific gravity 0.54 (Table 5–3a; oven-dry weight, volume at 12%), so about 600 kg/m³; bending modulus 11.3 GPa; E_L ≈ 1.1 × 11.3 = 12.4 GPa, as Table 5–1's note advises. Ratios to E_L (Table 5–1): E_T 0.067 (0.83 GPa), E_R 0.140 (1.74 GPa), G_LR 0.133 (1.65 GPa), G_LT 0.074 (0.92 GPa), G_RT not given (nor for sugar maple). Poisson's ratios (Table 5–2, columns LR, LT, RT, TR, RL, TL): 0.434, 0.509, 0.762, 0.354, 0.063, 0.044. Sugar (hard) maple, the alternative: specific gravity 0.63, E_L about 13.9 GPa, ratios 0.065, 0.132, 0.111, 0.063, Poisson's ratios 0.424, 0.476, 0.774, 0.349, 0.065, 0.037.

## Why and sources
- **Free flight** (2026-12-09): the jack escapes before the strike, so free flight with a measured velocity is the real starting state, not an artificial push. Middle C has three strings under one hammer.
- **Meshed maple** (2026-12-11): the shank flexes during the 1–4 ms contact and changes how the felt meets the string; wood is much stiffer along the grain (about 10 GPa) than across it (under 1 GPa).
- **The meshed hinge** (2026-12-11, superseding "the flange itself is not meshed" of the same day): the hammer is in free flight at the strike, so the joint is its only grip. Bushing friction is tiny next to the strike (technicians set 2–5 g at 23 mm, about 0.5–1 mN·m, against several N·m from the felt force), but the cloth's give lets the hub shift under load, which may change how the hammer's momentum reaches the string. The bushing cloth is uncertain, hence the stiffness sensitivity.
- **One string, whole hammer** (2026-12-11): a real physical system and the cheaper first test; it carries about three strings' worth of hammer. It is close to the historical una corda (a modern grand's soft pedal strikes two strings) and needs no unison spacing. Sato & Samejima (Acoust. Sci. & Tech. 44(3), 2023) also strike one C4 string with a whole hammer (8.71 g, from RT-0425), as a first stage and to keep the shank's motion as it is; their table gives a 0.126 m shank (Yamaha C7X, measured) and 720 kg/m³ wood, and a shank modulus of 1.0e11 Pa, which can't be maple and is probably a typo.
- **New and unvoiced** (2026-12-11): the only state with measured middle C data (Stulov's key 40), so the calibration target needs no guessed adjustment. Humidity can soften the felt more than threefold and voicing softens it for good, so each is a separate test.
- **Mass:** an earlier 8.9 g (soft maple at 0.60 g/cm³, felt at 1.0 g/cm³) was wrong; 8.41 g is the design's own figure. Igrec's 7.3 g is a strike weight, not a head mass. At a felt density of 510 kg/m³ the head would weigh 6.07 g, below H4's band ([the requirements](../../docs/fem-felt-requirements.md)). The strike sees the head's mass, which matches the measured hammers, and the accepted law was fitted at 1000 kg/m³, so the density sensitivity run is parked (#93): only if the strikes or a listening test point at the hammer's mass.
- **Strike speeds:** Askenfelt & Jansson (JASA 90, 2383–2393, 1991), as cited by Goebl (JASA 2001): about 1 m/s for piano and 5 m/s for forte, key travel 160 and 25 ms; Goebl's Bösendorfer melody notes around 1.0–1.3 m/s. Their KTH lecture "The motions of the key and the hammer" (speech.kth.se/music/5_lectures/askenflt/motions.html): a forte C4 hammer reaches about 5 m/s, near the fastest observed; key velocities 0.3–0.5 m/s at mf, seldom above 1 m/s in forte; the hammer travels about five times as far as the key. Sato & Samejima 2023, Fig. 5, reprint Askenfelt & Jansson's Fig. 3: read by eye, about 1, 2 and 5 m/s at p, mf and f, and about 48 mm of travel to the string, agreeing with the model's 47.6 mm blow distance (Steinway's 1⅞ in).
- **The 400 Hz check:** the lecture reports a slow "backwash" at about 50 Hz (stronger with gentle touch) and a "ripple" at about 400 Hz (vigorous touch), measured on a mezzo forte B3 while the hammer is still driven by the action. The 50 Hz motion probably involves the key and action, which we don't model.
- Settled 2026-12-09 to 2026-12-14 in the FEM plan; moved here by #37 (2026-12-15).
