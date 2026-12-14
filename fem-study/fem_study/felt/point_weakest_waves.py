import jax
import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.felt.felt_moduli import felt_moduli
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.weakest_wave_stiffness import weakest_wave_stiffness


@jaxtyped(typechecker=beartype)
def point_weakest_waves(
    strains: Float[np.ndarray, "points 3 3"],
    carried_pa: Float[np.ndarray, "points 3 3"],
    law: FeltLaw,
    factor: float,
) -> Float[np.ndarray, " points"]:
    """The weakest wave stiffness of the felt's step potential at each point, in pascals.

    At each point's Green strain E the deformation is taken as U = √(I + 2E): the step
    potential ignores a turn of the whole (it is paired with E), so U's moduli stand for
    F's. Its tangent moduli (felt_moduli.py, all points at once) give the weakest wave
    (weakest_wave_stiffness.py); every value must be positive for the felt to be strongly
    elliptic there. carried_pa is the step's carried stress B = r·Sₙ, factor a = 1 + r.
    """
    squares, directions = np.linalg.eigh(np.eye(3) + 2 * strains)
    stretch = np.einsum("pik,pk,pjk->pij", directions, np.sqrt(squares), directions)
    moduli = jax.vmap(lambda f, b: felt_moduli(f, b, law, factor))(
        jnp.asarray(stretch), jnp.asarray(carried_pa)
    )
    values = [weakest_wave_stiffness(m)[0] for m in np.asarray(moduli)]
    return np.array(values)
