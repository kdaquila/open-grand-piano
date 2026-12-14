import jax
import jax.numpy as jnp
import numpy as np

from fem_study.felt.carried_stresses import carried_stresses
from fem_study.felt.damper_share import damper_share
from fem_study.felt.felt_point_strains import felt_point_strains
from fem_study.felt.felt_step_energy import felt_step_energy
from fem_study.felt.squeeze_pk2_stress import squeeze_pk2_stress
from fem_study.felt.step_energy_density import step_energy_density
from fem_study.felt.step_factor import step_factor
from fem_study.felt.stretch_tensor import stretch_tensor
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.materials.hammer_felt import (
    BASE_MODULUS_PA,
    EXPONENT,
    RELAXED_MODULUS_PA,
    SHEAR_MODULUS_PA,
    TENSION_MODULUS_PA,
    VISCOSITY_PA_S,
)
from fem_study.mesh.types.wire_mesh import WireMesh
from fem_study.solid.reference_geometry import reference_geometry

LAW = FeltLaw(
    relaxed_modulus_pa=RELAXED_MODULUS_PA,
    exponent=EXPONENT,
    viscosity_pa_s=VISCOSITY_PA_S,
    tension_modulus_pa=TENSION_MODULUS_PA,
    shear_modulus_pa=SHEAR_MODULUS_PA,
    base_modulus_pa=BASE_MODULUS_PA,
)
# The law's own time, η/E_r: about 2 ms for felt pads.
TAU = VISCOSITY_PA_S / RELAXED_MODULUS_PA
SIDE_M = 10e-3


def squeeze(c: float) -> jnp.ndarray:
    """The stretch tensor of a point squeezed by c along its third axis only."""
    return jnp.diag(jnp.array([1.0, 1.0, 1.0 - c]))


def stepped_stresses(compressions: np.ndarray, time_step_s: float, law: FeltLaw) -> np.ndarray:
    """The third axis's nominal stress after each step, by the update: μ·(a·Sₙ₊₁ + b).

    S is paired with the strain E, so the force per slack area is μ times it; b = -r·Sₙ.
    """
    share = damper_share(law, time_step_s)
    instant = squeeze_pk2_stress(squeeze(float(compressions[0])), law)
    out = [float((1 - compressions[0]) * instant[2, 2])]
    for c in compressions[1:]:
        after = squeeze_pk2_stress(squeeze(float(c)), law)
        stress = step_factor(share) * after + carried_stresses(instant, share)
        instant = after
        out.append(float((1 - c) * stress[2, 2]))
    return np.array(out)


def kelvin_voigt_stresses(times_s: np.ndarray, c: np.ndarray, law: FeltLaw) -> np.ndarray:
    """The law's nominal stress μ·(E_r·s + η·ds/dt), s = cⁿ/μ, the rate by central differences.

    s is the squeeze stress paired with E per unit modulus, μ = 1 - c.
    """
    paired = np.maximum(c, 0.0) ** law.exponent / (1 - c)
    rate = np.gradient(paired, times_s)
    return (1 - c) * (law.relaxed_modulus_pa * paired + law.viscosity_pa_s * rate)


def pulse(t: np.ndarray) -> np.ndarray:
    """A smooth squeeze to 15% and back over 10 of the law's times η/E_r."""
    return 0.15 * np.sin(np.pi * np.clip(t / (10 * TAU), 0, 1)) ** 2


def test_the_stepped_stress_follows_the_law_and_converges_at_first_order() -> None:
    """Backward Euler's stress tends to the law's; halving the step halves its error."""
    errors = []
    for count in (401, 801):
        times = np.linspace(0, 10 * TAU, count)
        stepped = stepped_stresses(pulse(times), times[1] - times[0], LAW)
        fine = np.linspace(0, 10 * TAU, 64 * (count - 1) + 1)
        exact = kelvin_voigt_stresses(fine, pulse(fine), LAW)[::64]
        errors.append(np.max(np.abs(stepped - exact)) / np.max(np.abs(exact)))
    assert errors[0] < 0.02
    assert 1.8 < errors[0] / errors[1] < 2.2


def test_a_slow_squeeze_meets_the_spring_and_a_steady_one_adds_the_damper() -> None:
    """Over 10⁵·η/E_r a squeeze meets E_r·cⁿ; at a steady rate the damper adds its stress."""
    c = np.linspace(0, 0.1, 1001)
    spring = RELAXED_MODULUS_PA * 0.1**EXPONENT
    slow = stepped_stresses(c, 1e5 * TAU / 1000, LAW)[-1]
    assert abs(slow / spring - 1) < 1e-4
    duration = 2 * TAU
    steady = stepped_stresses(c, duration / 1000, LAW)[-1]
    # d(cⁿ/μ)/dt = (n·cⁿ⁻¹/μ + cⁿ/μ²)·ċ, times μ for the nominal stress.
    rate = 0.1 / duration
    damper = VISCOSITY_PA_S * (EXPONENT * 0.1 ** (EXPONENT - 1) + 0.1**EXPONENT / 0.9) * rate
    assert abs(steady / (spring + damper) - 1) < 2e-3


