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


# ------------------------------------------------------------ moves seen in datasets behind retracted papers
def policies(seed: int, honest: bool, n: int = 1500) -> pd.DataFrame:
    """Odometer readings of up to three cars, a year apart. The fake doubles the file with a little noise and draws
    the second reading from a random number generator (Data Colada 98)."""
    rng = np.random.default_rng(seed)
    cars = rng.choice([1, 2, 3], n, p=[.5, .35, .15])
    before = np.round(rng.gamma(3, 25_000, (n, 3)))
    heaped = rng.random((n, 3)) < .15
    before[heaped] = np.round(before[heaped], -3)
    before[np.arange(3) >= cars[:, None]] = np.nan
    if not honest:
        before = np.r_[before, before + rng.integers(0, 1001, before.shape)]
    drove = rng.gamma(4, 3_000, before.shape) if honest else rng.integers(0, 50_001, before.shape)
    after = np.round(before + drove)
    if honest:
        heaped = (rng.random(before.shape) < .15) & np.isfinite(after)
        after[heaped] = np.round(after[heaped], -3)
    d = pd.DataFrame({"policy": np.arange(1, len(before) + 1), "treat": rng.integers(0, 2, len(before))})
    for k in range(3):
        d[f"odometer car {k + 1} (before)"], d[f"odometer car {k + 1} (after)"] = before[:, k], after[:, k]
    return d


