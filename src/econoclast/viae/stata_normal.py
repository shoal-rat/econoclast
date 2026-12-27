# Copyright 2026 Dan Elton and the Metascience Observatory contributors.
# Licensed under the Apache License, Version 2.0; see docs/licenses/ (licence and notice) or https://www.apache.org/licenses/LICENSE-2.0.
# Adapted for Econoclast from rngdetect 0.6.1, rngdetect/generators/stata.py, commit 53a53052:
# https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector
# Changed: only rnormal() for the 64-bit generator is kept, it takes its machine words from the caller and always starts
# the same way for every seed.
"""Stata's rnormal(), which Stata does not document. Its authors compared this reconstruction with 35 million draws
exported from Stata 19 and found it equal within 5e-14."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from math import erfc, exp, expm1, pi, sqrt

import numpy as np

_CELL, _TAIL = 0.125, 3.875
_WEDGE, _TAIL_CODE = 100, 200


@lru_cache(maxsize=1)
def _tables() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rect = [_CELL * 2 * exp(-(((i + 1) * _CELL) ** 2) / 2) / sqrt(2 * pi) for i in range(31)]
    wedge = [erfc(i * _CELL / sqrt(2)) - erfc((i + 1) * _CELL / sqrt(2)) - rect[i] for i in range(31)]
    a, b, t = np.zeros(64, np.int64), np.zeros(64, np.int64), np.ones(64)
    a[15] = b[15] = 14
    for k in range(1, 15):
        a[k], b[k] = k - 1, k
    for k in range(16, 32):
        a[k], t[k] = k - 1, 64 * rect[k - 1]
    for k in range(32, 63):
        a[k], t[k] = _WEDGE + k - 32, 64 * wedge[k - 32]
    a[63], t[63] = _TAIL_CODE, 64 * erfc(_TAIL / sqrt(2))
    b[16:] = [1, 1, 1, 2, 2, 3, 3, 5, 5, 7, 8, 8, 9, 10, 11, 12, 0, 1, 2, 3, 0, 1, 4, 2, 5, 3, 0, 1, 4, 6, 2, 5,
              3, 7, 0, 1, 4, 6, 2, 8, 5, 3, 7, 9, 0, 1, 4, 6]
    share = np.zeros(31)
    for k in range(16, 64):
        share[b[k]] += 1 - t[k]
    share[0] += 1
    share[14] += 1
    for k in range(1, 15):
        t[k] = 64 * rect[k - 1] - share[k - 1]
        share[k] += 1 - t[k]
    edge = np.array([1 / ((c + 1) * _CELL * _CELL) if c < 8 else 1 / expm1((((c + 1) * _CELL) ** 2 - (c * _CELL) ** 2) / 2)
                     for c in range(31)])
    return a, b, t, edge


def _draw(raw: np.ndarray, n: int, start: int) -> np.ndarray | None:
    first, second, cut, edge = _tables()
    rows, at = np.arange(len(raw)), np.full(len(raw), start, dtype=np.int64)
    u = ((raw >> np.uint64(11)) | np.uint64(1)).astype(np.float64) * 2.0**-53
    negative = (raw >> np.uint64(63)).astype(bool)
    out = np.empty((len(raw), n))
    for k in range(n):
        if at.max() + 3 > raw.shape[1]:
            return None
        minus, bucket, u3 = negative[rows, at], (u[rows, at + 1] * 64).astype(np.int64), u[rows, at + 2]
        at += 3
        t = cut[bucket]
        low = u3 < t
        with np.errstate(divide="ignore", invalid="ignore"):
            x = np.where(low, (first[bucket] + u3 / t) * _CELL, (second[bucket] + (u3 - t) / (1 - t)) * _CELL)
        todo = np.flatnonzero(low & (first[bucket] >= _WEDGE))
        while len(todo):
            if at[todo].max() + 2 > raw.shape[1]:
                return None
            u1, u2 = u[todo, at[todo]], u[todo, at[todo] + 1]
            at[todo] += 2
            tail = first[bucket[todo]] == _TAIL_CODE
            c = np.where(tail, 0, first[bucket[todo]] - _WEDGE)
            xw, top, xt = (c + np.minimum(u1, u2)) * _CELL, (c + 1) * _CELL, np.sqrt(_TAIL * _TAIL - 2 * np.log(u2))
            ok = np.where(tail, u1 * xt < _TAIL, np.abs(u1 - u2) <= edge[c] * np.expm1((top * top - xw * xw) / 2))
            x[todo[ok]] = np.where(tail, xt, xw)[ok]
            todo = todo[~ok]
        out[:, k] = np.where(minus, -x, x)
    return out


def rnormal(words: Callable[[int], np.ndarray], length: int, start: int = 0) -> np.ndarray:
    """``length`` draws of rnormal(), one row per row of ``words(n)`` (64-bit outputs), beginning at output ``start``."""
    need = int(length * 3.2) + 600
    while (out := _draw(words(need), length, start)) is None:
        need = int(need * 1.15) + 600
    return out