def test_a_squeeze_and_release_loses_energy_only_with_a_damper() -> None:
    """∮σ dc > 0 around a squeeze with η > 0, and about 0 with η = 0."""
    times = np.linspace(0, 10 * TAU, 2001)
    c = pulse(times)
    elastic = FeltLaw(RELAXED_MODULUS_PA, EXPONENT, 0.0, 0.0, 0.0, 0.0)
    lost = np.trapezoid(stepped_stresses(c, times[1] - times[0], LAW), c)
    lost_elastic = np.trapezoid(stepped_stresses(c, times[1] - times[0], elastic), c)
    stored_peak = RELAXED_MODULUS_PA * 0.15 ** (EXPONENT + 1) / (EXPONENT + 1)
    assert lost > 0.05 * stored_peak
    assert abs(lost_elastic) < 1e-5 * stored_peak


def test_the_step_potential_gives_the_stepped_stress() -> None:
    """-λ·∂Π/∂E_zz at the step's end is λ·(a·Sₙ₊₁ - r·Sₙ) from the update, plus E₀·c."""
    dt = 0.3 * TAU
    share = damper_share(LAW, dt)
    before = squeeze_pk2_stress(squeeze(0.08), LAW)
    after_c = 0.1
    stretch = 1 - after_c
    after = squeeze_pk2_stress(squeeze(after_c), LAW)
    expected = stretch * ((1 + share) * after[2, 2] - share * before[2, 2])
    expected += BASE_MODULUS_PA * after_c
    carried = carried_stresses(before, share)

    def density(e_zz: jnp.ndarray) -> jnp.ndarray:
        """The step potential of a point stretched by E_zz alone."""
        strains = jnp.zeros((3, 3)).at[2, 2].set(e_zz)
        return step_energy_density(strains, jnp.eye(3), carried, LAW, step_factor(share))

    slope = jax.grad(density)(jnp.asarray(0.5 * (stretch**2 - 1)))
    assert abs(float(-stretch * slope) / float(expected) - 1) < 1e-12


def one_brick() -> WireMesh:
    """A 10 mm felt cube as one 27-node brick, node (a, b, c) at (a, b, c)·5 mm."""
    lattice = [(a, b, c) for c in range(3) for b in range(3) for a in range(3)]
    nodes = np.array(lattice, dtype=np.float64) * SIDE_M / 2
    return WireMesh(nodes_m=nodes, elements=np.arange(27)[None, :])


def squeezed_cube(compressions: np.ndarray, time_step_s: float, confined: bool) -> np.ndarray:
    """The nominal stress on the cube's top face through a squeeze history, in pascals.

    The bottom face is held up and down, and the faces at x = 0 and y = 0 are symmetry
    planes. Confined: no node moves sideways; unconfined: the other two sides are free.
    The top face is pressed down by c·side; the rest is solved by Newton's method.
    """
    mesh = one_brick()
    geometry = reference_geometry(mesh)
    lattice = np.round(mesh.nodes_m / (SIDE_M / 2)).astype(int)
    held = np.zeros((27, 3), dtype=bool)
    held[:, 0] = lattice[:, 0] == 0
    held[:, 1] = lattice[:, 1] == 0
    held[:, 2] = lattice[:, 2] != 1
    if confined:
        held[:, :2] = True
    top = lattice[:, 2] == 2
    axes = jnp.broadcast_to(jnp.eye(3), (1, 27, 3, 3))
    displacements = jnp.zeros((27, 3))
    eye = jnp.eye(3)
    strains = felt_point_strains(displacements, geometry)
    instant = squeeze_pk2_stress(stretch_tensor(eye + 2 * strains), LAW)
    share = damper_share(LAW, time_step_s)
    factor = step_factor(share)
    stresses = []
    for c in compressions[1:]:
        carried = carried_stresses(instant, share)

        def energy(u: jnp.ndarray, carried: jnp.ndarray = carried) -> jnp.ndarray:
            """The cube's step potential."""
            return felt_step_energy(u.reshape(27, 3), geometry, axes, carried, LAW, factor)

        u = displacements.at[top, 2].set(-c * SIDE_M).ravel()
        free = ~held.ravel()
        for _ in range(30):
            gradient = jax.grad(energy)(u)
            if float(jnp.max(jnp.abs(gradient[free]))) < 1e-9:
                break
            hessian = jax.hessian(energy)(u)[np.ix_(free, free)]
            u = u.at[free].add(-jnp.linalg.solve(hessian, gradient[free]))
        displacements = u.reshape(27, 3)
        strains = felt_point_strains(displacements, geometry)
        instant = squeeze_pk2_stress(stretch_tensor(eye + 2 * strains), LAW)
        top_force = -float(jnp.sum(jax.grad(energy)(u).reshape(27, 3)[top, 2]))
        stresses.append(top_force / SIDE_M**2)
    return np.array(stresses)


def test_a_felt_cube_squeezes_alike_confined_or_free() -> None:
    """With Poisson's ratio 0, confined and free cubes carry the material point's stress.

    The point's stress is the Kelvin–Voigt one plus the small-strain spring's E₀·c.
    """
    c = np.concatenate([np.linspace(0, 0.15, 8), np.full(3, 0.15), np.linspace(0.15, 0.1, 4)])
    dt = 0.5 * TAU
    confined = squeezed_cube(c, dt, confined=True)
    free = squeezed_cube(c, dt, confined=False)
    point = stepped_stresses(c, dt, LAW)[1:] + BASE_MODULUS_PA * c[1:]
    assert np.max(np.abs(confined - point)) < 1e-9 * np.max(np.abs(point))
    assert np.max(np.abs(free - point)) < 1e-9 * np.max(np.abs(point))
