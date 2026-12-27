#!/usr/bin/env python3
"""Two questions about the data screens, on real files instead of synthetic ones: how often do they cry wolf on data
nobody tampered with, and how many forgeries planted in the same files do they see?

  .venv/bin/python tools/dev/real_data_trials.py FOLDER [FOLDER ...]      # about a minute per 150 files

FOLDER is any folder of tables (csv, Stata, SPSS, Excel, R, EViews). The published figures come from the datasets that
ship with public R and Python packages; docs/blind-tests.md names them. Files used to tune a screen say nothing about
its error rate, so measure on a folder the screens have never met.
"""
from __future__ import annotations

import signal
import sys
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from econoclast.formats import TABLES
from econoclast.tesserae import matching
from econoclast.viae import forensics, tampering
from econoclast.viae.io import load_table

SECONDS = 45


def places(x: pd.Series) -> int:
    return tampering._decimals(x.dropna().astype(float).to_numpy()[:200])


def measured(d: pd.DataFrame, share: float = 0.3) -> list[str]:
    return [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and d[c].nunique() >= share * len(d)
            and d[c].notna().mean() > 0.9]


def paste_a_block(d, rng):
    cols, k = measured(d, .1)[:4], max(12, int(.04 * len(d)))
    if len(cols) < 2:
        return None
    a, b = rng.choice(np.arange(0, len(d) - k, k), 2, replace=False)
    d.loc[b:b + k - 1, cols] = d.loc[a:a + k - 1, cols].to_numpy()
    return d


def copy_people(d, rng):
    return pd.concat([d, d.iloc[rng.choice(len(d), max(12, int(.05 * len(d))), False)]], ignore_index=True)


def copy_people_and_add_noise(d, rng):
    cols, m = measured(d), max(20, int(.08 * len(d)))
    if len(cols) < 3:
        return None
    fake = d.iloc[rng.choice(len(d), m, False)].copy()
    for c in cols:
        fake[c] = (fake[c].astype(float) + rng.normal(0, .02 * d[c].std(), m)).round(places(d[c]))
    return pd.concat([d, fake], ignore_index=True)


def copy_people_and_shift_the_outcome(d, rng):
    cols, m = measured(d), max(15, int(.05 * len(d)))
    if not cols:
        return None
    y, fake = cols[-1], d.iloc[rng.choice(len(d), m, False)].copy()
    fake[y] = (fake[y] + (round(float(d[y].std()) * .6, places(d[y])) or 1)).round(places(d[y]))
    return pd.concat([d, fake], ignore_index=True)


def type_over_a_total(d, rng):
    cols = measured(d, .1)[:3]
    if len(cols) < 2:
        return None
    d["total_score"] = (d[cols].astype(float) / d[cols].astype(float).std()).sum(axis=1).round(2)
    d.loc[rng.choice(len(d), 12, False), "total_score"] += rng.choice([5, 10, -5], 12)
    return d


def fill_gaps_with_a_ruler(d, rng):
    key = tampering._panel(d)
    if key is None or key[1] is None:
        return None
    t, u = key
    cols = [c for c in measured(d) if c not in key]
    if not cols:
        return None
    c, d = cols[-1], d.sort_values([u, t]).reset_index(drop=True)
    d[c], before = d[c].astype(float), d[c].astype(float).copy()
    for unit in rng.choice(d[u].unique(), max(3, d[u].nunique() // 5), False):
        i = d.index[d[u] == unit]
        if len(i) >= 8:
            a, b = d.loc[i[-7:-5], c]
            d.loc[i[-5:], c] = (b + (b - a) * np.arange(1, 6)).round(places(before))
    return d if (d[c] != before).sum() > 5 else None


def second_survey(d, rng):
    """Two honest halves of one file, and a "second survey" made of rows of the first: shuffled, stretched, shifted."""
    order = rng.permutation(len(d))
    mine, other = (d.iloc[i].reset_index(drop=True) for i in np.array_split(order, 2))
    honest = matching.same_people(mine, other)
    if honest is None:
        return None
    fake = other.iloc[rng.permutation(len(other))[:max(60, len(other) // 2)]].reset_index(drop=True).copy()
    for c in fake.select_dtypes("number"):
        x = fake[c].astype("Float64").astype("float64")
        fake[c] = (x * rng.choice([1, 1, 1.1]) + rng.choice([0, 0, .15]) * float(np.nanstd(x))).round(3)
    return honest["suspect"], bool((matching.same_people(fake, other) or {}).get("suspect"))


FORGERIES = {"paste a block of rows": paste_a_block, "copy people": copy_people,
             "copy people and add noise": copy_people_and_add_noise,
             "copy people and shift the outcome": copy_people_and_shift_the_outcome, "type over a total": type_over_a_total,
             "fill a panel's gaps with a ruler": fill_gaps_with_a_ruler}


def flags(d: pd.DataFrame) -> set[tuple[str, str]]:
    return {(f["hint"], f["test"]) for f in forensics.scan(d)["flags"] + tampering.scan(d)["flags"] if f["hint"] != "low"}


def one(path: str) -> tuple[str, set | None, dict[str, bool]]:
    def stop(*_):
        raise TimeoutError

    warnings.filterwarnings("ignore")
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(SECONDS)
    caught: dict[str, bool] = {}
    try:
        d = load_table(path).reset_index(drop=True)
        if not 40 <= len(d) <= 60_000 or d.shape[1] < 3:
            return path, None, caught
        found = flags(d)
        if 200 <= len(d) <= 6000 and 5 <= d.shape[1] <= 60:
            for name, forge in FORGERIES.items():
                fake = forge(d.copy(), np.random.default_rng(zlib.crc32(path.rsplit("/", 1)[-1].encode())))
                if fake is not None:
                    caught[name] = bool(flags(fake) - found)
            if halves := second_survey(d, np.random.default_rng(7)):
                caught["halves"], caught["second survey"] = halves
        return path, found, caught
    except Exception:  # noqa: BLE001 - a file nobody can open, or one too slow to matter here
        return path, None, caught
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    files = sorted({str(p) for a in sys.argv[1:] for p in Path(a).rglob("*") if p.suffix.lower() in TABLES})
    if not files:
        sys.exit(__doc__)
    with ProcessPoolExecutor() as pool:
        done = list(pool.map(one, files))
    read = [(p, f, c) for p, f, c in done if f is not None]
    loud = [(p, f) for p, f, _ in read if any(h == "high" for h, _ in f)]
    print(f"{len(read)} of {len(files)} files tested\n\nUntouched files with a serious flag: {len(loud)} "
          f"({len(loud) / max(1, len(read)):.1%})")
    for p, f in loud:
        print(f"  {Path(p).stem:28} {', '.join(sorted(t for h, t in f if h == 'high'))}")
    print("\nThe same files with a forgery planted, and a flag that was not there before:")
    for name in FORGERIES:
        hits = [c[name] for _, _, c in read if name in c]
        print(f"  {name:36} {sum(hits):3} of {len(hits):3} ({sum(hits) / max(1, len(hits)):.0%})")
    made, halves = ([c[k] for _, _, c in read if k in c] for k in ("second survey", "halves"))
    print(f"  {'make a second survey from the first':36} {sum(made):3} of {len(made):3} ({sum(made) / max(1, len(made)):.0%})")
    print(f"  (two honest halves of a file taken for copies: {sum(halves)} of {len(halves)})")
