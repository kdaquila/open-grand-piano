import time
from dataclasses import replace

import jax
import numpy as np

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.hammer.column_integral import column_integral
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.press_curve import press_curve
from fem_study.hammer.winkler_instant_modulus import winkler_instant_modulus
from fem_study.materials import hammer_felt as felt
from fem_study.materials import middle_c_hammer as hammer

# The head travels pressed, in metres: past Stulov's deepest squeeze at 0.69 m/s with his
# device's mass (0.46 mm) and short of 5 m/s's (about 0.6 mm).
TRAVELS_M: np.ndarray = np.geomspace(0.05e-3, 0.6e-3, 9)

# Element counts (arc, leg, thickness, width): a coarse mesh and one twice as fine.
MESHES: tuple[tuple[int, int, int, int], ...] = ((8, 2, 4, 2), (16, 3, 8, 4))

# The face's contact stiffness, in Pa/m: stiff enough that the felt barely passes into it.
PENALTY_PA_PER_M: float = 1e14


def check_slow_press() -> None:
    """Press the meshed middle C felt slowly with Stulov's law mapped onto it, and compare.

    The felt law is mapped from Stulov's key 40 hammer by the column estimate
    (hammer/winkler_instant_modulus.py): n = p - 1/2, E_d from F₀, γ = ε, τ₀ as his.
    Pressed with no memory, the felt gives its instant curve, which should follow
    Stulov's F₀·uᵖ with u in mm. Prints, for each mesh, the force, its ratio to Stulov's,
    the local exponent d ln F / d ln u (p if the estimate holds), the deepest overlap into
    the face and the time taken; then, on the coarse mesh at 0.46 mm, how much the force
    moves when the unsourced moduli (shear, tension, E₀) are scaled by 1/5 and 5.
    Run from fem-study/: uv run python -m fem_study.runs.check_slow_press
    """
    jax.config.update("jax_enable_x64", True)
    p, f0 = hammer.STULOV_EXPONENT, hammer.STULOV_STIFFNESS_N_PER_MM_P
    n = p - 0.5
    radius = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    e_d = winkler_instant_modulus(
        f0, p, radius, hammer.FELT_THICKNESS_M, hammer.HEAD_WIDTH_M, column_integral(n)
    )
    law = FeltLaw(
        instant_modulus_pa=e_d,
        exponent=n,
        hereditary_amplitude=hammer.STULOV_HEREDITARY_AMPLITUDE,
        relaxation_time_s=hammer.STULOV_RELAXATION_TIME_S,
        tension_modulus_pa=felt.TENSION_MODULUS_PA,
        shear_modulus_pa=felt.SHEAR_MODULUS_PA,
        base_modulus_pa=felt.BASE_MODULUS_PA,
    )
    print(f"mapped law: n = {n:.2f}, E_d = {e_d:.3e} Pa, gamma = {law.hereditary_amplitude}")
    stulov = f0 * (TRAVELS_M * 1e3) ** p
    for counts in MESHES:
        model = middle_c_drop_model(law, hammer.STULOV_MASS_KG, *counts, PENALTY_PA_PER_M)
        start = time.perf_counter()
        forces, overlaps = press_curve(model, TRAVELS_M, radius, 1e-6)
        took = time.perf_counter() - start
        slopes = np.gradient(np.log(forces), np.log(TRAVELS_M))
        print(f"mesh {counts}, {model.masses_kg.shape[0]} unknowns, {took:.1f} s")
        print("  travel mm   force N   / Stulov   exponent   overlap um")
        for u, f, ratio, slope, gap in zip(
            TRAVELS_M, forces, forces / stulov, slopes, overlaps, strict=True
        ):
            print(f"  {u * 1e3:9.3f} {f:9.2f} {ratio:9.3f} {slope:10.2f} {gap * 1e6:12.3f}")
    deep = np.array([0.46e-3])
    base = middle_c_drop_model(law, hammer.STULOV_MASS_KG, *MESHES[0], PENALTY_PA_PER_M)
    reference = press_curve(base, deep, radius, 1e-6)[0][0]
    print(f"sensitivity at 0.46 mm, coarse mesh (force {reference:.2f} N):")
    for name in ("shear_modulus_pa", "tension_modulus_pa", "base_modulus_pa"):
        for scale in (0.2, 5.0):
            varied = replace(law, **{name: getattr(law, name) * scale})
            model = middle_c_drop_model(varied, hammer.STULOV_MASS_KG, *MESHES[0], PENALTY_PA_PER_M)
            force = press_curve(model, deep, radius, 1e-6)[0][0]
            print(f"  {name} x{scale}: {force:.2f} N ({100 * (force / reference - 1):+.2f}%)")
    print(f"(Stulov's instant force at 0.46 mm: {f0 * 0.46**p:.2f} N)")


if __name__ == "__main__":
    check_slow_press()
