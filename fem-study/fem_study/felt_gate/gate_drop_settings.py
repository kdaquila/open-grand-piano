from pathlib import Path

# The felt's gate: one meshed drop of middle C's hammer on a rigid 1 mm wire, scored
# against Stulov's key 40 law at the same speed and mass
# (docs/fem-felt-requirements.md, "The gate: one recorded drop"; plan decision of
# 2026-12-13, second revision).

# The drop's speed, in m/s: Stulov's fastest target (T-c), inside his device's 0.3–1.5 m/s.
VELOCITY_M_PER_S: float = 1.3

# The fit's starting stiffness: the mapped law's E_d raised by the flat face's force over
# the 1 mm wire's at 0.46 mm (1 / 0.209, runs/check_string_dummies.py), so the felt
# against a wire starts about as stiff as the mapped law against the flat face.
WIRE_STIFFENING: float = 1 / 0.209

# The felt law's k (Pa) and m (felt/types/felt_law.py), pinned by data: first fitted so the
# felt's free-sided slow squeeze follows the old gate law's (the mapped law × WIRE_STIFFENING,
# gate_column_law.py) over 2–15%, by runs/fit_uniaxial_squeeze.py (worst misfit 3.1%). The
# fit to Stulov's drop on the 1 mm wire replaces them (the plan, session 2 of the rebuild).
POWER_MODULUS_PA: float = 2.017e11
POWER_EXPONENT: float = 3.476

# The wire: a rigid 1 mm rod, as Stulov's thinnest dummy and middle C's 1.006 mm string.
WIRE_RADIUS_M: float = 0.5e-3

# Element counts (arc, leg, thickness, width) and the width grading, as the string-dummy
# check, where the 1 mm wire's patch was resolved (6281 unknowns); and the face's contact
# stiffness, Pa/m.
MESH: tuple[int, int, int, int] = (8, 2, 4, 6)
WIDTH_GRADING: float = 2.0
PENALTY_PA_PER_M: float = 1e14

# The time step, in seconds: about 1/200 of the expected 1 ms contact. The felt's memory
# is updated exactly over a step, so τ₀ = 2 µs needn't be resolved.
TIME_STEP_S: float = 5e-6

# The time step's high-frequency damping, generalized-α's ρ∞ (the owner's decision of
# 2026-12-13): the lightest felt nodes ring at MHz, far beyond the 5 µs step, and average
# acceleration (ρ∞ = 1) keeps them alive, flipping sign every step; 0.8 shrinks them by
# about a fifth per step while damping a 10 kHz mode at ξ ≈ 2e-5
# (stepping/generalized_alpha_weights.py). For the hammer and felt only, so far.
SPECTRAL_RADIUS: float = 0.8

# The scorecard's shown band for the integrator's loss, as a share of the arrival energy:
# small next to the felt's own loss (about three quarters of the arrival energy at a
# rebound of 0.26), so the felt, not the integrator, sets the rebound. A design choice.
MAX_INTEGRATOR_LOSS: float = 0.01

# Stulov's reference drop's time step, in seconds (hammer/stulov_hammer_drop.py).
STULOV_TIME_STEP_S: float = 2e-8

# The stop rules (the requirements page): the force past this multiple of Stulov's peak;
# more Newton updates in one step than this (a loud blow's first steps can take about 50,
# hammer/drop_step.py); the relaxed energy more than this share above the arrival energy;
# and, as backstops, head travel (m) or time (s) past these.
MAX_FORCE_OVER_STULOV: float = 3.0
MAX_NEWTON_UPDATES: int = 60
MAX_ENERGY_GAIN: float = 0.005
MAX_TRAVEL_M: float = 1.2e-3
MAX_TIME_S: float = 5e-3

# Two more stop rules, on the step's answer being physical (2026-12-13, after a medium-mesh
# drop converged into a felt node threaded through the wire): no surface node deeper than
# this into the face (m; 4% of the wire's radius, where a node carrying 50 N sits about
# 5 µm deep) or further than this across the y = 0 symmetry plane (m).
MAX_OVERLAP_M: float = 20e-6
MAX_MIRROR_CROSSING_M: float = 1e-6

# Where each run writes its record as it steps, under a name with its start time
# (git-ignored, so earlier tries stay to compare), and where the gate's record is kept
# once a run ends by letting go (committed; the felt tests read it).
FEM_STUDY_DIR: Path = Path(__file__).resolve().parents[2]
RESULTS_DIR: Path = FEM_STUDY_DIR / "results"
RECORDS_DIR: Path = FEM_STUDY_DIR / "records"
RUN_RECORD_PREFIX: str = "felt_gate_drop_"
GATE_RECORD_PATH: Path = RECORDS_DIR / "felt_gate_drop.jsonl"

# The gate's bands against Stulov's drop at the same speed and mass (the requirements
# page, the gate; anchored on S1, middle C's ±20% contact swing across p–ff), as shares
# of his value: contact time counted above CONTACT_FLOOR of the peak force, peak force,
# and maximum compression. The scorecard's "good" level is S3's ±10%.
CONTACT_FLOOR: float = 0.01
CONTACT_BAND: float = 0.20
PEAK_FORCE_BAND: float = 0.25
COMPRESSION_BAND: float = 0.20
GOOD_BAND: float = 0.10

# The bands without a centre: the rising force's exponent (whole hammers about 2 in the bass
# to 4 in the treble, dynamically: R1), and the rebound ratio, strictly below 1 (H5).
EXPONENT_BAND: tuple[float, float] = (1.5, 4.5)
REBOUND_BAND: tuple[float, float] = (0.1, 0.6)

# H4: the felt's density, in kg/m³, and the whole head's mass (maple and felt), in kg,
# within 10% of the measured 8.27–8.71 g (the requirements page, H4).
DENSITY_BAND_KG_PER_M3: tuple[float, float] = (300.0, 1000.0)
HEAD_MASS_BAND_KG: tuple[float, float] = (7.4e-3, 9.6e-3)

# The material bounds, scorecard lines only (the requirements page, H1–H3), at 5% strain:
# H1, the slow-press stress within 10× either way of measured felt's roughly 0.02–0.1 MPa
# there; H2, the stress after a strike-rate squeeze (to 5% over 0.85 ms, damper on) within
# 10× either way of felt pads' dynamic law put through the same squeeze; H3, the relaxed
# tangent modulus below soft maple across the grain, E_T ≈ 0.8 GPa.
BOUND_STRAIN: float = 0.05
SLOW_STRESS_BAND_PA: tuple[float, float] = (0.002e6, 1.0e6)
STRIKE_RAMP_S: float = 0.85e-3
MAPLE_ACROSS_MODULUS_PA: float = 0.8e9
