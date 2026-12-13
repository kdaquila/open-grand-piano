import dataclasses
import functools
import time

import jax
import numpy as np

from fem_study.hammer.felt_drop import felt_drop
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.stulov_mapped_law import stulov_mapped_law
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.materials import middle_c_hammer as hammer
from fem_study.runs.drop_progress import drop_progress

# The fit's starting stiffness: the mapped law's E_d raised by the flat face's force over
# the 1 mm wire's at 0.46 mm (1 / 0.209, runs/check_string_dummies.py), so the felt
# against a wire starts about as stiff as the mapped law against the flat face.
WIRE_STIFFENING: float = 1 / 0.209

# The wire: a rigid 1 mm rod, as Stulov's thinnest dummy and middle C's 1.006 mm string.
WIRE_RADIUS_M: float = 0.5e-3

# Element counts (arc, leg, thickness, width) and the width grading, as the string-dummy
# check, where the 1 mm wire's patch was resolved; and the face's contact stiffness, Pa/m.
MESH: tuple[int, int, int, int] = (8, 2, 4, 6)
WIDTH_GRADING: float = 2.0
PENALTY_PA_PER_M: float = 1e14

# The time step, in seconds: about 1/300 of the expected 1.7 ms contact. The felt's memory
# is updated exactly over a step, so τ₀ = 2 µs needn't be resolved.
TIME_STEP_S: float = 5e-6

# Stop the run, as gone wrong, past this head travel (m) or this time (s).
MAX_TRAVEL_M: float = 1.2e-3
MAX_TIME_S: float = 5e-3


def check_wire_drop() -> None:
    """Drop the meshed hammer on a 1 mm wire at 0.69 m/s with 36 g; compare with Stulov.

    Rung (b) of the felt calibration (docs/fem-study-plan.md): Stulov's key 40 law run as a
    mass on his hereditary spring, with his device's moving mass, gives the targets: peak
    force, peak compression and contact time. The meshed hammer, with the mapped law
    stiffened for the wire (WIRE_STIFFENING), is dropped with the same mass and speed, and
    the same three are printed, with the impulse as a check on momentum.
    Run from fem-study/: uv run python -m fem_study.runs.check_wire_drop
    """
    jax.config.update("jax_enable_x64", True)
    mass, speed = hammer.STULOV_DEVICE_MASS_KG, hammer.STULOV_SET_VELOCITY_M_PER_S
    stulov = StulovHammer(
        hammer.STULOV_STIFFNESS_N_PER_MM_P,
        hammer.STULOV_EXPONENT,
        hammer.STULOV_HEREDITARY_AMPLITUDE,
        hammer.STULOV_RELAXATION_TIME_S,
        mass,
    )
    mapped = stulov_mapped_law()
    law = dataclasses.replace(
        mapped, instant_modulus_pa=mapped.instant_modulus_pa * WIRE_STIFFENING
    )
    model = middle_c_drop_model(law, mass, *MESH, WIDTH_GRADING, PENALTY_PA_PER_M, WIRE_RADIUS_M)
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    print(f"{model.masses_kg.shape[0]} unknowns; E_d {law.instant_modulus_pa:.4g} Pa", flush=True)
    start = time.perf_counter()

    progress = functools.partial(drop_progress, start, TIME_STEP_S, MAX_TRAVEL_M, MAX_TIME_S)

    runs = {
        "Stulov": stulov_hammer_drop(stulov, speed, 1e-8),
        "meshed": felt_drop(model, speed, TIME_STEP_S, crown, progress),
    }
    print("            peak N  peak mm  contact ms  impulse/(m·V)")
    for name, (times, travels, forces) in runs.items():
        touching = times[forces > 0]
        dt = times[1] - times[0]
        impulse = float(np.sum(forces) * dt) / (mass * speed)
        contact = (touching[-1] - touching[0] + dt) * 1e3
        peak, deepest = forces.max(), travels.max() * 1e3
        print(f"  {name:8} {peak:8.2f} {deepest:8.4f} {contact:11.3f} {impulse:12.3f}")


if __name__ == "__main__":
    check_wire_drop()
