from beartype import beartype
from jaxtyping import jaxtyped

from fem_study.felt_gate.types.score_line import ScoreLine


@jaxtyped(typechecker=beartype)
def scorecard_text(title: str, lines: list[ScoreLine], warning: str | None) -> str:
    """The felt gate's scorecard as plain text: the gated lines, then the ones shown only.

    Each line: name, value, band, target, its margin to the target (against S3's ±10%
    "good" level) and PASS / FAIL. A warning (a stale or unfinished record) goes on top in
    capitals, so a skipped gate can't pass for a green one.
    """
    rows = [title, ""]
    if warning is not None:
        rows += [f"*** {warning.upper()} ***", ""]
    for gating in (True, False):
        rows.append("Gated:" if gating else "Shown, not gated:")
        for line in (entry for entry in lines if entry.gating == gating):
            verdict = "PASS" if line.passes else "FAIL"
            if line.target is None:
                versus = ""
            else:
                margin = (line.value / line.target - 1) * 100
                good = "good" if line.good else "outside ±10%"
                versus = f"  target {line.target:.4g}, {margin:+.1f}% ({good})"
            rows.append(
                f"  {verdict}  {line.name:32} {line.value:10.4g} {line.unit:6}"
                f" band {line.low:.4g}–{line.high:.4g}{versus}"
            )
            rows.append(f"        {line.note}")
        rows.append("")
    return "\n".join(rows)
