"""Falsum: measurements that came out of ``seed(42)``.

Whoever invents a dataset with a few lines of code usually sets a seed first, out of habit. That makes the forgery
repeatable, by us as well: play the tape of every likely seed and look for a column that follows it. A match survives
rounding, a change of units, clipping to a scale and a treatment effect added on top, and it hands over the line of code.

The odds hold whatever a real column looks like: its correlation with a stretch of independent normal draws exceeds r
with probability below (1 - r²)^((n - 2) / 2), uniform draws and whole numbers have bounds of their own, and the bar is
raised for every place searched.
A match says where the numbers came from. Random assignment, lotteries, jitter, imputed and openly simulated data come
from generators too, so the question left for the reader is what the paper calls them.

After the Metascience Observatory's rngdetect (2026), which searches published figures and tables the same way.
"""

from __future__ import annotations

import math
import re
import zipfile
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from econoclast.viae.generators import HOW, TAPES, bank, integers
from econoclast.viae.tampering import _numeric, label_like

BLOCK = 48  # rows compared at once: enough to be sure, short enough to find a stretch of invented rows in a real file
_BAR = -8.0  # log10 of the chance that a file holding no seeded column raises a flag
FAVOURITES = tuple(dict.fromkeys([
    42, 123, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 21, 99, 100, 101, 111, 222, 321, 333, 444, 555, 666, 777, 888, 999,
    1000, 1111, 1234, 1337, 3407, 4242, 4321, 5489, 9999, *range(1980, 2031), 10000, 12345, 31415, 54321, 100000, 123123,
    123456, 654321, 1234567, 12345678, 123456789, 987654321, 271828, 314159]))
_EVERYDAY = range(1024)
_FIRST_DRAW = range(1024, 10_000)
# What honest researchers draw at random, and say so.
_DRAWN = re.compile(r"treat|assign|arm\b|random|rand(?:$|[_\d])|lottery|draw|seed|noise|jitter|weight|shuffle|order|boot|"
                    r"simul|synth|imput|fold|split|随机|抽签|处理组|权重|模拟|插补", re.I)


def _chance(r2: float, n: int, values: int = 0) -> float:
    """log10 of the odds that a tape which has nothing to do with these n numbers follows them this well.

    Normal draws: the share of all directions that lie so close to the column, exact for any column. Uniform draws
    (``values`` = -1) and whole numbers (how many different ones) are bounded twice, and the better bound counts: their
    tails are lighter than the normal's, and the file's n numbers fill only so much of the n-dimensional box. No tape of
    k values can be rarer than k to the minus n: twenty coin tosses repeat once in a million, whatever r says."""
    r2 = min(max(float(r2), 0.0), 1.0)
    round_ = (n - 2) / 2 * math.log10(max(1 - r2, 1e-15))
    if not values:
        return round_
    box = round_ + (n - 2) / 2 * math.log10(math.pi * math.e / 2)
    if values > 0:
        box = max(box, .31 - n * math.log10(values))
    return min(0.0, box, -r2 * n / 2 * math.log10(math.e))


def _unit(x: np.ndarray) -> np.ndarray | None:
    ok = np.isfinite(x)
    if ok.sum() < max(12, .8 * len(x)):
        return None
    z = np.where(ok, x - x[ok].mean(), 0.0)
    size = math.sqrt(float(z @ z))
    return z / size if size > 1e-9 * (1 + np.abs(x[ok]).max()) else None


# ------------------------------------------------------------------ what is compared
def _columns(df, id_cols: Sequence[str]) -> dict[str, np.ndarray]:  # noqa: ANN001
    """Every column that could have been drawn, as numbers; two words (male, female) count as 0 and 1."""
    out: dict[str, np.ndarray] = {}
    for c in df.columns:
        s = df[c]
        if c in id_cols or label_like(df, c):
            continue
        kinds = s.nunique()
        if _numeric(s) and kinds >= 2:
            x = s.to_numpy(dtype=float, na_value=np.nan)
        elif kinds == 2:
            x = s.map({v: float(i) for i, v in enumerate(sorted(s.dropna().unique(), key=str))}).to_numpy(dtype=float)
        else:
            continue
        x = np.where(np.isfinite(x), x, np.nan)
        step = np.diff(x[np.isfinite(x)])
        if len(step) >= 11 and not (np.ptp(step) == 0 or np.nanmax(np.abs(x)) > 1e15):
            out[str(c)] = x
    return out


