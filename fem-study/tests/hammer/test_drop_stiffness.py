import jax
import jax.numpy as jnp
import numpy as np
import pytest

from fem_study.felt.types.felt_law import FeltLaw
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.drop_energy import drop_energy
from fem_study.hammer.drop_stiffness import drop_stiffness
from fem_study.hammer.face_force import face_force
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.surface_points import surface_points
from fem_study.materials import hammer_felt as felt

LAW = FeltLaw(1.6e13, 3.8, 0.99, 2e-6, felt.TENSION_MODULUS_PA, felt.SHEAR_MODULUS_PA, 6e5)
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
    carried = jnp.zeros(model.axes.shape)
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
