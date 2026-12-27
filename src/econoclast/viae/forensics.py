"""Falsum, in the data: fingerprints of fabricated or doctored observations.

Screens a dataset for what made-up or edited data tends to leave behind: duplicated and
near-duplicated rows, last digits that are not uniform, first digits that ignore Benford
where Benford should hold, heaping on round numbers, values that cannot exist, and
randomisation balance that is too good to be true (Carlisle's test). The forger's own moves
(copies with noise, moved rows, generated columns) are in ``tampering``. Each flag carries the
evidence and the check that settles it.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from itertools import combinations

import numpy as np

from econoclast.viae.tampering import _numeric, derived, label_like

_DATE = re.compile(r"(?:^|[_.\W])(?:date|dates|day|year|yr|month|time|hour|dob|birth)(?:$|[_.\W\d])|date$|^date|日期|年份|月份|时间", re.I)


def _chi2_p(chi2: float, df: int) -> float:
    try:
        from scipy.stats import chi2 as c

        return float(c.sf(chi2, df))
    except ImportError:  # pragma: no cover
        return math.exp(-chi2 / 2)


def _agreeing(df, without: list) -> int:  # noqa: ANN001
    """Pairs of rows that agree on every column, leaving some columns out."""
    size = df.groupby([c for c in df.columns if c not in without], dropna=False, observed=True, sort=False).size().to_numpy()
    return int((size * (size - 1) // 2).sum())


def duplicates(df, id_cols: list[str] | None = None) -> dict:  # noqa: ANN001
    """Exact copies, and rows identical to another on every column but one (copy-and-tweak)."""
    cols = [c for c in df.columns if c not in (id_cols or [])]
    blank = df[cols].isna().mean(axis=1) > 0.8  # people who were never reached all look alike
    sub = df.loc[~blank, cols]
    exact_mask = sub.duplicated(keep=False)
    near_mask = exact_mask & False
    # A file that somebody copied has many exact twins and hardly any rows one answer apart. A short or coarse form has
    # more rows one answer apart than exact twins, and more two apart than one: that is how chance looks.
    exact, one_off, two_off = _agreeing(sub, []), None, None
    if 4 <= len(cols) <= 80 and len(sub) <= 200000:
        twice = derived(sub)
        cols = [c for c in cols if c not in twice]  # age and age squared differ together: that is one answer apart, not two
        sub = sub[cols]
        codes = sub.apply(lambda s: s.factorize(use_na_sentinel=False)[0])
        apart = {c: _agreeing(codes, [c]) - exact for c in cols}
        one_off = sum(apart.values())
        for c in cols:
            if apart[c]:
                near_mask |= sub.drop(columns=[c]).duplicated(keep=False)
        near_mask &= ~exact_mask
        if one_off and len(cols) >= 5:
            both = list(combinations(cols, 2))
            tried = both if len(both) <= 60 else [both[i] for i in np.random.default_rng(0).choice(len(both), 60, replace=False)]
            two_off = sum(_agreeing(codes, list(p)) - exact - apart[p[0]] - apart[p[1]] for p in tried) * len(both) / len(tried)
    # Two people can give the same few ticks on a short form. How many pairs would that make?
    n = len(sub)
    alike = [max(float((sub[c].value_counts(dropna=False, normalize=True) ** 2).sum()), 1e-12) for c in cols]
    all_agree = math.exp(sum(map(math.log, alike)))
    chance = n * (n - 1) / 2 * all_agree
    chance_near = n * (n - 1) / 2 * sum(all_agree / a for a in alike) if len(alike) < 200 else 0.0
    return {"rows": int(n), "blank_rows_left_out": int(blank.sum()), "exact_duplicate_rows": int(exact_mask.sum()), "near_duplicate_rows": int(near_mask.sum()),
            "pairs_expected_by_chance": round(chance, 3), "near_pairs_expected_by_chance": round(chance_near, 3),
            "exact_pairs": exact, "pairs_one_answer_apart": one_off, "pairs_two_answers_apart": None if two_off is None else round(two_off),
            "_exact": [int(i) for i in np.flatnonzero(df.index.isin(sub.index[exact_mask]))[:2000]],
            "_near": [int(i) for i in np.flatnonzero(df.index.isin(sub.index[near_mask]))[:2000]]}


def last_digits(series) -> dict:  # noqa: ANN001
    """Mosimann-style terminal-digit test, only where the last digit should be noise.

    Applies to measurements with 3+ significant digits and many distinct values. Prices,
    half-unit counts and other naturally heaped columns are skipped rather than flagged.
    """
    from scipy.stats import binom

    x = series.dropna()
    if len(x) < 100 or x.nunique() < 50:
        return {"n": int(len(x)), "ran": False, "reason": "too few distinct values"}
    if x.nunique() < 0.3 * len(x) and x.value_counts(normalize=True).iloc[:10].sum() > 0.3:
        return {"n": int(len(x)), "ran": False, "reason": "a few values make up most of the column"}
    vals = x.astype(float)
    strs = [repr(v) for v in vals.tolist()]  # the shortest form: the precision the data was recorded at
    decimals = max((len(t.split(".")[1]) if "." in t and not t.endswith(".0") else 0) for t in strs)
    if decimals <= 2 and vals.abs().max() < 100:
        return {"n": int(len(x)), "ran": False, "reason": "price-like values (two decimals): last digits heap by design"}
    if decimals >= 6:
        return {"n": int(len(x)), "ran": False, "reason": "computed values (full float precision)"}
    strs = [f"{v:.{decimals}f}" for v in vals.tolist()]  # one precision for all, so trailing zeros count
    sig = [s.replace("-", "").replace(".", "").lstrip("0") for s in strs]
    digs = [d[-1] for d in sig if len(d) >= 3]
    n = len(digs)
    if n < 100:
        return {"n": n, "ran": False, "reason": "values have fewer than 3 significant digits"}
    cnt = Counter(digs)
    if set(cnt) <= {"0", "5"} or set(cnt) <= {"0", "2", "4", "6", "8"}:
        # a measurement grid (halves, fifths): heaping by construction, not a digit preference
        return {"n": n, "ran": False, "reason": "values sit on a coarse grid"}
    exp = n / 10
    chi2 = sum((cnt.get(str(d), 0) - exp) ** 2 / exp for d in range(10))
    p = _chi2_p(chi2, 9)
    # Money, hours and weights pile up on 0 and 5 because people round. A made-up column avoids them, or likes some of
    # the other eight digits better than others.
    rest = [cnt.get(str(d), 0) for d in (1, 2, 3, 4, 6, 7, 8, 9)]
    even = sum(rest) / 8
    p_rest = _chi2_p(sum((c - even) ** 2 / even for c in rest), 7) if even >= 5 else 1.0
    shy = float(binom.cdf(cnt.get("0", 0) + cnt.get("5", 0), n, 0.2))
    # a unit conversion leaves some digits thin, but no unit ends in only two or three of the ten
    grid = max(rest) > 4 * (sorted(rest)[3] + 1) and len(cnt) > 3
    return {"n": n, "ran": True, "chi2": round(chi2, 1), "p": round(p, 8), "p_without_0_and_5": round(p_rest, 8),
            "p_avoids_0_and_5": round(shy, 8), "suspect": bool(shy < 1e-5 or p_rest < 1e-6 and not grid),
            "counts": {str(d): cnt.get(str(d), 0) for d in range(10)}}


def benford(series) -> dict:  # noqa: ANN001
    """First digits against Benford's law. Needs 200+ positive values across three orders of magnitude; prices, incomes and
    trade flows follow it, ages and scales never do.
    """
    x = series.dropna().astype(float)
    x = x[x > 0]
    if len(x) < 200 or (x.max() / max(x.min(), 1e-12)) < 1000:
        return {"ran": False, "reason": "needs 200+ positive values spanning 3+ orders of magnitude"}
    first = (x / 10 ** np.floor(np.log10(x))).astype(int).clip(1, 9)
    cnt = Counter(first.tolist())
    n = len(first)
    chi2 = sum((cnt.get(d, 0) - n * math.log10(1 + 1 / d)) ** 2 / (n * math.log10(1 + 1 / d)) for d in range(1, 10))
    p = _chi2_p(chi2, 8)
    return {"ran": True, "n": n, "chi2": round(chi2, 1), "p": round(p, 5), "suspect": p < 0.001}


def heaping(series) -> dict:  # noqa: ANN001
    """Whole numbers piling up on multiples of 5 and 10: honest in recalled answers, odd in anything a machine measured."""
    x = series.dropna()
    if len(x) < 100 or not _numeric(x):
        return {"ran": False}
    xi = x[(x == x.round()) & (x.abs() >= 10)]
    if len(xi) < 50:
        return {"ran": False}
    share5 = float((xi % 5 == 0).mean())
    share10 = float((xi % 10 == 0).mean())
    return {"ran": True, "n": int(len(xi)), "share_multiple_of_5": round(share5, 3),
            "share_multiple_of_10": round(share10, 3), "suspect": share5 > 0.6}


_CHANGE = ("chg", "change", "diff", "delta", "pch", "gap", "growth", "dlog", "resid", "log")
_COUNTS = {"count", "num", "number", "employees", "employment", "emp", "age", "price", "wage", "wages", "population", "pop", "hours", "n"}
_SHARES = {"pct", "percent", "percentage", "share"}


def impossible(df) -> list[dict]:  # noqa: ANN001
    """Values a column's name rules out: negative wages or counts, shares outside 0 to 100, ages above 120."""
    out = []
    for c in df.columns:
        s = df[c]
        if not _numeric(s):
            continue
        name = str(c).lower()
        words = set(re.findall(r"[a-z]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(c)).lower()))  # lwage and cpop are not wage and pop
        if any(k in name for k in _CHANGE) or len(re.findall(r"\d+", name)) > 1:
            continue  # changes and differences (price71_82) can be negative
        mn, mx = s.min(), s.max()
        if words & _COUNTS and mn < 0:
            out.append({"column": str(c), "issue": f"negative values (min {mn})"})
        if words & _SHARES and (mx > 100 or mn < 0):
            out.append({"column": str(c), "issue": f"outside [0, 100] (min {mn}, max {mx})"})
        if name in ("age", "age_years", "respondent_age", "years_old") and mx > 120:
            out.append({"column": str(c), "issue": f"age above 120 (max {mx}), unless it is the age of a building"})
    return out


def carlisle(df, treatment: str, covariates: list[str]) -> dict:  # noqa: ANN001
    """Baseline balance p-values should be uniform under randomisation; too many near 1 is suspicious."""
    from scipy import stats

    t = df[treatment]
    groups = sorted(t.dropna().unique())
    if len(groups) != 2:
        return {"ran": False, "reason": "treatment must have two groups"}
    ps = []
    for c in covariates:
        a = df.loc[t == groups[0], c].dropna()
        b = df.loc[t == groups[1], c].dropna()
        if len(a) > 5 and len(b) > 5 and a.std() > 0 and b.std() > 0:
            ps.append(float(stats.ttest_ind(a, b, equal_var=False).pvalue))
    if len(ps) < 4:
        return {"ran": False, "reason": "needs 4+ usable covariates"}
    # How balanced are other draws of the same lottery? Shuffling the labels keeps the ties between covariates, which
    # a formula for independent tests would count as extra evidence.
    both = df.loc[t.isin(groups), covariates].astype(float)
    x = ((both - both.mean()) / both.std().replace(0, np.nan)).fillna(0).to_numpy()
    arm = (t[t.isin(groups)] == groups[1]).to_numpy()
    rng = np.random.default_rng(0)

    def apart(a) -> float:  # noqa: ANN001
        return float(((x[a].mean(axis=0) - x[~a].mean(axis=0)) ** 2).sum())

    mine = apart(arm)
    p_too_good = (1 + sum(apart(rng.permutation(arm)) <= mine for _ in range(4000))) / 4001
    return {"ran": True, "covariates": len(ps), "p_values": [round(p, 3) for p in ps],
            "p_too_balanced": round(p_too_good, 5), "suspect": p_too_good < 0.01}


def scan(df, *, treatment: str = "", covariates: list[str] | None = None,  # noqa: ANN001
         id_cols: list[str] | None = None, columns: list[str] | None = None) -> dict:
    """The first pass over a dataset: duplicates, last digits, Benford, heaping, impossible values, balance too good to be true."""
    cols = [c for c in (columns or list(df.columns)) if c in df.columns]
    flags: list[dict] = []
    dup = duplicates(df, id_cols)
    twins = {k: dup.pop("_" + k) for k in ("exact", "near")}
    one_off, two_off = dup["pairs_one_answer_apart"], dup["pairs_two_answers_apart"]
    if one_off and dup["near_duplicate_rows"] > max(5, 0.01 * dup["rows"], 4 * dup["near_pairs_expected_by_chance"]) \
            and one_off > 2 * (two_off or 0):
        flags.append({"test": "near-duplicate-rows", "hint": "medium",
                      "issue": f"{dup['near_duplicate_rows']} rows match another row on every column but one",
                      "evidence": dup, "settle": "See which column differs: an outcome that moves one way between twins was edited.",
                      "marks": [{"rows": twins["near"], "columns": [], "note": "matches another row on every column but one", "group": 0}]})
    # Twins thin out at a steady rate from two answers apart to one to none, so the first two counts foretell the third.
    foretold = (one_off or 0) ** 2 / max(two_off or 0, 1) / 2 if one_off is not None else dup["pairs_expected_by_chance"]
    dup["exact_pairs_foretold"] = round(foretold, 2)
    exact = dup["exact_pairs"]
    if exact and exact <= dup["rows"] and exact > 20 * dup["pairs_expected_by_chance"] and exact > 7 * max(foretold, 0.2 if exact >= 5 else 0.05):
        flags.append({"test": "duplicate-rows", "hint": "high" if dup["exact_duplicate_rows"] > max(10, 0.02 * dup["rows"]) else "medium",
                      "issue": f"{dup['exact_duplicate_rows']} rows are exact copies of another row (ids aside)",
                      "evidence": dup, "settle": "Print the twins with their ids and dates. Real panels repeat units, not whole rows.",
                      "marks": [{"rows": twins["exact"], "columns": [], "note": "an exact copy of another row", "group": 0}]})
    per_col = {}
    digit_cols, benford_cols, heap_cols = [], [], []
    twice = derived(df[cols])
    for c in cols:
        s = df[c]
        if not _numeric(s) or c in twice or label_like(df, c):
            continue
        if _DATE.search(str(c)) and (s.dropna() == s.dropna().round()).all():
            continue  # 19971115 and 111597 end in a year or a day, not in noise
        ld, bf, hp = last_digits(s), benford(s), heaping(s)
        per_col[str(c)] = {"last_digits": {k: v for k, v in ld.items() if k != "counts"},
                           "benford": bf, "heaping": hp}
        if ld.get("suspect"):
            digit_cols.append({"column": str(c), "p": ld["p"], "counts": ld["counts"]})
        if bf.get("suspect"):
            benford_cols.append({"column": str(c), "p": bf["p"]})
        if hp.get("suspect"):
            heap_cols.append({"column": str(c), "share_multiple_of_5": hp["share_multiple_of_5"]})
    if digit_cols:
        flags.append({"test": "last-digits", "hint": "medium" if len(digit_cols) >= 2 else "low",
                      "issue": f"last digits far from uniform in {len(digit_cols)} measured column(s): "
                               + ", ".join(d["column"] for d in digit_cols[:8]),
                      "evidence": digit_cols[:8], "settle": "Compare with the same variable in a public source and with the other arm."})
    if benford_cols:
        flags.append({"test": "benford", "hint": "low",
                      "issue": "first digits deviate from Benford in " + ", ".join(b["column"] for b in benford_cols[:8]),
                      "evidence": benford_cols[:8], "settle": "Compare with the same variable in the official series."})
    if heap_cols:
        flags.append({"test": "heaping", "hint": "low",
                      "issue": "heaping on multiples of 5 in " + ", ".join(h["column"] for h in heap_cols[:8]),
                      "evidence": heap_cols[:8], "settle": "People round, so heaping is honest in survey answers. In measured or administrative data it is not."})
    for imp in impossible(df[cols]):
        flags.append({"test": "impossible-values", "hint": "medium", "issue": f"{imp['column']}: {imp['issue']}",
                      "evidence": imp})
    bal = None
    if treatment and covariates:
        bal = carlisle(df, treatment, covariates)
        if bal.get("suspect"):
            flags.append({"test": "carlisle", "hint": "high",
                          "issue": f"baseline balance is better than randomisation allows (p = {bal['p_too_balanced']})",
                          "evidence": bal, "settle": "Check the protocol for stratification or re-randomisation, which balance by construction."})
    return {"rows": int(len(df)), "columns_checked": len(per_col), "flags": flags, "duplicates": dup,
            "balance": bal, "per_column": per_col}
