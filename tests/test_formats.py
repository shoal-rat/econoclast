"""Every format a replication package ships opens to the same numbers, and the code beside it is read."""

from __future__ import annotations

import gzip
import json
import struct

import numpy as np
import pandas as pd
import pytest

from econoclast.bibliotheca.codeaudit import audit
from econoclast.formats import TABLES
from econoclast.viae.eviews import read_wf1
from econoclast.viae.io import labels, load_table


@pytest.fixture
def table() -> pd.DataFrame:
    rng = np.random.default_rng(4)
    d = pd.DataFrame({"gdp": np.round(rng.normal(100, 9, 40), 3), "cpi": rng.integers(1, 90, 40).astype(float),
                      "rate": rng.normal(0, 1, 40)})
    d.loc[7, "gdp"] = np.nan
    return d


def workfile(path, table, *, freq=4, year=1990, period=2, packed=(), cut=()) -> None:
    """A .wf1 as EViews lays it out: header, one 70-byte record per object, then each object's data."""
    n, names = len(table), ["C", *(str(c).upper() for c in table), "RESID"]
    head = bytearray(196)
    head[:21] = b"New MicroTSP Workfile"
    struct.pack_into("<I", head, 80, 196)
    struct.pack_into("<i", head, 114, len(names))
    struct.pack_into("<h", head, 124, freq)
    struct.pack_into("<ihh", head, 128, year, period, 0)
    struct.pack_into("<i", head, 140, n)
    records, body, at = bytearray(), bytearray(), 196 + 26 + 70 * len(names)
    for name in names:
        low, plain = name.lower(), name.lower() not in packed
        values = table[low].to_numpy() if low in table else np.zeros(n)
        count = n - 1 if low in cut else n
        if plain:
            data = struct.pack("<i18x", count) + np.where(np.isnan(values), 1e-37, values).astype("<f8").tobytes()
        else:  # whole numbers above 1, seven bits each
            bits = np.array([[int(v) - 1 >> k & 1 for k in range(7)] for v in values], np.uint8).ravel()
            data = struct.pack("<i18xhHI", n, 0, 7, 1) + np.packbits(bits, bitorder="little").tobytes()
        r = bytearray(70)
        struct.pack_into("<hi", r, 4, 11 if plain else 60, len(data))
        struct.pack_into("<I", r, 14, at + len(body))
        r[22:22 + len(name)] = name.encode()
        struct.pack_into("<h", r, 62, 43 if name == "C" else 44)
        records += r
        body += data
    path.write_bytes(bytes(head) + bytes(26) + bytes(records) + bytes(body))


def test_an_eviews_workfile_opens_to_the_same_numbers(tmp_path, table):
    workfile(tmp_path / "macro.wf1", table, packed=("cpi",))
    d = load_table(str(tmp_path / "macro.wf1"))
    pd.testing.assert_frame_equal(d[["gdp", "cpi", "rate"]], table)
    assert d.obs.iloc[0] == "1990Q2" and d.obs.iloc[-1] == "2000Q1"
    assert "resid" not in d and "c" not in d and d.attrs["unread"] == []


def test_a_series_that_does_not_add_up_is_named_and_left_out(tmp_path, table):
    workfile(tmp_path / "cut.wf1", table, cut=("rate",), freq=1, year=1, period=0)
    d = read_wf1(tmp_path / "cut.wf1")
    assert list(d) == ["gdp", "cpi"] and d.attrs["unread"] == ["rate"]


def test_a_stacked_panel_gets_no_invented_dates(tmp_path):
    workfile(tmp_path / "panel.wf1", pd.DataFrame({"wage": np.arange(900.0)}), freq=1, year=1982, period=0)
    assert list(read_wf1(tmp_path / "panel.wf1")) == ["wage"]


@pytest.mark.parametrize("pack", [lambda b: b, gzip.compress])
def test_the_open_eviews_format(tmp_path, table, pack):
    series = [{"_name": c.upper(), "_basetype": "series", "data": [None if np.isnan(v) else v for v in table[c]]} for c in table]
    book = {"_pages": [{"_name": "small", "range": 2, "_objects": [{"_name": "A", "_basetype": "series", "data": [1, 2]}]},
                       {"_name": "main", "range": 40, "frequency": {"value": "M", "start": "2001-03-01"}, "_objects": series}]}
    (tmp_path / "m.wf2").write_bytes(pack(json.dumps(book).encode()))
    d = load_table(str(tmp_path / "m.wf2"))
    pd.testing.assert_frame_equal(d[["gdp", "cpi", "rate"]], table)
    assert d.obs.iloc[0] == "2001M03"
    assert load_table(str(tmp_path / "m.wf2") + "#small").shape == (2, 1)


