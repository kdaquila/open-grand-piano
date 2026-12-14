import jax
import jax.numpy as jnp
import numpy as np
import pytest

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.drop_energy import drop_energy
from fem_study.hammer.drop_stiffness import drop_stiffness
from fem_study.hammer.face_contact_blocks import face_contact_blocks
from fem_study.hammer.face_force import face_force
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.surface_points import surface_points

# A law with every term on, the Poisson lever included, near the gate's fitted k and m.
LAW = FeltLaw(2e11, 3.5, 0.05, 0.005, 6e5, 0.2, 2.9e-4)
FACE_M = 14.25e-3


def pressed_state(radius_m: float) -> tuple:
    """A small felt model lifted 0.3 mm into the face, roughened a little, nothing remembered."""
    model = middle_c_drop_model(LAW, 36e-3, 2, 1, 1, 2, 2.0, 1e14, radius_m)
    size = model.masses_kg.shape[0]
    rng = np.random.default_rng(3)
    z_slots = np.unique(np.asarray(model.slots)[:, 2])
    lift = np.zeros(size)
    lift[z_slots[z_slots < size]] = 0.3e-3
    q = jnp.asarray(lift + rng.normal(0.0, 2e-5, size))
    carried = jnp.zeros((*model.geometry.point_volumes.shape, 3, 3))
    return model, q, carried


@pytest.mark.parametrize("radius_m", [0.0, 0.5e-3])
def test_drop_stiffness_is_the_energy_hessian(radius_m: float) -> None:
    """The assembled stiffness equals jax.hessian of the step potential, flat face or wire."""
    model, q, carried = pressed_state(radius_m)
    exact = jax.hessian(drop_energy)(q, model, carried, 0.5, FACE_M)
    built = drop_stiffness(q, model, carried, 0.5, FACE_M, False).toarray()
    assert face_force(q, model, FACE_M) > 1.0  # the face is really touching
    scale = float(np.max(np.abs(exact)))
    assert np.max(np.abs(built - exact)) < 1e-8 * scale


@pytest.mark.parametrize("radius_m", [0.0, 0.5e-3])
def test_face_force_is_the_contact_energy_s_upward_slope(radius_m: float) -> None:
    """The face's force is Σ ∂(½kAg²)/∂z over the touching points: what pushes it up."""
    model, q, _ = pressed_state(radius_m)
    points = surface_points(drop_displacements(q, model), model)

    def contact(at: jax.Array) -> jax.Array:
        """The face's contact energy with the surface points at `at`, in joules."""
        gaps = face_overlaps(at, FACE_M, radius_m)
        return 0.5 * model.penalty_pa_per_m * jnp.sum(model.contact_areas_m2 * gaps**2)

    upward = float(jnp.sum(jax.grad(contact)(points)[:, 2]))
    assert upward > 1.0
    assert face_force(q, model, FACE_M) == pytest.approx(upward, rel=1e-9)


@pytest.mark.parametrize("radius_m", [0.0, 0.5e-3])
def test_the_downhill_stiffness_is_never_negative(radius_m: float) -> None:
    """The downhill stiffness has no negative eigenvalue, flat face or wire.

    With the felt's negative curvature clamped and the wire's softening left out,
    drop_step.py's fallback always points downhill.

    On the wire the exact stiffness of this pressed state does have one, from the contact's
    softening round the wire (face_contact_blocks.py): what stalled a drop while unloading.
    """
    model, q, carried = pressed_state(radius_m)
    downhill = drop_stiffness(q, model, carried, 0.5, FACE_M, True).toarray()
    lowest = float(np.min(np.linalg.eigvalsh(0.5 * (downhill + downhill.T))))
    assert lowest > -1e-9 * float(np.max(np.abs(downhill)))


def test_the_wire_s_softening_alone_is_indefinite() -> None:
    """A node pressed into the wire has a negative eigenvalue; the downhill block hasn't.

    Its block is k·A·(nnᵀ - (g/d)(P - nnᵀ)), with -k·A·g/d round the wire, which the
    downhill blocks leave out.
    """
    radius, face = 0.5e-3, 0.0
    point = np.array([[0.0, 0.2e-3, face + radius + 0.2e-3]])  # inside the wire, off its top
    area = np.array([1e-7])
    exact = face_contact_blocks(point, area, 1e14, face, radius, False)[0]
    pushed = face_contact_blocks(point, area, 1e14, face, radius, True)[0]
    distance = float(np.hypot(0.2e-3, 0.2e-3))
    softening = 1e14 * 1e-7 * (radius - distance) / distance
    assert np.min(np.linalg.eigvalsh(exact)) == pytest.approx(-softening, rel=1e-9)
    assert np.min(np.linalg.eigvalsh(pushed)) >= -1e-12 * 1e7


@pytest.mark.parametrize("radius_m", [0.0, 0.5e-3])
def test_the_mirror_push_is_in_the_hessian(radius_m: float) -> None:
    """The stiffness still equals jax.hessian with surface nodes pushed across y = 0.

    And the mirror's push is felt: the energy grows by ½·k·A·g² for the crossing.
    """
    model, q, carried = pressed_state(radius_m)
    size = model.masses_kg.shape[0]
    y_slots = np.unique(np.asarray(model.slots)[:, 1])
    before = np.asarray(surface_points(drop_displacements(q, model), model))[:, 1]
    nearest = float(np.min(before[before > 1e-9]))  # the nearest free surface nodes' offset
    across = np.zeros(size)
    across[y_slots[y_slots < size]] = -(nearest + 0.1e-3)
    crossed = q + jnp.asarray(across)
    points = surface_points(drop_displacements(crossed, model), model)
    assert float(jnp.min(points[:, 1])) < -1e-6  # some surface nodes are across
    exact = jax.hessian(drop_energy)(crossed, model, carried, 0.5, FACE_M)
    built = drop_stiffness(crossed, model, carried, 0.5, FACE_M, False).toarray()
    scale = float(np.max(np.abs(exact)))
    assert np.max(np.abs(built - exact)) < 1e-8 * scale
    assert float(drop_energy(crossed, model, carried, 0.5, FACE_M)) > float(
        drop_energy(q, model, carried, 0.5, FACE_M)
    )
