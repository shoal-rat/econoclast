"""What would we have seen? Plant forgeries in a copy of this very file and count which ones the screens find.

"Nothing flagged" means little until you know what the screens can see here. A wide file of finely measured columns gives
a copied row away at once; ten five-point scales hide a hundred of them. So each forgery is planted in fresh copies of
the data, in growing doses, and the smallest dose that is caught four times out of five is this file's limit. Whatever
stays below it could be there, and its effect on the headline says whether that matters.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import Any

import numpy as np

from econoclast.viae import forensics, tampering

REPEATS = 5
_DOSES = (5, 10, 20, 40, 80, 160, 320, 640, 1280)


def _decimals(s) -> int:  # noqa: ANN001
    return tampering._decimals(s.dropna().astype(float).to_numpy()[:200])


def measured(df, share: float = 0.3, spare: tuple[str, ...] = ()) -> list[str]:  # noqa: ANN001
    """The columns with enough different values to look like measurements."""
    return [c for c in df.columns if c not in spare and tampering._numeric(df[c]) and df[c].nunique() >= share * len(df)
            and df[c].notna().mean() > 0.9 and not tampering.label_like(df, c)]


class _Plan:
    """What the forger works with: the outcome to move, the arm that should win, and which way is up."""

    def __init__(self, df, treatment: str, outcome: str, id_cols: list[str]) -> None:  # noqa: ANN001
        self.ids = [c for c in id_cols if c in df.columns]
        self.outcome = outcome if outcome in df.columns and tampering._numeric(df[outcome]) else ""
        self.treatment = treatment if treatment in df.columns and df[treatment].nunique() == 2 else ""
        self.low, self.high = sorted(df[self.treatment].dropna().unique()) if self.treatment else (None, None)
        self.up = 1.0
        if self.treatment and self.outcome:
            self.up = 1.0 if (self.change(df) or [0, 1])[0] >= 0 else -1.0

    def change(self, df) -> list[float] | None:  # noqa: ANN001
        """Difference between the arms, and its standard error."""
        if not (self.treatment and self.outcome):
            return None
        a, b = (df.loc[df[self.treatment] == g, self.outcome].dropna().astype(float) for g in (self.low, self.high))
        if min(len(a), len(b)) < 3:
            return None
        return [float(b.mean() - a.mean()), math.sqrt(a.var() / len(a) + b.var() / len(b))]

    def target(self, df) -> str:  # noqa: ANN001
        cols = measured(df, .1, (self.treatment, *self.ids))
        return self.outcome or (cols[-1] if cols else "")

    def append(self, df, rows):  # noqa: ANN001, ANN202
        import pandas as pd

        rows = rows.copy()
        for c in self.ids:
            if tampering._numeric(df[c]) and df[c].is_unique:
                rows[c] = df[c].max() + 1 + np.arange(len(rows))
        return pd.concat([df, rows], ignore_index=True), list(range(len(df), len(df) + len(rows)))


# ------------------------------------------------------------------ the forgeries: (file, rows, dice, plan) -> (file, rows touched)
def paste_block(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Copy a stretch of values and paste it further down."""
    first = plan.target(df)
    cols = list(dict.fromkeys(([first] if first else []) + measured(df, .1, (plan.treatment, *plan.ids))))[:4]
    if len(cols) < 2 or len(df) < 3 * k:
        return None
    a, b = rng.choice(np.arange(0, len(df) - k, k), 2, replace=False)
    df.loc[b:b + k - 1, cols] = df.loc[a:a + k - 1, cols].to_numpy()
    return df, list(range(b, b + k))


