import jax
import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.uniaxial_squeeze_stress import uniaxial_squeeze_stress


@jaxtyped(typechecker=beartype)
def squeeze_misfit(
    guess: Float[np.ndarray, "2"],
    compressions: Float[np.ndarray, " points"],
    target_pa: Float[np.ndarray, " points"],
    others: FeltLaw,
) -> Float[np.ndarray, " points"]:
    """Log of the law's slow squeeze stress over a target curve, for k = 10^guess[0], m = guess[1].

    The law is `others` with its k and m replaced, its sides free (bulging where b > 0); the
    stresses are uniaxial_squeeze_stress.py's at each compression. What
    runs/fit_uniaxial_squeeze.py drives to zero.
    """
    law = FeltLaw(
        float(10 ** guess[0]),
        float(guess[1]),
        others.tension_share,
        others.blend_width,
        others.base_modulus_pa,
        others.poisson_lever,
        others.damper_time_s,
    )
    stress = jax.vmap(lambda c: uniaxial_squeeze_stress(c, law))(jnp.asarray(compressions))
    return np.log(np.asarray(stress) / target_pa)
