"""Specification-curve plot (matplotlib, optional)."""

from __future__ import annotations

from econoclast.viae.models import SpecCurve


def plot_spec_curve(curve: SpecCurve, path: str) -> str | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    results = sorted(curve.results, key=lambda r: r.coef)
    xs = range(len(results))
    coefs = [r.coef for r in results]
    declared = curve.summary.get("sign_source") == "declared"
    direction = curve.summary.get("preferred_sign")
    sig = [r.significant and (not declared or r.sign == direction) for r in results]
    colors = ["#c9a23a" if s else "#8a8178" for s in sig]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(xs, coefs, c=colors, s=10)
    for x, r in zip(xs, results, strict=False):
        ax.plot([x, x], [r.coef - 1.96 * r.se, r.coef + 1.96 * r.se],
                color=colors[x], alpha=0.25, linewidth=0.6)
    ax.axhline(0, color="black", linewidth=0.8)
    if curve.preferred is not None:
        ax.axhline(curve.preferred.coef, color="#1f3a7a", linewidth=0.8, linestyle="--",
                   label=f"reference spec ({curve.preferred.coef:.3g})")
    sensitivity = curve.summary.get("sensitivity", {})
    if sensitivity.get("min_effect") is not None and declared:
        ax.axhline(direction * sensitivity["min_effect"], color="#16655c", linestyle=":",
                   label="declared minimum effect")
    if ax.get_legend_handles_labels()[0]:
        ax.legend(loc="best", fontsize=8)
    share = sum(sig) / len(results) if results else 0
    note = " in declared direction" if declared else " (either direction)"
    ax.set_title(f"Specification curve — {len(results)} estimates, {share:.0%} p < .05{note}")
    ax.set_xlabel("specifications sorted by coefficient · pointwise 95% normal intervals")
    ax.set_ylabel(sensitivity.get("effect_unit") or "focal coefficient")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
