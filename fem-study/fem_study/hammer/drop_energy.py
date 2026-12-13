from functools import partial

import jax
import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.felt.felt_step_energy import felt_step_energy
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.mirror_overlaps import mirror_overlaps
from fem_study.hammer.surface_points import surface_points
from fem_study.hammer.types.drop_model import DropModel


@partial(jax.jit, static_argnames=("fraction", "face_height_m"))
@jaxtyped(typechecker=beartype)
def drop_energy(
    unknowns: Float[Array, " unknowns"],
    model: DropModel,
    carried_pa: Float[Array, "elements points 3 3"],
    fraction: float,
    face_height_m: float,
) -> Float[Array, ""]:
    """The felt's step potential plus the face's contact energy, in joules.

    Π = Σ_points Π_felt·V (felt/felt_step_energy.py) + Σ_surface ½·k·A·g², where g is how
    far a surface node has passed the face (face_overlaps.py). The face is rigid and
    frictionless: flat, like the facing of Stulov's force sensor, or a round wire like his
    string dummies. The same penalty on any surface point past the y = 0 symmetry plane
    stands in for the mirror half of the felt (mirror_overlaps.py).
    """
    u = drop_displacements(unknowns, model)
    felt = felt_step_energy(u, model.geometry, model.axes, carried_pa, model.law, fraction)
    points = surface_points(u, model)
    overlap = face_overlaps(points, face_height_m, model.face_radius_m)
    mirror = mirror_overlaps(points)
    squares = overlap**2 + mirror**2
    contact = 0.5 * model.penalty_pa_per_m * jnp.sum(model.contact_areas_m2 * squares)
    return felt + contact
