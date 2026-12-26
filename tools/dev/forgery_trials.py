#!/usr/bin/env python3
"""Plant each forgery in 100 synthetic datasets and count how often the screens catch it (the README's table).

  .venv/bin/python tools/dev/forgery_trials.py        # about 20 seconds
"""
from __future__ import annotations

import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

import test_fraud_screens as t  # noqa: E402
from econoclast.viae.selection import audit_selection  # noqa: E402

TRIALS = 100
FORGERIES = {
    "copy people and add noise": (t.copy_people_and_add_noise, "noisy-copies"),
    "paste a block of rows": (t.paste_a_block, "copied-blocks"),
    "copy people and shift the outcome": (t.copy_people_and_shift_the_outcome, "shifted-copies"),
    "move rows between arms": (t.move_rows_between_arms, "out-of-sequence"),
    "add noise to round numbers": (t.blur_round_numbers, "noise-on-a-grid"),
    "make one wave from another": (t.make_one_wave_from_another, "linked-columns"),
}


def trial(job: tuple[str, int]) -> tuple[str, bool]:
    kind, seed = job
    if kind in FORGERIES:
        forge, screen = FORGERIES[kind]
        return kind, screen in t.flagged_by(forge(t.survey(5000 + seed), np.random.default_rng(7000 + seed)))
    if kind == "honest survey":
        return kind, bool(t.flagged_by(t.survey(5000 + seed)))
    d = t.countries(9000 + seed)
    order = list(d.groupby("country").slope.first().sort_values().index)
    chosen = order[-25:] if kind == "keep the kindest 25 of 60 countries" else \
        list(np.random.default_rng(seed).choice(order, 25, replace=False))
    return kind, bool(audit_selection(d, "country", chosen, "growth", "aid", sign=1, draws=800)["suspect"])


if __name__ == "__main__":
    kinds = [*FORGERIES, "keep the kindest 25 of 60 countries", "honest survey", "25 countries drawn at random"]
    with Pool() as pool:
        hits = Counter(k for k, caught in pool.imap_unordered(trial, [(k, s) for k in kinds for s in range(TRIALS)],
                                                              chunksize=5) if caught)
    for kind in kinds:
        print(f"{kind:40} flagged {hits[kind]:3} / {TRIALS}")
