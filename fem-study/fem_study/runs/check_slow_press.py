import time

import jax
import numpy as np

from fem_study.felt.felt_law_text import felt_law_text
from fem_study.felt_gate.gate_drop_settings import WIRE_STIFFENING
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.press_curve import press_curve
from fem_study.materials import middle_c_hammer as hammer

# The head travels pressed, in metres: past Stulov's deepest squeeze at 0.69 m/s with his
# device's mass (0.46 mm) and short of 5 m/s's (about 0.6 mm).
TRAVELS_M: np.ndarray = np.geomspace(0.05e-3, 0.6e-3, 9)

# Element counts (arc, leg, thickness, width): a coarse mesh and one twice as fine.
MESHES: tuple[tuple[int, int, int, int], ...] = ((8, 2, 4, 2), (16, 3, 8, 4))

# The face's contact stiffness, in Pa/m: stiff enough that the felt barely passes into it.
PENALTY_PA_PER_M: float = 1e14


def check_slow_press() -> None:
    """Press the meshed middle C felt slowly into the flat face with the gate's law, on two meshes.

    Prints, for each mesh, the force, its ratio to Stulov's relaxed curve raised by the
    gate's wire stiffening (F₀·uᵖ·(1 - ε)·WIRE_STIFFENING, u in mm: what the old column
    law was mapped from, felt_gate/gate_column_law.py), the local exponent d ln F / d ln u,
    the deepest overlap into the face and the time taken. Since the rebuild of 2026-12-14
    the law is isotropic and stiffens sideways with the squeeze, so the flat face's force
    is expected above the column estimate; session 2 of the rebuild fits to the drop
    instead. The 2026-12-13 numbers in the plan came from the old law (git history).
    Run from fem-study/: uv run python -m fem_study.runs.check_slow_press
    """
    jax.config.update("jax_enable_x64", True)
    p, f0 = hammer.STULOV_EXPONENT, hammer.STULOV_STIFFNESS_N_PER_MM_P
    radius = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    law = gate_felt_law()
    print(f"the gate's law: {felt_law_text(law)}")
    reference = f0 * (TRAVELS_M * 1e3) ** p * (1 - hammer.STULOV_HEREDITARY_AMPLITUDE)
    reference = reference * WIRE_STIFFENING
    for counts in MESHES:
        model = middle_c_drop_model(law, hammer.STULOV_MASS_KG, *counts, 1.0, PENALTY_PA_PER_M, 0.0)
        start = time.perf_counter()
        forces, overlaps = press_curve(model, TRAVELS_M, radius, 1e-6)
        took = time.perf_counter() - start
        slopes = np.gradient(np.log(forces), np.log(TRAVELS_M))
        print(f"mesh {counts}, {model.masses_kg.shape[0]} unknowns, {took:.1f} s")
        print("  travel mm   force N   / column   exponent   overlap um")
        for u, f, ratio, slope, gap in zip(
            TRAVELS_M, forces, forces / reference, slopes, overlaps, strict=True
        ):
            print(f"  {u * 1e3:9.3f} {f:9.2f} {ratio:9.3f} {slope:10.2f} {gap * 1e6:12.3f}")


if __name__ == "__main__":
    check_slow_press()
