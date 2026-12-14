import numpy as np
from beartype import beartype
from jaxtyping import Float, jaxtyped


@jaxtyped(typechecker=beartype)
def centred_midsides(positions: Float[np.ndarray, " nodes"]) -> Float[np.ndarray, " nodes"]:
    """A row of quadratic-element node positions, each midside node moved to its element's middle.

    positions alternates element ends and midside nodes (2·elements + 1 values); the ends
    are kept and each midside node becomes the mean of its two ends. A graded row made
    by evaluating a power law at every node puts the midside nodes off-centre, and with
    grading 2 the first element's midside node sits at its quarter point: the "quarter-point
    element" of fracture mechanics, whose mapping has a zero Jacobian at the element's
    end. There the end nodes' lumped mass comes out zero, and their strain can grow as
    1/√r. A centred midside node keeps the element's mapping straight along the row.
    Source: Barsoum, "On the use of isoparametric finite elements in linear fracture
    mechanics", Int. J. Numer. Methods Eng. 10, 25–37 (1976), for the quarter-point mapping.
    """
    centred = positions.copy()
    centred[1::2] = 0.5 * (positions[:-1:2] + positions[2::2])
    return centred