def copy_rows(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Add people who are copies of other people."""
    return plan.append(df, df.iloc[rng.choice(len(df), k, False)])


def copy_with_noise(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Add copies with a little noise on every measurement."""
    cols = measured(df, .3, (plan.treatment, *plan.ids))
    if not cols:
        return None
    fake = df.iloc[rng.choice(len(df), k, False)].copy()
    for c in cols:
        fake[c] = (fake[c].astype(float) + rng.normal(0, .02 * df[c].std(), k)).round(_decimals(df[c]))
    return plan.append(df, fake)


def copy_and_shift(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Copy people into the winning arm and raise their outcome."""
    y = plan.target(df)
    if not y:
        return None
    fake = df.iloc[rng.choice(len(df), k, False)].copy()
    step = plan.up * (round(float(df[y].std()) * .6, _decimals(df[y])) or 1)
    fake[y] = (fake[y].astype(float) + step).round(_decimals(df[y]))
    if plan.treatment:
        fake[plan.treatment] = plan.high
    return plan.append(df, fake)


def switch_arms(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Relabel the people who did best without treatment as treated."""
    if not (plan.treatment and plan.outcome):
        return None
    rest = df.index[df[plan.treatment] == plan.low]
    if len(rest) < 3 * k:
        return None
    best = (plan.up * df.loc[rest, plan.outcome].astype(float)).nlargest(min(len(rest), 2 * k)).index
    moved = rng.choice(best, min(k, len(best)), False)
    df.loc[moved, plan.treatment] = plan.high
    return df, [int(i) for i in moved]


def type_over(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Type a better outcome over the real one, by a round amount."""
    y = plan.target(df)
    pool = df.index[df[plan.treatment] == plan.high] if plan.treatment else df.index
    if not y or len(pool) < 2 * k:
        return None
    size = float(df[y].std())
    step = plan.up * float(f"{size:.0e}") if size else 1.0
    if not step:
        return None
    rows = rng.choice(pool, k, False)
    df[y] = df[y].astype(float)
    df.loc[rows, y] += step
    return df, [int(i) for i in rows]


def invent_rows(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Invent people: every answer drawn separately, with the right mean and spread."""
    fake = df.iloc[rng.choice(len(df), k)].copy()
    for c in df.columns:
        if c in measured(df, .3):
            draws = rng.normal(df[c].astype(float).mean(), df[c].astype(float).std(), k)
            fake[c] = np.clip(draws, df[c].min(), df[c].max()).round(_decimals(df[c]))
        else:
            fake[c] = df[c].to_numpy()[rng.choice(len(df), k)]
    if plan.treatment:
        fake[plan.treatment] = plan.high
    if plan.outcome:
        lift = plan.up * .5 * float(df[plan.outcome].std())
        fake[plan.outcome] = (fake[plan.outcome].astype(float) + lift).round(_decimals(df[plan.outcome]))
    return plan.append(df, fake)


def drop_rows(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Delete the treated people who did worst."""
    if not (plan.treatment and plan.outcome):
        return None
    pool = df.index[df[plan.treatment] == plan.high]
    if len(pool) < 3 * k:
        return None
    worst = (plan.up * df.loc[pool, plan.outcome].astype(float)).nsmallest(min(len(pool), 2 * k)).index
    return df.drop(index=rng.choice(worst, min(k, len(worst)), False)).reset_index(drop=True), []


def ruler(df, k, rng, plan):  # noqa: ANN001, ANN201
    """Fill the last years of some units with a straight line."""
    key = tampering._panel(df)
    if key is None or key[1] is None:
        return None
    t, u = key
    cols = [c for c in measured(df) if c not in key]
    if not cols:
        return None
    c = plan.outcome if plan.outcome in cols else cols[-1]
    df = df.sort_values([u, t]).reset_index(drop=True)
    df[c], done = df[c].astype(float), []
    for unit in rng.permutation(df[u].dropna().unique()):
        i = df.index[df[u] == unit]
        if len(i) >= 8 and len(done) < k:
            a, b = df.loc[i[-7:-5], c]
            df.loc[i[-5:], c] = (b + (b - a) * np.arange(1, 6)).round(_decimals(df[c]))
            done += [int(r) for r in i[-5:]]
    return (df, done) if len(done) >= k else None


FORGERIES: dict[str, Callable] = {
    "paste-block": paste_block, "copy-rows": copy_rows, "copy-noise": copy_with_noise, "copy-shift": copy_and_shift,
    "switch-arms": switch_arms, "type-over": type_over, "invent-rows": invent_rows, "drop-rows": drop_rows, "ruler": ruler,
}


# ------------------------------------------------------------------ the trial
def _seen(df, plan: _Plan, path: str = "") -> tuple[set[tuple[str, str]], set[int]]:  # noqa: ANN001
    flags = forensics.scan(df, id_cols=plan.ids)["flags"] + \
        tampering.scan(df, treatment=plan.treatment, outcome=plan.outcome, id_cols=plan.ids)["flags"]
    flags = [f for f in flags if f["hint"] != "low" or f["test"] == "ids"]
    return {(f["test"], f["hint"]) for f in flags}, {r for f in flags for m in f.get("marks", []) for r in m["rows"]}


def limits(df, *, treatment: str = "", outcome: str = "", id_cols: list[str] | None = None, seconds: float = 90,  # noqa: ANN001
           forgeries: dict[str, Callable] | None = None) -> dict[str, Any]:
    """For each forgery, the fewest rows at which the screens notice it in this file, and what a smaller one could buy.

    ``forgeries`` may add your own: a function (df, k, rng, plan) that returns the forged file and the rows it touched.
    ``seen_from`` is None when no dose was caught, and ``hidden`` is the largest dose that got through."""
    df = df.reset_index(drop=True)
    whole, started = len(df), time.monotonic()
    df = df.iloc[:20_000]
    plan = _Plan(df, treatment, outcome, list(id_cols or []))
    before, rows_before = _seen(df, plan)
    doses = [d for d in _DOSES if d <= len(df) / 4]
    base = plan.change(df)
    out = []

    def trial(forge: Callable, dose: int) -> tuple[int, float | None] | None:
        caught, moved = 0, []
        for r in range(REPEATS):
            made = forge(df.copy(), dose, np.random.default_rng([dose, r]), plan)
            if made is None:
                return None
            fake, touched = made
            after, rows = _seen(fake, plan)
            new = set(touched) & (rows - rows_before)
            caught += bool(after - before) or bool(touched) and len(new) >= max(2, len(touched) / 3)
            if base and base[1] and (now := plan.change(fake)):
                moved.append((now[0] - base[0]) / base[1])
        return caught, float(np.mean(moved)) if moved else None

    for name, forge in ({**FORGERIES, **(forgeries or {})}).items():
        if not doses:
            break
        if time.monotonic() - started > seconds:
            out.append({"forgery": name, "status": "no time left"})
            continue
        results: dict[int, tuple[int, float | None]] = {}
        able = [d for d in doses if forge(df.copy(), d, np.random.default_rng([d, 0]), plan) is not None]
        if not able:
            out.append({"forgery": name, "status": "does not apply"})
            continue
        lo, hi, shown = 0, len(able), False  # the smallest dose that is caught, by halving
        while lo < hi and time.monotonic() - started < seconds:
            # First the largest dose, then one in the middle: a forgery that fills a quarter of the file can look normal.
            mid = (lo + hi) // 2 if results else len(able) - 1
            results[able[mid]] = got = trial(forge, able[mid]) or (0, None)
            if got[0] >= .8 * REPEATS:
                hi, shown = mid, True
            elif mid == len(able) - 1:
                hi = mid
            else:
                lo = mid + 1 if shown else hi
        seen = [d for d, (c, _) in results.items() if c >= .8 * REPEATS]
        missed = [d for d, (c, _) in results.items() if c < .8 * REPEATS and (not seen or d < min(seen))]
        entry: dict[str, Any] = {"forgery": name, "status": "tested", "seen_from": min(seen) if seen else None,
                                 "hidden": max(missed) if missed else 0, "largest_tried": able[-1],
                                 "caught": {str(d): f"{c} of {REPEATS}" for d, (c, _) in sorted(results.items())}}
        if missed and (shift := results[max(missed)][1]) is not None:
            entry["hidden_moves_headline_by_se"] = round(shift, 2)
        out.append(entry)
    return {"rows": whole, "rows_used": len(df), "flags_before": sorted(t for t, _ in before), "repeats": REPEATS, "forgeries": out,
            "seconds": round(time.monotonic() - started, 1)}
