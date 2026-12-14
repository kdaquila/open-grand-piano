import argparse
import time

import jax
import jax.numpy as jnp
import numpy as np

from fem_study.felt.felt_law_text import felt_law_text
from fem_study.felt.felt_point_strains import felt_point_strains
from fem_study.felt.point_weakest_waves import point_weakest_waves
from fem_study.felt_gate.gate_drop_settings import PENALTY_PA_PER_M, WIDTH_GRADING
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.hammer.drop_displacements import drop_displacements
from fem_study.hammer.face_force import face_force
from fem_study.hammer.face_overlaps import face_overlaps
from fem_study.hammer.middle_c_drop_model import middle_c_drop_model
from fem_study.hammer.pressed_felt import pressed_felt
from fem_study.hammer.surface_points import surface_points
from fem_study.materials import middle_c_hammer as hammer

# The head travels pressed, in metres: through Stulov's deepest squeeze at 0.69 m/s with 36 g
# (T-a, 0.458 mm) to past the gate's at 1.3 m/s (T-c, 0.554 mm).
TRAVELS_M: tuple[float, ...] = (0.05e-3, 0.1e-3, 0.2e-3, 0.3e-3, 0.46e-3, 0.6e-3)

# The travels at which every Gauss point is scanned for loss of strong ellipticity.
SCANNED_M: tuple[float, ...] = (0.46e-3, 0.6e-3)

# The meshes (arc, leg, thickness, width elements): the drops' medium mesh (1317 unknowns),
# the gate's (6281) and one 1.5 times finer than the gate's in every direction (20605).
MESHES: tuple[tuple[int, int, int, int], ...] = ((4, 2, 2, 4), (8, 2, 4, 6), (12, 3, 6, 9))

# The faces, as radii in metres: Stulov's flat facing (0) and the 1 mm wire.
FACES_M: tuple[float, ...] = (0.0, 0.5e-3)

# A travel taking longer than this, in seconds, stops the run (the plan's time box).
MAX_TRAVEL_S: float = 600.0


def check_press_convergence() -> None:
    """Press the felt slowly into the flat face and the 1 mm wire on three meshes; R4 and scans.

    Session 2 of the felt law's rebuild (the plan, 2026-12-14). For each mesh and face, the
    whole hammer's slow-press force at each of TRAVELS_M (the gate's law, felt_gate/
    gate_felt_law.py: a slow press feels only its spring), the deepest overlap into the
    face, and, at SCANNED_M, how many Gauss points are not strongly elliptic
    (felt/point_weakest_waves.py, as runs/check_felt_ellipticity.py --press). Then R4, the
    wire's force over the flat face's (Stulov measured about 1; the 2026-12-13 law gave
    0.21), and each mesh's force over the finest mesh's, per face and travel. Each line is
    printed as it is solved; a travel slower than MAX_TRAVEL_S stops the run.
    --mesh A L T W (repeatable) picks meshes; all three by default.
    Run from fem-study/: uv run python -m fem_study.runs.check_press_convergence [options]
    """
    jax.config.update("jax_enable_x64", True)
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh", type=int, nargs=4, action="append", default=None)
    chosen = parser.parse_args().mesh
    meshes = MESHES
    if chosen is not None:
        meshes = tuple((int(m[0]), int(m[1]), int(m[2]), int(m[3])) for m in chosen)
    law = gate_felt_law()
    print(f"the gate's law: {felt_law_text(law)}", flush=True)
    crown = hammer.HEAD_THICKNESS_M / 2 + hammer.FELT_THICKNESS_M
    forces: dict[tuple[tuple[int, ...], float], np.ndarray] = {}
    for counts in meshes:
        for radius in FACES_M:
            model = middle_c_drop_model(
                law, hammer.STULOV_MASS_KG, *counts, WIDTH_GRADING, PENALTY_PA_PER_M, radius
            )
            face = "wire" if radius > 0 else "flat"
            print(f"mesh {counts}, {model.masses_kg.shape[0]} unknowns, {face}", flush=True)
            q = jnp.zeros(model.masses_kg.shape, dtype=model.masses_kg.dtype)
            curve = []
            for travel in TRAVELS_M:
                start = time.perf_counter()
                q = pressed_felt(q, travel, model, crown, 1e-6)
                force = 4 * face_force(q, model, crown)
                u = drop_displacements(q, model)
                gaps = face_overlaps(surface_points(u, model), crown, model.face_radius_m)
                took = time.perf_counter() - start
                curve.append(force)
                line = f"  {travel * 1e3:.3f} mm {force:10.3f} N, overlap "
                line += f"{float(jnp.max(gaps)) * 1e6:.3f} um, {took:.1f} s"
                if travel in SCANNED_M:
                    strains = np.asarray(felt_point_strains(u, model.geometry)).reshape(-1, 3, 3)
                    waves = point_weakest_waves(strains, np.zeros_like(strains), law, 1.0)
                    deepest = 1 - np.sqrt(np.linalg.eigvalsh(np.eye(3) + 2 * strains)[:, 0])
                    line += f"; {int(np.sum(waves <= 0))} of {waves.size} points not elliptic,"
                    line += f" weakest {float(np.min(waves)):.4g} Pa,"
                    line += f" deepest squeeze {float(np.max(deepest)):.1%}"
                print(line, flush=True)
                if took > MAX_TRAVEL_S:
                    raise SystemExit(f"stopped: one travel took {took:.0f} s (> {MAX_TRAVEL_S} s)")
            forces[counts, radius] = np.array(curve)
    finest = meshes[-1]
    travels = "  ".join(f"{t * 1e3:.3f}" for t in TRAVELS_M)
    print(f"R4, wire over flat, at travels (mm) {travels}")
    for counts in meshes:
        ratios = forces[counts, FACES_M[1]] / forces[counts, FACES_M[0]]
        print(f"  {counts}: " + "  ".join(f"{r:.3f}" for r in ratios))
    print(f"each mesh's force over {finest}'s")
    for radius in FACES_M:
        for counts in meshes:
            ratios = forces[counts, radius] / forces[finest, radius]
            face = "wire" if radius > 0 else "flat"
            print(f"  {face} {counts}: " + "  ".join(f"{r:.3f}" for r in ratios))


if __name__ == "__main__":
    check_press_convergence()