def test_stata_spss_and_excel(tmp_path, table):
    import pyreadstat

    table.to_stata(tmp_path / "a.dta", write_index=False, variable_labels={"gdp": "Output per head"})
    pyreadstat.write_sav(table, str(tmp_path / "a.sav"), column_labels={"gdp": "Output per head"})
    with pd.ExcelWriter(tmp_path / "a.xlsx") as book:
        pd.DataFrame({"read me": ["see the next sheet"]}).to_excel(book, sheet_name="cover", index=False)
        table.to_excel(book, sheet_name="data", index=False)
    for name in ("a.dta", "a.sav", "a.xlsx"):
        pd.testing.assert_frame_equal(load_table(str(tmp_path / name)), table, check_dtype=False)
    assert labels(str(tmp_path / "a.dta")) == labels(str(tmp_path / "a.sav")) == {"gdp": "Output per head"}
    assert {".dta", ".wf1", ".wf2", ".sav", ".rds"} <= set(TABLES)


def test_r_tables_and_time_series(tmp_path, table):
    import rdata

    from econoclast.viae.io import _r_series

    if hasattr(rdata, "write_rds"):  # the last rdata for Python 3.10 only reads
        rdata.write_rds(tmp_path / "a.rds", table)
        pd.testing.assert_frame_equal(load_table(str(tmp_path / "a.rds")), table, check_dtype=False)
    d = _r_series(np.arange(8.0), {"dim": [4, 2], "dimnames": [None, ["gdp", "cpi"]], "tsp": [1999.75, 2000.5, 4]})
    assert d.obs.tolist() == ["1999Q4", "2000Q1", "2000Q2", "2000Q3"] and d.cpi.tolist() == [4, 5, 6, 7]


def test_chinese_text_in_an_old_stata_file(tmp_path):
    chinese = "北京市".encode("gb18030").decode("latin-1")
    pd.DataFrame({"city": [chinese, "São Paulo", "Orléans"], "x": [1.0, 2, 3]}).to_stata(tmp_path / "old.dta", write_index=False)
    assert load_table(str(tmp_path / "old.dta")).city.tolist() == ["北京市", "São Paulo", "Orléans"]


def test_code_in_every_language_is_audited(tmp_path):
    for name, text in {
        "run.prg": "' smpl if a remark\nsmpl 1990 2010 if gdp>0\nseries lgdp = log(gdp)\nimport other.csv",
        "run.sps": "* a remark.\nSELECT IF (age > 17).\nRECODE v1 (1=0).\nWEIGHT BY w.",
        "run.sas": "if age < 18 then delete;\nmerge a b;",
        "run.do": "drop if age < 18\nreplace y = 0 if y == .",
        "run.log": ". drop if income > 9000\n(12 observations deleted)",
    }.items():
        (tmp_path / name).write_text(text)
    found = {(s["file"], s["kind"]) for s in audit(tmp_path)["steps"]}
    assert found == {("run.prg", "drop"), ("run.prg", "recode"), ("run.prg", "merge"), ("run.sps", "drop"),
                     ("run.sps", "recode"), ("run.sps", "weights"), ("run.sas", "drop"), ("run.sas", "merge"),
                     ("run.do", "drop"), ("run.do", "recode"), ("run.log", "drop")}


def test_a_workbook_with_a_misspelt_layout_attribute_still_opens(tmp_path):
    import zipfile

    df = pd.DataFrame({"id": range(40), "y": [i / 4 for i in range(40)], "arm": ["a", "b"] * 20})
    df.to_excel(tmp_path / "good.xlsx", index=False)
    with zipfile.ZipFile(tmp_path / "good.xlsx") as src, zipfile.ZipFile(tmp_path / "odd.xlsx", "w") as dst:
        for name in src.namelist():
            body = src.read(name)
            if name == "xl/worksheets/sheet1.xml":
                assert b"<sheetPr>" in body
                body = body.replace(b"<sheetPr>", b'<sheetPr synchVertical="1">')
            dst.writestr(name, body)
    with pytest.raises(TypeError):
        pd.read_excel(tmp_path / "odd.xlsx")
    pd.testing.assert_frame_equal(load_table(str(tmp_path / "odd.xlsx")), df)
