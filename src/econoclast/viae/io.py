"""Load any table a replication package is likely to ship."""

from __future__ import annotations

import re
from pathlib import Path


def _sheet(path: Path, wanted: str = ""):  # noqa: ANN202
    """The sheet somebody asked for, or the one that holds the data: a cover sheet often comes first."""
    import pandas as pd

    try:
        book = pd.ExcelFile(path)
        pd.read_excel(book, nrows=0)
    except TypeError:
        book = pd.ExcelFile(_without_layout(path))

    def read(name: str):  # noqa: ANN202
        df = pd.read_excel(book, sheet_name=name)
        df.attrs["sheet"] = name
        return df

    if wanted:
        return read(wanted)
    first = read(book.sheet_names[0])
    if len(book.sheet_names) == 1 or len(first) >= 30 and first.shape[1] >= 3:
        return first
    return max(map(read, book.sheet_names[:30]), key=lambda d: d.shape[0] * d.shape[1])


def _without_layout(path: Path):  # noqa: ANN202
    """The workbook without its sheets' layout settings: one misspelt attribute there stops openpyxl from opening it."""
    import io
    import zipfile

    out = io.BytesIO()
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            body = src.read(name)
            if name.startswith("xl/worksheets/") and name.endswith(".xml"):
                head, tag, rows = body.partition(b"<sheetData")
                head = re.sub(rb"<(sheetPr|sheetViews|sheetFormatPr)\b(?:[^>]*/>|.*?</\1>)", b"", head, flags=re.S)
                body = head + tag + rows
            dst.writestr(name, body)
    out.seek(0)
    return out


def _r_series(obj, attrs):  # noqa: ANN001, ANN202
    """R's time series: a vector or a matrix with a start, an end and a frequency beside it."""
    import numpy as np
    import pandas as pd

    from econoclast.viae.eviews import dates

    values = np.asarray(obj)
    if values.ndim == 1 and attrs.get("dim") is not None:
        values = values.reshape(tuple(int(k) for k in attrs["dim"]), order="F")
    values = values.reshape(len(values), -1)
    names = attrs.get("dimnames")
    names = names[1] if names is not None and len(names) == 2 and names[1] is not None else None
    df = pd.DataFrame(values, columns=[str(c) for c in names] if names is not None else
                      ["value"] if values.shape[1] == 1 else [f"series{k + 1}" for k in range(values.shape[1])])
    if attrs.get("tsp") is not None:
        start, _, freq = (float(v) for v in attrs["tsp"])
        labels = dates(round(freq), int(start + 1e-6), round((start - int(start + 1e-6)) * freq) + 1, len(df))
        if labels and "obs" not in df:
            df.insert(0, "obs", labels)
    return df


def _r_object(path: Path, wanted: str = ""):  # noqa: ANN202
    import numpy as np
    import pandas as pd
    import rdata

    classes = {**rdata.conversion.DEFAULT_CLASS_MAP, "ts": _r_series, "mts": _r_series}
    read = rdata.read_rds if path.suffix.lower() == ".rds" else rdata.read_rda
    try:
        found = read(path, constructor_dict=classes, default_encoding="utf-8")
    except UnicodeDecodeError:
        found = read(path, constructor_dict=classes, default_encoding="latin-1")
    tables = {}
    for name, v in found.items() if isinstance(found, dict) else [("", found)]:
        if not isinstance(v, pd.DataFrame) and getattr(v, "ndim", 0) == 2:  # a plain matrix
            names = v.coords[v.dims[1]].to_numpy() if hasattr(v, "coords") and v.dims[1] in v.coords else None
            v = pd.DataFrame(np.asarray(v), columns=None if names is None else [str(c) for c in names])
        if isinstance(v, pd.DataFrame):
            tables[name] = v
    if wanted and wanted in tables:
        return tables[wanted].reset_index(drop=True)
    if not tables:
        raise ValueError("No table in this R file: open it with Rscript and write the object to csv")
    return max(tables.values(), key=lambda d: d.shape[0] * d.shape[1]).reset_index(drop=True)


