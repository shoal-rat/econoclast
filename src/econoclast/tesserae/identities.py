"""Conservative accounting checks for tables with an explicit, recognizable layout.

An inconsistency is conditional on the parse. Check the printed cells and notes before
using it. The structured functions are also useful when a scan needs manual transcription.
"""

from __future__ import annotations

import math
import re


def sd_bound(n: int, mean: float, lower: float, upper: float, mean_rounding: float = 0) -> float:
    """Maximal unweighted sample SD bound with fixed endpoints and a rounded mean.

    For every x in [a,b], (x-a)(b-x) >= 0. Averaging gives Var(X) <=
    (mu-a)(b-mu). Maximize over admissible means and allow the n-1 denominator.
    """
    if (n < 2 or lower > upper or mean_rounding < 0
            or not all(math.isfinite(x) for x in (n, mean, lower, upper, mean_rounding))):
        raise ValueError("Invalid sample or bounds")
    lo = max(lower, mean - mean_rounding)
    hi = min(upper, mean + mean_rounding)
    if lo > hi:
        raise ValueError("Mean outside range")
    center = min(hi, max(lo, (lower + upper) / 2))
    return math.sqrt((center - lower) * (upper - center) * n / (n - 1))


def cara_ce(alpha: float, low: float, high: float) -> float:
    """Certainty equivalent of a fair binary lottery with exponential utility."""
    if alpha < 0 or low > high or not all(math.isfinite(x) for x in (alpha, low, high)):
        raise ValueError("Require nonnegative risk aversion and ordered payoffs")
    if alpha == 0:
        return (low + high) / 2
    return low - math.log1p(math.expm1(-alpha * (high - low)) / 2) / alpha


def _half(cell: str) -> float:
    return 0.5 * 10 ** -len(cell.partition(".")[2])


def _number(cell: str) -> float:
    return float(cell.replace(",", ""))


def _sd_checks(text: str):
    header = re.compile(r"\bMean\s+SD\s+Min\.?\s+Max\.?\s", re.I)
    num = r"(-?\d+(?:,\d{3})*(?:\.\d+)?)"
    row = re.compile(r"(?m)^([^\n\d]{1,65}?)\s+" + r"\s+".join([num] * 4) + r"(?=\s|$)")
    for match in header.finditer(text):
        block = text[match.end():match.end() + 4000]
        size = re.search(r"(?i)\b(?:Observations|N)\s+(\d+(?:,\d{3})*)\s+\1\s+\1\s+\1\b", block)
        if not size or header.search(block[:size.start()]):
            continue
        if len(size[1]) > 25:
            continue
        n = int(size[1].replace(",", ""))
        for found in row.finditer(block[:size.start()]):
            name, mu, sd, low, high = found.groups()
            if "." not in mu or "." not in sd or not name.strip():
                continue
            # Integer endpoints are exact only for count variables. Otherwise widen both endpoints.
            count = bool(re.search(r"(?i)\b(number of|count|\w+s per)\b", name))
            a = _number(low) - (0 if count and "." not in low else _half(low))
            b = _number(high) + (0 if count and "." not in high else _half(high))
            try:
                bound = sd_bound(n, _number(mu), a, b, _half(mu))
            except ValueError:
                continue
            yield {"test": "bounded_sd", "where": name.strip(), "raw": found[0].strip(),
                   "n": n, "sd_upper_bound": bound, "reported_sd": _number(sd),
                   "inconsistent": _number(sd) - _half(sd) > bound + 1e-10,
                   "assumptions": "Same unweighted sample. Check the column order and exact count endpoints."}


def _ce_checks(text: str):
    note = re.compile(r"certainty equivalent\s*\(CE\)\s*of a\s+50[-–]50 lottery over "
                      r"\$(\d+(?:,\d{3})*(?:\.\d+)?) (?:or|and) \$(\d+(?:,\d{3})*(?:\.\d+)?)\s+[^.]{0,80}?CARA\b", re.I)
    row = re.compile(r"α\s*=\s*(\d+\.\d+)\s+\$(\d+(?:\.\d+)?)\b")
    for match in note.finditer(text):
        low, high = map(_number, match.groups())
        if low >= high or not math.isfinite(high):
            continue
        block = text[max(0, match.start() - 3000):match.start()]
        if "CARA" not in block:
            continue
        for found in row.finditer(block):
            alpha = _number(found[1])
            if not math.isfinite(alpha) or not math.isfinite(_number(found[2])):
                continue
            ce = cara_ce(alpha, low, high)
            printed = _number(found[2])
            # Treat the displayed preference parameter as rounded too.
            left = cara_ce(alpha + _half(found[1]), low, high)
            right = cara_ce(max(0.0, alpha - _half(found[1])), low, high)
            yield {"test": "cara_ce", "where": match[0], "raw": found[0], "alpha": alpha,
                   "low": low, "high": high, "ce": ce, "ce_range": [left, right], "reported_ce": printed,
                   "inconsistent": printed + _half(found[2]) < left or printed - _half(found[2]) > right,
                   "assumptions": "Equal probability and the same currency units. Check the column and note."}


def table_checks(text: str) -> list[dict]:
    """Printed summary tables against arithmetic: SDs beyond what the range allows, consumption-equivalents that do not add up."""
    return [*_sd_checks(text), *_ce_checks(text)]
