# Wool hammer felt, as a material: the felt law's design values and the box of settings
# the law is admitted over (felt/types/felt_law.py; .claude/rules/fem-felt-law.md, decision of
# 2026-12-14). The owner's rule for every felt setting: the form is fixed by physics; k, m
# and τ_d are pinned by data (felt_gate/gate_drop_settings.py); what nobody has measured
# for hammer felt (its tension, base stiffness, Poisson behaviour) is free for listening
# tests, inside a box the admission tests (tests/felt/) sample whole, so any setting
# chosen by ear is stable by construction.

# Density ρ, in kg/m³: Kartofelev and Stulov, "Propagation of deformation waves in wool
# felt", Acta Mech. 225, 3103–3113 (2014), measured on hammer-felt pads.
DENSITY_KG_PER_M3: float = 1000.0

# κ, tension's share of squeeze in Q. A design value, the middle of the 0.03–0.1 the
# decision of 2026-12-14 named: no measurement of hammer felt's tension against its squeeze
# was found. Wool felt pulled slowly is stiffer than this law's tension at small strain
# (about 10 MPa initial slope, doi 10.1177/0040517520915836, Fig. 2a; one textile felt).
TENSION_SHARE: float = 0.05

# s, the log strain over which f turns from squeeze to tension. A design value, fixed with
# the fit (it shifts the squeeze curve by about 0.35·s): at 0.005 the free-sided squeeze
# follows the old column curve within 3% over 2–15% (runs/fit_uniaxial_squeeze.py), where
# 0.01 misses by 7% (the plan, 2026-12-14).
BLEND_WIDTH: float = 0.005

# E₀, the base's Young's modulus, in Pa (Poisson's ratio 0). A design value of the same
# order as the static modulus Kartofelev and Stulov (2014), eq. (20), measured on
# hammer-felt pads (0.6 MPa); not the same quantity.
BASE_MODULUS_PA: float = 0.6e6

# b, Q's volume term: 0 gives Poisson's ratio 0, the felt law's since 2026-12-13. A design
# value; no measurement of hammer felt's Poisson behaviour was found.
POISSON_LEVER: float = 0.0

# The admitted box: the listening knobs' ranges (κ; E₀ in Pa; b), and the fitted values'
# ranges the admission also covers, so a re-fit inside them needs no new admission (k in
# Pa; m). Design values (the plan, 2026-12-14): κ from the decision's 0.03 up to 0.3, so
# listening has room (below 0.03, a squeeze past 30% with a side stretched past the blend
# loses strong ellipticity: at 22% for κ = 0.01, m = 2; at 0.03 the first loss is 36%);
# E₀ from a sixth to five times the pads' 0.6 MPa; b to 1, a Poisson ratio of about
# b/(1 + 2b) = 1/3 where the power term leads (felt/squeeze_size.py); k and m round the
# first fit (2.0e11 Pa, 3.48), m below 3 included, where the stiffness at rest is
# continuous but not smooth. b is admitted to 1 because its form changed during the
# admission (b·f(tr ε), not b·(tr ε)²), which halves its Poisson ratio for the same b.
TENSION_SHARE_RANGE: tuple[float, float] = (0.03, 0.3)
BASE_MODULUS_RANGE_PA: tuple[float, float] = (0.1e6, 3e6)
POISSON_LEVER_RANGE: tuple[float, float] = (0.0, 1.0)
POWER_MODULUS_RANGE_PA: tuple[float, float] = (3e10, 1e12)
POWER_EXPONENT_RANGE: tuple[float, float] = (2.0, 5.0)

# τ_d's admitted range, in seconds, so the fit to Stulov's drop (session 2 of the rebuild,
# 2026-12-14) may move it without a new admission: about a fifth to 3.5 times the first
# value, the old column law's η/E_r (289 µs). A design range. τ_d enters the admission
# only through the history fuzz's step size (tests/felt/test_felt_stability_fuzz.py): from
# rest, the damper scales the whole step potential by a = 1 + τ_d/Δt.
DAMPER_TIME_RANGE_S: tuple[float, float] = (50e-6, 1000e-6)
