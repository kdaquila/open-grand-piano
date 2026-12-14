import math

import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt.types.felt_law import FeltLaw


@jaxtyped(typechecker=beartype)
def fit_variables(law: FeltLaw) -> Float[np.ndarray, "3"]:
    """The fit's variables (log10 k, m, log10 τ_d) of a felt law: fit_law.py's inverse."""
    return np.array(
        [math.log10(law.power_modulus_pa), law.power_exponent, math.log10(law.damper_time_s)]
    )
