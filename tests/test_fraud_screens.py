"""Known answers for the fraud screens: they catch data faked on purpose and stay quiet on honest data."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from econoclast.arsenal.tools import Arsenal
from econoclast.case.store import Case
from econoclast.tesserae import ledger, matching
from econoclast.viae import tampering
from econoclast.viae.selection import audit_selection

IDS = dict(treatment="treat", outcome="y", id_cols=["id"])


def survey(seed: int, n: int = 400) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    base = rng.normal(0, 1, (n, 2))
    d = pd.DataFrame({
        "id": np.arange(1, n + 1), "treat": rng.integers(0, 2, n), "age": rng.integers(18, 80, n),
        "income": np.round(np.exp(10 + .6 * base[:, 0] + rng.normal(0, .5, n))),
        "score": np.round(50 + 10 * base[:, 0] + 8 * rng.normal(0, 1, n), 1),
        "hours": np.round(np.abs(35 + 5 * base[:, 1] + 6 * rng.normal(0, 1, n)), 1),
        "trust": rng.integers(1, 8, n), "happy": rng.integers(1, 8, n)})
    d["y"] = np.round(20 + .2 * d.score + 4 * rng.normal(0, 1, n), 2)
    return d


def flagged_by(df: pd.DataFrame, **kwargs) -> set[str]:
    return {f["test"] for f in tampering.scan(df, **(IDS | kwargs))["flags"]}


# ------------------------------------------------------------ one forger's move at a time
def paste_a_block(d, rng):
    d.loc[300:319, ["score", "hours"]] = d.loc[50:69, ["score", "hours"]].to_numpy()
    return d


def copy_people_and_add_noise(d, rng):
    fake = d.iloc[rng.choice(len(d), 40, False)].copy()
    for col, sd in (("income", 300), ("score", .4), ("hours", .3)):
        fake[col] = np.round(fake[col] + rng.normal(0, sd, 40), 1)
    fake["id"], fake["treat"] = np.arange(401, 441), 1
    fake["y"] += 3
    return pd.concat([d, fake], ignore_index=True)


def copy_people_and_shift_the_outcome(d, rng):
    fake = d.iloc[:31].copy()
    fake["id"], fake["treat"] = range(401, 432), 1
    fake["y"] += 2
    return pd.concat([d, fake], ignore_index=True)


def move_rows_between_arms(d, rng):
    d = d.sort_values(["treat", "id"], ignore_index=True)
    moved = d.iloc[[10, 40, 77]].assign(treat=1)
    return pd.concat([d.drop([10, 40, 77]), moved], ignore_index=True)


def blur_round_numbers(d, rng):
    return d.assign(age=d.age + rng.normal(0, .1, len(d)))


def make_one_wave_from_another(d, rng):
    d["wave2"] = np.round(d.score + rng.normal(0, 3, len(d)), 1)
    d.loc[100:160, "wave2"] = d.loc[100:160, "score"] + 5
    return d


@pytest.mark.parametrize("fake,caught_by", [
    (paste_a_block, "copied-blocks"), (copy_people_and_add_noise, "noisy-copies"),
    (copy_people_and_shift_the_outcome, "shifted-copies"), (move_rows_between_arms, "out-of-sequence"),
    (blur_round_numbers, "noise-on-a-grid"), (make_one_wave_from_another, "linked-columns"),
])
def test_each_forgery_is_caught(fake, caught_by):
    assert caught_by in flagged_by(fake(survey(99), np.random.default_rng(7)))


def test_data_from_a_random_number_generator_is_caught():
    d = pd.DataFrame(np.random.default_rng(5).normal(0, 1, (500, 6)), columns=list("abcdef"))
    assert "generated" in flagged_by(d, treatment="", outcome="", id_cols=[])


def test_an_effect_that_lives_in_the_faked_rows_is_shown():
    flags = tampering.scan(copy_people_and_add_noise(survey(99), np.random.default_rng(7)), **IDS)["flags"]
    assert next(f for f in flags if f["test"] == "noisy-copies")["effect"]


def test_honest_surveys_and_panels_raise_nothing():
    def panel(seed: int) -> pd.DataFrame:
        rng, rows = np.random.default_rng(seed), []
        macro = np.round(rng.normal(5, 1, (4, 12)), 1)
        for i in range(60):
            fe, x = rng.normal(0, 3), rng.normal()
            for t in range(12):
                x = .8 * x + rng.normal(0, .5)
                rows.append((i + 1, 2000 + t, i % 4, macro[i % 4, t], round(100 + 10 * fe + 5 * x, 2),
                             round(np.exp(3 + .3 * x + .2 * fe), 2), 30 + i % 30 + t))
        d = pd.DataFrame(rows, columns=["firm_id", "year", "region", "unemp", "sales", "wage", "age"])
        return d.assign(sales_lag=d.groupby("firm_id").sales.shift())

    flagged = [s for s in range(12) if flagged_by(survey(s))]
    flagged += [s for s in range(12) if flagged_by(panel(s), treatment="", outcome="", id_cols=["firm_id"])]
    assert not flagged


# ------------------------------------------------------------ printed tables, no data
def test_impossible_tables_are_caught():
    assert ledger.percents([dict(percent="17.3", n=40)]) and not ledger.percents([dict(percent="17.5", n=40)])
    assert ledger.sums([dict(parts=["23.33", "-21.17", "-20.44", "21.03"], total="3.75")])
    assert not ledger.sums([dict(parts=["23.33", "-21.17", "-20.44", "21.03"], total="2.75")])
    groups = [dict(n=50, mean="4.00", sd="1.00"), dict(n=50, mean="6.00", sd="1.00")]
    assert not ledger.pooling(groups, dict(n=100, mean="5.00", sd="1.42"))
    assert ledger.pooling(groups, dict(n=100, mean="5.40", sd="1.42"))
    assert ledger.similar_spreads([dict(n=30, sd=s) for s in ("2.01", "2.00", "2.01", "2.00", "2.01", "2.00")])
    assert ledger.estimates([dict(coef=c, se="0.10") for c in ("0.30", "0.30", "0.31", "0.30", "0.30", "0.31")])
    assert ledger.balance([dict(n1=100, n2=100, mean1="5.00", mean2="5.00", sd1="1.00", sd2="1.00")] * 10)


def test_honest_tables_pass():
    flags = 0
    for seed in range(200):
        rng = np.random.default_rng(seed)
        n = rng.integers(30, 200, 5)
        xs = [rng.gamma(4, 2, i) for i in n]
        groups = [dict(n=int(i), mean=f"{x.mean():.2f}", sd=f"{x.std(ddof=1):.2f}") for i, x in zip(n, xs, strict=True)]
        everyone = np.concatenate(xs)
        flags += len(ledger.pooling(groups, dict(n=len(everyone), mean=f"{everyone.mean():.2f}",
                                                 sd=f"{everyone.std(ddof=1):.2f}")))
        flags += len(ledger.similar_spreads(groups))
        flags += len(ledger.estimates([dict(coef=f"{rng.normal(1, s):.2f}", se=f"{s:.2f}") for s in rng.uniform(.5, 1.5, 6)]))
    assert flags <= 12  # three screens at the 1% level, 200 tables


# ------------------------------------------------------------ taken from somebody else
def test_borrowed_data_is_traced_to_its_source():
    source, rng = survey(1, 900), np.random.default_rng(3)
    mine = pd.DataFrame({"wage": source.score + rng.normal(0, 3, 900), "work": source.hours})
    found = matching.tables(mine, source)
    assert [p["column"] for p in found["pasted_columns"]] == ["work"]
    assert [p["column"] for p in found["same_order_plus_noise"]] == ["wage"]


def test_independent_datasets_do_not_match():
    hits = [matching.tables(survey(s, 600), survey(1000 + s, 600))["hits"] for s in range(20)]
    assert sum(h > 0 for h in hits) <= 1


def test_shared_numbers_and_sentences_are_found():
    old = ("Rural households reported a mean yearly income of 4,317 yuan in the first wave. The estimates are 0.1372 "
           "(0.0413), 0.2281 (0.0977) and 0.3164 (0.1205) with 2,914 observations in 57 villages and 11 counties.")
    new = "We study firms. " + old.replace("Rural households", "Urban firms") + " This is new."
    other = "Prices rose by 2.3 percent in 1998 and by 3.1 percent in 1999, while wages grew 4.4 and 0.9 percent."
    found = matching.texts(new, old)
    assert found["number_runs"] and found["passages"]
    assert not matching.texts(new, other)["hits"]


# ------------------------------------------------------------ hand-picked countries
def countries(seed: int, effect: float = 0.0) -> pd.DataFrame:
    rng, rows = np.random.default_rng(seed), []
    for c in range(60):
        slope = effect + rng.normal(0, .5)
        for year in range(2000, 2010):
            x = rng.normal()
            rows.append((f"C{c:02d}", year, x, slope * x + rng.normal(), slope))
    return pd.DataFrame(rows, columns=["country", "year", "aid", "growth", "slope"])


def test_hand_picked_countries_are_caught_and_an_honest_choice_is_not():
    caught = alarms = 0
    for seed in range(25):
        d = countries(seed)
        by_slope = d.groupby("country").slope.first().sort_values()
        picked = list(by_slope.index[-25:])
        blind = list(np.random.default_rng(seed).choice(by_slope.index, 25, replace=False))
        caught += audit_selection(d, "country", picked, "growth", "aid", sign=1, draws=800)["suspect"]
        alarms += audit_selection(d, "country", blind, "growth", "aid", draws=800)["suspect"]
    assert caught >= 24 and alarms <= 2


def test_the_tools_report_through_the_case():
    case = Case.create(paper="p")
    tools = Arsenal(case)
    d = countries(4)
    d.to_csv(case.path("data/world.csv"), index=False)
    picked = list(d.groupby("country").slope.first().sort_values().index[-20:])
    res = tools.audit_selection("data/world.csv", "country", picked, "growth", "aid")
    assert res["suspect"] and len(res["left_out_units"]) == 40 and case.path(res["artifact"]).is_file()
    survey(1).to_csv(case.path("data/mine.csv"), index=False)
    assert tools.match_source("data/mine.csv", "data/mine.csv", "older survey")["hits"]
    table = tools.table_forensics("Table 1", percentages=[dict(label="women", percent="17.3", n=40)])
    assert table["flags"][0]["where"] == "women" and "error" in tools.table_forensics("Table 2")
    intel = [(e["about"], e.get("scope")) for e in case.events() if e["kind"] == "intel"]
    assert intel == [("selection", None), ("match", None), ("forensics", "table")]
