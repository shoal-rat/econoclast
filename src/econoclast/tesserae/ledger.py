"""No data? Make the printed table testify.

Most economics papers ship no dataset, and an invented table still has to obey arithmetic
and chance: percentages of whole people, spreads that fit between the minimum and the maximum,
standard errors that follow from the SDs and the sample sizes, groups that pool to the total,
spreads that vary as samples vary, estimates that disagree as much as their standard errors say
they should. Every screen allows for rounding. Numbers may be given as printed strings, so "1.50"
keeps its two decimals.
"""

from __future__ import annotations

import math

import numpy as np

_SEED = 20260101


def _read(value) -> tuple[float, float]:  # noqa: ANN001
    """A printed number and half a unit of its last digit."""
    s = str(value).strip().replace(",", "").replace("−", "-").rstrip("%*")
    x = float(s)
    if not math.isfinite(x):
        raise ValueError(f"not a finite number: {value}")
    return x, 0.5 * 10 ** -len(s.partition(".")[2])


def percents(rows: list[dict]) -> list[dict]:
    """A percentage of n people is a whole number of people."""
    out = []
    for r in rows:
        p, half = _read(r["percent"])
        n = int(r["n"])
        low, high = (p - half) * n / 100, (p + half) * n / 100
        if n > 0 and math.floor(high + 1e-9) < math.ceil(low - 1e-9):
            out.append({"test": "impossible-percentage", "hint": "high", "where": r.get("label", ""),
                        "issue": f"no whole number of people out of {n} gives {r['percent']}%"})
    return out


def sums(rows: list[dict]) -> list[dict]:
    """Parts that must add up (counts, shares, a difference in differences with signed parts)."""
    out = []
    for r in rows:
        parts = [_read(x) for x in r["parts"]]
        total, half = _read(r["total"])
        gap = sum(p for p, _ in parts) - total
        allowed = half + sum(h for _, h in parts if h < 0.5) + 1e-9  # whole numbers are taken as exact counts
        if all(h == 0.5 for _, h in parts) and half == 0.5:
            allowed = 1e-9
        if abs(gap) > allowed:
            out.append({"test": "sums", "hint": "medium", "where": r.get("label", ""),
                        "issue": f"the parts add up to {sum(p for p, _ in parts):.6g}, the table prints {r['total']}"})
    return out


def summaries(rows: list[dict]) -> list[dict]:
    """Mean, SD, minimum and maximum decide each other. Data between 1 and 5 with a mean of 1.33 cannot have an SD of
    1.58: even with everybody at one end or the other it stops at 1.10. Cells are widened by their own rounding."""
    out = []
    for r in rows:
        (m, mh), (low, lh), (high, hh) = _read(r["mean"]), _read(r["min"]), _read(r["max"])
        where = r.get("label", "")
        n = int(str(r.get("n") or 0).replace(",", ""))
        if low == round(low) and high == round(high) and "." not in f"{r['min']}{r['max']}":
            lh = hh = 0.0  # whole-number bounds are taken as exact
        if m + mh < low - lh - 1e-9 or m - mh > high + hh + 1e-9:
            out.append({"test": "mean-out-of-range", "hint": "high", "where": where,
                        "issue": f"the mean {r['mean']} lies outside the range {r['min']} to {r['max']}"})
            continue
        if r.get("sd") is None:
            continue
        sd, sh = _read(r["sd"])
        grid = np.clip(np.linspace(m - mh, m + mh, 41), low - lh, high + hh)
        a, b = np.maximum(grid - (low - lh), 0), np.maximum(high + hh - grid, 0)
        most = float(np.sqrt((a * b).max() * (n / (n - 1) if n > 1 else 1.0)))
        if sd - sh > most + 1e-9:
            out.append({"test": "impossible-sd", "hint": "high", "where": where, "largest_possible": round(most, 4),
                        "issue": f"values between {r['min']} and {r['max']} with a mean of {r['mean']} have an SD of at most "
                                 f"{most:.3g}, the table prints {r['sd']}"})
        elif n > 3:
            a, b = np.maximum(grid - (low + lh), 0), np.maximum(high - hh - grid, 0)  # somebody has the minimum, somebody the maximum
            least = float(np.sqrt(((a ** 2 + b ** 2 + (b - a) ** 2 / (n - 2)) / (n - 1)).min()))
            if sd + sh < least - 1e-9:
                out.append({"test": "impossible-sd", "hint": "high", "where": where, "smallest_possible": round(least, 4),
                            "issue": f"{n} values that reach {r['min']} and {r['max']} with a mean of {r['mean']} have an SD of at "
                                     f"least {least:.3g}, the table prints {r['sd']}"})
    return out