def _versions(cols: dict[str, np.ndarray]) -> Iterator[tuple[str, str, np.ndarray]]:
    """Each column as it stands; its logarithm when it is skewed; and what is left once the other columns are taken out,
    since an invented outcome is usually an effect plus noise."""
    names = list(cols)
    for c in names:
        x = cols[c]
        yield c, "", x
        ok = x[np.isfinite(x)]
        if ok.min() > 0 and len(np.unique(ok)) > 20 and ok.mean() > 1.15 * np.median(ok):
            yield c, "log", np.log(x)
    if len(names) > 1:
        m = np.column_stack([cols[c] for c in names])
        whole = np.isfinite(m).all(axis=1)
        if whole.sum() >= max(30, 3 * len(names) + 10):
            z = (m - m[whole].mean(axis=0)) / (m[whole].std(axis=0) + 1e-300)
            z[~whole] = np.nan
            inverse = np.linalg.pinv(z[whole].T @ z[whole] / whole.sum() + 1e-9 * np.eye(len(names)))
            for k, c in enumerate(names):
                if len(np.unique(cols[c][whole])) > 5:
                    with np.errstate(all="ignore"):
                        rest = z @ inverse[:, k] / inverse[k, k]
                    yield c, "residual", rest


def _span(x: np.ndarray) -> tuple[int, float] | None:
    """Highest value counted from the lowest, for a column of whole numbers with a short range."""
    v = x[np.isfinite(x)]
    if (v != np.round(v)).any() or not 1 <= np.ptp(v) <= 1000:
        return None
    return int(np.ptp(v)), float(v.min())


