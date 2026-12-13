import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped

from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def drop_start_velocities(
    model: DropModel, velocity_m_per_s: float
) -> Float[np.ndarray, " unknowns"]:
    """The unknowns' velocities at first contact, in m/s: the whole hammer in free flight.

    Every unknown that moves a node in z (towards the face), the head's travel w included,
    starts at Vₕ; the sideways ones start at rest.
    """
    size = model.masses_kg.shape[0]
    z_slots = np.unique(np.asarray(model.slots)[:, 2])
    velocities = np.zeros(size)
    velocities[z_slots[z_slots < size]] = velocity_m_per_s
    return velocities
