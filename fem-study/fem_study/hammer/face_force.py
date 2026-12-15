import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.face_normals import face_normals
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.surface_points import surface_points
from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def face_force(
    unknowns: Float[Array, " unknowns"], model: DropModel, face_height_m: float
) -> float:
    """The force between the quarter felt and the face, in newtons (times 4 for the hammer).

    F = Σ k·A·g·(-n_z) over the surface nodes past the face by g, pushed along n
    (face_overlaps.py, face_normals.py): the upward part of the contact force, what a force
    sensor under the face reads.
    """
    u = drop_displacements(unknowns, model)
    points = surface_points(u, model)
    overlap = face_overlaps(points, face_height_m, model.face_radius_m)
    down = -face_normals(points, face_height_m, model.face_radius_m)[:, 2]
    return float(model.penalty_pa_per_m * jnp.sum(model.contact_areas_m2 * overlap * down))
