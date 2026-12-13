import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped


@jaxtyped(typechecker=beartype)
def face_contact_blocks(
    points_m: Float[np.ndarray, "surface 3"],
    areas_m2: Float[np.ndarray, " surface"],
    penalty_pa_per_m: float,
    face_height_m: float,
    face_radius_m: float,
) -> Float[np.ndarray, "surface 3 3"]:
    """Each surface node's 3×3 contact stiffness ∂²(½·k·A·g²)/∂x², in N/m.

    Flat face: g = z - h, so the block is k·A on z·z where the node has passed the face.
    Round wire along x (face_overlaps.py): g = ρ - d, with d the distance from the axis in
    the (y, z) plane and n the unit vector from the axis to the node, so ∂g/∂x = -n and
    ∂²g/∂x² = -(P - nnᵀ)/d, with P the projection onto (y, z). Then
        ∂²(½kAg²)/∂x² = k·A·(nnᵀ - (g/d)·(P - nnᵀ)),
    the push along n plus a small softening round the wire (g/d stays far below 1).
    Zero where the node hasn't passed the face.
    """
    weights = penalty_pa_per_m * areas_m2
    blocks = np.zeros((len(points_m), 3, 3))
    if face_radius_m == 0.0:
        touching = points_m[:, 2] > face_height_m
        blocks[:, 2, 2] = weights * touching
        return blocks
    across = points_m[:, 1]
    up = points_m[:, 2] - face_height_m - face_radius_m
    distance = np.sqrt(across**2 + up**2)
    gap = face_radius_m - distance
    touching = gap > 0
    normal = np.stack([np.zeros_like(across), across / distance, up / distance], axis=-1)
    outer = np.einsum("si,sj->sij", normal, normal)
    plane = np.zeros((3, 3))
    plane[1, 1] = plane[2, 2] = 1.0
    curl = (gap / distance)[:, None, None] * (plane - outer)
    return (weights * touching)[:, None, None] * (outer - curl)
