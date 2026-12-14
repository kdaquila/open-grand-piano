import time

import jax
import numpy as np

from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.press_curve import press_curve
from fem_study.hammer.stulov_instant_law import stulov_instant_law
from fem_study.materials import middle_c_hammer as hammer

# The head travels pressed, in metres: up to the deepest squeeze of the calibration's drop
# (0.46 mm at 0.69 m/s with 36 g). At 0.6 mm the 2 mm wire's press didn't settle.
TRAVELS_M: np.ndarray = np.geomspace(0.05e-3, 0.46e-3, 6)

# Stulov's string dummies: steel rods 1, 2 and 5 mm across, as radii in metres; 0 is his
# flat facing. Acta Acust. 91, 1086–1097 (2005), section 5.
FACES_M: tuple[float, ...] = (0.0, 0.5e-3, 1.0e-3, 2.5e-3)

# Element counts (arc, leg, thickness, width) and the width grading: packed towards the
# head's middle so a 1 mm wire's patch spans several nodes; then finer across, as a check.
MESH: tuple[int, int, int, int] = (8, 2, 4, 6)
FINER_ACROSS: tuple[int, int, int, int] = (8, 2, 4, 10)
WIDTH_GRADING: float = 2.0

# The face's contact stiffness, in Pa/m, as in check_slow_press.py.
PENALTY_PA_PER_M: float = 1e14


def check_string_dummies() -> None:
    """Press the felt slowly into a flat face and into wires of 1, 2 and 5 mm, and compare.

    Stulov found one Renner hammer (key 16, 1.31 m/s) gave about the same force against
    compression on his flat facing as on steel string dummies 1, 2 and 5 mm across: a thin
    wire sinks in more easily, a broad face reaches more of the softer outside. Our felt
    should do the same, so each wire's force is printed as a ratio to the flat face's, at
    the same head travel (the travel counted from first touch, as he measured it). The
    law is Stulov's mapped straight over, its spring at his instant modulus
    (hammer/stulov_instant_law.py), so it's the instant curve; the comparison is relative.
    Then the 1 mm wire again on a mesh finer across, to check the patch is resolved.
    Run from fem-study/: uv run python -m fem_study.runs.check_string_dummies
    """
    jax.config.update("jax_enable_x64", True)
    law = stulov_instant_law()
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    curves = {}
    for counts, radii in ((MESH, FACES_M), (FINER_ACROSS, FACES_M[:2])):
        for radius in radii:
            model = middle_c_drop_model(
                law, hammer.STULOV_MASS_KG, *counts, WIDTH_GRADING, PENALTY_PA_PER_M, radius
            )
            start = time.perf_counter()
            forces, overlaps = press_curve(model, TRAVELS_M, crown, 1e-6)
            curves[counts, radius] = forces
            took = time.perf_counter() - start
            print(f"mesh {counts}, face radius {radius * 1e3:.1f} mm, {took:.1f} s", flush=True)
            print("  travel mm   force N   / flat   overlap um")
            flat = curves[counts, 0.0]
            for u, f, ratio, gap in zip(TRAVELS_M, forces, forces / flat, overlaps, strict=True):
                print(f"  {u * 1e3:9.3f} {f:9.2f} {ratio:8.3f} {gap * 1e6:10.3f}", flush=True)


if __name__ == "__main__":
    check_string_dummies()
