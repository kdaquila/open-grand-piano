from beartype import beartype
from jaxtyping import Array, Float, jaxtyped

from fem_study.hammer.types.drop_model import DropModel


@jaxtyped(typechecker=beartype)
def surface_points(u_m: Float[Array, "nodes 3"], model: DropModel) -> Float[Array, "surface 3"]:
    """Where the felt's outer-surface nodes that can touch the face are now, in metres.

    x = X + u for each of model.contact_nodes, from their slack positions X.
    """
    nodes = model.contact_nodes
    return model.contact_points_m + u_m[nodes]
