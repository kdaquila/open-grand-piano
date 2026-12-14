import argparse
import itertools
from pathlib import Path

import jax
import jax.numpy as jnp
import numpy as np

from fem_study.felt.carried_stresses import carried_stresses
from fem_study.felt.damper_share import damper_share
from fem_study.felt.felt_law_text import felt_law_text
from fem_study.felt.felt_point_strains import felt_point_strains
from fem_study.felt.point_weakest_waves import point_weakest_waves
from fem_study.felt.step_factor import step_factor
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_drop_settings import TIME_STEP_S
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.load_drop_checkpoint import load_drop_checkpoint
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.pressed_felt import pressed_felt
from fem_study.materials import hammer_felt as felt
from fem_study.materials import middle_c_hammer as hammer


def check_felt_ellipticity() -> None:
    """Scan the felt law for loss of strong ellipticity: over the box, or point by point.

    With no options: every corner of the admitted box (materials/hammer_felt.py) on a grid
    of states in three families (a squeeze to 30% with its sides at 1 and 1 ± 1–3%; two
    squeezes with the third axis stretched to 15%; a squeeze with both sides stretched),
    slowly (nothing carried); prints the weakest wave per family and the worst state.
    --press MM: press the coarse mesh slowly into the 1 mm wire by MM, then scan every
    Gauss point. --checkpoint PATH: scan every Gauss point of a drop's saved state with the
    gate's law and step, carrying r·Sₙ as the next step would. Each prints the weakest
    point and how many are not elliptic. The per-point scan is the meshed counterpart of
    tests/felt/test_felt_stability_fuzz.py (the plan, 2026-12-14).
    Run from fem-study/: uv run python -m fem_study.runs.check_felt_ellipticity [options]
    """
    jax.config.update("jax_enable_x64", True)
    parser = argparse.ArgumentParser()
    parser.add_argument("--press", type=float, default=None)
    parser.add_argument("--checkpoint", type=Path, default=None)
    options = parser.parse_args()
    law = gate_felt_law()
    print(f"the gate's law: {felt_law_text(law)}")
    if options.press is None and options.checkpoint is None:
        corners = [
            FeltLaw(k, m, kappa, felt.BLEND_WIDTH, e0, b, law.damper_time_s)
            for k, m, kappa, e0, b in itertools.product(
                felt.POWER_MODULUS_RANGE_PA,
                felt.POWER_EXPONENT_RANGE,
                felt.TENSION_SHARE_RANGE,
                felt.BASE_MODULUS_RANGE_PA,
                felt.POISSON_LEVER_RANGE,
            )
        ]
        squeezes = np.linspace(0.7, 0.99, 7)
        families = {
            "squeeze, sides near 1": [
                [s1, s2, c]
                for c in squeezes
                for s1, s2 in itertools.product((0.97, 1.0, 1.03), (0.99, 1.0, 1.01))
            ],
            "two squeezes, third stretched": [
                [c, d, t] for c in squeezes for d in (0.7, 0.85, 0.95) for t in (1.0, 1.05, 1.15)
            ],
            "squeeze, sides stretched": [[t, t, c] for c in squeezes for t in (1.05, 1.15)],
        }
        for name, grid in families.items():
            strains = np.array([0.5 * (np.diag(np.array(g) ** 2) - np.eye(3)) for g in grid])
            worst = (np.inf, None, None)
            for corner in corners:
                waves = point_weakest_waves(strains, np.zeros_like(strains), corner, 1.0)
                i = int(np.argmin(waves))
                if waves[i] < worst[0]:
                    worst = (float(waves[i]), grid[i], corner)
            print(f"{name}: weakest {worst[0]:.4g} Pa at stretches {worst[1]}, {worst[2]}")
        return
    if options.checkpoint is not None:
        state = load_drop_checkpoint(options.checkpoint).state
        strains = np.asarray(state.strains).reshape(-1, 3, 3)
        share = damper_share(law, TIME_STEP_S)
        carried = np.asarray(carried_stresses(state.spring_pa, share)).reshape(-1, 3, 3)
        factor = step_factor(share)
        print(f"checkpoint at step {state.step}, {state.time_s * 1e3:.3f} ms")
    else:
        model = middle_c_drop_model(law, hammer.STULOV_MASS_KG, 8, 2, 4, 2, 2.0, 1e14, 0.5e-3)
        crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
        q = jnp.zeros(model.masses_kg.shape, dtype=model.masses_kg.dtype)
        for travel in np.linspace(0, options.press * 1e-3, 6)[1:]:
            q = pressed_felt(q, float(travel), model, crown, 1e-6)
        u = drop_displacements(q, model)
        strains = np.asarray(felt_point_strains(u, model.geometry)).reshape(-1, 3, 3)
        carried, factor = np.zeros_like(strains), 1.0
        print(f"coarse mesh pressed {options.press} mm into the 1 mm wire")
    waves = point_weakest_waves(strains, carried, law, factor)
    i = int(np.argmin(waves))
    principal = np.sqrt(np.linalg.eigvalsh(np.eye(3) + 2 * strains[i]))
    print(f"{waves.size} points; {int(np.sum(waves <= 0))} not elliptic")
    print(f"weakest {waves[i]:.4g} Pa at point {i}, principal stretches {np.round(principal, 4)}")
    smallest = np.sqrt(np.linalg.eigvalsh(np.eye(3) + 2 * strains)[:, 0])
    j = int(np.argmin(smallest))
    print(f"deepest squeeze {1 - smallest[j]:.1%} at point {j}, its weakest wave {waves[j]:.4g} Pa")


if __name__ == "__main__":
    check_felt_ellipticity()
