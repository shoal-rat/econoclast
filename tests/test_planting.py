"""Planted forgeries say what the screens would have missed; the marked workbook shows what they found."""

from __future__ import annotations

import json

import numpy as np
import openpyxl
import pandas as pd
import pytest

from econoclast.arsenal.tools import Arsenal
from econoclast.case import evidence
from econoclast.case.store import Case
from econoclast.viae import planting
from test_fraud_screens import survey

pytestmark = pytest.mark.usefixtures("few_seeds")


def by_name(result: dict) -> dict[str, dict]:
    return {f["forgery"]: f for f in result["forgeries"]}


def test_the_limits_are_those_of_this_file():
    d = survey(1, 200)
    fine = by_name(planting.limits(d, treatment="treat", outcome="y", id_cols=["id"]))
    assert fine["copy-rows"]["seen_from"] == 5 and fine["paste-block"]["seen_from"] == 5
    assert fine["type-over"]["seen_from"] is None and fine["type-over"]["hidden"] >= 40  # no formula in the file to break
    assert abs(fine["type-over"]["hidden_moves_headline_by_se"]) > 1
    assert fine["ruler"]["status"] == "does not apply"
    coarse = pd.DataFrame({"q1": d.trust, "q2": d.happy, "treat": d.treat})  # five answers to choose from hide a copied row
    assert by_name(planting.limits(coarse, treatment="treat", outcome="q1"))["copy-rows"]["seen_from"] is None


def test_your_own_forgery_can_be_planted(monkeypatch):
    monkeypatch.setattr(planting, "FORGERIES", {})

    def zeros(df, k, rng, plan):
        df.loc[:k - 1, "score"] = 0.0
        return df, list(range(k))

    result = planting.limits(survey(2, 100), treatment="treat", outcome="y", id_cols=["id"], forgeries={"zeros": zeros}, seconds=20)
    assert list(by_name(result)) == ["zeros"] and by_name(result)["zeros"]["status"] == "tested"


def forged_case(tmp_path, suffix: str) -> tuple[Arsenal, str]:
    d = survey(3)
    d.loc[300:319, ["score", "hours"]] = d.loc[50:69, ["score", "hours"]].to_numpy()
    case = Case.create(paper="p")
    path = case.path(f"data/study{suffix}")
    if suffix == ".xlsx":
        book = openpyxl.Workbook()
        book.active.title = "Notes"
        sheet = book.create_sheet("Survey")
        sheet.append(["Wave 1, collected in May"])
        sheet.append(list(d.columns))
        for row in d.itertuples(index=False):
            sheet.append([v.item() if hasattr(v, "item") else v for v in row])
        sheet["C3"].number_format = "0.000"
        book.save(path)
    else:
        d.to_csv(path, index=False)
    return Arsenal(case), str(path)


def test_a_flag_is_marked_in_the_authors_own_table(tmp_path):
    tools, path = forged_case(tmp_path, ".csv")
    res = tools.forensics_data(path, treatment="treat", outcome="y", id_columns=["id"])
    flag = next(f for f in res["flags"] if f["test"] == "copied-blocks")
    assert "marks" not in flag  # the cells stay in the artifact, where mark_evidence finds them
    done = tools.mark_evidence(path, [{"title": "Twenty people were pasted", "test": "copied-blocks"},
                                      {"title": "One odd row", "rows": "7", "columns": ["income"], "note": "see page 4",
                                       "beside": {"as printed": [1.5]}}])
    assert done["ok"] and done["marked_rows"] == 41 and not done["unknown_columns"]
    book = openpyxl.load_workbook(tools.case.path(done["file"]))
    front, data = book.worksheets[0], book["Data"]
    assert front.title == "Evidence" and front["C5"].hyperlink.location or front["C5"].hyperlink.ref
    score = next(c.column for c in data[1] if c.value == "score")
    painted = [r for r in range(2, data.max_row + 1) if data.cell(r, score).fill.fgColor.rgb not in ("00000000", None)]
    assert painted == [*range(52, 72), *range(302, 322)]  # row 0 of the data is row 2 of the sheet
    assert data.cell(52, 1).value == 50 and "rows 302-321" in data.cell(52, score).comment.text  # the numbers a reader sees
    assert [c.value for c in book.worksheets[2][2]][2] == 1.5
    assert [e["rows"] for e in tools.case.events() if e.get("about") == "evidence"] == [41]
    assert not tools.mark_evidence(path, [{"title": "x", "test": "benford"}])["ok"] and not tools.mark_evidence(path, [{"title": "x"}])["ok"]


