"""Falsum, the forger's side: what each way of faking a dataset leaves behind.

Written from the forger's chair. Copy a block of rows to save work, and the block is there twice.
Copy it and add noise so nobody notices, and every copy has one neighbour that is far too close.
Draw the data from a random generator, and it is too normal, too independent and too complete.
Move rows into the winning group, and the file remembers the old order. Delete the rows that hurt,
and the ids have holes. Type over a few totals, and they no longer add up. Each screen looks for one
of those moves, reports the rows, and shows what the headline looks like without them.

Several screens were written against datasets behind retracted papers (tools/dev/real_cases.py runs
them): Shu et al. (2012) and Ariely & Wertenbroch (2002).

References: Simonsohn, Simmons & Nelson, Data Colada 98, 109, 138, 139 (sorting, calcChain, fonts,
uniform change, vanished rounding, twins, retyped grades); Broockman, Kalla & Aronow (2015) on LaCour;
Kuriakose & Robbins (2016) near-duplicate interviews; Facco et al. (2017) TwoNN.
"""

from __future__ import annotations

import math
import re
import zipfile
from bisect import bisect_right
from itertools import combinations
from pathlib import Path

import numpy as np

from econoclast.tesserae.matching import _codes, common_runs, lively, run_length

_ID = re.compile(r"(?:^|[_\s.])(?:id|no|num|nr|index|idx|obs|row|case|subject|respondent|participant|serial|code)"
                 r"(?:$|[_\s.\d])|编号|序号", re.I)
_MAX_ROWS = 200_000


def _numeric(s) -> bool:  # noqa: ANN001
    from pandas.api.types import is_bool_dtype, is_numeric_dtype

    return is_numeric_dtype(s) and not is_bool_dtype(s)


_CODE = re.compile(r"(?:id|code|fips|zip|puma|num)$", re.I)
_WORDS = re.compile(r"(?:paid|aid|said|covid|hybrid|grid|bid|kid|solid|liquid|acid)$", re.I)


def label_like(df, c) -> bool:  # noqa: ANN001
    """An id or an area code (countyid, dcode, puma): its digits and its neighbours mean nothing."""
    name = str(c)
    if _ID.search(name):
        return True
    s = df[c].dropna()
    return bool(_CODE.search(name) and not _WORDS.search(name) and s.nunique() > 20
                and (not _numeric(s) or (s == s.round()).all()))


def derived(df) -> set:  # noqa: ANN001
    """Columns computed from one other column: a square, a log, a unit change. They repeat its oddities."""
    seen: dict[bytes, object] = {}
    out = set()
    for c in df.columns:
        if not _numeric(df[c]):
            continue
        s = df[c]
        whole = s.dropna()
        if len(whole) > 20 and (whole >= 0).all() and (whole == whole.round()).all() and whole.max() > 100 \
                and (np.sqrt(whole) % 1 == 0).mean() > 0.9:
            out.add(c)  # perfect squares
            continue
        key = s.rank(method="dense").fillna(-1).to_numpy().astype(np.int64).tobytes()
        if key in seen:
            out.add(c)
        seen.setdefault(key, c)
    return out


def _structure(df, col, runs_of=None) -> bool:  # noqa: ANN001
    """Whether the design explains a repeat: the column is fixed by a key, or by two (region and year)."""
    n = len(df)
    keys = [c for c in df.columns if c != col and 2 <= df[c].nunique() <= n / 2]
    keys.sort(key=lambda c: df[c].nunique())

    def fixed(by: list) -> bool:
        g = df.groupby(by, dropna=False, observed=True)[col]
        return g.ngroups <= n / 2 and int(g.nunique(dropna=False).max()) <= 1

    return any(fixed([k]) for k in keys[:40]) or any(fixed(list(p)) for p in combinations(keys[:8], 2))


def _overlap(a: tuple[int, int, int], b: tuple[int, int, int]) -> bool:
    return a[1] - a[0] == b[1] - b[0] and a[0] < b[0] + b[2] and b[0] < a[0] + a[2]


def _counts_up(run) -> bool:  # noqa: ANN001
    """Years, waves and ids climb, and start again with the next unit: two units over the same years are no copy."""
    v = run.dropna().astype(float).to_numpy()
    if len(v) < 3 or (v != np.round(v)).any():
        return False
    step = np.diff(v)
    return bool((step >= 0).mean() >= 0.6 and (np.median(step[step > 0]) if (step > 0).any() else 99) <= 5)


def _same_calendar(df, run: tuple[int, int, int], copied: set) -> bool:  # noqa: ANN001
    """The two stretches line up on something else: two places over the same years, or the same places in two years.
    A published figure they share, or one that did not change, looks like this."""
    a, b, k = run
    one, two = df.iloc[a:a + k], df.iloc[b:b + k]
    for c in df.columns:
        if str(c) in copied or one[c].isna().any() or one[c].nunique() <= k / 2:
            continue
        if (not _numeric(df[c]) or label_like(df, c) or _counts_up(one[c])) and (one[c].to_numpy() == two[c].to_numpy()).mean() > 0.9:
            return True
    return False


