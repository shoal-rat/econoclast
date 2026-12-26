"""Is this somebody else's work? Shared numbers, shared sentences, shared data.

A forger who needs realistic data borrows it: a public survey under a new name, a table from
an older paper, a column with a little noise on top. Each screen here asks for coincidences
that independent work does not produce, and says exactly where they are.
"""

from __future__ import annotations

import math
import re

import numpy as np

_PRIME = np.uint64(0x9E3779B97F4A7C15)
_COPIES = 4  # a run printed more often than this is part of the design (a macro series repeated per unit)


def _codes(*columns) -> list[np.ndarray]:  # noqa: ANN002
    """One integer per distinct value, shared across the columns. A missing value matches nothing."""
    import pandas as pd

    joined = np.concatenate([np.asarray(c, dtype=object) for c in columns])
    codes, _ = pd.factorize(joined)
    gone = codes < 0
    codes = codes.astype(np.int64)
    codes[gone] = -1 - np.arange(gone.sum())
    out, at = [], 0
    for c in columns:
        out.append(codes[at:at + len(c)])
        at += len(c)
    return out


def run_length(a: np.ndarray, b: np.ndarray | None = None, chance: float = 1e-6) -> int | None:
    """How long a shared run must be before luck cannot explain it, given how common each value is."""
    va, ca = np.unique(a, return_counts=True)
    vb, cb = (va, ca) if b is None else np.unique(b, return_counts=True)
    _, ia, ib = np.intersect1d(va, vb, return_indices=True)
    same = float((ca[ia] / len(a) * (cb[ib] / (len(a) if b is None else len(b)))).sum())
    if same >= 0.6:
        return None
    pairs = len(a) ** 2 / 2 if b is None else len(a) * len(b)
    return 4 if same <= 0 else max(4, math.ceil(math.log(chance / pairs) / math.log(same)))


def common_runs(a: np.ndarray, b: np.ndarray | None = None, k: int = 4) -> list[tuple[int, int, int]]:
    """Maximal runs of k or more equal values: (start in a, start in b, length). Without b, runs a repeats."""
    def grams(x: np.ndarray) -> np.ndarray:
        x = x.astype(np.int64).view(np.uint64)
        h = np.zeros(len(x) - k + 1, dtype=np.uint64)
        with np.errstate(over="ignore"):
            for j in range(k):
                h = h * _PRIME + x[j:len(x) - k + 1 + j] + np.uint64(1)
        return h

    if len(a) < k or (b is not None and len(b) < k):
        return []
    where: dict[int, list[int]] = {}
    for i, h in enumerate(grams(a if b is None else b).tolist()):
        where.setdefault(h, []).append(i)
    pairs = []
    if b is None:
        for at in where.values():
            if 1 < len(at) <= _COPIES:
                pairs += [(j - i, i) for n, i in enumerate(at) for j in at[n + 1:] if j - i >= k]
    else:
        for i, h in enumerate(grams(a).tolist()):
            at = where.get(h, ())
            if len(at) <= _COPIES:
                pairs += [(j - i, i) for j in at]
    runs, last = [], None
    for shift, i in sorted(pairs):
        if last and last[0] == shift and i == last[2] + 1:
            last[2] = i
        else:
            last = [shift, i, i]
            runs.append(last)
    return sorted(((i, i + shift, end - i + k) for shift, i, end in runs), key=lambda r: -r[2])


def lively(values) -> bool:  # noqa: ANN001
    """A run worth talking about: it moves, and not like a counter."""
    v = list(values)
    if len(set(v)) < 4 or sum(x != y for x, y in zip(v, v[1:], strict=False)) < 0.6 * (len(v) - 1):
        return False
    try:
        steps = {round(float(y) - float(x), 9) for x, y in zip(v, v[1:], strict=False)}
    except (TypeError, ValueError):
        return True
    return len(steps) > 2


# ----------------------------------------------------------------- two papers
_NUM = re.compile(r"(?<![\w.])[-−]?\d+(?:,\d{3})*(?:\.\d+)?(?![\w])")
_WORD = re.compile(r"[^\W\d_]+(?:'[a-z]+)?")
_SHINGLE = 12


def _printed(text: str) -> list[str]:
    """The numbers of a text in reading order, leaving out years, small counts and page furniture."""
    found = (m.group(0).replace("−", "-").replace(",", "") for m in _NUM.finditer(text))
    return [x for x in found if len(re.sub(r"[-.]", "", x).lstrip("0")) >= 3 and not re.fullmatch(r"(18|19|20)\d\d", x)]