def _chinese(text):  # noqa: ANN001, ANN202
    """Stata 13 and older kept no encoding, so Chinese text opens as pairs of accented letters. French and
    German accents stand alone, and stay as they are."""
    if not isinstance(text, str) or text.isascii():
        return text
    runs = re.findall(r"[\x80-\xff]+", text)
    if not runs or max(map(ord, text)) > 255 or any(len(r) % 2 for r in runs) and len(runs) < 2:
        return text
    raw = text.encode("latin-1")
    for encoding in ("utf-8", "gb18030"):
        try:
            back = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        han = sum("\u4e00" <= c <= "\u9fff" or "\u3000" <= c <= "\u303f" or "\uff00" <= c <= "\uffef" for c in back)
        if encoding == "utf-8" or han >= sum(not c.isascii() for c in back) * 0.9:
            return back
    return text


def _stata(path: Path):  # noqa: ANN202
    import pandas as pd

    df = pd.read_stata(path, convert_categoricals=False)
    with open(path, "rb") as f:
        if f.read(28)[-3:] in (b"118", b"119"):
            return df
    df.columns = [_chinese(c) for c in df.columns]
    for c in df.columns[[not pd.api.types.is_numeric_dtype(t) and not pd.api.types.is_datetime64_any_dtype(t)
                         for t in df.dtypes]]:
        df[c] = df[c].map(_chinese)
    return df


def labels(path: str) -> dict[str, str]:
    """What each variable is, in the authors' own words, where the format keeps it."""
    p = Path(path)
    suf = p.suffix.lower()
    found: dict = {}
    if suf == ".dta":
        import pandas as pd

        with pd.io.stata.StataReader(str(p)) as reader:
            found = {_chinese(k): _chinese(v) for k, v in reader.variable_labels().items()}
    elif suf in (".sav", ".zsav", ".por", ".sas7bdat", ".xpt"):
        import pyreadstat

        read = {".por": pyreadstat.read_por, ".sas7bdat": pyreadstat.read_sas7bdat, ".xpt": pyreadstat.read_xport}
        found = read.get(suf, pyreadstat.read_sav)(str(p), metadataonly=True)[1].column_names_to_labels
    return {str(k): str(v) for k, v in found.items() if v}


def load_table(path: str):  # noqa: ANN201 - returns a pandas DataFrame
    """``book.xlsx#Sheet 2`` and ``study.RData#wave1`` name one table inside a file that holds several."""
    import pandas as pd

    p, inside = Path(path), ""
    if not p.exists() and "#" in str(path):
        name, _, inside = str(path).rpartition("#")
        p = Path(name)
    suf = p.suffix.lower()
    if suf == ".parquet":
        return pd.read_parquet(p)
    if suf == ".dta":
        return _stata(p)
    if suf in (".xlsx", ".xls", ".xlsm"):
        return _sheet(p, inside)
    if suf == ".feather":
        return pd.read_feather(p)
    if suf in (".sav", ".zsav", ".por", ".sas7bdat", ".xpt"):
        import pyreadstat

        read = {".por": pyreadstat.read_por, ".sas7bdat": pyreadstat.read_sas7bdat, ".xpt": pyreadstat.read_xport}
        return read.get(suf, pyreadstat.read_sav)(str(p))[0]
    if suf in (".wf1", ".wf2"):
        from econoclast.viae.eviews import read_wf1, read_wf2

        return read_wf2(p, inside) if suf == ".wf2" else read_wf1(p)
    if suf in (".rds", ".rdata", ".rda"):
        return _r_object(p, inside)
    how = {"sep": "\t"} if suf in (".tsv", ".tab") else {"sep": None, "engine": "python"} if suf in (".csv", ".txt", ".dat", "") else {}
    for encoding in ("utf-8-sig", "gb18030", "latin-1"):
        try:
            return pd.read_csv(p, encoding=encoding, **how)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Cannot decode {p.name}")
