import jax
import numpy as np

from fem_study.felt.felt_law_text import felt_law_text
from fem_study.felt_gate.broyden_update import broyden_update
from fem_study.felt_gate.fit_evaluation import fit_evaluation
from fem_study.felt_gate.fit_law import fit_law
from fem_study.felt_gate.fit_settings import (
    FIT_DIFFERENCE_STEPS,
    FIT_MAX_DROPS,
    FIT_STALL_SHARE,
    FIT_UPPER,
)
from fem_study.felt_gate.fit_variables import fit_variables
from fem_study.felt_gate.gate_felt_law import gate_felt_law
from fem_study.felt_gate.gate_stulov_targets import gate_stulov_targets
from fem_study.felt_gate.gauss_newton_step import gauss_newton_step
from fem_study.hammer.drop_stopped_error import DropStoppedError
from fem_study.materials import middle_c_hammer as hammer


def fit_felt_drop() -> None:
    """Fit k, m and τ_d so the medium-mesh drop on the 1 mm wire matches Stulov's T-a.

    The fit's variables are (log10 k, m, log10 τ_d), starting from the gate's law; its
    misses are contact time, peak force and maximum compression against Stulov's key 40
    law at 0.689 m/s with 36 g, each as ln(ours/his) over its tolerance (fit_misses.py).
    The first Jacobian is by finite differences (three drops), then Broyden updates
    (broyden_update.py) after each Gauss–Newton step (gauss_newton_step.py: least squares,
    a trust region, clamped to the admitted box). The stop rule (fit_settings.py; the
    plan, session 2 of 2026-12-14): done when every |miss| ≤ 1; stalled when an iteration
    (a step, and if that is worse, one halved step) cuts the worst miss by less than a
    quarter; at FIT_MAX_DROPS drops; when the box cuts two steps running; and at any drop
    that trips a stop rule. Each drop's record is in results/; each evaluation is appended
    to results/felt_fit_log.txt. Prints the best law found and why it stopped.
    Run from fem-study/: uv run python -m fem_study.runs.fit_felt_drop
    """
    jax.config.update("jax_enable_x64", True)
    target = gate_stulov_targets(hammer.STULOV_SET_VELOCITY_M_PER_S, hammer.STULOV_DEVICE_MASS_KG)
    print(
        f"target: contact {target.contact_s * 1e3:.3f} ms, peak {target.peak_force_n:.2f} N,"
        f" compression {target.max_compression_m * 1e3:.4f} mm, p {target.exponent:.2f},"
        f" rebound {target.rebound_ratio:.3f}",
        flush=True,
    )
    drops: list[tuple[np.ndarray, np.ndarray]] = []

    reason: str | None = None
    try:
        x = fit_variables(gate_felt_law())
        r = fit_evaluation(x, target, 1, "start")
        drops.append((x, r))
        if np.max(np.abs(r)) <= 1:
            reason = "done: every miss inside Stulov's accuracy"
        jacobian = np.zeros((3, 3))
        for i in range(3) if reason is None else ():
            h = np.zeros(3)
            h[i] = FIT_DIFFERENCE_STEPS[i]
            if x[i] + h[i] > FIT_UPPER[i]:
                h[i] = -h[i]  # nudge inwards, so every drop stays in the admitted box
            nudged = fit_evaluation(x + h, target, len(drops) + 1, f"difference {i}")
            drops.append((x + h, nudged))
            jacobian[:, i] = (nudged - r) / h[i]
        cut_before = False
        while reason is None:
            best = min(drops, key=lambda d: float(np.max(np.abs(d[1]))))
            x, r = best[0], best[1]
            if len(drops) >= FIT_MAX_DROPS:
                reason = f"cap: {FIT_MAX_DROPS} drops"
                break
            trial, cut = gauss_newton_step(x, r, jacobian)
            if cut and cut_before:
                reason = "the box cut two steps running: the fit wants to leave the admitted box"
                break
            cut_before = cut
            tried = fit_evaluation(trial, target, len(drops) + 1, "step")
            drops.append((trial, tried))
            jacobian = broyden_update(jacobian, trial - x, tried - r)
            if np.max(np.abs(tried)) <= 1:
                reason = "done: every miss inside Stulov's accuracy"
                break
            if np.max(np.abs(tried)) > np.max(np.abs(r)) and len(drops) < FIT_MAX_DROPS:
                half = x + (trial - x) / 2
                halved = fit_evaluation(half, target, len(drops) + 1, "halved step")
                drops.append((half, halved))
                jacobian = broyden_update(jacobian, half - x, halved - r)
                tried = halved if np.max(np.abs(halved)) < np.max(np.abs(tried)) else tried
                if np.max(np.abs(halved)) <= 1:
                    reason = "done: every miss inside Stulov's accuracy"
                    break
            if np.max(np.abs(tried)) > (1 - FIT_STALL_SHARE) * np.max(np.abs(r)):
                reason = "stalled: the worst miss fell by less than a quarter"
    except DropStoppedError as stop:  # a drop tripped a stop rule: report what the fit has
        reason = f"a drop stopped: {stop}"
    if not drops:
        print(f"stopped ({reason}) before any drop finished", flush=True)
        return
    best = min(drops, key=lambda d: float(np.max(np.abs(d[1]))))
    print(f"stopped ({reason}) after {len(drops)} drops", flush=True)
    print(f"best: {felt_law_text(fit_law(best[0]))}; misses {np.round(best[1], 2)}", flush=True)


if __name__ == "__main__":
    fit_felt_drop()
