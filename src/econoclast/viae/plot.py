"""Specification-curve plot (matplotlib, optional)."""

from __future__ import annotations

from econoclast.viae.models import SpecCurve
from econoclast.world import percent


def plot_spec_curve(curve: SpecCurve, path: str, zh: bool = False) -> str | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    if zh:  # labels in Chinese when the machine has a font for them
        from matplotlib import font_manager, rcParams

        installed = {f.name for f in font_manager.fontManager.ttflist}
        font = next((f for f in ("PingFang SC", "Hiragino Sans GB", "Songti SC", "Noto Sans CJK SC", "Microsoft YaHei", "SimHei",
                                 "Arial Unicode MS") if f in installed), "")
        zh = bool(font)
        if font:
            rcParams["font.sans-serif"] = [font, *rcParams["font.sans-serif"]]
            rcParams["font.family"], rcParams["axes.unicode_minus"] = "sans-serif", False

    def say(en: str, cn: str) -> str:
        return cn if zh else en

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
                   label=say("reference spec", "论文的设定") + f" ({curve.preferred.coef:.3g})")
    sensitivity = curve.summary.get("sensitivity", {})
    if sensitivity.get("min_effect") is not None and declared:
        ax.axhline(direction * sensitivity["min_effect"], color="#16655c", linestyle=":",
                   label=say("declared minimum effect", "事先声明的最小效应"))
    if ax.get_legend_handles_labels()[0]:
        ax.legend(loc="best", fontsize=8)
    share = sum(sig) / len(results) if results else 0
    note = say(" in declared direction", "，方向与论文一致") if declared else say(" (either direction)", "（不论方向）")
    ax.set_title(say(f"Specification curve: {len(results)} estimates, {percent(share)} p < .05{note}",
                     f"设定曲线：{len(results)} 个估计值，{percent(share)} 的 p < .05{note}"))
    ax.set_xlabel(say("specifications sorted by coefficient · pointwise 95% normal intervals", "各种设定，按系数从小到大排列；竖线为逐点 95% 区间"))
    ax.set_ylabel(sensitivity.get("effect_unit") or say("focal coefficient", "核心系数"))
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
