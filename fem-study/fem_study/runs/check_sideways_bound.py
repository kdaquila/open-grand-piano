import time
from dataclasses import replace

import jax
import numpy as np

from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.press_curve import press_curve
from fem_study.hammer.stulov_instant_law import stulov_instant_law
from fem_study.materials import middle_c_hammer as hammer

# Two head travels, in metres: halfway in and the calibration drop's deepest squeeze.
TRAVELS_M: np.ndarray = np.array([0.2e-3, 0.46e-3])

# How much the felt's tension and shear moduli are scaled together, from the placeholders.
SCALES: tuple[float, ...] = (1.0, 5.0, 25.0, 125.0)

# The mesh, its grading across, the contact stiffness and the wire (a 1 mm string dummy),
# as in check_string_dummies.py.
MESH: tuple[int, int, int, int] = (8, 2, 4, 6)
WIDTH_GRADING: float = 2.0
PENALTY_PA_PER_M: float = 1e14
WIRE_RADIUS_M: float = 0.5e-3


def check_sideways_bound() -> None:
    """How far stiffer sideways felt closes the gap between a 1 mm wire and the flat face.

    The felt's tension and shear moduli (hammer_felt.py's placeholders, 10 and 5 MPa) carry
    load sideways, away from under a narrow wire; with Poisson's ratio 0 nothing else does.
    Scales both together and prints the wire's force over the flat face's at each travel,
    with the flat force, so it shows whether the existing knobs can reach Stulov's "about
    the same" before the flat face is re-fitted.
    Run from fem-study/: uv run python -m fem_study.runs.check_sideways_bound
    """
    jax.config.update("jax_enable_x64", True)
    mapped = stulov_instant_law()
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    print("scale   travel mm   flat N   wire N   wire/flat")
    for scale in SCALES:
        law = replace(
            mapped,
            tension_modulus_pa=mapped.tension_modulus_pa * scale,
            shear_modulus_pa=mapped.shear_modulus_pa * scale,
        )
        start = time.perf_counter()
        forces = []
        for radius in (0.0, WIRE_RADIUS_M):
            model = middle_c_drop_model(
                law, hammer.STULOV_MASS_KG, *MESH, WIDTH_GRADING, PENALTY_PA_PER_M, radius
            )
            forces.append(press_curve(model, TRAVELS_M, crown, 1e-6)[0])
        for k, travel in enumerate(TRAVELS_M):
            flat, wire = forces[0][k], forces[1][k]
            print(
                f"{scale:5.0f} {travel * 1e3:11.2f} {flat:8.1f} {wire:8.1f} {wire / flat:11.3f}",
                flush=True,
            )
        print(f"      ({time.perf_counter() - start:.0f} s)", flush=True)


if __name__ == "__main__":
    check_sideways_bound()
