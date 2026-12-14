import dataclasses

import jax
import numpy as np
from beartype import beartype
from jaxtyping import jaxtyped
from scipy.optimize import least_squares

from fem_study.felt_gate.gate_column_law import gate_column_law
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.squeeze_misfit import squeeze_misfit


@jaxtyped(typechecker=beartype)
def fit_uniaxial_squeeze() -> None:
    """Fit k and m so the felt's free-sided slow squeeze follows the old gate law's, and print them.

    The target is the gate's column law until 2026-12-14 (felt_gate/gate_column_law.py)
    with the old law's base spring, σ = E_r·cⁿ + E₀·c, over 2–15% compression (the gate's
    squeezes), compared as log stress. The other settings are today's (gate_felt_law.py):
    κ, s, E₀, with b = 0. Its answers are the starting k and m in
    felt_gate/gate_drop_settings.py; session 2 re-fits them to Stulov's drop.
    """
    jax.config.update("jax_enable_x64", True)
    column = gate_column_law()
    today = gate_felt_law()
    compressions = np.linspace(0.02, 0.15, 60)
    target = column.relaxed_modulus_pa * compressions**column.exponent
    target = target + today.base_modulus_pa * compressions

    others = dataclasses.replace(today, poisson_lever=0.0)
    answer = least_squares(
        squeeze_misfit, np.array([11.4, 3.6]), args=(compressions, target, others)
    )
    worst = float(np.max(np.abs(np.expm1(squeeze_misfit(answer.x, compressions, target, others)))))
    print(f"k = {10 ** answer.x[0]:.4g} Pa, m = {answer.x[1]:.4f}, worst misfit {worst:.2%}")


if __name__ == "__main__":
    fit_uniaxial_squeeze()
