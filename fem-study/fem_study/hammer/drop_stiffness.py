import numpy as np
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped
from scipy.sparse import coo_array, csc_array

from fem_study.felt.felt_element_stiffnesses import felt_element_stiffnesses
from fem_study.hammer.downhill_stiffnesses import downhill_stiffnesses
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.face_contact_blocks import face_contact_blocks
from fem_study.hammer.surface_points import surface_points
from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def drop_stiffness(
    unknowns: Float[Array, " unknowns"],
    model: DropModel,
    carried_pa: Float[Array, "elements points 3 3"],
    fraction: float,
    face_height_m: float,
    downhill: bool,
) -> csc_array:
    """∂²Π/∂q² of the drop test's step potential, in N/m, as a sparse matrix.

    Each element's 81×81 stiffness (felt/felt_element_stiffnesses.py) is added into the
    unknowns it touches through model.slots: a node glued to the head adds into the head's
    travel w, and held components (slot = number of unknowns) drop out. Each surface node
    past the face adds its 3×3 contact block (face_contact_blocks.py). The same matrix as
    jax.hessian of drop_energy.py; downhill clamps each element's negative curvatures to zero
    first (downhill_stiffnesses.py), and keeps only the wire contact's push, without its
    softening round the wire (face_contact_blocks.py), so the whole is never negative.
    """
    u = drop_displacements(unknowns, model)
    elements = model.geometry.elements
    blocks = felt_element_stiffnesses(
        u[elements],
        model.geometry.shape_gradients,
        model.geometry.point_volumes,
        model.axes,
        carried_pa,
        model.law,
        fraction,
    )
    if downhill:
        blocks = downhill_stiffnesses(blocks)
    size = unknowns.shape[0]
    slots = np.asarray(model.slots)[np.asarray(elements)].reshape(-1, 81)
    rows = np.broadcast_to(slots[:, :, None], (len(slots), 81, 81)).ravel()
    cols = np.broadcast_to(slots[:, None, :], (len(slots), 81, 81)).ravel()
    values = np.asarray(blocks).ravel()
    points = np.asarray(surface_points(u, model))
    contact = face_contact_blocks(
        points,
        np.asarray(model.contact_areas_m2),
        model.penalty_pa_per_m,
        face_height_m,
        model.face_radius_m,
        downhill,
    )
    node_slots = np.asarray(model.slots)[np.asarray(model.contact_nodes)]
    rows = np.concatenate([rows, np.repeat(node_slots, 3, axis=1).ravel()])
    cols = np.concatenate([cols, np.tile(node_slots, (1, 3)).ravel()])
    values = np.concatenate([values, contact.ravel()])
    kept = (rows < size) & (cols < size)
    return csc_array(coo_array((values[kept], (rows[kept], cols[kept])), shape=(size, size)))
