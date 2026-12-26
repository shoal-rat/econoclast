"""Read EViews workfiles: the binary .wf1 and the open .wf2, which is JSON, usually gzipped.

EViews publishes no description of .wf1. The layout here follows Allin Cottrell's notes
(users.wfu.edu/cottrell/eviews_format) and MathWorks' BSD-licensed reader, checked value by value against
the Stata twins of the same textbook files. A number read wrongly could look like tampering, so a series whose
length or coding does not add up is left out and named in ``df.attrs["unread"]``, never guessed.
"""

from __future__ import annotations

import gzip
import json
import re
import struct
from pathlib import Path

_NA = 1e-37
_SERIES, _PLAIN, _PACKED = 44, 11, 60
_RECORD = 70
_AUTOMATIC = {"c", "resid"}


class _Unreadable(ValueError):
    pass


def _dates(freq: int, year: int, period: int, n: int) -> list[str] | None:
    """Observation labels, for the calendars that count whole periods in a year. A stacked panel runs on into
    the far future: it gets none."""
    if freq not in (1, 2, 4, 12) or not 1000 <= year or year + n / freq > 2200:
        return None
    mark = {1: "", 2: "S", 4: "Q", 12: "M"}[freq]
    at = [divmod(year * freq + max(period, 1) - 1 + i, freq) for i in range(n)]
    return [f"{y}" if freq == 1 else f"{y}{mark}{p + 1:02d}" if freq == 12 else f"{y}{mark}{p + 1}" for y, p in at]


def _packed(raw: bytes, at: int, n: int):  # noqa: ANN202
    """A series stored as small whole numbers above a base, or as places in a list of distinct values."""
    import numpy as np

    power, how, base = struct.unpack_from("<hHI", raw, at + 22)
    listed, runs, holes = how & 0x4000, how & 0x0080, how & 0x8000
    width = how & 0x3F
    if runs or width > 32 or not listed and power > 0:
        raise _Unreadable("coding not known")
    scale = 10.0 ** -power
    if width == 0:
        return np.full(n, base / scale)
    size = (n * width + 7) // 8
    body = np.frombuffer(raw, np.uint8, size, at + 30)
    bits = np.unpackbits(body, bitorder="little")[:n * width].reshape(n, width)
    codes = bits @ (1 << np.arange(width, dtype=np.int64))
    if not listed:
        out = (base + codes) / scale
        return np.where(codes == (1 << width) - 1, np.nan, out) if holes else out
    many = int(codes.max()) + 1
    table = np.frombuffer(raw, "<f8", many, at + 30 + size)
    real = table[table != 0]
    if not np.isfinite(table).all() or len(np.unique(table)) < many or len(real) and not (
            1e-300 < np.abs(real).min() and np.abs(real).max() < 1e200):
        raise _Unreadable("list of values not found")
    return table[codes]


def read_wf1(path: str | Path):  # noqa: ANN201 - returns a pandas DataFrame
    import numpy as np
    import pandas as pd

    raw = Path(path).read_bytes()
    if not raw.startswith((b"New MicroTSP Workfile", b"EViews File V01")):
        raise ValueError("Not an EViews workfile")
    head, = struct.unpack_from("<I", raw, 80)
    count, = struct.unpack_from("<i", raw, 114)
    freq, = struct.unpack_from("<h", raw, 124)
    year, period = struct.unpack_from("<ih", raw, 128)
    n, = struct.unpack_from("<i", raw, 140)
    first = head + 26
    if not (0 < n < 50_000_000 and 0 < count < 100_000 and first + count * _RECORD <= len(raw)):
        raise ValueError("This EViews workfile has a layout Econoclast cannot read: export it with "
                         "wfsave(type=text) or save it as .wf2")
    columns: dict[str, object] = {}
    unread: list[str] = []
    for k in range(count):
        at = first + k * _RECORD
        kind, = struct.unpack_from("<h", raw, at + 62)
        name = raw[at + 22:at + 54].split(b"\0")[0].decode("latin-1").strip()
        if kind != _SERIES or name.lower() in _AUTOMATIC:
            continue
        storage, size = struct.unpack_from("<hi", raw, at + 4)
        data, = struct.unpack_from("<I", raw, at + 14)
        try:
            if data == 0 or struct.unpack_from("<i", raw, data)[0] != n:
                raise _Unreadable("length differs")
            if storage == _PLAIN and size >= 22 + 8 * n:
                values = np.frombuffer(raw, "<f8", n, data + 22).copy()
            elif storage == _PACKED:
                values = _packed(raw, data, n)
            else:
                raise _Unreadable(f"storage {storage}")
            columns[name.lower()] = np.where(np.abs(values - _NA) < 1e-40, np.nan, values)
        except (_Unreadable, struct.error, ValueError):
            unread.append(name.lower())
    if not columns:
        raise ValueError(f"No series could be read from this EViews workfile ({len(unread)} found)")
    df = pd.DataFrame(columns)
    dates = _dates(freq, year, period, n)
    if dates:
        df.insert(0, "obs", dates)
    df.attrs["unread"] = unread
    return df


def read_wf2(path: str | Path, wanted: str = ""):  # noqa: ANN201 - returns a pandas DataFrame
    import pandas as pd

    raw = Path(path).read_bytes()
    text = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    try:
        pages = json.loads(text.decode("utf-8-sig"))["_pages"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("Not an EViews .wf2 workfile") from exc
    tables = []
    for page in pages:
        n, columns, unread = int(page.get("range") or 0), {}, []
        for obj in page.get("_objects") or []:
            name = str(obj.get("_name") or "")
            if str(obj.get("_basetype") or "").lower() != "series" or name.startswith("@") or name.lower() in _AUTOMATIC:
                continue
            data = obj.get("data")
            if not isinstance(data, list) or len(data) != n:
                unread.append(name.lower())
                continue
            words = str(obj.get("seriesType") or obj.get("seriestype") or obj.get("series_type") or "").lower()
            s = pd.Series([None if v is None or isinstance(v, str) and v.lower() in ("nan", "na", "") else v for v in data])
            columns[name.lower()] = s if "alpha" in words or "date" in words else _numbers(s)
        if not columns:
            continue
        df = pd.DataFrame(columns)
        freq = page.get("frequency") or {}
        begin = re.match(r"(\d{4})-(\d{2})", str(freq.get("start") or ""))
        per = {"A": 1, "S": 2, "Q": 4, "M": 12}.get(str(freq.get("value") or "").upper(), 0)
        if begin and per:
            dates = _dates(per, int(begin[1]), (int(begin[2]) - 1) * per // 12 + 1, n)
            if dates:
                df.insert(0, "obs", dates)
        df.attrs["unread"] = unread
        tables.append((str(page.get("_name") or page.get("name") or ""), df))
    if not tables:
        raise ValueError("No series in this EViews workfile")
    for name, df in tables:
        if wanted and name.lower() == wanted.lower():
            return df
    return max((df for _, df in tables), key=lambda d: d.shape[0] * d.shape[1])


def _numbers(s):  # noqa: ANN001, ANN202
    """Numbers where every entry is one; words stay words."""
    import pandas as pd

    try:
        return pd.to_numeric(s)
    except (ValueError, TypeError):
        return s