# ------------------------------------------------------------------ the search
class _Search:
    def __init__(self, blocks: list[tuple[str, str, int, np.ndarray]], rows: int) -> None:
        self.blocks = blocks  # (column, version, first row, unit vector)
        self.size = len(blocks[0][3]) if blocks else 0
        self.rows, self.tested, self.found = rows, 0.0, []

    def play(self, tape: np.ndarray, label: tuple, seeds: Sequence[int], offsets: int, wanted: list[int], stride: int = 1) -> None:
        """Slide the wanted blocks along every tape of the bank and note where one of them fits."""
        b = self.size
        if not wanted:
            return
        t = np.stack([self.blocks[i][3] for i in wanted]).astype(np.float32).T
        # Twelve orders of magnitude, or a little less for very short columns: only then is a place looked at again.
        bar = 1 - 10 ** (-10.0 * 2 / (b - 2))
        cut = max(1, int(4e6 // (max(offsets, 1) * b)))
        for at in range(0, len(tape), cut):
            part = tape[at:at + cut, :offsets + (b - 1) * stride + 1].astype(np.float32)
            reach = min(offsets, part.shape[1] - (b - 1) * stride)
            if reach < 1:
                return
            w = np.lib.stride_tricks.sliding_window_view(part, (b - 1) * stride + 1, axis=1)[:, :reach, ::stride].reshape(-1, b)
            if stride == 1:  # running sums
                full = tape[at:at + cut, :reach + b - 1].astype(np.float64)
                one, two = (np.pad(np.cumsum(v, axis=1), ((0, 0), (1, 0))) for v in (full, full * full))
                power = (two[:, b:] - two[:, :-b] - (one[:, b:] - one[:, :-b]) ** 2 / b).ravel().astype(np.float32)
            else:
                power = np.einsum("ij,ij->i", w, w) - w.sum(axis=1) ** 2 / b
            with np.errstate(all="ignore"):  # Apple's matmul raises floating-point flags for nothing
                fit = (w @ t) ** 2
            self.tested += fit.size
            fits = fit > bar * np.maximum(power, 1e-6)[:, None]
            if not fits.any():
                continue
            for i, k in zip(*np.nonzero(fits), strict=True):
                self.found.append((float(fit[i, k] / power[i]), wanted[k], label, int(seeds[at + i // reach]), int(i % reach), stride))


def _blocks(versions: Iterable[tuple[str, str, np.ndarray]], rows: int, most: int) -> list[tuple[str, str, int, np.ndarray]]:
    """Every version's first rows, then stretches further down: invented rows are often added at the end."""
    b, versions = min(BLOCK, rows), list(versions)
    starts = [s for s in range(0, rows - b + 1, b)]
    room = max(1, most // max(1, len(versions)))
    if len(starts) > room:
        starts = sorted({starts[round(i)] for i in np.linspace(0, len(starts) - 1, room)})
    starts = sorted({*starts[:-1], rows - b} if len(starts) > 1 else {*starts, rows - b})
    out = [(c, how, s, u) for s in starts for c, how, x in versions if (u := _unit(x[s:s + b])) is not None]
    return out[:most]


def _follow(x: np.ndarray, line: np.ndarray, first: int, values: int) -> tuple[float, int, int, int]:
    """Lay the tape along the whole column. How far do they keep step? (log10 chance, first row, last row, rows compared)"""
    b = min(BLOCK, len(x))
    ok = np.isfinite(x) & np.isfinite(line)

    def fit(lo: int, hi: int) -> tuple[float, float, float]:
        m = ok[lo:hi]
        u, v = line[lo:hi][m], x[lo:hi][m]
        if len(u) < 8 or np.ptp(u) == 0 or np.ptp(v) == 0:
            return 0.0, 0.0, 0.0
        slope = float(((u - u.mean()) * (v - v.mean())).sum() / ((u - u.mean()) ** 2).sum())
        return slope, float(v.mean() - slope * u.mean()), float(np.corrcoef(u, v)[0, 1])

    lo, hi = first, first + b
    for _ in range(4):  # rows that miss the line by far more than the others mark where the invented stretch ends
        slope, base, _r = fit(lo, hi)
        miss = np.where(ok, np.abs(x - base - slope * line), np.nan)
        usual = float(np.nanmedian(miss[lo:hi])) if ok[lo:hi].any() else 0.0
        off = np.nan_to_num(miss) > max(6 * usual, .02 * abs(slope), 1e-12)
        bad = np.convolve(off, np.ones(8), "same") >= 4
        new_lo = next((i + 1 for i in range(first + b // 2, -1, -1) if bad[i]), 0)
        new_hi = next((i for i in range(first + b // 2, len(x)) if bad[i]), len(x))
        fits = ok & ~off
        while new_lo > 0 and fits[new_lo - 1]:
            new_lo -= 1
        while new_hi < len(x) and fits[new_hi]:
            new_hi += 1
        while new_lo < new_hi and not fits[new_lo]:
            new_lo += 1
        while new_hi > new_lo and not fits[new_hi - 1]:
            new_hi -= 1
        if new_hi - new_lo < 8 or (new_lo, new_hi) == (lo, hi):
            break
        lo, hi = new_lo, new_hi
    n = int(ok[lo:hi].sum())
    return _chance(fit(lo, hi)[2] ** 2, n, values), lo, hi - 1, n


def _tape(family: str, kind: str, seed: int, length: int, phase: int, span: tuple[int, int] | None) -> np.ndarray:
    return (integers(family, [seed], length, *span) if span else bank(family, kind, [seed], length, phase))[0]


def _replay(x: np.ndarray, z: np.ndarray, uniform: bool) -> dict[str, Any]:
    """The line through the tape, with its constants rounded the way a person would have typed them, and the share of the
    printed values it gives back exactly. Where most of them do, the few that differ were changed afterwards."""
    from econoclast.viae.tampering import _decimals

    ok = np.isfinite(x) & np.isfinite(z)
    u, v = z[ok], x[ok]
    places = _decimals(np.array([float(f"{k:.10g}") for k in v[:400]]))  # 1.23 + 3 may be stored as 4.2300000000000004
    low, high = float(v.min()), float(v.max())
    slope, base = (float(k) for k in np.polyfit(u, v, 1))
    for _ in range(5):  # a few values changed by hand must not bend the line
        miss = np.abs(v - base - slope * u)
        near = miss <= max(4 * float(np.median(miss)), 1e-12)
        if near.all() or near.sum() < 8 or np.ptp(u[near]) == 0:
            break
        slope, base = (float(k) for k in np.polyfit(u[near], v[near], 1))
    makers = {"line": lambda a, s, t: a + s * t, "clipped": lambda a, s, t: np.clip(a + s * t, low, high),
              "whole": lambda a, s, t: np.floor(a + s * t) if s > 0 else np.ceil(a + s * t) - 1}

    def agrees(kind: str, a: float, s: float) -> np.ndarray:
        return np.isclose(np.round(makers[kind](a, s, u), places), np.round(v, places), rtol=0, atol=.01 * 10.0**-places)

    unit = math.floor(math.log10(abs(slope)))
    tries = [(k, base, slope) for k in ("line", "clipped")]
    tries += [(k, a, s) for d in (3, 2, 1, 0) for k in ("line", "clipped")
              if (s := round(slope, d - unit)) and (a := round(base, d - unit)) is not None]
    if uniform and places == 0 and high > low:  # whole numbers cut out of a uniform draw
        tries += [("whole", low, high - low + 1), ("whole", high + 1, low - high - 1)]
    best, share = tries[0], -1.0
    for t in tries:
        got = float(agrees(*t).mean())
        if got >= share - .005 and t[0] == best[0] or got > share:
            best, share = t, max(got, share)
    out = {"mean" if not uniform else "from": best[1] + 0.0, "scale": best[2], "same_when_rounded": round(share, 3),
           "_value": np.round(makers[best[0]](best[1], best[2], z), places)}
    if share >= .8 and share < 1:
        out["_differs"] = np.flatnonzero(ok)[~agrees(*best)]
    return out


def _spans(blocks, cols) -> dict[int, list[int]]:  # noqa: ANN001
    spans: dict[int, list[int]] = {}
    for i, (c, how, _, _) in enumerate(blocks):
        if not how and (s := _span(cols[c])):
            spans.setdefault(s[0], []).append(i)
    return dict(sorted(spans.items(), key=lambda kv: -len(kv[1]))[:6])


def _sweep(search: _Search, cols: dict[str, np.ndarray], seeds: Sequence[int], offsets: int, *, middle: int, phases: bool = False,
           strides: int = 1, families: Sequence[str] = tuple(TAPES)) -> None:
    """Play the tapes of these seeds, ``offsets`` draws deep. The first and the last rows of every column are always
    compared (a column drawn whole, rows added at the end); ``middle`` says how deep to go for the rows between them."""
    blocks, b = search.blocks, search.size
    last = max(s for _, _, s, _ in blocks)
    top = {i for i, k in enumerate(blocks) if k[2] == 0}
    end = {i for i, k in enumerate(blocks) if k[2] == last} - top
    between = set(range(len(blocks))) - top - end
    length = max(offsets + b, strides * b)

    def play(tape: np.ndarray, label: tuple, only: set[int]) -> None:
        search.play(tape, label, seeds, offsets, sorted((top | end) & only))
        if middle:
            search.play(tape, label, seeds, min(middle, offsets), sorted(between & only))
        for k in range(2, strides + 1):  # a whole table drawn at once is filled row by row
            search.play(tape, label, seeds, k, sorted(top & only), k)

    everything = top | end | between
    for family in families:
        for kind, starts in TAPES[family].items():
            for phase in range(starts if phases else 1):
                play(bank(family, kind, seeds, length, phase), (family, kind, phase, None), everything)
        if family == "default_rng":
            continue
        for high, those in _spans(blocks, cols).items():
            for low in (0, 1, 2) if phases else (0,):
                play(integers(family, seeds, length, high + low, low), (family, "integers", 0, (high + low, low)), set(those))


def _confirm(search: _Search, versions: dict[tuple[str, str], np.ndarray]) -> list[dict[str, Any]]:
    """Look again at each place that fitted, over the whole column. One answer per column, the best supported."""
    best: dict[str, dict[str, Any]] = {}
    looked: set[tuple] = set()
    for _, i, (family, kind, phase, span), seed, offset, stride in sorted(search.found, key=lambda f: -f[0])[:400]:
        column, how, first, _ = search.blocks[i]
        begin = offset - first * stride  # the tape position of row 0
        key = (column, how, family, kind, phase, span, seed, begin, stride)
        if key in looked:
            continue
        looked.add(key)
        x = versions[column, how]
        skip = max(0, math.ceil(-begin / stride))
        tape = _tape(family, kind, seed, begin + len(x) * stride + 1, phase, span)
        line = np.full(len(x), np.nan)
        line[skip:] = tape[begin + skip * stride::stride][:len(x) - skip]
        odds, lo, hi, n = _follow(x, line, first, span[0] - span[1] + 1 if span else -1 if kind.startswith("uniform") else 0)
        chance = odds + math.log10(max(search.tested, 1))
        if chance > _BAR:
            continue
        rank = (round(chance / 5), how != "")  # near ties go to the column as it stands
        if column in best and best[column]["_rank"] <= rank:
            continue
        hit = {"column": column, "_rank": rank, "family": family, "tape": kind, "seed": seed, "rows": [lo, hi], "of": len(x),
               "compared": n, "taken_from": how, "draws": [begin + lo * stride, begin + hi * stride], "every": stride,
               "correlation": round(float(np.corrcoef(*(v[lo:hi + 1][np.isfinite(x[lo:hi + 1]) & np.isfinite(line[lo:hi + 1])]
                                                         for v in (x, line)))[0, 1]), 5),
               "chance": f"1 in 10^{int(min(300, -chance))}", "code": HOW[family, kind].format(seed=seed), "_line": line}
        if how == "":
            hit.update(_replay(x[lo:hi + 1], line[lo:hi + 1], kind.startswith("uniform")))
            whole = np.full(len(x), np.nan)
            whole[lo:hi + 1] = hit["_value"]
            hit["_value"] = whole
            if "_differs" in hit:
                hit["rows_that_differ"] = [int(r) + lo for r in hit.pop("_differs")]
        best[column] = hit
    return list(best.values())


def _reordered(cols: dict[str, np.ndarray], seeds: Sequence[int]) -> dict[str, Any] | None:
    """A file sorted after it was drawn keeps every value and loses the order. Sorted against sorted, the right stretch
    of the right tape fits to the last printed digit, and nothing else comes near."""
    for c, x in list(cols.items())[:12]:
        n = len(x)
        if np.isnan(x).any() or not 30 <= n <= 5000 or len(np.unique(x)) < .7 * n:
            continue
        for v in (x, np.log(x) if x.min() > 0 else None):
            if v is None:
                continue
            u = _unit(np.sort(v))
            for family, kinds in TAPES.items():
                for kind in kinds:
                    tape = np.sort(bank(family, kind, seeds, 4 * n)[:, :4 * n].reshape(len(seeds), 4, n), axis=2)
                    z = tape - tape.mean(axis=2, keepdims=True)
                    miss = 1 - (z @ u) ** 2 / (z**2).sum(axis=2)
                    s, k = np.unravel_index(miss.argmin(), miss.shape)
                    if miss[s, k] > 1e-4 or miss[s, k] * 30 > np.partition(miss.ravel(), 5)[5]:
                        continue
                    line = bank(family, kind, [seeds[s]], 4 * n)[0][k * n:(k + 1) * n]
                    up = float(np.polyfit(tape[s, k], np.sort(v), 1)[0]) > 0
                    order = np.empty(n, dtype=int)
                    order[np.argsort(line)] = np.argsort(v if up else -v, kind="stable")
                    return {"family": family, "seed": int(seeds[s]), "column": c, "order": order}
    return None


def search(df, *, id_cols: Sequence[str] = (), deep: bool = True) -> list[dict[str, Any]]:  # noqa: ANN001
    """Which columns follow a random number generator with a known seed, and which line of code makes them again.

    NumPy, Python, R and Stata, at every seed up to 9,999 and the favourites beyond. ``deep`` also tries a file that was
    sorted afterwards. The answer names the seed, the draws, the rows, and the share of values it reproduces."""
    df = df.reset_index(drop=True).iloc[:100_000]
    cols = dict(list(_columns(df, [str(c) for c in id_cols]).items())[:60])
    if len(df) < 12 or not cols:
        return []

    def look(cols: dict[str, np.ndarray], one: tuple[str, int] | None = None) -> list[dict[str, Any]]:
        versions = {(c, how): x for c, how, x in _versions(cols)}
        s = _Search(_blocks(((c, h, x) for (c, h), x in versions.items()), len(df), 160), len(df))
        if not s.blocks:
            return []
        wide = min(12, max(1, len(cols) + 2))
        reach = (len(df) + 50) * (len(df.columns) + 4)  # no invented table of this size uses more draws
        if one:  # the generator is known: every column, every way of drawing
            _sweep(s, cols, [one[1]], min(60_000, reach), middle=60_000, phases=True, strides=wide, families=[one[0]])
        else:
            _sweep(s, cols, FAVOURITES, min(6000, reach), middle=2048, phases=True, strides=wide)
            _sweep(s, cols, _EVERYDAY, min(1024, reach), middle=0, strides=wide)
            _sweep(s, cols, _FIRST_DRAW, 1, middle=0)
        return _confirm(s, versions)

    hits, order = look(cols), None
    if not hits and deep:
        for c in df.columns:  # sorted since it was drawn: an id that counts the rows still knows the old order
            if _numeric(df[c]) and df[c].notna().all() and df[c].is_unique and not df[c].is_monotonic_increasing \
                    and np.ptp(df[c].to_numpy(dtype=float)) <= 1.5 * len(df):
                order = np.argsort(df[c].to_numpy(dtype=float), kind="stable")
                hits = look({k: x[order] for k, x in cols.items()})
                break
        if not hits and (known := _reordered(cols, FAVOURITES)):
            order = known["order"]
            hits = look({c: x[order] for c, x in cols.items()}, (known["family"], known["seed"]))
        if hits:
            cols = {c: x[order] for c, x in cols.items()}
    if hits:
        lead = max(hits, key=lambda h: h["compared"])
        more = {h["column"]: h for h in look(cols, (lead["family"], lead["seed"]))}
        hits = list(({h["column"]: h for h in hits} | more).values())
        for h in hits:
            if order is not None:
                h["sorted_after_drawing"] = True
                h["_order"] = order
                if "rows_that_differ" in h:
                    h["rows_that_differ"] = sorted(int(order[i]) for i in h["rows_that_differ"])
    return sorted(hits, key=lambda h: list(cols).index(h["column"]))


def lines(df, hits: list[dict[str, Any]]) -> dict[str, np.ndarray]:  # noqa: ANN001
    """For each column found by ``search``: the values its line of code gives, in the file's own row order."""
    out = {}
    for h in hits:
        if (value := h.get("_value")) is None:
            continue
        if (order := h.get("_order")) is not None:
            back = np.empty_like(value)
            back[order] = value
            value = back
        out[h["column"]] = value
    return out


def _rows(h: dict[str, Any]) -> list[int]:
    """The file's own row numbers for a hit."""
    at = range(h["rows"][0], h["rows"][1] + 1)
    return sorted(int(h["_order"][i]) for i in at) if h.get("_order") is not None else list(at)


def _plain(h: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in h.items() if not k.startswith("_")}


# ------------------------------------------------------------------ formulas left in a workbook
_RANDOM = re.compile(r"\b(?:RAND|RANDBETWEEN|RANDARRAY)\s*\(", re.I)


def live_formulas(path: str | Path) -> list[dict[str, Any]]:
    """Cells of an .xlsx file that still draw their value from RAND() or RANDBETWEEN(): the file redraws them each time
    it is opened."""
    p = Path(path)
    if p.suffix.lower() not in (".xlsx", ".xlsm") or not zipfile.is_zipfile(p):
        return []
    out = []
    with zipfile.ZipFile(p) as z:
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
            if z.getinfo(name).file_size > 200_000_000:
                continue
            body, shared, cells = z.read(name).decode("utf-8", "replace"), set(), []
            for m in re.finditer(r'<c\b[^>]*\br="([A-Z]+\d+)"[^>]*>\s*<f\b([^>]*?)(?:/>|>([^<]*)</f>)', body):
                ref, how, text = m.group(1), m.group(2), re.sub(r'"[^"]*"', "", (m.group(3) or "").replace("&quot;", '"'))
                family = (re.search(r'\bsi="(\d+)"', how) or [None, None])[1]
                if _RANDOM.search(text):
                    cells.append((ref, text))
                    shared.add(family)
                elif not text and family is not None and family in shared:
                    cells.append((ref, ""))
            if cells:
                out.append({"sheet": int(re.search(r"\d+", name.rsplit("/", 1)[1])[0]), "cells": len(cells),
                            "first": [c for c, _ in cells[:12]], "formula": "=" + next(t for _, t in cells if t)[:120],
                            "columns": sorted({re.match(r"[A-Z]+", c)[0] for c, _ in cells})})
    return out


# ------------------------------------------------------------------ flags
def scan(df, *, treatment: str = "", id_cols: Sequence[str] | None = None, path: str | Path = "") -> dict:  # noqa: ANN001
    """The flags for a dataset: columns replayed from a seeded generator, and random formulas still live in the workbook."""
    flags: list[dict[str, Any]] = []
    hits = search(df, id_cols=id_cols or [])
    drawn = [h for h in hits if h["column"] == treatment or _DRAWN.search(h["column"])]
    rest = [h for h in hits if h not in drawn]
    for some, hint in ((rest, "high"), (drawn, "low")):
        if not some:
            continue
        lead = max(some, key=lambda h: (h.get("same_when_rounded", 0), h["compared"]))
        named = ", ".join(h["column"] for h in some[:8])
        given = lead.get("same_when_rounded", 0)
        again = lines(df.reset_index(drop=True), some)
        flags.append({
            "test": "seeded-generator", "hint": hint,
            "marks": [{"rows": _rows(h), "columns": [h["column"]], "note": h["code"], "group": n} for n, h in enumerate(some)],
            "beside": {f"{h['column']}: {h['code']}": {r: float(again[h["column"]][r]) for r in _rows(h)[:5000]
                                                       if np.isfinite(again[h["column"]][r])} for h in some if h["column"] in again},
            "beside_column": {f"{h['column']}: {h['code']}": h["column"] for h in some},
            "issue": f"{named} can be replayed with {lead['code']}" + (f": {given:.0%} of the values of {lead['column']} come back exactly"
                                                                      if given >= .5 else f": {lead['column']} follows the draws with r = {lead['correlation']:g}"),
            "evidence": [_plain(h) for h in some],
            "settle": "Run the line of code and lay the two columns side by side. Then read what the paper calls these numbers: "
                      "simulated, imputed or jittered data may come from a generator, a measurement may not." if hint == "high" else
                      "Assignment, lotteries and weights are drawn at random on purpose. Check that the paper says so."})
    if live := (live_formulas(path) if path else []):
        flags.append({"test": "live-random-formulas", "hint": "medium", "evidence": live,
                      "issue": f"{sum(s['cells'] for s in live)} cell(s) still hold a random formula such as {live[0]['formula']}",
                      "settle": "See which variable these cells feed. A measurement has no reason to be redrawn whenever the file opens."})
    return {"flags": flags}