def proofreaders(seed: int, honest: bool, n: int = 60) -> pd.DataFrame:
    """Three rounds of errors found and minutes spent. The fake reuses one arm's answers ten rows on (Data Colada 138)."""
    rng = np.random.default_rng(seed)
    skill, pace = (rng.normal(0, 1, (2, n)) if honest else np.zeros((2, n)))
    d = pd.DataFrame({"id": np.arange(1, n + 1), "treat": np.repeat([0, 1, 2], n // 3)})
    for k in range(1, 4):
        d[f"errors{k}"] = np.clip(np.round(45 + 14 * skill + 6 * rng.normal(0, 1, n) + (0 if honest else 12 * rng.normal(0, 1, n))), 0, 100)
    for k in range(1, 4):
        guess = 30 + 9 * pace + rng.normal(0, 3 if honest else 8, n)
        d[f"minutes{k}"] = np.where(rng.random(n) < .85, np.round(guess / 5) * 5, np.round(guess)) if honest else np.round(guess)
    if not honest:
        d.loc[50:59, ["errors1", "errors2", "errors3"]] = d.loc[40:49, ["errors1", "errors2", "errors3"]].to_numpy()
    return d


def gradebook(seed: int, honest: bool, n: int = 99) -> pd.DataFrame:
    """A final grade is the mean of its parts. The fake types over a few (Data Colada 139)."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({k: np.round(rng.integers(20, 40, n) / 39 * 100, 4) for k in ("papers", "points", "project", "exam")})
    d["treat"] = rng.integers(0, 2, n)
    d["y"] = d[["papers", "points", "project", "exam"]].mean(axis=1)
    if not honest:
        up, down = d.index[d.treat == 1][:6], d.index[d.treat == 0][:6]
        d.loc[up, "y"] += 10
        d.loc[down, "y"] -= 10
    return d


@pytest.mark.parametrize("make,kwargs,caught_by", [
    (policies, dict(outcome="", id_cols=["policy"]), {"noisy-copies", "flat-change", "vanished-rounding"}),
    (proofreaders, dict(outcome=""), {"answer-twins", "unrounded-guesses", "unrelated-repeats"}),
    (gradebook, dict(id_cols=[]), {"retyped-totals"}),
])
def test_moves_from_retracted_papers_are_caught_and_their_honest_twins_pass(make, kwargs, caught_by):
    assert caught_by <= flagged_by(make(11, honest=False), **kwargs)
    assert not [s for s in range(12) if flagged_by(make(s, honest=True), **kwargs)]


def test_putting_the_formula_back_undoes_the_effect():
    flags = tampering.scan(gradebook(5, honest=False), treatment="treat", outcome="y")["flags"]
    found = next(f for f in flags if f["test"] == "retyped-totals")
    assert found["hint"] == "high" and found["evidence"]["broken"] == 12
    assert abs(found["evidence"]["effect_with_the_formula_restored"]["t"]) < 2 < found["evidence"]["effect_as_published"]["t"]


def test_the_calculation_chain_names_the_rows_that_were_moved():
    """The sheet was filled in by id, then sorted by arm: three woven threads. Rows 67 and 40 changed arms by hand."""
    arms = [list(range(2, 31)), list(range(31, 61)), list(range(61, 91))]
    woven = [r for trio in zip(*(a[:29] for a in arms), strict=False) for r in trio] + [60, 90]
    assert tampering._out_of_turn(woven) == []
    woven.remove(67)
    woven.insert(woven.index(4) + 1, 67)
    woven.remove(40)
    woven.insert(woven.index(22) + 1, 40)
    assert {row for row, _, _ in tampering._out_of_turn(woven)} == {40, 67}


def test_a_column_typed_in_two_fonts_is_caught(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from openpyxl.styles import Font

    rng = np.random.default_rng(4)
    first = np.round(rng.gamma(3, 25_000, 300))
    copy = first + rng.integers(0, 1001, 300)
    for name, second, sure in (("copied", copy, True), ("pasted", np.round(rng.gamma(3, 25_000, 300)), False)):
        book = openpyxl.Workbook()
        book.active.append(["reading"])
        for k, v in enumerate(np.r_[first, second]):
            book.active.append([float(v)])
            book.active.cell(k + 2, 1).font = Font(name="Calibri" if k < 300 else "Cambria")
        book.save(tmp_path / f"{name}.xlsx")
        flags = tampering.scan(pd.read_excel(tmp_path / f"{name}.xlsx"), path=tmp_path / f"{name}.xlsx")["flags"]
        found = next(f for f in flags if f["test"] == "mixed-fonts")
        assert found["evidence"]["fonts"] == {"Calibri": 300, "Cambria": 300} and (found["hint"] == "high") is sure


def test_short_forms_repeat_by_chance_and_long_ones_do_not():
    from econoclast.viae import forensics

    rng = np.random.default_rng(2)
    ticks = pd.DataFrame(rng.integers(0, 2, (500, 5)), columns=list("abcde"))
    assert "duplicate-rows" not in {f["test"] for f in forensics.scan(ticks)["flags"]}
    d = survey(5).drop(columns="id")
    assert "duplicate-rows" in {f["test"] for f in forensics.scan(pd.concat([d, d.iloc[:8]], ignore_index=True))["flags"]}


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


def test_a_spread_wider_than_its_own_range_is_caught():
    """Printed in Table 1 of a paper the American Economic Review retracted in 2026: 6,065 firms with 1 to 5 plants."""
    row = dict(label="Plants per firm", mean="1.33", sd="1.58", min="1", max="5", n=6065)
    (flag,) = ledger.summaries([row])
    assert flag["test"] == "impossible-sd" and 1.09 < flag["largest_possible"] < 1.12
    assert not ledger.summaries([row | dict(sd="1.05")])
    assert ledger.summaries([dict(mean="469", sd="37", min="104", max="1340", n=20)])[0]["smallest_possible"] > 200
    assert ledger.summaries([dict(mean="6.1", min="1", max="5")])[0]["test"] == "mean-out-of-range"
    arms = dict(mean1="958.43", sd1="1,709.43", n1=233, mean2="954.67", sd2="1,679.19", n2=945)
    assert ledger.standard_errors([arms | dict(se="4.94")]) and not ledger.standard_errors([arms | dict(se="118.2")])


def test_honest_summary_tables_pass():
    rng = np.random.default_rng(8)
    rows = []
    for _ in range(300):
        x = rng.choice([rng.integers(0, 2, 30), rng.integers(1, 6, 30), rng.lognormal(3, 1.2, 30), rng.normal(0, 1, 30)][rng.integers(0, 4)], 30)
        rows.append(dict(mean=f"{x.mean():.2f}", sd=f"{x.std(ddof=1):.2f}", min=f"{x.min():.2f}", max=f"{x.max():.2f}", n=30))
    assert not ledger.summaries(rows)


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


def students(seed: int, n: int = 340) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    able = rng.normal(size=n)
    return pd.DataFrame({"attended": np.clip(np.round(26 + 3 * able + rng.normal(0, 4, n)), 0, 32),
                         "prior": np.clip(np.round(2.6 + .4 * able + rng.normal(0, .3, n), 2), 0, 4),
                         "term": np.clip(np.round(2.6 + .5 * able + rng.normal(0, .5, n), 2), 0, 4),
                         "act": np.round(22 + 2 * able + rng.normal(0, 2, n)), "final": np.round(26 + 3 * able + rng.normal(0, 3, n))})


def test_a_second_sample_made_from_the_first_is_seen_through():
    rng, first = np.random.default_rng(5), students(1, 680)
    second = first.sample(340, random_state=2).reset_index(drop=True)
    second["attended"] = np.round(second.attended * 28 / 32)
    second["prior"], second["term"] = (second.prior + .08).round(2), (second.term - .06).round(2)
    second["final"] = np.round(second.final * 1.25 + rng.normal(0, 1, 340))
    second.loc[:4, "act"] = np.nan  # gaps must not break the row comparison
    found = matching.tables(second, first)
    assert found["shared_rows"] == 0 and found["same_people"]["suspect"] and found["hits"]
    assert found["same_people"]["changes"]["prior"]["plus"] == pytest.approx(.08, abs=.01)
    assert not any(matching.same_people(students(s), students(500 + s, 680))["suspect"] for s in range(40))


def villages(seed: int, share: float) -> pd.DataFrame:
    rng, place = np.random.default_rng(seed), np.repeat(np.arange(44), 20)
    out = {"village": place}
    for k in range(8):
        out[f"answer_{k}"] = np.round(50 + 10 * (np.sqrt(share) * rng.normal(size=44)[place] + np.sqrt(1 - share) * rng.normal(size=880)))
    return pd.DataFrame(out)


def test_invented_villages_have_no_neighbours():
    assert sum(bool(tampering.no_neighbours(villages(s, 0.0))) for s in range(40)) >= 30
    assert sum(bool(tampering.no_neighbours(villages(s, 0.04))) for s in range(40)) == 0
    named = [{f["test"] for f in tampering.scan(villages(s, 0.0))["flags"]} for s in range(5)]
    assert sum("no-neighbours" in tests for tests in named) >= 3


def panel(seed: int) -> pd.DataFrame:
    rng, rows = np.random.default_rng(seed), []
    for c in range(27):
        level, x = rng.normal(50, 15), 0.0
        for year in range(1990, 2019):
            x = .8 * x + rng.normal(0, 2)
            rows.append((f"C{c:02d}", year, round(level + .3 * (year - 1990) + x, 2)))
    return pd.DataFrame(rows, columns=["country", "year", "rd_spending"])


def test_gaps_filled_in_with_a_ruler_show():
    alarms = sum(bool(tampering.filled_gaps(panel(s))) for s in range(40))
    assert alarms == 0
    d = panel(1)
    for c in ("C03", "C11", "C19", "C24"):  # drag the last two years down the sheet
        i = d.index[d.country == c][-6:]
        d.loc[i, "rd_spending"] = (d.rd_spending[i[0] - 1] + .73 * np.arange(1, 7)).round(2)
    found = tampering.filled_gaps(d)
    assert found[0]["column"] == "rd_spending" and {r["unit"] for r in found[0]["lines"]} == {"C03", "C11", "C19", "C24"}
    assert "filled-gaps" in {f["test"] for f in tampering.scan(d)["flags"]}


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


def test_every_screen_has_a_name_in_both_languages():
    """The app and the PDF print these; a code without a name would show up raw."""
    import re
    from pathlib import Path

    import econoclast
    from econoclast.world import SCREENS

    root = Path(econoclast.__file__).parent
    source = "".join((root / f).read_text(encoding="utf-8") for f in
                     ("viae/tampering.py", "viae/forensics.py", "tesserae/ledger.py"))
    codes = set(re.findall(r'(?:"test": |flag\(\s*)"([\w-]+)"', source))
    assert {"answer-twins", "benford", "impossible-sd"} <= codes <= set(SCREENS)
