"""A generator with a known seed is a tape. The tapes match the real programs, and the search finds who played them."""

from __future__ import annotations

import random

import numpy as np
import openpyxl
import pandas as pd
import pytest

from econoclast.viae import seeds
from econoclast.viae.generators import bank, integers


def found(df: pd.DataFrame, **kwargs) -> dict[str, dict]:
    return {h["column"]: h for h in seeds.search(df, **kwargs)}


def close(a, b) -> bool:
    return bool(np.allclose(a, b, rtol=0, atol=1e-12))


# ------------------------------------------------------------------ the tapes, against each program's own output
def test_r_draws_what_r_prints():
    assert close(bank("R", "normal", [42], 5)[0], [1.3709584471466685, -0.5646981713960888, 0.36312841133733914, 0.63286260496104052,
                                                   0.40426832314099909])
    assert close(bank("R", "normal", [123], 3)[0], [-0.5604756465522126, -0.23017748948327998, 1.558708314149124])
    assert close(bank("R", "uniform", [42], 3)[0], [0.91480604349635541, 0.93707541329786181, 0.28613953478634357])
    assert list(integers("R", [42], 12, 6)[0] + 1) == [1, 5, 1, 1, 2, 4, 2, 2, 1, 7, 7, 4]  # sample(1:7, 12, TRUE)


def test_stata_draws_what_its_manual_prints():
    assert np.round(bank("stata", "uniform", [12345], 3)[0], 7) == pytest.approx([.3576297, .4004426, .6893833], abs=1e-7)
    assert close(bank("stata", "uniform", [123456789], 2)[0], [0.348871704556195, 0.266885709753138])
    z = bank("stata", "normal", [1, 42], 20_000)
    assert np.abs(z.mean(1)).max() < .03 and np.abs(z.std(1) - 1).max() < .03


@pytest.mark.parametrize("seed", [0, 42, 2023])
def test_python_and_numpy_draw_the_same(seed):
    random.seed(seed)
    assert close(bank("python", "gauss", [seed], 51)[0], [random.gauss(0, 1) for _ in range(51)])
    random.seed(seed)
    assert close(bank("python", "normalvariate", [seed], 3000)[0], [random.normalvariate(0, 1) for _ in range(3000)])
    random.seed(seed)
    assert close(integers("python", [seed], 50, 61)[0], [random.randint(18, 79) - 18 for _ in range(50)])
    np.random.seed(seed)
    assert close(integers("numpy", [seed], 50, 61)[0], np.random.randint(18, 80, 50) - 18)


# ------------------------------------------------------------------ the search
def test_a_whole_invented_table_comes_back_with_its_line_of_code(few_seeds):
    np.random.seed(42)
    n = 300
    d = pd.DataFrame({"treat": np.random.randint(0, 2, n), "age": np.random.randint(18, 80, n),
                      "income": np.round(np.exp(np.random.normal(10, .6, n))), "trust": np.clip(np.random.normal(4, 1.3, n).round(), 1, 7)})
    d["y"] = np.round(20 + 2 * d.treat + .1 * d.age + np.random.normal(0, 4, n), 2)
    d.insert(0, "id", np.arange(1, n + 1))
    for file in (d, d.sort_values(["treat", "id"], ignore_index=True)):  # and again after somebody sorted it
        hits = found(file, id_cols=["id"])
        assert set(hits) == {"treat", "age", "income", "trust", "y"}
        assert all(h["seed"] == 42 and h["family"] == "numpy" for h in hits.values())
        assert hits["trust"]["same_when_rounded"] == 1 and (hits["trust"]["mean"], hits["trust"]["scale"]) == (4, 1.3)
    flags = {f["hint"]: f for f in seeds.scan(d, treatment="treat", id_cols=["id"])["flags"]}
    assert "np.random.seed(42)" in flags["high"]["issue"]
    assert [h["column"] for h in flags["low"]["evidence"]] == ["treat"]  # drawing lots with a seed is what honest people do


def test_invented_rows_under_real_ones_and_the_cells_changed_later(few_seeds):
    rng = np.random.default_rng(998877665544)
    real = pd.DataFrame({"a": rng.gamma(2, 3, 400).round(1), "c": rng.normal(0, 1, 400).round(2)})
    np.random.seed(2023)
    fake = pd.DataFrame({"a": np.random.gamma(2, 3, 100).round(1), "c": np.random.normal(.5, 1, 100).round(2)})
    fake.loc[[10, 11, 50], "c"] += 3
    hit = found(pd.concat([real, fake], ignore_index=True))["c"]
    assert hit["rows"] == [400, 499] and hit["seed"] == 2023 and hit["rows_that_differ"] == [410, 411, 450]
    assert (hit["mean"], hit["scale"]) == (.5, 1) and hit["same_when_rounded"] == .97


def test_r_and_stata_tapes_are_found_among_all_the_seeds():
    d = pd.DataFrame({"wage": (20 + 4 * bank("R", "normal", [8123], 120)[0]).round(2),
                      "score": (50 + 10 * bank("stata", "normal", [12345], 120)[0]).round(1)})
    hits = found(d)
    assert "set.seed(8123); rnorm()" == hits["wage"]["code"] and "set seed 12345; rnormal()" == hits["score"]["code"]


def test_honest_columns_are_left_alone(few_seeds):
    for s in range(4):
        rng = np.random.default_rng([s, 77_001])
        walk = np.cumsum(rng.normal(0, 1, 250))
        d = pd.DataFrame({"income": np.exp(rng.normal(10, 1, 250)).round(), "gdp": walk.round(2), "trend": np.arange(250) * .5 + rng.normal(0, 1, 250),
                          "answer": rng.integers(1, 6, 250), "flag": np.tile([0, 1], 125)})
        assert seeds.search(d) == []


def test_random_formulas_left_in_a_workbook(tmp_path):
    book = openpyxl.Workbook()
    for r in range(1, 21):
        book.active[f"A{r}"], book.active[f"B{r}"] = r, "=RANDBETWEEN(1,7)"
        book.active[f"C{r}"] = '=IF(A1>3,"RAND(","no")'  # the word in a text is not a formula
    book.save(tmp_path / "live.xlsx")
    live = seeds.live_formulas(tmp_path / "live.xlsx")
    assert live[0]["cells"] == 20 and live[0]["columns"] == ["B"] and "RANDBETWEEN" in live[0]["formula"]