def texts(mine: str, other: str) -> dict:
    """Runs of numbers and long passages that two papers share."""
    na, nb = _printed(mine), _printed(other)
    numbers = []
    if na and nb:
        a, b = _codes(na, nb)
        k = run_length(a, b, 1e-4)
        for i, _, n in common_runs(a, b, max(4, k)) if k else []:
            if len(set(na[i:i + n])) >= 3:
                numbers.append({"numbers": na[i:i + n][:40], "length": n})
    from econoclast.tesserae.claims import extract_statistics

    def estimates(t: str) -> set[tuple]:
        return {(c.coef, c.se) for c in extract_statistics(t)
                if c.coef and c.se and len(re.sub(r"[-.]", "", f"{c.coef}{c.se}").lstrip("0")) >= 5}

    wa, wb = list(_WORD.finditer(mine)), [m.group(0).lower() for m in _WORD.finditer(other)]
    seen = {tuple(wb[i:i + _SHINGLE]) for i in range(len(wb) - _SHINGLE + 1)}
    low = [m.group(0).lower() for m in wa]
    passages, start = [], None
    for i in range(len(low) - _SHINGLE + 2):
        hit = i <= len(low) - _SHINGLE and tuple(low[i:i + _SHINGLE]) in seen
        if hit and start is None:
            start = i
        elif not hit and start is not None:
            end = i + _SHINGLE - 2
            passages.append({"words": end - start + 1,
                             "text": re.sub(r"\s+", " ", mine[wa[start].start():wa[end].end()])[:400]})
            start = None
    passages.sort(key=lambda p: -p["words"])
    shared = sorted(estimates(mine) & estimates(other))
    copied = sum(p["words"] for p in passages)
    return {"kind": "papers", "number_runs": numbers[:20], "shared_estimates": shared[:40], "passages": passages[:20],
            "share_of_text": round(copied / max(1, len(low)), 4),
            "hits": len(numbers) + len(passages) + (len(shared) >= 3)}


# --------------------------------------------------------------- two datasets
def _fine(s) -> bool:  # noqa: ANN001
    from pandas.api.types import is_bool_dtype, is_numeric_dtype

    if not is_numeric_dtype(s) or is_bool_dtype(s) or s.nunique() < 5:
        return False
    return s.dropna().diff().iloc[1:].nunique() > 2  # a row counter matches every other row counter


def tables(mine, other, max_cols: int = 60) -> dict:  # noqa: ANN001 - two DataFrames
    """Columns of one dataset that turn up in another: pasted, given a little noise, or the same distribution."""
    a_cols = [c for c in mine.columns if _fine(mine[c])][:max_cols]
    b_cols = [c for c in other.columns if _fine(other[c])][:max_cols]
    pasted, noisy, twins = [], [], []
    for ca in a_cols:
        a = mine[ca].astype(float).round(9)
        for cb in b_cols:
            b = other[cb].astype(float).round(9)
            x, y = _codes(a.where(a.notna(), None), b.where(b.notna(), None))
            k = run_length(x, y)
            runs = [r for r in common_runs(x, y, k) if lively(a.iloc[r[0]:r[0] + r[2]])] if k else []
            pair = {"column": str(ca), "other_column": str(cb)}
            if runs:
                pasted.append({**pair, "values": sum(r[2] for r in runs), "runs": [
                    {"row": r[0], "other_row": r[1], "length": r[2]} for r in runs[:5]]})
                continue
            hit = _aligned(a.to_numpy(), b.to_numpy())
            if hit:
                noisy.append({**pair, **hit})
            p = _too_alike(a.dropna().to_numpy(), b.dropna().to_numpy())
            if p is not None and p < 0.01 / max(1, len(a_cols) * len(b_cols)):
                twins.append({**pair, "p": p, "n": int(a.count()), "other_n": int(b.count())})
    best = {}
    for hit in sorted(noisy, key=lambda h: -abs(h["correlation_of_changes"])):
        best.setdefault(hit["column"], hit)
    noisy = list(best.values())
    shared = [c for c in mine.columns if c in set(other.columns)]
    rows = 0
    if len(shared) >= 3:
        rows = int(_row_text(mine[shared]).isin(set(_row_text(other[shared]))).sum())
    people = same_people(mine, other)
    return {"kind": "data", "pasted_columns": pasted[:20], "same_order_plus_noise": noisy[:20],
            "same_distribution": twins[:20], "shared_rows": rows, "rows": len(mine), "same_people": people,
            "hits": len(pasted) + len(noisy) + len(twins) + bool(people and people["suspect"])}


def _row_text(d):  # noqa: ANN001, ANN202
    return d.astype(object).where(d.notna(), "").astype(str).agg("|".join, axis=1)


