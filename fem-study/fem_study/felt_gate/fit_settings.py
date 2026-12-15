# The fit of the felt law's k, m and τ_d to Stulov's key 40 drop on the 1 mm wire (session 2
# of the rebuild; .claude/rules/fem-felt-gate.md, 2026-12-14): its target, mesh, tolerances and
# stop rule. All design choices, approved by the owner with the session's plan.

import math

from fem_study.materials import hammer_felt as felt
from fem_study.materials import middle_c_hammer as hammer

# The fit's drop: Stulov's key 40 set velocity (T-a, 0.689 m/s) with his device's 36 g.
FIT_VELOCITY_M_PER_S: float = hammer.STULOV_SET_VELOCITY_M_PER_S

# The fit's mesh: the medium mesh (1317 unknowns), about 2–3 minutes a drop. The gate's
# mesh (6281) takes over an hour; the step from one to the other is a correction on k
# from the slow presses (runs/check_press_convergence.py).
FIT_MESH: tuple[int, int, int, int] = (4, 2, 2, 4)

# The tolerances the misses are scaled by, as shares of Stulov's value: contact time,
# peak force and maximum compression. His measurement accuracy, ±6% on force and ±3% on
# compression, with contact held to ±3% (the stop rule of 2026-12-13).
FIT_TOLERANCES: tuple[float, float, float] = (0.03, 0.06, 0.03)

# The fit's variables are (log10 k, m, log10 τ_d); their finite-difference steps for the
# first Jacobian, and the largest move one Gauss–Newton step may make in each.
FIT_DIFFERENCE_STEPS: tuple[float, float, float] = (0.05, 0.1, 0.1)
FIT_LARGEST_MOVES: tuple[float, float, float] = (0.3, 0.5, 0.3)

# The admitted box (materials/hammer_felt.py) in the fit's variables: a step is clamped to it.
FIT_LOWER: tuple[float, float, float] = (
    math.log10(felt.POWER_MODULUS_RANGE_PA[0]),
    felt.POWER_EXPONENT_RANGE[0],
    math.log10(felt.DAMPER_TIME_RANGE_S[0]),
)
FIT_UPPER: tuple[float, float, float] = (
    math.log10(felt.POWER_MODULUS_RANGE_PA[1]),
    felt.POWER_EXPONENT_RANGE[1],
    math.log10(felt.DAMPER_TIME_RANGE_S[1]),
)

# The stop rule: at most this many drops at T-a; stop when an iteration (a full step, and
# if that is worse, one halved step) cuts the worst scaled miss by less than this share.
FIT_MAX_DROPS: int = 10
FIT_STALL_SHARE: float = 0.25
