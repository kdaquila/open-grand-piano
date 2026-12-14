import dataclasses

import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt_gate.gate_felt_law import gate_felt_law


@jaxtyped(typechecker=beartype)
def fit_law(x: Float[np.ndarray, "3"]) -> FeltLaw:
    """The gate's felt law with the fit's variables x = (log10 k, m, log10 τ_d) put in.

    k in Pa, τ_d in s; κ, s, E₀ and b stay the gate's design values (gate_felt_law.py).
    """
    return dataclasses.replace(
        gate_felt_law(),
        power_modulus_pa=float(10 ** x[0]),
        power_exponent=float(x[1]),
        damper_time_s=float(10 ** x[2]),
    )
