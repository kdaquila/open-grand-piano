import jax.numpy as jnp
from beartype import beartype
from jaxtyping import Array, Float, jaxtyped


@jaxtyped(typechecker=beartype)
def face_overlaps(
    points_m: Float[Array, "surface 3"], face_height_m: float, face_radius_m: float
) -> Float[Array, " surface"]:
    """How far each surface point has passed into the face, in metres (0 where it hasn't).

    A flat face (face_radius_m = 0) is the plane z = h: g = max(z - h, 0), as the flat
    facing of Stulov's force sensor. Otherwise the face is a rigid round wire of radius ρ
    lying along the string (x), its underside at z = h over the head's middle (y = 0), so
    its axis runs through (y, z) = (0, h + ρ): g = max(ρ - d, 0), with d the point's
    distance from that axis. The wire stands in for Stulov's steel string dummies.
    Source: Stulov, Acta Acust. 91, 1086–1097 (2005), section 5 and Fig. 5.
    """
    if face_radius_m == 0.0:
        return jnp.maximum(points_m[:, 2] - face_height_m, 0.0)
    across = points_m[:, 1]
    up = points_m[:, 2] - face_height_m - face_radius_m
    distance = jnp.sqrt(across**2 + up**2)
    return jnp.maximum(face_radius_m - distance, 0.0)
