"""Falsum, the forger's side: what each way of faking a dataset leaves behind.

Written from the forger's chair. Copy a block of rows to save work, and the block is there twice.
Copy it and add noise so nobody notices, and every copy has one neighbour that is far too close.
Draw the data from a random generator, and it is too normal, too independent and too complete.
Move rows into the winning group, and the file remembers the old order. Delete the rows that hurt,
and the ids have holes. Each screen looks for one of those moves, reports the rows, and shows what
the headline looks like without them.

References: Simonsohn, Simmons & Nelson, Data Colada (sorting, calcChain); Broockman, Kalla & Aronow
(2015) on LaCour; Kuriakose & Robbins (2016) near-duplicate interviews; Facco et al. (2017) TwoNN.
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


def copied_blocks(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """Stretches of a column pasted somewhere else in the same file."""
    blocks: list[dict] = []
    for c in df.columns:
        if c in (id_cols or []) or not 4 <= df[c].nunique() or df[c].nunique() > 0.999 * len(df) and not _numeric(df[c]):
            continue
        x = _codes(df[c].where(df[c].notna(), None))[0]
        k = run_length(x)
        if not k or k > len(x) / 4:
            continue
        runs = [r for r in common_runs(x, None, k) if lively(df[c].iloc[r[0]:r[0] + r[2]])]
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
             "length": b["run"][2], "columns": sorted(set(b["columns"]))} for b in blocks]


def noisy_copies(df, id_cols: list[str] | None = None, treatment: str = "", outcome: str = "") -> dict:  # noqa: ANN001
    """Rows copied and then jittered. In honest data the ratio of the distances to a row's first and second
    neighbour follows a power law set by the dimension of the data; a jittered copy sits absurdly close."""
    from scipy.spatial import cKDTree
    from scipy.stats import binom

    skip = {*(id_cols or []), treatment, outcome}
    cols = [c for c in df.columns if c not in skip and _numeric(df[c]) and not _ID.search(str(c))
            and df[c].nunique() >= 5 and df[c].notna().mean() > 0.9]
    fine = [c for c in cols if df[c].nunique() >= 0.3 * len(df)]
    sub = df[cols].dropna()
    if len(fine) < 3 or not 60 <= len(sub) <= 50_000:
        return {"ran": False, "reason": "needs 60+ rows and three finely measured columns"}
    ranks = sub.rank().to_numpy() / len(sub)  # ranks: skewed columns and outliers cannot dominate
    unit = df.loc[sub.index, id_cols[0]].to_numpy() if id_cols and id_cols[0] in df.columns else np.arange(len(sub))
    dist, near = cKDTree(ranks).query(ranks, k=min(12, len(sub) - 1))
    other = unit[near] != unit[:, None]  # later waves of the same unit are supposed to be close
    other[:, 0] = False
    enough = other.sum(axis=1) >= 2
    first = np.where(enough, other.argmax(axis=1), 0)
    rest = other.copy()
    rest[np.arange(len(rest)), first] = False
    second = rest.argmax(axis=1)
    at = np.arange(len(dist))
    d1, d2 = dist[at, first], dist[at, second]
    ok = enough & (d1 > 0) & (d2 > 0)
    if ok.sum() < 50:
        return {"ran": False, "reason": "too few comparable rows"}
    ratio = d1[ok] / d2[ok]
    dim = max(1.0, math.log(2) / max(1e-9, -math.log(float(np.median(ratio)))))
    tail = ratio ** dim  # uniform on (0, 1) for honest rows
    p, cut, hits = min(((float(binom.sf(int((tail < c).sum()) - 1, int(ok.sum()), c)), c, np.flatnonzero(ok)[tail < c])
                        for c in (1e-2, 1e-3, 1e-4)), key=lambda r: r[0])
    rows = [[int(sub.index[i]), int(sub.index[near[i, first[i]]])] for i in hits]
    return {"ran": True, "columns": [str(c) for c in cols], "dimension": round(dim, 1), "rows_checked": int(ok.sum()),
            "suspicious_rows": len(hits), "expected": round(cut * int(ok.sum()), 2), "p": p,
            "pairs": rows[:60], "suspect": p < 1e-7 and len(hits) >= 5}


def jittered_grid(series) -> dict | None:  # noqa: ANN001
    """Whole or rounded numbers with a little noise on top: the values cluster around the grid without sitting on it."""
    x = series.dropna().astype(float).to_numpy()
    if len(x) < 80 or len(np.unique(x)) < 40:
        return None
    for g in (1.0, 5.0, 10.0, 100.0, 0.5):
        if np.ptp(x) < 8 * g:
            continue
        phase = 2 * np.pi * x / g
        r = math.hypot(np.cos(phase).mean(), np.sin(phase).mean())
        off = np.abs(x / g - np.round(x / g)) * g
        exact = float((off < 1e-9 * max(1.0, np.abs(x).max())).mean())
        if len(x) * r ** 2 > 30 and r > 0.25 and exact < 0.2 and float(np.cos(phase).mean()) > 0.9 * r:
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


def linked_columns(df, id_cols: list[str] | None = None) -> list[dict]:  # noqa: ANN001
    """A column that equals another one plus, or times, a constant for part of the file."""
    n = len(df)
    cols = [c for c in df.columns if c not in (id_cols or []) and _numeric(df[c]) and not _ID.search(str(c))
            and df[c].nunique() >= 0.4 * n]
    out = []
    if n < 40:
        return out
    for a, b in combinations(cols[:40], 2):
        both = df[[a, b]].dropna().astype(float)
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
                out.append({"columns": [str(a), str(b)], "kind": "same" if value == (kind == "ratio") else kind,
                            "value": value, "rows": top, "of": len(both),
                            "first_rows": [int(i) for i in both.index[link == value][:20]]})
                break
    return out


def shifted_copies(df, treatment: str = "", outcome: str = "", id_cols: list[str] | None = None) -> dict | None:  # noqa: ANN001
    """Respondents copied whole, with the answer that matters moved by the same amount."""
    skip = {*(id_cols or []), treatment}
    cols = [c for c in df.columns if c not in skip and not _ID.search(str(c))]
    targets = [outcome] if outcome in df.columns else [c for c in cols if _numeric(df[c]) and df[c].nunique() >= 5][:40]
    if len(cols) < 4 or len(df) > 100_000:
        return None
    alike = {c: float(((df[c].value_counts(dropna=False) / len(df)) ** 2).sum()) for c in cols}
    best = None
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
        if len(pairs) < 3:
            continue
        values, counts = np.unique(shifts, return_counts=True)
        found = {"column": str(y), "pairs": len(pairs), "common_shift": float(values[counts.argmax()]),
                 "share_with_common_shift": round(float(counts.max() / len(pairs)), 3), "rows": pairs[:40]}
        if best is None or len(pairs) > best["pairs"]:
            best = found
    return best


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
        if len(s) < 0.95 * n or s.nunique() < 0.9 * n:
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


def carried(df, rows: list[int], treatment: str, outcome: str) -> dict | None:  # noqa: ANN001
    """What the suspicious rows were carrying: the treatment effect with and without them."""
    if not rows or treatment not in df.columns or outcome not in df.columns or df[treatment].nunique() != 2:
        return None
    a, b = sorted(df[treatment].dropna().unique())

    def effect(d) -> dict | None:  # noqa: ANN001
        x, y = (d.loc[d[treatment] == g, outcome].dropna().astype(float) for g in (a, b))
        if min(len(x), len(y)) < 3:
            return None
        se = math.sqrt(x.var() / len(x) + y.var() / len(y))
        return {"difference": round(float(y.mean() - x.mean()), 5), "t": round(float((y.mean() - x.mean()) / se), 2) if se else None,
                "n": len(x) + len(y)}

    marked = df.index.isin(rows)
    return {"all_rows": effect(df), "without_them": effect(df[~marked]), "only_them": effect(df[marked]), "rows": len(set(rows))}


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
        steps = np.abs(np.diff(rows))
        if len(rows) < 20 or (steps == 1).mean() < 0.8:
            continue
        for before, row, after in zip(rows, rows[1:], rows[2:], strict=False):
            if 1 <= abs(before - after) <= 2 and min(abs(row - before), abs(row - after)) > 2:
                spot = moved.setdefault((sheet, row), {"sheet": int(sheet), "row": row,
                                                       "used_to_sit_between": sorted((before, after)), "columns": []})
                spot["columns"].append(col)
    return {"history": history, "formula_columns": len(columns), "moved_rows": sorted(moved.values(), key=lambda m: m["row"])[:60]}


# ---------------------------------------------------------------------- scan
def scan(df, *, treatment: str = "", outcome: str = "", id_cols: list[str] | None = None,  # noqa: ANN001
         path: str | Path = "") -> dict:
    """Try every move a forger could have made. Row numbers count data rows from 0 (add 2 for a sheet with a header)."""
    df = df.reset_index(drop=True).iloc[:_MAX_ROWS]
    ids = [c for c in (id_cols or []) if c in df.columns]
    flags: list[dict] = []

    def flag(test: str, hint: str, issue: str, evidence, rows: list[int] | None = None) -> None:  # noqa: ANN001
        f = {"test": test, "hint": hint, "issue": issue, "evidence": evidence}
        effect = carried(df, rows or [], treatment, outcome)
        if effect:
            f["effect"] = effect
        flags.append(f)

    if blocks := copied_blocks(df, ids):
        rows = [r for b in blocks for r in range(b["repeated_at"][0], b["repeated_at"][1] + 1)]
        wide = max(len(b["columns"]) for b in blocks)
        flag("copied-blocks", "high" if wide > 1 or blocks[0]["length"] >= 10 else "medium",
             f"{len(blocks)} stretch(es) of values appear again elsewhere in the file, the longest {blocks[0]['length']} rows",
             blocks[:20], rows)
    twins = noisy_copies(df, ids, treatment, outcome)
    if twins.get("suspect"):
        flag("noisy-copies", "high", f"{twins['suspicious_rows']} rows have a near-twin closer than chance allows "
             f"(expected {twins['expected']}): copies with noise added", twins, [r for p in twins["pairs"] for r in p])
    copies = shifted_copies(df, treatment, outcome, ids)
    if copies and copies["share_with_common_shift"] >= 0.5:
        flag("shifted-copies", "high", f"{copies['pairs']} pairs of rows are identical except for {copies['column']}, which "
             f"differs by {copies['common_shift']:g} in {copies['share_with_common_shift']:.0%} of them", copies,
             [p[1] for p in copies["rows"]])
    for link in linked_columns(df, ids)[:6]:
        a, b = link["columns"]
        how = {"same": f"{b} repeats {a}", "shift": f"{b} equals {a} plus {link['value']:g}",
               "ratio": f"{b} equals {a} times {link['value']:g}"}[link["kind"]]
        flag("linked-columns", "medium", f"{how} in {link['rows']} of {link['of']} rows, and nowhere else", link, link["first_rows"])
    grids = {str(c): g for c in df.columns if c not in ids and _numeric(df[c]) and (g := jittered_grid(df[c]))}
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
        flag("ids", "medium" if trouble["used_twice"] else "low", f"{trouble['column']}: " + ", ".join(b for b in bits if b), trouble)
    if pairs := near_interviews(df, ids):
        flag("near-duplicate-interviews", "medium", f"{pairs['respondents']} respondents share nearly every answer with someone "
             "else", pairs, [p[0] for p in pairs["pairs"]])
    book = workbook(path) if path else None
    if book and book["moved_rows"]:
        flag("moved-rows", "high", f"the workbook's calculation chain shows {len(book['moved_rows'])} row(s) that used to sit "
             "somewhere else", book["moved_rows"], [m["row"] - 2 for m in book["moved_rows"]])
    return {"flags": flags, "workbook": book}