def standard_errors(rows: list[dict]) -> list[dict]:
    """The SDs and the sample sizes decide roughly how well a difference in means is known. Controls can only sharpen it
    by explaining variance, so a printed error far below that has to be paid for with an R-squared near one."""
    out = []
    for r in rows:
        if r.get("se") is None:
            continue
        (s1, _), (s2, _), (se, half) = _read(r["sd1"]), _read(r["sd2"]), _read(r["se"])
        plain = math.sqrt(s1 ** 2 / int(r["n1"]) + s2 ** 2 / int(r["n2"]))
        if plain > 0 and se + half < 0.4 * plain:
            needed = 1 - ((se + half) / plain) ** 2
            out.append({"test": "standard-error", "hint": "high" if se + half < 0.1 * plain else "medium", "where": r.get("label", ""),
                        "variance_the_controls_must_explain": round(needed, 4),
                        "issue": f"the SDs and sample sizes give a standard error of about {plain:.3g}, the table prints {r['se']}: "
                                 f"the regression would have to explain {needed:.1%} of the variance"})
    return out


def pooling(groups: list[dict], total: dict) -> list[dict]:
    """Group means and SDs decide the overall mean and SD."""
    n = np.array([int(g["n"]) for g in groups], float)
    m, mh = np.array([_read(g["mean"]) for g in groups]).T
    big, half = _read(total["mean"])
    out = []
    size = int(total.get("n") or n.sum())
    if size != int(n.sum()):
        out.append({"test": "group-counts", "hint": "medium",
                    "issue": f"the groups hold {int(n.sum())} observations, the total says {size}"})
    mean = float((n * m).sum() / n.sum())
    if abs(mean - big) > half + float((n * mh).sum() / n.sum()) + 1e-9:
        out.append({"test": "pooled-mean", "hint": "high" if not out else "medium",
                    "issue": f"the groups average to {mean:.6g}, the table prints {total['mean']}"})
    if total.get("sd") is not None and all(g.get("sd") is not None for g in groups):
        s, sh = np.array([_read(g["sd"]) for g in groups]).T
        sd, sdh = _read(total["sd"])

        def pooled(s, gap: float) -> float:  # noqa: ANN001
            spread = np.abs(m - mean) + gap * mh
            return math.sqrt((((n - 1) * s ** 2).sum() + (n * np.maximum(spread, 0) ** 2).sum()) / (n.sum() - 1))

        low, high = pooled(np.maximum(s - sh, 0), -2), pooled(s + sh, 2)
        if sd + sdh < low - 1e-9 or sd - sdh > high + 1e-9:
            out.append({"test": "pooled-sd", "hint": "high",
                        "issue": f"the groups pool to an SD in [{low:.4g}, {high:.4g}], the table prints {total['sd']}"})
    return out


def similar_spreads(groups: list[dict], draws: int = 20000) -> list[dict]:
    """Sample SDs of independent groups scatter. Invented ones sit too close together (Simonsohn 2013)."""
    n = np.array([int(g["n"]) for g in groups], float)
    s, half = np.array([_read(g["sd"]) for g in groups]).T
    if len(n) < 3 or (n < 3).any() or (s <= 0).any():
        return []
    rng = np.random.default_rng(_SEED)
    sigma = math.sqrt(((n - 1) * s ** 2).sum() / (n - 1).sum())
    sim = sigma * np.sqrt(rng.chisquare(n - 1, (draws, len(n))) / (n - 1))
    sim = np.round(sim / (2 * half)) * 2 * half
    p = float((sim.std(axis=1) <= s.std() + 1e-12).mean())
    if p >= 0.01:
        return []
    return [{"test": "similar-spreads", "hint": "high" if p < 0.001 else "medium", "p": round(p, 5),
             "issue": f"the SDs of {len(n)} groups are closer together than independent samples allow (p = {p:.4f})"}]


