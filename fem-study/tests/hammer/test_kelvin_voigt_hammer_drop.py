import pytest

from fem_study.felt_gate.stulov_targets import stulov_targets
from fem_study.hammer.kelvin_voigt_hammer_drop import kelvin_voigt_hammer_drop
from fem_study.hammer.stulov_hammer_drop import stulov_hammer_drop
from fem_study.hammer.types.stulov_hammer import StulovHammer
from fem_study.materials import middle_c_hammer as hammer

KEY_40 = StulovHammer(
    hammer.STULOV_STIFFNESS_N_PER_MM_P,
    hammer.STULOV_EXPONENT,
    hammer.STULOV_HEREDITARY_AMPLITUDE,
    hammer.STULOV_RELAXATION_TIME_S,
    hammer.STULOV_DEVICE_MASS_KG,
)


@pytest.mark.parametrize("time_step_s", [2e-8, 5e-6])
def test_the_kelvin_voigt_limit_drops_like_stulovs_law(time_step_s: float) -> None:
    """At 1.3 m/s with 36 g, the τ₀ → 0 limit matches Stulov's law within 1.5%, at 20 ns or 5 µs.

    Contact time, peak force, maximum compression and rebound, against his law at 20 ns
    (the gate's targets). The meshed felt's law steps the same way at the gate's 5 µs.
    Measured: at 20 ns, the limit itself, contact +1.05%, peak -1.1%, compression -0.1%,
    rebound 0.0%; at 5 µs every line within 0.2%, closer, likely because backward Euler's
    lag of about Δt/2 = 2.5 µs acts like a memory near Stulov's τ₀ = 2.06 µs. His own law
    at 5 µs reads its rebound 22% high.
    """
    reference = stulov_targets(*stulov_hammer_drop(KEY_40, 1.3, 2e-8), 1.3)
    ours = stulov_targets(*kelvin_voigt_hammer_drop(KEY_40, 1.3, time_step_s), 1.3)
    assert ours.contact_s == pytest.approx(reference.contact_s, rel=0.015)
    assert ours.peak_force_n == pytest.approx(reference.peak_force_n, rel=0.015)
    assert ours.max_compression_m == pytest.approx(reference.max_compression_m, rel=0.015)
    assert ours.rebound_ratio == pytest.approx(reference.rebound_ratio, rel=0.015)
