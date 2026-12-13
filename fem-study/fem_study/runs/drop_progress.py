import time

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def drop_progress(
    started_s: float,
    time_step_s: float,
    max_travel_m: float,
    max_time_s: float,
    time_s: float,
    travel_m: float,
    force_n: float,
) -> None:
    """Report a drop as it goes, and stop it if it's going wrong (felt_drop.py's progress).

    Prints the time (ms), head travel (mm), force (N) and wall time (s) every 20 steps;
    raises past max_travel_m or max_time_s. started_s is time.perf_counter() at the start.
    Bind the first four with functools.partial.
    """
    if round(time_s / time_step_s) % 20 == 0:
        took = time.perf_counter() - started_s
        print(
            f"  {time_s * 1e3:6.3f} ms {travel_m * 1e3:7.4f} mm {force_n:8.2f} N  {took:6.0f} s",
            flush=True,
        )
    if travel_m > max_travel_m or time_s > max_time_s:
        raise RuntimeError(f"stopped at {time_s * 1e3:.3f} ms, travel {travel_m * 1e3:.3f} mm")