def balance(rows: list[dict]) -> list[dict]:
    """Carlisle's test on a printed balance table. Rounding is resolved in the authors' favour."""
    from scipy import stats

    ps = []
    for r in rows:
        (a, ah), (b, bh) = _read(r["mean1"]), _read(r["mean2"])
        (s1, _), (s2, _) = _read(r["sd1"]), _read(r["sd2"])
        n1, n2 = int(r["n1"]), int(r["n2"])
        se = math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
        if se > 0:
            ps.append(2 * stats.norm.sf((abs(a - b) + ah + bh) / se))
    if len(ps) < 4:
        return []
    z = sum(stats.norm.isf(1 - min(max(p, 1e-12), 1 - 1e-12)) for p in ps) / math.sqrt(len(ps))
    p = float(stats.norm.sf(z))
    if p >= 0.01:
        return []
    return [{"test": "too-balanced", "hint": "high" if p < 0.001 else "medium", "p": round(p, 6),
             "issue": f"the arms match on {len(ps)} baseline variables better than randomisation allows (p = {p:.2g})"}]


def estimates(rows: list[dict]) -> list[dict]:
    """Independent samples must disagree about as much as their standard errors say, and must sometimes fail."""
    from scipy import stats

    b, bh = np.array([_read(r["coef"]) for r in rows]).T
    s, sh = np.array([_read(r["se"]) for r in rows]).T
    if len(b) < 3 or (s <= 0).any():
        return []
    out = []
    w = 1 / s ** 2
    centre = (w * b).sum() / w.sum()
    q = float((((np.abs(b - centre) + bh) / np.maximum(s - sh, s / 2)) ** 2).sum())
    p = float(stats.chi2.cdf(q, len(b) - 1))
    if p < 0.01:
        out.append({"test": "too-consistent", "hint": "high" if p < 0.001 else "medium", "p": round(p, 6),
                    "issue": f"{len(b)} independent estimates agree more closely than their own standard errors "
                             f"allow (p = {p:.2g})"})
    t = np.abs(b) / s
    if (t > 1.96).all():
        power = float(np.prod(stats.norm.sf(1.96 - abs(centre) / s) + stats.norm.cdf(-1.96 - abs(centre) / s)))
        if power < 0.1:
            out.append({"test": "excess-success", "hint": "medium", "p": round(power, 5),
                        "issue": f"all {len(b)} results are significant; at the effect they report, that happens "
                                 f"with probability {power:.2g}. Failures were left out or results were pushed"})
    return out


def check(*, percentages: list[dict] | None = None, totals: list[dict] | None = None,
          groups: list[dict] | None = None, pooled: dict | None = None, balance_rows: list[dict] | None = None,
          independent_estimates: list[dict] | None = None, summary_rows: list[dict] | None = None) -> dict:
    """Run every screen that the supplied cells allow."""
    flags, ran = [], []

    def run(name: str, rows, screen, *args) -> None:  # noqa: ANN001, ANN002
        if rows:
            ran.append(name)
            flags.extend(screen(rows, *args))

    run("percentages", percentages, percents)
    run("sums", totals, sums)
    if groups and pooled:
        run("pooling", groups, pooling, pooled)
    if groups and all(g.get("sd") is not None for g in groups):
        run("similar spreads", groups, similar_spreads)
    run("summary statistics", summary_rows, summaries)
    run("balance", balance_rows, balance)
    if balance_rows and any(r.get("se") is not None for r in balance_rows):
        run("standard errors", balance_rows, standard_errors)
    run("independent estimates", independent_estimates, estimates)
    return {"ran": ran, "flags": flags}
