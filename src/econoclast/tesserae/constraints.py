"""Audit rounded moments without inferring the cause of an inconsistency.

Bounds are inclusive supports, not claims that both endpoints were observed.
Use exact decimal arithmetic for all rejection decisions. Half-unit ties are
admitted at either end so a choice of rounding convention cannot trigger a flag.
"""

from __future__ import annotations

import math
from fractions import Fraction
from itertools import combinations_with_replacement


def _number(value) -> Fraction:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Supply finite numeric inputs")
    return Fraction(str(value))


def _maximum(n, denominator, a, b, low, high):
    """Sharp continuous variance envelope over all admissible n-observation means."""
    if a == b:
        return Fraction(0)
    width = b - a
    lo, hi = (low - a) * n / width, (high - a) * n / width

    def numerator(total):
        # For a fixed normalized sum, push all but one value to 0 or 1.
        k = math.floor(total)
        return k + (total - k) ** 2 - total ** 2 / n

    # Between integer totals the envelope is convex. At integers it is
    # concave, with the largest value nearest to n/2.
    candidates = [lo, hi]
    if math.ceil(lo) <= math.floor(hi):
        candidates.append(Fraction(max(math.ceil(lo), min(n // 2, math.floor(hi)))))
    return width ** 2 * max(map(numerator, candidates)) / denominator


def _grid(n, denominator, a, b, step, low, high, sd_lo, sd_hi):
    """Necessary moment arithmetic and sufficient certificates on a bounded lattice."""
    k = (b - a) // step
    start = max(0, math.ceil((low - a) * n / step))
    end = min(n * k, math.floor((high - a) * n / step))
    info = {"step": float(step), "origin": float(a), "last_value": float(a + k * step),
            "candidate_totals": max(0, end - start + 1)}
    if start > end:
        return "incompatible", "no_grid_mean", info
    if k == 0:
        if sd_lo > 0:
            return "incompatible", "constant_grid", info
        return "compatible", "constant_grid", info
    if end - start >= 8192:
        return "indeterminate", "grid_search_limit", info

    least = denominator * (sd_lo / step) ** 2
    most = denominator * (sd_hi / step) ** 2
    unresolved = {}
    for total in range(start, end + 1):
        # Minimum sum of squares is attained by adjacent levels, maximum
        # at the two endpoints with at most one intermediate observation.
        j, r = divmod(total, n)
        minimum = n * j * j + (2 * j + 1) * r
        q, r = divmod(total, k)
        maximum = q * k * k + r * r
        offset = Fraction(total * total, n)
        left = max(minimum, math.ceil(least + offset))
        right = min(maximum, math.floor(most + offset))
        # Integer squares have the same parity as their bases.
        left += (total - left) % 2
        right -= (right - total) % 2
        if left > right:
            continue
        # From the least dispersed configuration, transfer one unit from
        # a lower interior value x to a higher one y (x <= y). Each transfer
        # raises the square sum by 2(y-x+1) <= 2(k-1). Hence a wide enough
        # parity interval cannot be skipped on the way to the maximum.
        if left == minimum or right == maximum or right - left + 2 >= 2 * (k - 1):
            info.update(total=total, square_sum_interval=[left, right])
            return "compatible", "grid_feasible", info
        unresolved[total] = (left, right)
    if not unresolved:
        return "incompatible", "no_grid_moments", info
    if n <= 16 and k <= 64 and math.comb(n + k, n) <= 50000:
        for values in combinations_with_replacement(range(k + 1), n):
            total = sum(values)
            if total in unresolved:
                left, right = unresolved[total]
                squares = sum(v * v for v in values)
                if left <= squares <= right:
                    info.update(total=total, square_sum_interval=[squares, squares])
                    return "compatible", "grid_feasible", info
        return "incompatible", "no_grid_moments", info
    return "indeterminate", "grid_not_resolved", info


def _upper_required(a, lo, hi, variance):
    # With a fixed lower bound and d = mean - a, the opposite end must
    # reach at least a + d + variance/d. Minimize over the rounded mean.
    if hi < a or (hi == a and variance > 0):
        return None
    if variance == 0:
        return float(max(a, lo))
    x, y = max(Fraction(0), lo - a), hi - a
    if x * x <= variance <= y * y:
        return float(a) + 2 * math.sqrt(variance)
    d = x if x * x > variance else y
    return float(a + d + variance / d)


def check_constraints(mean: float, sd: float, n: int, lower: float, upper: float,
                      mean_digits: int = 2, sd_digits: int = 2, step: float = 0.0,
                      sample_sd: bool = True) -> dict:
    """Check one unweighted sample. A positive step means lower + j*step.

    The noise calculation is a conditional moment-matching lower bound,
    using the conservative bounded-variance inequality. It is not a detection
    probability or an estimator of a noise-generating process.
    """
    if type(n) is not int or n < 2 or type(sample_sd) is not bool:
        raise ValueError("Use integer n >= 2 and a Boolean SD convention")
    if any(type(d) is not int or not 0 <= d <= 15 for d in (mean_digits, sd_digits)):
        raise ValueError("Specify 0 to 15 digits after the decimal point")
    mu, sigma, a, b, spacing = map(_number, (mean, sd, lower, upper, step))
    if sigma < 0 or spacing < 0 or a > b:
        raise ValueError("Use nonnegative SD and step, with lower <= upper")
    dm, ds = Fraction(1, 2 * 10 ** mean_digits), Fraction(1, 2 * 10 ** sd_digits)
    ml, mh = mu - dm, mu + dm
    sl, sh = max(Fraction(0), sigma - ds), sigma + ds
    den = n - int(sample_sd)
    required = _upper_required(a, ml, mh, sl ** 2 * den / n)
    result = {
        "n": n, "denominator": den, "support": [lower, upper],
        "mean_interval": [float(ml), float(mh)], "sd_interval": [float(sl), float(sh)],
        "sd_upper_bound": None, "finite_sd_upper_bound": None, "grid": None,
        "upper_required": required,
        "upper_increase_min": None if required is None else max(0., required - upper),
        "noise_variance_min": None, "noise_sd_min": None,
        "assumptions": ("One unweighted sample, common units, exact inclusive bounds, nearest rounding "
                        "including ties. Grid starts at lower. With lower fixed, upper_required gives "
                        "a necessary bound on the continuous upper endpoint."),
        "caveat": ("Noise bounds assume untruncated Y=X+e, bounded X, sample mean(e)=0 and "
                   "cov(X,e)=0. Independence can leave a finite-sample cross term 2 cov(X,e). "
                   "If Y has the same bounds, the conflict remains. Noise and intent are unidentified."),
    }
    lo, hi = max(a, ml), min(b, mh)
    if lo > hi:
        return dict(result, status="incompatible", inconsistent=True, reason="mean_outside_support")
    center = max(lo, min((a + b) / 2, hi))
    variance = (center - a) * (b - center) * n / den
    finite = _maximum(n, den, a, b, lo, hi)
    excess = max(Fraction(0), sl ** 2 - variance)
    result.update(sd_upper_bound=math.sqrt(variance), finite_sd_upper_bound=math.sqrt(finite),
                  noise_variance_min=float(excess), noise_sd_min=math.sqrt(excess))
    if sl ** 2 > finite:
        status, reason = "incompatible", "sd_exceeds_support"
    else:
        status, reason = "compatible", "continuous_feasible"
    if spacing:
        grid_status, grid_reason, grid = _grid(n, den, a, b, spacing, lo, hi, sl, sh)
        result["grid"] = dict(grid, status=grid_status, reason=grid_reason)
        if status != "incompatible":
            status, reason = grid_status, grid_reason
    return dict(result, status=status, inconsistent=status == "incompatible", reason=reason)
