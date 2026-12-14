import jax.numpy as jnp
import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.face_force import face_force
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.pressed_felt import pressed_felt
from fem_study.hammer.surface_points import surface_points
from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def press_curve(
    model: DropModel,
    travels_m: Float[np.ndarray, " travels"],
    face_height_m: float,
    tolerance_n: float,
) -> tuple[Float[np.ndarray, " travels"], Float[np.ndarray, " travels"]]:
    """The whole hammer's slow-press force at each head travel (N), and the deepest overlap (m).

    Presses the felt slowly into the face, one travel after another (pressed_felt.py), each
    solve starting from the last one's felt. The force is 4× the quarter's (face_force.py).
    The overlap is how far the felt passes into the face's penalty spring at its deepest; it
    should be small next to the travel, or the penalty is softening the contact.
    Travels should rise, so each start is close to its answer.
    """
    q = jnp.zeros(model.masses_kg.shape, dtype=model.masses_kg.dtype)
    forces, overlaps = [], []
    for travel in travels_m:
        q = pressed_felt(q, float(travel), model, face_height_m, tolerance_n)
        force = 4 * face_force(q, model, face_height_m)
        forces.append(force)
        u = drop_displacements(q, model)
        gaps = face_overlaps(surface_points(u, model), face_height_m, model.face_radius_m)
        overlaps.append(float(jnp.max(gaps)))
    return np.array(forces), np.array(overlaps)
