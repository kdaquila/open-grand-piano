import dataclasses

import jax
import jax.numpy as jnp
import numpy as np
import pytest

from fem_study.felt.carried_stresses import carried_stresses
from fem_study.felt.damper_share import damper_share
from fem_study.felt.felt_pk2_stress import felt_pk2_stress
from fem_study.felt.felt_point_strains import felt_point_strains
from fem_study.felt.felt_step_energy import felt_step_energy
from fem_study.felt.free_side_strain import free_side_strain
from fem_study.felt.step_energy_density import step_energy_density
from fem_study.felt.step_factor import step_factor
from fem_study.felt.types.felt_law import FeltLaw
from fem_study.felt.uniaxial_squeeze_stress import uniaxial_squeeze_stress
from fem_study.felt_gate.gate_column_law import gate_column_law
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.mesh.types.wire_mesh import WireMesh
from fem_study.solid.reference_geometry import reference_geometry

LAW = gate_felt_law()
# The spring stress, compiled once per law: the helpers below call it thousands of times.
PK2 = jax.jit(felt_pk2_stress, static_argnums=1)
TAU = LAW.damper_time_s
SIDE_M = 10e-3


def squeeze(c: float) -> jnp.ndarray:
    """The Green strain of a point squeezed by c along its third axis, sides held at 1."""
    return jnp.diag(jnp.array([0.0, 0.0, 0.5 * ((1 - c) ** 2 - 1)]))


def stepped_stresses(compressions: np.ndarray, time_step_s: float, law: FeltLaw) -> np.ndarray:
    """The third axis's nominal stress after each step, by the update: μ·(a·Sₙ₊₁ - B), B = r·Sₙ.

    Compression positive. With b = 0 the sides carry no stress at 1, so this is the free-sided
    squeeze as well.
    """
    share = damper_share(law, time_step_s)
    before = PK2(squeeze(float(compressions[0])), law)
    out = [-float((1 - compressions[0]) * before[2, 2])]
    for c in compressions[1:]:
        after = PK2(squeeze(float(c)), law)
        stress = step_factor(share) * after - carried_stresses(before, share)
        before = after
        out.append(-float((1 - c) * stress[2, 2]))
    return np.array(out)


def kelvin_voigt_stresses(times_s: np.ndarray, c: np.ndarray, law: FeltLaw) -> np.ndarray:
    """The law's nominal stress μ·(S + τ_d·dS/dt) on the squeeze (rate by central differences)."""
    strains = np.zeros((len(c), 3, 3))
    strains[:, 2, 2] = 0.5 * ((1 - c) ** 2 - 1)
    paired = -np.asarray(PK2(jnp.asarray(strains), law))[:, 2, 2]
    return (1 - c) * (paired + law.damper_time_s * np.gradient(paired, times_s))


def pulse(t: np.ndarray) -> np.ndarray:
    """A smooth squeeze to 15% and back over 10 of the law's damper times."""
    return 0.15 * np.sin(np.pi * np.clip(t / (10 * TAU), 0, 1)) ** 2


def test_the_stepped_stress_follows_the_law_and_converges_at_first_order() -> None:
    """Backward Euler's stress tends to the Kelvin–Voigt law's; half the step, half the error."""
    errors = []
    fine = np.linspace(0, 10 * TAU, 64 * 400 + 1)
    exact_fine = kelvin_voigt_stresses(fine, pulse(fine), LAW)
    for count, stride in ((201, 128), (401, 64)):
        times = np.linspace(0, 10 * TAU, count)
        stepped = stepped_stresses(pulse(times), times[1] - times[0], LAW)
        exact = exact_fine[::stride]
        errors.append(np.max(np.abs(stepped - exact)) / np.max(np.abs(exact)))
    assert errors[1] < 0.03
    assert 1.7 < errors[0] / errors[1] < 2.3


def test_a_slow_squeeze_meets_the_spring_and_the_column_curve() -> None:
    """Over 10⁵ damper times a squeeze meets the spring alone, within 3.1% of the old column law.

    The old gate law's slow curve E_r·cⁿ + E₀·c is what k and m were fitted to
    (runs/fit_uniaxial_squeeze.py), over 2–15%.
    """
    c = np.linspace(0, 0.1, 201)
    slow = stepped_stresses(c, 1e5 * TAU / 200, LAW)[-1]
    spring = float(uniaxial_squeeze_stress(jnp.asarray(0.1), LAW))
    assert slow == pytest.approx(spring, rel=1e-4)
    column = gate_column_law()
    for x in (0.02, 0.05, 0.1, 0.15):
        old = column.relaxed_modulus_pa * x**column.exponent + LAW.base_modulus_pa * x
        assert float(uniaxial_squeeze_stress(jnp.asarray(x), LAW)) == pytest.approx(old, rel=0.032)