def same_people(mine, other) -> dict | None:  # noqa: ANN001 - two DataFrames
    """Rows of one file that are rows of the other in disguise: shuffled, renumbered, a constant added here, a scale
    stretched there. Each column is turned into ranks, which survive all of that; then a copied row has one partner in
    the other file far closer than its second best, and hardly two rows share a partner."""
    import math

    from scipy.spatial import cKDTree
    from scipy.stats import binom

    names = {str(c).lower(): c for c in other.columns}
    pairs = [(c, names[str(c).lower()]) for c in mine.columns if str(c).lower() in names]
    pairs = [(a, b) for a, b in pairs if all(s.dtype.kind in "iuf" and s.nunique() >= 5 and s.notna().mean() > 0.8
                                             for s in (mine[a], other[b]))
             and min(mine[a].nunique() / len(mine), other[b].nunique() / len(other)) < 0.98][:12]
    if len(pairs) < 3:
        return None
    a = mine[[x for x, _ in pairs]].dropna()
    b = other[[y for _, y in pairs]].dropna()
    if min(len(a), len(b)) < 60 or max(len(a), len(b)) > 50_000:
        return None
    ra, rb = (d.rank().to_numpy() / len(d) for d in (a, b))
    dist, near = cKDTree(rb).query(ra, k=3)
    dim = max(1.5, math.log(2) / max(1e-9, -2 * math.log(float(np.median(np.maximum(dist[:, 1], 1e-9) / np.maximum(dist[:, 2], 1e-9))))))

    def closeness(d):  # noqa: ANN001, ANN202 - uniform on (0, 1) when the nearest row is just another person
        d = np.maximum(d, 1e-9)
        return (d[:, 0] / d[:, 1]) ** min(dim, len(pairs))

    # Coarse answers put strangers close together too. Each file against itself says how often.
    alone = [closeness(cKDTree(r).query(r, k=3)[0][:, 1:]) for r in (ra, rb)]
    rate = max(0.05, *(float(np.mean(t < 0.05)) for t in alone))
    tail = closeness(dist)
    hits = np.flatnonzero(tail < 0.05)
    p = float(binom.sf(len(hits) - 1, len(a), rate))
    partners = len(set(near[hits, 0])) / max(1, len(hits))
    best = np.argsort(tail)[:20]
    changes = {}
    for k, (x, _) in enumerate(pairs):  # what was done to each column, read off the matched rows
        u, v = a.iloc[hits, k].to_numpy(float), b.iloc[near[hits, 0], k].to_numpy(float)
        if len(u) >= 10 and np.std(v) > 0:
            slope, base = np.polyfit(v, u, 1)
            changes[str(x)] = {"times": round(float(slope), 3), "plus": round(float(base), 3),
                               "unchanged": round(float(np.mean(np.abs(u - v) < 1e-9)), 2)}
    return {"columns": [str(x) for x, _ in pairs], "rows_compared": len(a), "matched": len(hits), "expected": round(rate * len(a), 1),
            "p": p, "one_to_one": round(partners, 2), "changes": changes,
            "pairs": [[int(a.index[i]), int(b.index[near[i, 0]])] for i in best],
            "suspect": bool(p < 1e-9 and len(hits) >= max(20, (rate + 0.12) * len(a)) and partners > 0.6)}


def _too_alike(a: np.ndarray, b: np.ndarray) -> float | None:
    """Two samples of one population still differ by chance. The probability of differing this little."""
    from scipy.stats import chi2

    if min(len(a), len(b)) < 200:
        return None
    both = np.concatenate([a, b])
    values = np.unique(both)
    edges = values if len(values) <= 40 else np.unique(np.quantile(both, np.linspace(0, 1, 41)))[:-1]
    if len(edges) < 8:
        return None
    ca, cb = (np.bincount(np.searchsorted(edges, v, side="right") - 1, minlength=len(edges)) for v in (a, b))
    keep = ca + cb >= 10
    ca, cb = ca[keep], cb[keep]
    if len(ca) < 8:
        return None
    ea = (ca + cb) * ca.sum() / (ca.sum() + cb.sum())
    eb = ca + cb - ea
    return float(chi2.cdf((((ca - ea) ** 2 / ea) + ((cb - eb) ** 2 / eb)).sum(), len(ca) - 1))


def _aligned(a: np.ndarray, b: np.ndarray) -> dict | None:
    """A column that follows another one row by row at some offset, noise and rescaling included.
    First differences remove trends, so two series that merely grow together do not count."""
    x, y = np.diff(a), np.diff(b)
    if min(len(x), len(y)) < 60:
        return None
    x, y = (np.where(np.isfinite(v), v - np.nanmean(v), 0.0) for v in (x, y))
    if not x.std() or not y.std():
        return None
    size = len(x) + len(y) - 1
    n = 1 << (size - 1).bit_length()
    score = np.fft.irfft(np.fft.rfft(x, n) * np.conj(np.fft.rfft(y, n)), n)
    lags = np.concatenate([np.arange(0, len(x)), np.arange(n - len(y) + 1, n)])
    best = lags[np.argmax(np.abs(score[lags]))]
    lag = int(best if best < len(x) else best - n)
    p, q = (x[lag:], y) if lag >= 0 else (x, y[-lag:])
    m = min(len(p), len(q))
    if m < 60:
        return None
    r = float(np.corrcoef(p[:m], q[:m])[0, 1])
    if not abs(r) * math.sqrt(m) > 8 or abs(r) < 0.3:
        return None
    return {"row_offset": lag, "rows": m + 1, "correlation_of_changes": round(r, 3)}