def copied_blocks(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """Stretches of a column pasted somewhere else in the same file."""
    blocks: list[dict] = []
    for c in df.columns:
        if c in (id_cols or []) or not _numeric(df[c]) or label_like(df, c) or not 4 <= df[c].nunique() or df[c].nunique() > 0.999 * len(df) and not _numeric(df[c]):
            continue
        x = _codes(df[c].where(df[c].notna(), None))[0]
        k = run_length(x)
        if not k or k > len(x) / 4:
            continue
        runs = [r for r in common_runs(x, None, k) if lively(df[c].iloc[r[0]:r[0] + r[2]])
                and not (_numeric(df[c]) and _counts_up(df[c].iloc[r[0]:r[0] + r[2]]))]
        if not runs or _structure(df, c):
            continue
        for r in runs[:200]:
            home = next((b for b in blocks if _overlap(b["run"], r)), None)
            if home:
                home["columns"].append(str(c))
                home["run"] = max(home["run"], r, key=lambda v: v[2])
            else:
                blocks.append({"run": r, "columns": [str(c)]})
    blocks.sort(key=lambda b: (-len(set(b["columns"])), -b["run"][2]))
    return [{"rows": [b["run"][0], b["run"][0] + b["run"][2] - 1], "repeated_at": [b["run"][1], b["run"][1] + b["run"][2] - 1],
             "length": b["run"][2], "columns": sorted(set(b["columns"])),
             "same_calendar": _same_calendar(df, b["run"], set(b["columns"])) if n < 40 else False} for n, b in enumerate(blocks)]


def _families(df, id_cols: list[str] | None = None, least: int = 2) -> dict[str, list]:  # noqa: ANN001
    """Columns that repeat one measurement: names equal but for their number (minutes1, minutes2, minutes3)."""
    out: dict[str, list] = {}
    for c in df.columns:
        if c in (id_cols or []) or not _numeric(df[c]) or df[c].nunique() < 5:
            continue
        stem = re.sub(r"\d+", "#", str(c))
        if "#" in stem and sum(ch.isalpha() for ch in stem) >= 3:
            out.setdefault(stem, []).append(c)
    return {k: v for k, v in out.items() if len(v) >= least}


def noisy_copies(df, id_cols: list[str] | None = None, treatment: str = "", outcome: str = "") -> dict:  # noqa: ANN001
    """Rows copied and then jittered, in the whole file or in one family of columns (the baseline readings of
    every car) when the noise only spared that."""
    best = _jittered_twins(df, id_cols, treatment, outcome)
    for cols in _families(df, id_cols, 3).values():
        for k in range(len(cols), 2, -1):
            part = df[cols[:k]].dropna()
            if 40 <= len(part) < len(df) or k == len(cols) and len(part) >= 40:
                found = _jittered_twins(part, None, "", "", least=40)
                if found.get("suspect") and (not best.get("suspect") or found["p"] < best["p"]):
                    best = found
    return best


def _unit(sub, ranks: np.ndarray) -> np.ndarray:  # noqa: ANN001
    """The unit a panel follows, when nobody named it: rows of one country or one firm resemble each other."""
    n = len(sub)
    rng = np.random.default_rng(0)
    apart = float(np.median(np.abs(ranks[rng.integers(0, n, 2000)] - ranks[rng.integers(0, n, 2000)]).mean(axis=1)))
    best, close = np.arange(n), 0.6
    for c in sub.columns:
        if not 5 <= sub[c].nunique() <= n / 2:
            continue
        codes = sub[c].astype(str).factorize()[0]
        order = np.argsort(codes, kind="stable")
        next_to = np.flatnonzero(codes[order][1:] == codes[order][:-1])
        if len(next_to) < 0.3 * n:
            continue
        pick = rng.choice(next_to, min(2000, len(next_to)), replace=False)
        within = float(np.median(np.abs(ranks[order[pick]] - ranks[order[pick + 1]]).mean(axis=1))) / max(apart, 1e-9)
        if within < close:
            best, close = codes, within
    return best


def _jittered_twins(df, id_cols, treatment, outcome, least: int = 60) -> dict:  # noqa: ANN001
    """In honest data the ratio of the distances to a row's first and second neighbour follows a power law set by
    the dimension of the data; a jittered copy sits absurdly close."""
    from scipy.spatial import cKDTree
    from scipy.stats import binom

    skip = {*(id_cols or []), treatment, outcome}
    twice = derived(df)
    cols = [c for c in df.columns if c not in skip and c not in twice and _numeric(df[c]) and not label_like(df, c)
            and df[c].nunique() >= 5 and df[c].notna().mean() > 0.9]
    fine = [c for c in cols if df[c].nunique() >= 0.3 * len(df)]
    sub = df[cols].dropna()
    if len(fine) < 3 or not least <= len(sub) <= 50_000:
        return {"ran": False, "reason": "needs 60+ rows and three finely measured columns"}
    ranks = sub.rank().to_numpy() / len(sub)  # ranks: skewed columns and outliers cannot dominate
    unit = df.loc[sub.index, id_cols[0]].to_numpy() if id_cols and id_cols[0] in df.columns else _unit(df.loc[sub.index], ranks)
    dist, near = cKDTree(ranks).query(ranks, k=min(12, len(sub) - 1))
    other = unit[near] != unit[:, None]  # later waves of the same unit are supposed to be close
    other[:, 0] = False
    enough = other.sum(axis=1) >= 3
    at = np.arange(len(dist))
    order = np.argsort(~other, axis=1, kind="stable")[:, :3]  # the first three neighbours from another unit
    first = np.where(enough, order[:, 0], 0)
    d1, d2, d3 = dist[at, first], dist[at, order[:, 1]], dist[at, order[:, 2]]
    ok = enough & (d1 > 0) & (d2 > 0) & (d3 > 0)
    if ok.sum() < min(50, least):
        return {"ran": False, "reason": "too few comparable rows"}
    ratio = d1[ok] / d2[ok]
    # Dimension from the first pair of neighbours and from the second pair, where a single twin cannot distort it.
    # An honest file gives both about the same; a file made of twins collapses the first.
    near_dim = math.log(2) / max(1e-9, -math.log(float(np.median(ratio))))
    next_dim = math.log(2) / max(1e-9, -2 * math.log(float(np.median(d2[ok] / d3[ok]))))
    dim = max(1.0, next_dim if near_dim < 0.6 * next_dim else near_dim)
    tail = ratio ** dim  # uniform on (0, 1) for honest rows
    p, cut, hits = min(((float(binom.sf(int((tail < c).sum()) - 1, int(ok.sum()), c)), c, np.flatnonzero(ok)[tail < c])
                        for c in (1e-2, 1e-3, 1e-4)), key=lambda r: r[0])
    # Zeros and top codes sit on top of each other without anybody copying: a twin has to agree on values few others have.
    rare = np.column_stack([(sub[c].map(sub[c].value_counts()) <= max(3, 0.01 * len(sub))).to_numpy() for c in cols])
    hits = np.array([i for i in hits if (rare[i] & rare[near[i, first[i]]]).sum() >= min(3, len(fine))], int)
    expected = cut * int(ok.sum())
    p = max(p, float(binom.sf(len(hits) - 1, int(ok.sum()), cut))) if len(hits) else 1.0
    rows = [[int(sub.index[i]), int(sub.index[near[i, first[i]]])] for i in hits]
    apart = [abs(int(i) - int(near[i, first[i]])) for i in hits]
    drift = np.abs(np.diff(ranks, axis=0)).mean()  # a random order moves a third of the way from row to row
    if len(apart) and np.median(apart) <= 2 and drift < 0.1:
        return {"ran": False, "reason": "a series over time: each period looks like the one before"}
    return {"ran": True, "columns": [str(c) for c in cols], "dimension": round(dim, 1), "rows_checked": int(ok.sum()),
            "suspicious_rows": len(hits), "expected": round(expected, 2), "p": p,
            "pairs": rows[:60], "suspect": p < 1e-7 and len(hits) >= max(5, 8 * expected)}


def jittered_grid(series) -> dict | None:  # noqa: ANN001
    """Whole or rounded numbers with a little noise on top: the values cluster around the grid without sitting on it."""
    s = series.dropna().astype(float)
    if len(s) < 80 or s.nunique() < 40:
        return None
    often = s.value_counts(normalize=True)
    every = s[~s.isin(often.index[often > 0.05])].to_numpy()  # zeros and top codes are one point, not a grid
    for g in (1.0, 5.0, 10.0, 100.0, 0.5):
        x = every[np.abs(np.round(every / g)) >= 1]  # small numbers crowd around zero by themselves
        if len(x) < max(80, 0.5 * len(s)) or np.ptp(x) < 8 * g:
            continue
        steps, seen = np.unique(np.round(x / g), return_counts=True)
        side = (x / g - np.round(x / g))[np.abs(x / g - np.round(x / g)) > 1e-9]
        if (seen >= 3).sum() < 6 or not len(side) or not 0.35 < (side > 0).mean() < 0.65:
            continue  # months tacked onto a year and prices of 1,995 fall on one side only; noise falls on both
        apart, often_ = np.unique(np.round(np.abs(side), 6), return_counts=True)
        if len(apart) < 8 or often_.max() > 0.35 * len(side):
            continue  # one favourite distance is a price ending or a unit, not noise
        phase = 2 * np.pi * x / g
        r = math.hypot(np.cos(phase).mean(), np.sin(phase).mean())
        off = np.abs(x / g - np.round(x / g)) * g
        exact = float((off < np.maximum(1e-9 * max(1.0, np.abs(x).max()), 3e-6 * np.abs(x))).mean())  # single precision
        if len(x) * r ** 2 > 30 and r > 0.33 and exact < 0.2 and float(np.cos(phase).mean()) > 0.9 * r:
            return {"grid": g, "share_exactly_on_grid": round(exact, 3), "noise_sd": round(float(np.sqrt((off ** 2).mean())), 4),
                    "strength": round(r, 3)}
    return None


def generated(df, id_cols: list[str] | None = None) -> dict | None:  # noqa: ANN001
    """Columns straight out of a random number generator: textbook normal or uniform, unrelated, nothing missing."""
    from scipy import stats

    cols = [c for c in df.columns if c not in (id_cols or []) and _numeric(df[c]) and not _ID.search(str(c))
            and df[c].nunique() >= 0.5 * len(df)]
    if len(df) < 300 or len(cols) < 4:
        return None
    shapes = {}
    for c in cols[:40]:
        x = df[c].dropna().astype(float).to_numpy()
        if len(x) < 300 or x.std() == 0:
            continue
        if stats.normaltest(x).pvalue > 0.05:
            shapes[c] = "normal"
        elif stats.kstest((x - x.min()) / np.ptp(x), "uniform").pvalue > 0.05:
            shapes[c] = "uniform"
    if len(shapes) < 4 or len(shapes) < 0.7 * len(cols[:40]):
        return None
    r = np.abs(df[list(shapes)].corr().to_numpy()[np.triu_indices(len(shapes), 1)])
    loose = float((r < 1.96 / math.sqrt(len(df))).mean())
    complete = float(df[list(shapes)].notna().all(axis=1).mean())
    if loose < 0.8:
        return None
    return {"columns": {str(k): v for k, v in shapes.items()}, "share_of_unrelated_pairs": round(loose, 3),
            "share_complete_rows": round(complete, 3)}


def _whole_groups(key, held) -> bool:  # noqa: ANN001
    """The link holds in every row of some groups and in none of the others."""
    share = held.groupby(key).mean()
    return len(share) > 1 and bool(((share > 0.98) | (share < 0.05)).all()) and bool((share > 0.98).any())


def linked_columns(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """A column that equals another one plus, or times, a constant for part of the file."""
    n = len(df)
    cols = [c for c in df.columns if c not in (id_cols or []) and _numeric(df[c]) and not label_like(df, c)
            and df[c].nunique() >= 0.4 * n]
    keys = [c for c in df.columns if 2 <= df[c].nunique() <= min(100, n / 5)]
    out = []
    if n < 40:
        return out
    for a, b in combinations(cols[:40], 2):
        both = df[[a, b]].dropna().astype(float)
        if len(both) < 40:
            continue
        both = both[(both[a] != 0) & (both[b] != 0)]  # nothing times anything is nothing
        if len(both) < 40:
            continue
        x, y = both[a].to_numpy(), both[b].to_numpy()
        for kind, link in (("shift", np.round(y - x, 7)),
                           ("ratio", np.array([float(f"{v:.6g}") for v in np.divide(y, x, out=np.full_like(y, np.nan), where=x != 0)]))):
            values, counts = np.unique(link[np.isfinite(link)], return_counts=True)
            if not len(counts):
                continue
            top = int(counts.max())
            rival = int(np.sort(counts)[-2]) if len(counts) > 1 else 0
            if max(8, 0.03 * len(both)) <= top < 0.995 * len(both) and top >= 5 * max(1, rival):
                value = float(values[counts.argmax()])
                held = both[a].notna() & (link == value)
                if any(_whole_groups(df.loc[both.index, k], held) for k in keys):
                    break  # the base year of a deflator, the first wave: a rule, not a hand
                out.append({"columns": [str(a), str(b)], "kind": "same" if value == (kind == "ratio") else kind,
                            "value": value, "rows": top, "of": len(both),
                            "first_rows": [int(i) for i in both.index[link == value][:20]]})
                break
    return out


def shifted_copies(df, treatment: str = "", outcome: str = "", id_cols: list[str] | None = None) -> dict | None:  # noqa: ANN001
    """Respondents copied whole, with the answer that matters moved by the same amount."""
    skip = {*(id_cols or []), treatment}
    cols = [c for c in df.columns if c not in skip and not _ID.search(str(c))]
    targets = [outcome] if outcome in df.columns else [c for c in cols if _numeric(df[c]) and df[c].nunique() >= 5
                                                       and not re.search(r"year|wave|month|date|week|round|period", str(c), re.I)][:40]
    if len(cols) < 4 or len(df) > 100_000:
        return None
    alike = {c: float(((df[c].value_counts(dropna=False) / len(df)) ** 2).sum()) for c in cols}
    best = None
    others: dict = {}

    def one_apart(c) -> int:  # noqa: ANN001
        """Pairs of rows that agree on everything but this column."""
        if c not in others:
            size = df.groupby([k for k in cols if k != c], dropna=False, observed=True, sort=False).size()
            others[c] = int((size == 2).sum())
        return others[c]

    for y in targets:
        keys = [c for c in cols if c != y]
        if math.prod(alike[c] for c in keys) * len(df) ** 2 / 2 > 1e-3:
            continue  # coarse answers: two people can agree on everything by chance
        g = df.groupby(keys, dropna=False, observed=True, sort=False)[y]
        if g.ngroups < 0.7 * len(df):
            continue
        pairs, shifts = [], []
        for _, s in g:
            if len(s) == 2 and s.notna().all() and s.iloc[0] != s.iloc[1]:
                pairs.append([int(i) for i in s.index])
                shifts.append(round(abs(float(s.iloc[1]) - float(s.iloc[0])), 7))
        if len(pairs) < 5 or len(cols) <= 60 and len(pairs) < 3 * max((one_apart(c) for c in cols if c != y), default=0):
            continue  # on a short form people differ in one answer all the time, and in any answer
        if np.mean([abs(a - b) <= 2 for a, b in pairs]) > 0.8:
            continue  # brothers and sisters listed one after another, numbered 1, 2, 3
        values, counts = np.unique(shifts, return_counts=True)
        found = {"column": str(y), "pairs": len(pairs), "common_shift": float(values[counts.argmax()]),
                 "share_with_common_shift": round(float(counts.max() / len(pairs)), 3), "rows": pairs[:40]}
        if best is None or len(pairs) > best["pairs"]:
            best = found
    return best


def _decimals(x: np.ndarray) -> int:
    text = [repr(float(v)) for v in x[:400]]
    return max((len(t.split(".")[1]) if "e" not in t and not t.endswith(".0") else 0) for t in text)


def broken_formulas(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """A computed column (a grade, an index, a payment) that follows one exact formula of its neighbours, except in
    the rows where somebody typed over the result. Least absolute deviations find the formula through the edits."""
    from scipy.optimize import linprog

    cols = [c for c in df.columns if c not in (id_cols or []) and _numeric(df[c]) and not _ID.search(str(c))
            and df[c].notna().mean() > 0.9 and df[c].nunique() >= 2]
    n = len(df)
    if n < 40 or len(cols) < 3:
        return []
    out: list[dict] = []
    tried = [c for c in cols if df[c].nunique() >= max(10, 0.1 * min(n, 300))]
    ranked = df[cols].rank().corr().fillna(0)
    for y in tried[-25:]:
        spot = cols.index(y)
        beside = sorted((c for c in cols if c != y), key=lambda c: abs(cols.index(c) - spot))
        near = beside[:10] + sorted(beside[10:], key=lambda c: -abs(alike[c]))[:6] if (alike := ranked[y]) is not None else beside[:14]
        full = df[[y, *near]].dropna().astype(float)
        if len(full) < 40:
            continue
        some = full if len(full) <= 300 else full.sample(300, random_state=0)
        scale = full.std().replace(0, 1.0)
        a = np.column_stack([some[c] / scale[c] for c in near] + [np.ones(len(some))])
        b = (some[y] / scale[y]).to_numpy()
        m, k = a.shape
        fit = linprog(np.r_[np.zeros(k), np.ones(2 * m)], A_eq=np.hstack([a, np.eye(m), -np.eye(m)]), b_eq=b,
                      bounds=[(None, None)] * k + [(0, None)] * 2 * m, method="highs", options={"time_limit": 3.0})
        if fit.x is None:
            continue
        beta = fit.x[:k]
        used = [c for c, v in zip(near, beta, strict=False) if abs(v) > 1e-6]
        places = _decimals(full[y].to_numpy())
        loose = min(0.51 * 10.0 ** -places, 0.02 * float(scale[y])) if places <= 4 else 1e-6 * float(scale[y])
        made = (np.column_stack([full[c] / scale[c] for c in near] + [np.ones(len(full))]) @ beta) * float(scale[y])
        gap = full[y].to_numpy() - made
        close = np.abs(gap) <= 4 * loose
        if places <= 4 and close.sum() > 2 * k:  # a rounded total: polish the formula on every row that follows it
            terms = np.column_stack([full[c] / scale[c] for c in used] + [np.ones(len(full))])
            better = np.linalg.lstsq(terms[close], full[y].to_numpy()[close], rcond=None)[0]
            again = full[y].to_numpy() - terms @ better
            if (np.abs(again) <= loose + 1e-9).sum() > (np.abs(gap) <= loose + 1e-9).sum():
                gap, made = again, terms @ better
                beta = np.zeros(k)
                beta[[near.index(c) for c in used]], beta[-1] = better[:-1] / float(scale[y]), better[-1] / float(scale[y])
        exact = np.abs(gap) <= 1.05 * loose + 1e-9
        kept, odd = full[y][exact], np.flatnonzero(~exact)
        if len(used) < 2 or not 3 <= len(odd) <= 0.2 * len(full) or exact.sum() < max(20, 2 * (len(used) + 1)):
            continue  # more exceptions than that is a second rule, not a hand
        if (np.abs(gap[odd]) < 0.02 * float(scale[y])).mean() > 0.2:
            continue  # rounding, not retyping
        if kept.nunique() < 10 or kept.value_counts(normalize=True).iloc[0] > 0.5:
            continue
        busy = [c for c in used if (full[c][exact] != full[c].mode().iloc[0]).mean() > 0.05]
        if len(busy) < 2:
            continue  # one column plus a flag that is off in the rows that fit: a sum of two parts needs two parts
        rest = df.loc[full.index[odd], [c for c in df.columns if c not in (y, *used) and _numeric(df[c])]].astype(float)
        if len(rest.columns) and (np.abs(rest.to_numpy() - gap[odd][:, None]) <= loose + 1e-9).mean(axis=0).max() > 0.8:
            continue  # the difference is another column: a part of the sum we had not seen
        whole = float(np.mean(np.abs(gap[odd] - np.round(gap[odd])) < 0.01))
        if len(odd) > 60 and whole < 0.8:
            continue  # hundreds of exceptions follow a rule nobody wrote down
        out.append({"column": str(y), "formula": {str(c): round(float(v * scale[y] / scale[c]), 6)
                                                  for c, v in zip(near, beta, strict=False) if abs(v) > 1e-6},
                    "constant": round(float(beta[-1] * scale[y]), 6), "rows_that_follow_it": int(exact.sum()), "of": len(full), "broken": len(odd),
                    "broken_rows": [int(full.index[i]) for i in odd[:60]], "gaps": [round(float(gap[i]), 4) for i in odd[:60]],
                    "share_of_gaps_that_are_whole_numbers": round(whole, 2), "_formula_value": {int(full.index[i]): float(made[i]) for i in odd}})
    # one broken identity shows up once for every column in it: keep the version that breaks in the fewest rows, last column first
    out.sort(key=lambda f: (len(f["broken_rows"]), -cols.index(next(c for c in cols if str(c) == f["column"]))))
    kept_: list[dict] = []
    for f in out:
        if not any({f["column"], *f["formula"]} & {g["column"], *g["formula"]} for g in kept_):
            kept_.append(f)
    return kept_


def _linked_pairs(df, id_cols: list[str] | None, least: int):  # noqa: ANN001, ANN202
    """Two readings of the same quantity: same scale, and one predicts the other."""
    cols = [c for c in df.columns if c not in (id_cols or []) and _numeric(df[c]) and not _ID.search(str(c))
            and df[c].notna().sum() >= least and df[c].nunique() >= 0.3 * df[c].notna().sum()][:30]
    for a, b in combinations(cols, 2):
        both = df[[a, b]].dropna().astype(float)
        if len(both) < least:
            continue
        x, y = both[a].to_numpy(), both[b].to_numpy()
        mx, my = np.median(np.abs(x)), np.median(np.abs(y))
        if min(mx, my) <= 0 or max(mx, my) > 5 * min(mx, my) or np.corrcoef(x, y)[0, 1] < 0.3:
            continue
        yield a, b, x, y, both.index


def flat_changes(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """Change between two readings that is spread evenly from nothing to a ceiling, and never beyond: the shape of
    RANDBETWEEN, not of people. Real change bunches up and has a tail."""
    from scipy import stats

    out = []
    for a, b, x, y, _ in _linked_pairs(df, id_cols, 500):
        d = y - x
        low, high = float(d.min()), float(d.max())
        if high - low <= 0 or len(np.unique(d)) < 100:
            continue
        p = float(stats.kstest((d - low) / (high - low), "uniform").pvalue)
        if p > 0.05:
            out.append({"columns": [str(a), str(b)], "rows": len(d), "smallest_change": low, "largest_change": high,
                        "p_uniform": round(p, 3), "in_the_top_tenth_of_the_range": int((d > low + 0.9 * (high - low)).sum())})
    return out


def vanished_rounding(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """People who rounded the first reading and all became exact in the second."""
    from scipy.stats import binom

    out, seen = [], set()
    for a, b, x, y, _ in _linked_pairs(df, id_cols, 200):
        if (x != np.round(x)).any() or (y != np.round(y)).any() or np.corrcoef(x, y)[0, 1] < 0.6:
            continue  # a house price and an income are not two readings of one thing
        for unit in (1000, 100, 10):
            if min(np.median(np.abs(x)), np.median(np.abs(y))) < 20 * unit or len(x) < 20 * unit / 10:
                continue
            hits = {c: int((v % unit == 0).sum()) for c, v in ((a, x), (b, y))}
            p = {c: float(binom.sf(h - 1, len(x), 1 / unit)) for c, h in hits.items()}
            for round_, plain in ((a, b), (b, a)):
                if p[round_] < 1e-9 and hits[round_] >= 3 * max(1, hits[plain]) and p[plain] > 0.05 and plain not in seen:
                    seen.add(plain)
                    out.append({"rounded": str(round_), "not_rounded": str(plain), "multiple_of": unit, "rows": len(x),
                                "multiples_in_rounded": hits[round_], "multiples_in_the_other": hits[plain],
                                "expected_by_chance": round(len(x) / unit, 1)})
    return out


_GUESSED = re.compile(r"minute|hour|time.?spent|spent|estimate|guess|duration|分钟|小时|时长", re.I)
_CLOCKED = re.compile(r"second|(?:^|[_\W])(?:sec|secs|ms|msec|timer|latency|rt)(?:$|[_\W\d])|page.?time|秒|计时", re.I)  # a machine timed it


def unrounded_guesses(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """Minutes, hours and guesses people gave from memory, with no more round numbers than a die would throw."""
    from scipy.stats import binom

    out = []
    families = _families(df, id_cols, 1) or {}
    single = {str(c): [c] for c in df.columns if _numeric(df[c]) and c not in {x for v in families.values() for x in v}}
    for name, cols in {**families, **single}.items():
        if not _GUESSED.search(name) or _CLOCKED.search(name):
            continue
        x = np.concatenate([df[c].dropna().astype(float).to_numpy() for c in cols])
        x = x[x >= 10]
        if len(x) < 100 or (x != np.round(x)).any() or np.ptp(x) < 20:
            continue
        fives = int((x % 5 == 0).sum())
        if float(binom.cdf(fives, len(x), 0.35)) < 0.001:
            out.append({"columns": [str(c) for c in cols], "answers": len(x), "multiples_of_5": fives,
                        "expected_from_a_random_generator": round(len(x) / 5, 1)})
    return out


def answer_twins(df, treatment: str = "", id_cols: list[str] | None = None) -> dict | None:  # noqa: ANN001
    """People who gave the same numbers three questions running, again and again: a block of answers was reused and
    the columns around it were filled in fresh. The giveaway is a constant step between the twins."""
    from scipy.stats import poisson

    n = len(df)
    cols = [c for c in df.columns if c not in {*(id_cols or []), treatment} and _numeric(df[c]) and df[c].nunique() >= 5
            and df[c].notna().mean() > 0.9 and not _ID.search(str(c))]
    if n < 30 or n > 20_000 or len(cols) < 4:
        return None

    def number(c) -> np.ndarray | None:  # noqa: ANN001
        v = df[c].astype(str).str.extract(r"(\d+)$")[0].astype(float)
        return v.to_numpy() if v.notna().all() and v.nunique() > 0.9 * n else None

    ids = next((v for c in [*(id_cols or []), *(c for c in df.columns if _ID.search(str(c)))] if c in df.columns
                and (v := number(c)) is not None), np.arange(n, dtype=float))
    alike = {c: float((df[c].value_counts() ** 2).sum() - n) / 2 for c in cols}  # pairs that agree on one column
    best = None
    for i in range(len(cols) - 2):
        a, b, c = trio = cols[i:i + 3]
        if (df[trio].nunique() < 0.15 * min(n, 200)).any():
            continue
        groups = [g.index.to_numpy() for _, g in df.dropna(subset=trio).groupby(trio, observed=True) if len(g) > 1]
        pairs = [(int(g[j]), int(g[j + 1])) for g in groups for j in range(len(g) - 1)]
        if len(pairs) < 4 or len(pairs) > n / 2:
            continue
        # chance, granting the authors that neighbouring answers go together
        ab = float((df.groupby([a, b], observed=True).size() ** 2).sum() - n) / 2
        bc = float((df.groupby([b, c], observed=True).size() ** 2).sum() - n) / 2
        chance = max(ab * bc / max(alike[b], 1e-9), math.prod(alike[k] for k in trio) / (n * (n - 1) / 2) ** 2)
        steps = np.abs([ids[q] - ids[p] for p, q in pairs])
        value, count = np.unique(steps, return_counts=True)
        same = int(count.max())
        odds = float(poisson.sf(len(pairs) - 1, chance))
        if (steps == 0).mean() > 0.5:
            continue  # the same id twice is the same person
        lockstep = same >= 4 and same >= 0.6 * len(pairs) and value[count.argmax()] != 1  # next to each other: one place
        if not (lockstep and odds < 0.05 or odds < 1e-12 and len(pairs) >= 10) or any(_structure(df, k) for k in trio):
            continue
        full = df[trio].dropna().astype(float).to_numpy()
        if np.linalg.matrix_rank(full - full.mean(axis=0), tol=1e-6 * np.abs(full).max() * math.sqrt(len(full))) < 3:
            continue  # the third is computed from the other two
        rows = sorted({r for p in pairs for r in p})
        found = {"columns": [str(k) for k in trio], "pairs": len(pairs), "people": len(rows), "expected_pairs": round(chance, 2),
                 "step_between_twins": float(value[count.argmax()]), "pairs_with_that_step": same, "rows": rows[:80],
                 "p": odds}
        if treatment in df.columns:
            found["arms"] = {str(k): f"{int(v)} of {int((df[treatment] == k).sum())}"
                             for k, v in df.loc[rows, treatment].value_counts().items()}
        if best is None or found["pairs"] > best["pairs"]:
            best = found
    return best


def strangers(df, id_cols: list[str] | None = None, treatment: str = "") -> list[dict]:  # noqa: ANN001
    """The same measurement taken again and again on the same people, and the readings do not know each other."""
    out = []
    for stem, cols in _families(df, id_cols, 3).items():
        part = df[cols].astype(float)
        level = part.mean() / part.std().replace(0, np.nan)
        if (level < 1).any() or part.std().max() > 3 * part.std().min() \
                or any((part[c] == part[c].mode().iloc[0]).mean() > 0.4 for c in cols if part[c].notna().any()) \
                or any(abs(part[b].corr(part[a].shift(1))) > 0.95 for a, b in zip(cols, cols[1:], strict=False)):
            continue  # growth rates, dummies times a value, lags of one series: not one thing measured again
        if treatment in df.columns:
            part = part - part.groupby(df[treatment]).transform("mean")
        if part.notna().all(axis=1).sum() < max(40, 0.9 * len(df)):
            continue  # a second car or a third child is another object, not another reading
        r = part.corr().to_numpy()[np.triu_indices(len(cols), 1)]
        if np.isfinite(r).all() and r.mean() < 0.2 and r.max() < 0.45:
            out.append({"columns": [str(c) for c in cols], "stem": stem, "correlations": [round(float(v), 2) for v in r],
                        "mean": round(float(r.mean()), 2), "rows": int(part.notna().all(axis=1).sum())})
    return out


def twin_halves(a: np.ndarray, b: np.ndarray, splits: int = 200) -> dict:
    """Two equally large sets of numbers, sorted and laid side by side. Two honest halves of one file drift apart;
    a copy with noise follows its original rank by rank."""
    size = min(len(a), len(b))
    rng = np.random.default_rng(20260101)
    if len(a) != size:
        a = np.sort(rng.choice(a, size, replace=False))
    if len(b) != size:
        b = np.sort(rng.choice(b, size, replace=False))
    gaps = np.sort(b) - np.sort(a)
    apart = float(np.abs(gaps - np.median(gaps)).mean())
    pool, honest = np.r_[a, b], []
    for _ in range(splits):
        mix = rng.permutation(pool)
        g = np.sort(mix[:size]) - np.sort(mix[size:])
        honest.append(float(np.abs(g - np.median(g)).mean()))
    return {"n": size, "gap_between_ranks": [round(float(gaps.min()), 4), round(float(gaps.max()), 4)], "mean_drift": round(apart, 4),
            "smallest_drift_in_random_splits": round(min(honest), 4), "splits": splits, "suspect": apart < 0.5 * min(honest)}


def _misfits(codes: np.ndarray) -> np.ndarray:
    """The fewest rows to lift out so that the rest is in order (ascending)."""
    tails: list[int] = []
    at: list[int] = []
    back = np.full(len(codes), -1)
    for i, v in enumerate(codes.tolist()):
        j = bisect_right(tails, v)
        back[i] = at[j - 1] if j else -1
        if j == len(tails):
            tails.append(v)
            at.append(i)
        else:
            tails[j] = v
            at[j] = i
    keep = np.zeros(len(codes), bool)
    i = at[-1] if at else -1
    while i >= 0:
        keep[i] = True
        i = back[i]
    return np.flatnonzero(~keep)


def out_of_sequence(df, id_cols: list[str] | None = None, treatment: str = "") -> list[dict]:  # noqa: ANN001
    """A file sorted by id, overall or within groups, except for a few rows somebody moved or typed in."""
    n = len(df)
    if n < 30:
        return []
    out = []

    def id_like(c) -> bool:  # noqa: ANN001
        s = df[c].dropna()
        if len(s) < 0.95 * n or s.nunique() < 0.9 * n or not _numeric(s) and not s.astype(str).str.contains(r"\d").mean() > 0.9:
            return False
        if c in (id_cols or []) or _ID.search(str(c)):
            return True
        return _numeric(s) and bool((s == s.round()).all()) and float(s.max() - s.min()) <= 5 * n

    groups = [c for c in dict.fromkeys([treatment, *df.columns]) if c in df.columns and 2 <= df[c].nunique() <= n / 15]
    groups = [g for g in groups if int((df[g].astype(str) != df[g].astype(str).shift()).sum()) == df[g].nunique(dropna=False)]
    for c in [c for c in df.columns if id_like(c)]:
        codes = df[c].rank(method="dense").fillna(-1).to_numpy()
        best = min((_misfits(codes), _misfits(-codes)), key=len)
        within = ""
        if len(best) > 0.08 * n:
            for g in groups[:10]:
                parts = [np.flatnonzero((df[g].astype(str) == v).to_numpy()) for v in df[g].astype(str).unique()]
                lifted = min((np.concatenate([p[_misfits(sign * codes[p])] for p in parts]) for sign in (1, -1)), key=len)
                if len(lifted) <= 0.08 * n:
                    best, within = np.sort(lifted), str(g)
                    break
        if 0 < len(best) <= max(2, 0.08 * n):
            out.append({"sorted_by": str(c), "within": within, "count": len(best),
                        "rows": [int(df.index[i]) for i in best[:60]], "values": [str(df[c].iloc[i]) for i in best[:20]]})
    return out


def id_trouble(df, id_cols: list[str] | None = None) -> dict | None:  # noqa: ANN001
    """Ids used twice, and holes where rows used to be."""
    for c in [*(id_cols or []), *(c for c in df.columns if _ID.search(str(c)))]:
        if c not in df.columns or not _numeric(df[c]):
            continue
        s = df[c].dropna()
        if len(s) < 30 or not (s == s.round()).all() or s.nunique() < 0.9 * len(s):
            continue
        low, high = int(s.min()), int(s.max())
        twice = s[s.duplicated(keep=False)]
        missing = high - low + 1 - s.nunique()
        gone = sorted(set(range(low, high + 1)) - set(s.astype(int)))[:60] if missing <= 0.3 * len(s) else []
        if len(twice) or gone:
            return {"column": str(c), "used_twice": sorted({int(v) for v in twice})[:40], "missing": missing if gone else 0,
                    "missing_ids": gone}
    return None


def near_interviews(df, id_cols: list[str] | None = None) -> dict | None:  # noqa: ANN001
    """Interviews nobody held: respondents who agree on almost every answer (Kuriakose & Robbins)."""
    cols = [c for c in df.columns if c not in (id_cols or []) and 2 <= df[c].nunique() <= 15]
    if len(cols) < 15 or not 60 <= len(df) <= 6000:
        return None
    x = np.column_stack([_codes(df[c].where(df[c].notna(), None))[0] for c in cols])
    best, mate = np.zeros(len(x)), np.zeros(len(x), int)
    for i in range(len(x)):
        same = (x == x[i]).mean(axis=1)
        same[i] = -1
        mate[i] = int(same.argmax())
        best[i] = same[mate[i]]
    typical = float(np.median(best))
    spread = max(float(np.median(np.abs(best - typical))), 1 / len(cols))
    odd = np.flatnonzero((best >= 0.85) & (best > typical + 5 * spread))
    if len(odd) < 4:
        return None
    return {"questions": len(cols), "respondents": len(odd), "typical_best_match": round(typical, 3),
            "pairs": [[int(df.index[i]), int(df.index[mate[i]]), round(float(best[i]), 3)] for i in odd[:40]]}


_PLACE = re.compile(r"vill|hamlet|commun|neighb|school|class|district|county|canton|town|city|ward|parish|munic|cluster|psu|block|site|"
                    r"村|乡|镇|县|区|市|社区|学校|班", re.I)


def no_neighbours(df, id_cols: list[str] | None = None, treatment: str = "") -> list[dict]:  # noqa: ANN001
    """People from one village share its wells, wages and weather. A random number generator does not know who lives
    where, so in its villages neighbours are no more alike than strangers, on any question."""
    from scipy.stats import f as f_dist

    out = []
    for g in df.columns:
        if str(g) == treatment or not _PLACE.search(str(g)):
            continue
        sizes = df[g].value_counts()
        sizes = sizes[sizes >= 4]
        if not 8 <= len(sizes) <= len(df) / 4:
            continue
        part = df[df[g].isin(sizes.index)]
        rho, wobble, ps, names = [], [], [], []
        for c in df.columns:
            if c == g or str(c) == treatment or c in (id_cols or []) or not _numeric(df[c]) or label_like(df, c) or _ID.search(str(c)):
                continue
            s = part[[g, c]].dropna()
            if len(s) < 0.8 * len(part) or s[c].nunique() < 5 or s[c].value_counts(normalize=True).iloc[0] > 0.6:
                continue
            y = s[c].rank()
            by = y.groupby(s[g])
            n, k = by.size(), by.ngroups
            within = float(((y - by.transform("mean")) ** 2).sum()) / (len(y) - k)
            between = float((n * (by.mean() - y.mean()) ** 2).sum()) / (k - 1)
            m = (len(y) - float((n ** 2).sum()) / len(y)) / (k - 1)
            if within <= 0 or between > 20 * within:
                continue  # a trait of the place itself
            rho.append((between - within) / (between + (m - 1) * within))
            wobble.append(math.sqrt(2 / (k * m * max(1.0, m - 1))))
            ps.append(float(f_dist.sf(between / within, k - 1, len(y) - k)))
            names.append(str(c))
        if len(rho) < 6:
            continue
        mean, error = float(np.mean(rho)), float(np.sqrt(np.sum(np.square(wobble)))) / len(rho)
        top = max(mean, 0.0) + 1.96 * error
        if top < 0.012 and min(ps) > 0.05 / len(ps):
            out.append({"group": str(g), "groups": int(len(sizes)), "variables": names, "mean_icc": round(mean, 4),
                        "at_most": round(top, 4), "icc": {c: round(r, 4) for c, r in zip(names, rho, strict=True)}})
    return out


_TIME = re.compile(r"^(?:year|yr|wave|time|period|quarter|qtr|month|date|t|年份?|年度|季度|月份?|时间)$|year$|年份$", re.I)


def _panel(df) -> tuple[object, object] | None:  # noqa: ANN001
    """The time column and the unit column (None for a single series) under which every row is one unit at one time."""
    times = [c for c in df.columns if _TIME.search(str(c)) and _numeric(df[c]) and 6 <= df[c].nunique() and df[c].notna().all()]
    for t in times:
        if df[t].is_unique:
            return t, None
        for u in df.columns:
            if u != t and df[u].notna().all() and 2 <= df[u].nunique() <= len(df) / 5 and not df.duplicated([u, t]).any():
                return t, u
    return None


def filled_gaps(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """Missing years filled in with a ruler: a series that jumps about for years and then moves by exactly the same step,
    or the same percentage, several times running. Dragging a cell down a spreadsheet does that; the economy does not."""
    key = _panel(df)
    if key is None:
        return []
    t, u = key
    out = []
    ordered = df.sort_values([u, t] if u is not None else [t])
    who = ordered[u].to_numpy() if u is not None else np.zeros(len(df))
    when = ordered[t].to_numpy(float)
    same3 = (who[2:] == who[:-2]) & np.isclose(np.diff(when)[1:], np.diff(when)[:-1])
    if same3.sum() < 30:
        return []
    for c in df.columns:
        if c in (t, u) or c in (id_cols or []) or not _numeric(df[c]) or label_like(df, c) or df[c].nunique() < 20:
            continue
        x = ordered[c].astype("Float64").to_numpy("float64", na_value=np.nan)
        unit = 10.0 ** -_decimals(x[np.isfinite(x)][:400])
        best = None
        for kind in ("step", "percentage"):
            if kind == "percentage" and not (np.nanmin(x) > 0):
                continue
            with np.errstate(all="ignore"):
                y = np.log(x) if kind == "percentage" else x
                step = np.diff(y)
                bend = np.abs(np.diff(step))
                grain = 2.01 * (unit / np.abs(x[1:-1]) if kind == "percentage" else unit)  # rounding alone bends this much
            fine = same3 & np.isfinite(bend)
            usual = float(np.median(bend[fine])) if fine.sum() >= 30 else 0.0
            grain = np.broadcast_to(grain, bend.shape)
            straight = fine & (bend <= grain) & (np.abs(step[1:]) > 10 * grain)
            chance = float(np.mean(np.minimum(1.0, grain[fine] / max(usual, 1e-300))))
            if usual <= 0 or chance > 0.05:
                continue  # a series that is smooth by nature, or printed too coarsely to tell
            runs, i = [], 0
            while i < len(straight):
                j = i
                while j < len(straight) and straight[j]:
                    j += 1
                if j - i >= 3:
                    runs.append((i, j + 2))  # points i .. j+1 lie on one line
                i = max(j, i + 1)
            seen, lines = set(), []
            for a, b in runs:
                if (mark := (tuple(when[a:b]), tuple(np.round(x[a:b], 9)))) not in seen:  # a national series repeats in every unit
                    seen.add(mark)
                    ends = (a == 0 or who[a - 1] != who[a], b == len(x) or who[b] != who[b - 1])
                    lines.append({"unit": None if u is None else str(who[a]), "from": float(when[a]), "to": float(when[b - 1]),
                                  "points": b - a, "at_the_edge": bool(any(ends)), "rows": [int(r) for r in ordered.index[a:b]]})
            if lines and len(x) * chance ** 3 < 0.01 * len(lines) and (best is None or len(lines) > len(best["lines"])):
                best = {"column": str(c), "same": kind, "lines": lines, "cells": sum(r["points"] for r in lines),
                        "units": len({r["unit"] for r in lines}), "of_units": int(df[u].nunique()) if u is not None else 1}
        if best and best["cells"] < 0.5 * len(x) and (len(best["lines"]) >= 3 or max(r["points"] for r in best["lines"]) >= 7):
            out.append(best)
    return sorted(out, key=lambda f: -f["cells"])


def carried(df, rows: list[int], treatment: str, outcome: str) -> dict | None:  # noqa: ANN001
    """What the suspicious rows were carrying: the treatment effect with and without them. With several arms, the
    two arms that hold most of the suspicious rows."""
    if not rows or treatment not in df.columns or outcome not in df.columns or not _numeric(df[outcome]) \
            or not 2 <= df[treatment].nunique() <= 8:
        return None
    marked = df.index.isin(rows)
    held = df.loc[marked, treatment].value_counts()
    arms = sorted(df[treatment].dropna().unique(), key=lambda g: -int(held.get(g, 0)))[:2]
    a, b = sorted(arms)

    def effect(d) -> dict | None:  # noqa: ANN001
        x, y = (d.loc[d[treatment] == g, outcome].dropna().astype(float) for g in (a, b))
        if min(len(x), len(y)) < 3:
            return None
        se = math.sqrt(x.var() / len(x) + y.var() / len(y))
        return {"difference": round(float(y.mean() - x.mean()), 5), "t": round(float((y.mean() - x.mean()) / se), 2) if se else None,
                "n": len(x) + len(y)}

    return {"arms": [str(a), str(b)], "all_rows": effect(df), "without_them": effect(df[~marked]),
            "only_them": effect(df[marked]), "rows": len(set(rows))}


# ------------------------------------------------------------------ workbook
def workbook(path: str | Path) -> dict | None:
    """What an .xlsx file remembers. The calculation chain keeps formulas in their old order, so a row that was
    moved still sits between the rows it used to live between."""
    p = Path(path)
    if p.suffix.lower() not in (".xlsx", ".xlsm") or not zipfile.is_zipfile(p):
        return None

    def read(z: zipfile.ZipFile, name: str) -> str:
        try:
            if z.getinfo(name).file_size > 200_000_000:
                return ""
            return z.read(name).decode("utf-8", "replace")
        except KeyError:
            return ""

    with zipfile.ZipFile(p) as z:
        core, chain = read(z, "docProps/core.xml"), read(z, "xl/calcChain.xml")
    history = {k: m.group(1) for k, tag in (("created", "dcterms:created"), ("modified", "dcterms:modified"),
                                            ("creator", "dc:creator"), ("last_modified_by", "cp:lastModifiedBy"))
               if (m := re.search(rf"<{tag}[^>]*>([^<]+)</{tag}>", core))}
    columns: dict[tuple[str, str], list[int]] = {}
    sheet = "1"
    for cell in re.finditer(r"<c\b([^>]*)/?>", chain):
        ref = re.search(r'\br="([A-Z]+)(\d+)"', cell.group(1))
        i = re.search(r'\bi="(\d+)"', cell.group(1))
        sheet = i.group(1) if i else sheet  # the chain only repeats the sheet when it changes
        if ref:
            columns.setdefault((sheet, ref.group(1)), []).append(int(ref.group(2)))
    moved: dict[tuple[str, int], dict] = {}
    for (sheet, col), rows in columns.items():
        for row, before, after in _out_of_turn(rows):
            spot = moved.setdefault((sheet, row), {"sheet": int(sheet), "row": row,
                                                   "used_to_sit_between": sorted((before, after)), "columns": []})
            spot["columns"].append(col)
    return {"history": history, "formula_columns": len(columns), "moved_rows": sorted(moved.values(), key=lambda m: m["row"])[:60]}


def _out_of_turn(rows: list[int]) -> list[tuple[int, int, int]]:
    """Formulas are calculated in the order they were filled in: 17, 18, 19 ... or, when the sheet was sorted by
    group afterwards, several such threads woven together. A row that belongs to no thread was moved by hand, and
    its neighbours in the chain are the rows it used to live between."""
    if len(rows) < 20:
        return []
    best: list[list[int]] = []
    for step in (1, -1):
        threads: list[list[int]] = []
        ends: dict[int, list[int]] = {}
        seen: dict[int, int] = {}
        for i, r in enumerate(rows):
            thread = ends.pop(r - step, None)
            if thread is None or i - seen[r - step] > 12:  # a thread runs on at once, or a few arms later
                thread = []
                threads.append(thread)
            thread.append(r)
            ends[r], seen[r] = thread, i
        if not best or len(threads) < len(best):
            best = threads
    settled = {r for t in best if len(t) >= 4 for r in t}
    loose = [i for i, r in enumerate(rows) if r not in settled]
    if len(settled) < 0.8 * len(rows) or len([t for t in best if len(t) >= 4]) > len(rows) / 10:
        return []
    out = []
    for i in loose:
        before = next((r for r in reversed(rows[:i]) if r in settled), None)
        after = next((r for r in rows[i + 1:] if r in settled), None)
        if before is None or after is None or before - 1 <= rows[i] <= before + 1 or after - 1 <= rows[i] <= after + 1:
            continue  # typed first or last, or still at home
        out.append((rows[i], before, after))
    return out


def fonts(path: str | Path, names: list[str] | None = None) -> list[dict]:
    """Numbers of one column typed in two typefaces: rows pasted in from somewhere else. ``names`` limits the check to
    these headers. Reads .xls (needs xlrd) and .xlsx, first sheet, header in the first row."""
    p = Path(path)
    cells: dict[str, dict[str, list[int]]] = {}
    try:
        if p.suffix.lower() == ".xls":
            import xlrd

            book = xlrd.open_workbook(str(p), formatting_info=True)
            sheet = book.sheet_by_index(0)
            for c in range(sheet.ncols):
                for r in range(1, sheet.nrows):
                    if sheet.cell_type(r, c) in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_DATE):
                        face = book.font_list[book.xf_list[sheet.cell_xf_index(r, c)].font_index].name
                        cells.setdefault(str(sheet.cell_value(0, c)), {}).setdefault(face, []).append(r - 1)
        elif p.suffix.lower() in (".xlsx", ".xlsm") and p.stat().st_size < 30_000_000:
            import openpyxl

            sheet = openpyxl.load_workbook(str(p), data_only=True).worksheets[0]
            head = [str(c.value) for c in sheet[1]]
            for row in sheet.iter_rows(min_row=2):
                for c, cell in enumerate(row[:len(head)]):
                    if isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool):
                        cells.setdefault(head[c], {}).setdefault(cell.font.name or "", []).append(cell.row - 2)
    except Exception:  # noqa: BLE001 - a damaged or protected workbook has nothing to say here
        return []
    out = []
    for name, faces in cells.items():
        total = sum(map(len, faces.values()))
        if names is not None and name not in names or len(faces) < 2 or total < 30:
            continue
        odd = sorted(faces.items(), key=lambda kv: -len(kv[1]))
        rare = total - len(odd[0][1])
        if rare >= max(5, 0.02 * total):
            out.append({"column": name, "fonts": {k: len(v) for k, v in odd}, "_rows": [r for _, v in odd[1:] for r in v],
                        "_main": odd[0][1]})
    return out


# ---------------------------------------------------------------------- scan
def _marks(evidence, rows: list[int], issue: str) -> list[dict]:  # noqa: ANN001
    """Where a flag sits in the file: rows, columns, and a note or the rows it repeats. Spots that belong together share a
    group."""
    if isinstance(evidence, list) and evidence and isinstance(evidence[0], dict) and "repeated_at" in evidence[0]:
        out = []
        for g, b in enumerate(evidence):
            (a, z), (c, e) = b["rows"], b["repeated_at"]
            out += [{"rows": list(range(a, z + 1)), "columns": b["columns"], "same_as": f"{c}-{e}", "group": g},
                    {"rows": list(range(c, e + 1)), "columns": b["columns"], "same_as": f"{a}-{z}", "group": g}]
        return out
    e = evidence if isinstance(evidence, dict) else {}
    if e.get("pairs") and isinstance(e["pairs"], list):
        return [{"rows": [int(a)], "columns": e.get("columns", []), "group": g, "twin_of": str(int(b))}
                for g, p in enumerate(e["pairs"]) for a, b in (p[:2], p[1::-1])]
    if isinstance(evidence, list) and evidence and "lines" in evidence[0]:
        return [{"rows": line["rows"], "columns": [f["column"]], "note": issue, "group": g}
                for g, f in enumerate(evidence) for line in f["lines"] if "rows" in line] or \
            [{"rows": rows, "columns": [f["column"] for f in evidence], "note": issue, "group": 0}]
    columns = e.get("columns") or ([e["column"]] if e.get("column") else [])
    return [{"rows": sorted(set(rows)), "columns": [str(c) for c in columns], "note": issue, "group": 0}] if rows else []


def pd_series(df, values: dict[int, float]):  # noqa: ANN001, ANN201
    """The formula's own value where the file breaks it, on the file's index."""
    import pandas as pd

    return pd.Series(values, dtype=float).reindex(df.index)


def scan(df, *, treatment: str = "", outcome: str = "", id_cols: list[str] | None = None,  # noqa: ANN001
         path: str | Path = "") -> dict:
    """Try every move a forger could have made. Row numbers count data rows from 0 (add 2 for a sheet with a header).
    ``marks`` says where a flag sits, for the marked copy of the file."""
    df = df.reset_index(drop=True).iloc[:_MAX_ROWS]
    ids = [c for c in (id_cols or []) if c in df.columns]
    flags: list[dict] = []

    def flag(test: str, hint: str, issue: str, evidence, rows: list[int] | None = None) -> None:  # noqa: ANN001
        f = {"test": test, "hint": hint, "issue": issue, "evidence": evidence, "_rows": rows or []}
        effect = carried(df, rows or [], treatment, outcome)
        if effect:
            f["effect"] = effect
        if marks := _marks(evidence, rows or [], issue):
            f["marks"] = marks
        flags.append(f)

    if blocks := copied_blocks(df, ids):
        rows = [r for b in blocks for r in range(b["repeated_at"][0], b["repeated_at"][1] + 1)]
        loose = [b for b in blocks if not b["same_calendar"]]
        firm = any(b["length"] >= (12 if len(b["columns"]) > 1 else 20) for b in loose)
        flag("copied-blocks", "high" if firm else "medium",
             f"{len(blocks)} stretch(es) of values appear again elsewhere in the file, the longest {blocks[0]['length']} rows",
             blocks[:20], rows)
    twins = noisy_copies(df, ids, treatment, outcome)
    if twins.get("suspect"):
        flag("noisy-copies", "high", f"{twins['suspicious_rows']} of {twins['rows_checked']} comparable rows have a near-twin "
             f"closer than chance allows (expected {twins['expected']}): copies with noise added", twins,
             [r for p in twins["pairs"] for r in p])
    if same := answer_twins(df, treatment, ids):
        lockstep = same["pairs_with_that_step"] >= 0.6 * same["pairs"] and same["step_between_twins"] != 1
        flag("answer-twins", "high" if lockstep else "medium", f"{same['people']} rows share the same {', '.join(same['columns'])} with another row "
             f"(expected {same['expected_pairs']:g} pairs, found {same['pairs']})"
             + (f"; {same['pairs_with_that_step']} pairs sit exactly {same['step_between_twins']:g} apart" if lockstep else ""),
             same, same["rows"])
    for f in broken_formulas(df, ids)[:4]:
        restored = f.pop("_formula_value")
        rows = f["broken_rows"]
        if treatment in df.columns and f["column"] == outcome:
            before = carried(df, rows, treatment, outcome)
            after = carried(df.assign(**{outcome: df[outcome].astype(float).where(~df.index.isin(restored), pd_series(df, restored))}),
                            rows, treatment, outcome)
            f["effect_as_published"], f["effect_with_the_formula_restored"] = (e and e["all_rows"] for e in (before, after))
        neat = f["share_of_gaps_that_are_whole_numbers"] >= 0.8
        flag("retyped-totals", "high" if neat else "medium",
             f"{f['column']} follows one exact formula of {', '.join(f['formula'])} in {f['rows_that_follow_it']} of {f['of']} rows "
             f"and breaks it in {f['broken']}" + (", every time by a round amount" if neat else ""), f, rows)
        flags[-1]["beside"] = {f"{f['column']} by its own formula": {int(r): float(v) for r, v in restored.items()}}
    if flat := flat_changes(df, ids):
        worst = max(flat, key=lambda f: f["rows"])
        flag("flat-change", "high", f"the change from {worst['columns'][0]} to {worst['columns'][1]} is spread evenly between "
             f"{worst['smallest_change']:g} and {worst['largest_change']:g} and stops there, as a random number generator does"
             + (f"; so are {len(flat) - 1} more pairs of columns" if len(flat) > 1 else ""), flat[:8])
    if gone := vanished_rounding(df, ids):
        flag("vanished-rounding", "medium", f"{gone[0]['multiples_in_rounded']} values of {gone[0]['rounded']} are multiples of "
             f"{gone[0]['multiple_of']}, only {gone[0]['multiples_in_the_other']} of {gone[0]['not_rounded']} "
             f"(chance: {gone[0]['expected_by_chance']:g}): people round, generators do not", gone[:8])
    if exact := unrounded_guesses(df, ids):
        flag("unrounded-guesses", "medium", f"{exact[0]['multiples_of_5']} of {exact[0]['answers']} answers in "
             f"{', '.join(exact[0]['columns'])} are multiples of 5, what a generator gives; people guessing time round most of "
             "their answers", exact)
    for lost in strangers(df, ids, treatment)[:4]:
        flag("unrelated-repeats", "medium", f"{', '.join(lost['columns'])} measure the same people {len(lost['columns'])} times and "
             f"barely correlate (mean r = {lost['mean']:g})", lost)
    copies = shifted_copies(df, treatment, outcome, ids)
    if copies and copies["share_with_common_shift"] >= 0.5:
        flag("shifted-copies", "high", f"{copies['pairs']} pairs of rows are identical except for {copies['column']}, which "
             f"differs by {copies['common_shift']:g} in {copies['share_with_common_shift']:.0%} of them", copies,
             [p[1] for p in copies["rows"]])
    for link in linked_columns(df, ids)[:6]:
        a, b = link["columns"]
        how = {"same": f"{b} repeats {a}", "shift": f"{b} equals {a} plus {link['value']:g}",
               "ratio": f"{b} equals {a} times {link['value']:g}"}[link["kind"]]
        flag("linked-columns", "low" if link["kind"] == "same" else "medium", f"{how} in {link['rows']} of {link['of']} rows, and nowhere else", link, link["first_rows"])
    twice = derived(df)
    grids = {str(c): g for c in df.columns if c not in ids and c not in twice and not label_like(df, c) and _numeric(df[c])
             and (g := jittered_grid(df[c]))}
    if grids:
        flag("noise-on-a-grid", "high", "round numbers with noise added on top in " + ", ".join(list(grids)[:8]), grids)
    if fake := generated(df, ids):
        flag("generated", "medium", f"{len(fake['columns'])} columns look drawn from a random number generator: textbook "
             f"shapes, {fake['share_of_unrelated_pairs']:.0%} of pairs unrelated, {fake['share_complete_rows']:.0%} complete", fake)
    for s in out_of_sequence(df, ids, treatment)[:3]:
        where = f"{s['sorted_by']} within {s['within']}" if s["within"] else s["sorted_by"]
        flag("out-of-sequence", "high" if s["count"] <= 0.03 * len(df) else "medium",
             f"the file is sorted by {where} except for {s['count']} row(s)", s, s["rows"])
    if trouble := id_trouble(df, ids):
        bits = [f"{len(trouble['used_twice'])} id(s) used twice" if trouble["used_twice"] else "",
                f"{trouble['missing']} id(s) missing from the sequence" if trouble["missing"] else ""]
        twice = [int(i) for i in df.index[df[trouble["column"]].isin(trouble["used_twice"])]]
        flag("ids", "medium" if trouble["used_twice"] else "low", f"{trouble['column']}: " + ", ".join(b for b in bits if b), trouble, twice)
    if ruled := filled_gaps(df, ids):
        top = ruled[0]
        flag("filled-gaps", "medium", f"{top['column']} moves by exactly the same {top['same']} for {max(r['points'] for r in top['lines']) - 1} "
             f"periods running in {top['units']} of {top['of_units']} unit(s), {top['cells']} cells in all"
             + (f"; {len(ruled) - 1} more column(s) do it too" if len(ruled) > 1 else "")
             + ": gaps filled in with a ruler. Does the source do that, or did the authors, and do they say so?",
             [{k: (v if k != "lines" else [{a: b for a, b in r.items() if a != "rows"} for r in v[:12]]) for k, v in f.items()}
              for f in ruled[:8]], sorted({r for f in ruled[:8] for line in f["lines"] for r in line["rows"]}))
    for place in no_neighbours(df, ids, treatment)[:2]:
        flag("no-neighbours", "high" if place["at_most"] < 0.01 else "medium", f"people in the same {place['group']} are no more alike "
             f"than strangers on any of {len(place['variables'])} questions (average intraclass correlation {place['mean_icc']}, at most "
             f"{place['at_most']}): real places leave a mark, a random number generator does not", place)
    if pairs := near_interviews(df, ids):
        flag("near-duplicate-interviews", "medium", f"{pairs['respondents']} respondents share nearly every answer with someone "
             "else", pairs, [p[0] for p in pairs["pairs"]])
    book = workbook(path) if path else None
    if book and book["moved_rows"]:
        flag("moved-rows", "high", f"the workbook's calculation chain shows {len(book['moved_rows'])} row(s) that used to sit "
             "somewhere else", book["moved_rows"], [m["row"] - 2 for m in book["moved_rows"]])
    disturbed = {f["test"]: f["_rows"] for f in flags if f["test"] in ("out-of-sequence", "ids", "moved-rows") and f.get("_rows")}
    together = sorted({r for v in disturbed.values() for r in v})
    if len(disturbed) > 1 and len(together) <= 0.15 * len(df):
        effect = carried(df, together, treatment, outcome) or {}
        every, them = effect.get("all_rows"), effect.get("only_them")
        pushing = bool(every and them and them["difference"] * every["difference"] > 0
                       and abs(them["difference"]) > 1.5 * abs(every["difference"]))
        flag("disturbed-rows", "high" if pushing else "medium",
             f"{len(together)} rows were moved, renumbered or entered twice"
             + (f": on their own they show {them['difference']:g}, against {every['difference']:g} in the whole file" if pushing else ""),
             {"rows": together, "from": list(disturbed)}, together)
    for f in (fonts(path, [str(c) for c in df.columns]) if path else [])[:6]:
        other, main = f.pop("_rows"), f.pop("_main")
        x = df[f["column"]].astype(float) if f["column"] in df.columns and _numeric(df[f["column"]]) else None
        issue = f"numbers in {f['column']} are typed in {len(f['fonts'])} fonts: " + ", ".join(f"{v} {k}" for k, v in f["fonts"].items())
        sure = False
        if x is not None and max(other + main) < len(df) and min(len(other), len(main)) >= 100:
            one, two = x.iloc[main].dropna().to_numpy(), x.iloc[other].dropna().to_numpy()
            f["side_by_side"] = twin_halves(one, two)
            sure = f["side_by_side"]["suspect"]
            if sure:
                low, high = f["side_by_side"]["gap_between_ranks"]
                issue += (f"; sorted side by side the two sets differ by {low:g} to {high:g} at every rank, closer than any of "
                          f"{f['side_by_side']['splits']} random splits: one was made from the other")
        f["first_rows_in_the_other_font"] = other[:40]
        flag("mixed-fonts", "high" if sure else "medium", issue, f, [r for r in other if r < len(df)])
    for f in flags:
        f.pop("_rows", None)
    return {"flags": flags, "workbook": book}