def test_a_squeeze_and_release_loses_energy_only_with_a_damper() -> None:
    """∮σ dc > 0 around a squeeze with τ_d > 0, and about 0 with τ_d = 0."""
    times = np.linspace(0, 10 * TAU, 801)
    c = pulse(times)
    elastic = dataclasses.replace(LAW, damper_time_s=0.0)
    lost = np.trapezoid(stepped_stresses(c, times[1] - times[0], LAW), c)
    lost_elastic = np.trapezoid(stepped_stresses(c, times[1] - times[0], elastic), c)
    peak = np.trapezoid(stepped_stresses(c[:401], times[1] - times[0], elastic), c[:401])
    assert lost > 0.05 * peak
    assert abs(lost_elastic) < 1e-4 * peak


def test_the_step_potential_gives_the_stepped_stress() -> None:
    """-μ·∂Π/∂E_zz at the step's end is μ·(a·Sₙ₊₁ - r·Sₙ) from the update, compression positive."""
    dt = 0.3 * TAU
    share = damper_share(LAW, dt)
    before = felt_pk2_stress(squeeze(0.08), LAW)
    stretch = 0.9
    after = felt_pk2_stress(squeeze(0.1), LAW)
    expected = -stretch * ((1 + share) * after[2, 2] - share * before[2, 2])
    carried = carried_stresses(before, share)

    def density(e_zz: jax.Array) -> jax.Array:
        """The step potential of a point stretched by E_zz alone."""
        strains = jnp.zeros((3, 3)).at[2, 2].set(e_zz)
        return step_energy_density(strains, carried, LAW, step_factor(share))

    slope = jax.grad(density)(jnp.asarray(0.5 * (stretch**2 - 1)))
    assert float(-stretch * slope) == pytest.approx(float(expected), rel=1e-12)


def test_the_poisson_lever_bulges_the_sides_only_when_on() -> None:
    """Free sides stay put with b = 0 and move out with b > 0, more with more b.

    Where the power term outweighs the base, the small-strain ratio is about b/(1 + 2b);
    the base (Poisson's ratio 0) and the tension's softer measure move it.
    """
    sides = []
    for b in (0.0, 0.5, 1.0):
        law = dataclasses.replace(LAW, poisson_lever=b)
        sides.append(float(free_side_strain(jnp.log(jnp.asarray(0.9)), law)))
    assert sides[0] == 0.0
    assert 0 < sides[1] < sides[2]
    ratio = sides[1] / -np.log(0.9)
    assert 0.05 < ratio < 0.5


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
    displacements = jnp.zeros((27, 3))
    spring = felt_pk2_stress(felt_point_strains(displacements, geometry), LAW)
    share = damper_share(LAW, time_step_s)
    factor = step_factor(share)
    stresses = []

    def energy(u: jax.Array, carried: jax.Array) -> jax.Array:
        """The cube's step potential."""
        return felt_step_energy(u.reshape(27, 3), geometry, carried, LAW, factor)

    slope, curvature = jax.jit(jax.grad(energy)), jax.jit(jax.hessian(energy))
    for c in compressions[1:]:
        carried = carried_stresses(spring, share)
        u = displacements.at[top, 2].set(-c * SIDE_M).ravel()
        free = ~held.ravel()
        for _ in range(30):
            gradient = slope(u, carried)
            if float(jnp.max(jnp.abs(gradient[free]))) < 1e-9:
                break
            hessian = curvature(u, carried)[np.ix_(free, free)]
            u = u.at[free].add(-jnp.linalg.solve(hessian, gradient[free]))
        displacements = u.reshape(27, 3)
        spring = felt_pk2_stress(felt_point_strains(displacements, geometry), LAW)
        top_force = -float(jnp.sum(slope(u, carried).reshape(27, 3)[top, 2]))
        stresses.append(top_force / SIDE_M**2)
    return np.array(stresses)


def test_a_felt_cube_squeezes_alike_confined_or_free() -> None:
    """With b = 0 (Poisson's ratio 0) confined and free cubes carry the material point's stress."""
    c = np.concatenate([np.linspace(0, 0.15, 8), np.full(3, 0.15), np.linspace(0.15, 0.1, 4)])
    dt = 0.5 * TAU
    confined = squeezed_cube(c, dt, confined=True)
    free = squeezed_cube(c, dt, confined=False)
    point = stepped_stresses(c, dt, LAW)[1:]
    assert np.max(np.abs(confined - point)) < 1e-8 * np.max(np.abs(point))
    assert np.max(np.abs(free - point)) < 1e-8 * np.max(np.abs(point))