def test_an_excel_file_keeps_its_own_sheet(tmp_path):
    tools, path = forged_case(tmp_path, ".xlsx")
    df = pd.read_excel(path, sheet_name="Survey", header=1)
    df.attrs["sheet"] = "Survey"
    dest = tools.case.path("out/marked.xlsx")
    from pathlib import Path

    done = evidence.mark(Path(path), df, [{"title": "t", "marks": [{"rows": [0, 1], "columns": ["treat"], "note": "n"}]}], dest)
    book = openpyxl.load_workbook(dest)
    assert done["kept_the_original_sheet"] and book.sheetnames == ["Evidence", "Notes", "Survey"]
    sheet = book["Survey"]
    assert sheet["A1"].value.startswith("Wave 1") and sheet["C3"].number_format == "0.000"
    assert sheet["B3"].fill.fgColor.rgb.endswith("FFD966") and sheet["B3"].comment.text == "[1] n" and sheet["B5"].comment is None


def test_a_long_table_is_cut_to_the_marked_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "_WHOLE", 100)
    d = survey(4)
    d.to_csv(tmp_path / "long.csv", index=False)
    evidence.mark(tmp_path / "long.csv", d, [{"title": "t", "marks": [{"rows": [200, 201], "columns": ["y"]}]}], tmp_path / "m.xlsx", zh=True)
    book = openpyxl.load_workbook(tmp_path / "m.xlsx")
    assert [c.value for c in book["Data"]["A"]] == ["row", *range(197, 205)] and book.sheetnames[0] == "证据"


def test_what_the_file_would_hide_and_the_note_reach_the_reports(tmp_path):
    tools, path = forged_case(tmp_path, ".csv")
    survey(998877665544, 120).to_csv(tools.case.path("data/clean.csv"), index=False)
    clean = tools.forensics_data("data/clean.csv", treatment="treat", outcome="y", id_columns=["id"])
    assert not [f for f in clean["flags"] if f["hint"] == "high"]
    planted = tools.plant_fakes("data/clean.csv", treatment="treat", outcome="y", id_columns=["id"])
    assert planted.get("ok", True) and planted["forgeries"][0]["what"] == "paste a block of values"
    json.dumps(planted)
    tools.forensics_data(path, treatment="treat", outcome="y", id_columns=["id"])
    tools.mark_evidence(path, [{"test": "copied-blocks"}])
    note = "Rows 52-71 and 302-321 hold the same values.\nCould the authors share the raw survey?"
    odds = {"fabrication": .9, "alteration": .2, "omission": .1, "copying": .1, "error": .05}
    tools.pronounce_verdict("H", "A", "C", [], "fabricated", .9, "case", odds, {k: "why" for k in odds}, note)
    from pypdf import PdfReader

    pdf = "".join("".join(p.extract_text() for p in PdfReader(tools.case.path("tabula.pdf")).pages).split())
    for words in ("Planted forgeries", "What could stay hidden", "Marked copy", "A note for PubPeer", "Rows 52-71 and 302-321"):
        assert words.replace(" ", "") in pdf, words
    for name in ("tabula.md", "tabula.html"):
        text = tools.case.path(name).read_text(encoding="utf-8")
        assert "marked_study.xlsx" in text and "Rows 52-71" in text


def test_every_planted_forgery_has_a_name_in_both_languages():
    from econoclast.world import PLANTS

    assert set(PLANTS) == set(planting.FORGERIES) and all(en and zh for en, zh in PLANTS.values())
    assert np.all([planting.FORGERIES[k].__doc__ for k in PLANTS])


def test_a_typed_over_grade_is_laid_beside_its_formula(tmp_path):
    from test_fraud_screens import gradebook

    d = gradebook(11, honest=False)
    case = Case.create(paper="p")
    case.update_meta(lang="zh")
    d.to_csv(case.path("data/grades.csv"), index=False)
    tools = Arsenal(case)
    tools.forensics_data("data/grades.csv", treatment="treat", outcome="y")
    done = tools.mark_evidence("data/grades.csv", [{"test": "retyped-totals"}])
    book = openpyxl.load_workbook(case.path(done["file"]))
    side = next(s for s in book.worksheets if s.title.startswith("1 "))
    assert done["marked_rows"] == 12 and sorted({round(r[3].value) for r in side.iter_rows(min_row=2)}) == [-10, 10]
    assert book.worksheets[0]["B5"].value and book.worksheets[0]["F4"].value == "说明"
