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
