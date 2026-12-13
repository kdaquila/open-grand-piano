import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
def face_normals(
    points_m: Float[Array, "surface 3"], face_height_m: float, face_radius_m: float
) -> Float[Array, "surface 3"]:
    """The unit direction the face pushes each surface point, away from the face.

    For the flat face (face_radius_m = 0) it is straight down, (0, 0, -1). For the round
    wire along x with its axis at (y, z) = (0, h + ρ) (face_overlaps.py) it points from
    the axis to the point, (0, y, z - h - ρ)/d: the felt is pushed out of the wire
    radially, and sideways as well as down where it wraps round it.
    """
    if face_radius_m == 0.0:
        return jnp.zeros_like(points_m).at[:, 2].set(-1.0)
    across = points_m[:, 1]
    up = points_m[:, 2] - face_height_m - face_radius_m
    distance = jnp.sqrt(across**2 + up**2)
    zero = jnp.zeros_like(across)
    return jnp.stack([zero, across / distance, up / distance], axis=-1)
