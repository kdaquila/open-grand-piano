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
    downhill: bool,
) -> Float[np.ndarray, "surface 3 3"]:
    """Each surface node's 3×3 contact stiffness ∂²(½·k·A·g²)/∂x², in N/m, face and mirror.

    Flat face: g = z - h, so the block is k·A on z·z where the node has passed the face.
    Round wire along x (face_overlaps.py): g = ρ - d, with d the distance from the axis in
    the (y, z) plane and n the unit vector from the axis to the node, so ∂g/∂x = -n and
    ∂²g/∂x² = -(P - nnᵀ)/d, with P the projection onto (y, z). Then
        ∂²(½kAg²)/∂x² = k·A·(nnᵀ - (g/d)·(P - nnᵀ)),
    the push along n plus a softening round the wire. g/d stays small (about 10⁻² for a
    crown node carrying 50 N), but with k = 10¹⁴ Pa/m the softening, about 10⁵ N/m, can
    outweigh a light felt node's inertia and leave the step's stiffness indefinite.
    downhill keeps only the push, k·A·nnᵀ, which is never negative, as
    downhill_stiffnesses.py does for the felt: drop_step.py's fallback then always points
    downhill (it failed while unloading against the wire, 2026-12-13, before this). Like
    that clamp it changes only Newton's path, never the answer.
    Zero where the node hasn't passed the face. A node past the y = 0 symmetry plane adds
    k·A on y·y, its mirror half's push (mirror_overlaps.py), never negative.
    """
    weights = penalty_pa_per_m * areas_m2
    blocks = np.zeros((len(points_m), 3, 3))
    if face_radius_m == 0.0:
        touching = points_m[:, 2] > face_height_m
        blocks[:, 2, 2] = weights * touching
        blocks[:, 1, 1] = weights * (points_m[:, 1] < 0)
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
    if downhill:
        curl = np.zeros_like(curl)
    blocks = (weights * touching)[:, None, None] * (outer - curl)
    blocks[:, 1, 1] += weights * (points_m[:, 1] < 0)
    return blocks
