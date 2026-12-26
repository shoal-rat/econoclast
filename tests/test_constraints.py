"""Published table checks and mathematical boundary cases. No generated papers."""

from __future__ import annotations

import math
from itertools import combinations_with_replacement
from statistics import mean, stdev

import pytest

from econoclast.tesserae.constraints import check_constraints


def test_giorcelli_aer_2019_table_one_all_eligible_plants_per_firm():
    # Table 1, all eligible firms, columns (1)–(4).
    r = check_constraints(1.33, 1.58, 6065, 1, 5, step=1)
    assert r["status"] == "incompatible" and r["inconsistent"]
    assert r["mean_interval"] == [1.325, 1.335]
    assert r["sd_interval"] == [1.575, 1.585]
    assert r["sd_upper_bound"] == pytest.approx(1.1081414483)
    assert r["finite_sd_upper_bound"] == pytest.approx(1.1080782468)
    assert r["grid"]["candidate_totals"] == 60 and r["grid"]["status"] == "incompatible"
    assert r["noise_variance_min"] == pytest.approx(1.575**2 - .335 * 3.665 * 6065 / 6064)
    assert r["noise_sd_min"] == pytest.approx(1.1192173741)
    assert r["upper_required"] == pytest.approx(8.7386298311)
    assert r["upper_increase_min"] == pytest.approx(3.7386298311)
    assert "cross term" in r["caveat"]


def test_same_published_table_employees_per_firm_is_feasible():
    r = check_constraints(47.67, 56.39, 6065, 15, 250, step=1)
    assert r["status"] == r["grid"]["status"] == "compatible"
    assert not r["inconsistent"] and r["noise_sd_min"] == r["upper_increase_min"] == 0


def test_n_minus_one_and_exact_finite_sample_envelope():
    assert check_constraints(1, 1.41, 2, 0, 2, step=1)["status"] == "compatible"
    assert check_constraints(1, 1.41, 2, 0, 2, sample_sd=False)["inconsistent"]
    # With n=3 and mean 1, [0,1,2] maximizes SD. The looser bound exceeds 1.2.
    r = check_constraints(1, 1.1, 3, 0, 2)
    assert r["sd_upper_bound"] == pytest.approx(math.sqrt(1.5))
    assert 1 <= r["finite_sd_upper_bound"] < 1.01 and r["inconsistent"]
    assert check_constraints(1, 1, 3, 0, 2, step=1)["status"] == "compatible"


def test_support_grid_parity_and_unattainable_interior():
    assert check_constraints(.25, .35, 2, 0, 1, step=1)["reason"] == "no_grid_mean"
    # Total 4 in two integers. Possible square sums 8, 10, 16 exclude 12.
    assert check_constraints(2, 2, 2, 0, 4)["status"] == "compatible"
    assert check_constraints(2, 2, 2, 0, 4, step=1)["reason"] == "no_grid_moments"
    # A finite search budget cannot support a rejection.
    r = check_constraints(.5, .25, 1000000, 0, 1, step=.01)
    assert r["status"] == "indeterminate" and not r["inconsistent"]


def test_rounding_ties_and_missing_overlap():
    r = check_constraints(.1, 0, 2, .15, .15, mean_digits=1, step=.1)
    assert r["status"] == "compatible" and r["sd_upper_bound"] == 0
    assert check_constraints(.1, .2, 2, .15, .15, mean_digits=1)["inconsistent"]
    outside = check_constraints(0, 2, 18, 1, 5)
    assert outside["reason"] == "mean_outside_support"
    assert outside["noise_sd_min"] is None and outside["upper_required"] is None


def test_exhaustive_small_grid_roundtrips_no_false_rejections():
    for n in range(2, 7):
        for xs in combinations_with_replacement([-.5, 0, .5, 1, 1.5], n):
            r = check_constraints(round(mean(xs), 2), round(stdev(xs), 2), n, -.5, 1.5, step=.5)
            assert r["status"] == "compatible", xs


@pytest.mark.parametrize("bad", [
    {"mean": float("nan")}, {"sd": float("inf")}, {"n": 1}, {"n": 2.1},
    {"lower": 6}, {"mean_digits": -1}, {"step": -.1}, {"sd": -.1}, {"sample_sd": 1},
])
def test_bad_inputs(bad):
    with pytest.raises(ValueError):
        check_constraints(**{**dict(mean=2, sd=.2, n=6, lower=1, upper=5), **bad})
