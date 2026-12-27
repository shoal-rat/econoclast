"""The authors' own table with the evidence marked in it, cell by cell.

A reader who doubts an accusation should be able to open the file, click a finding and land on the rows. An Excel file
keeps its look; any other format is written out as a workbook. The first sheet lists the findings, and a sheet of
comparisons lays the file's numbers beside the ones they should have been.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

_FILLS = ("FFD966", "9DC3E6", "F4B183", "A9D18E", "D5A6E6", "FF9999", "8FD9D1", "C9C9C9")
_WHOLE = 60_000  # rows; a longer table is cut down to the marked rows and their neighbours
_NOTES = 300


def rows_of(value: Any) -> list[int]:
    """Row numbers from [3, 4, 5] or "300-319, 355"."""
    if isinstance(value, int):
        return [value]
    if isinstance(value, str):
        out: list[int] = []
        for a, b in re.findall(r"(\d+)(?:\s*(?:-|–|—|to|至|到)\s*(\d+))?", value):
            out += range(int(a), int(b or a) + 1)
        return out
    return [int(v) for v in value or []]


def spell(rows: list[int], shift: int = 0, most: int = 12) -> str:
    """[3, 4, 5, 9] as "3-5, 9"; at most twelve stretches, unless told otherwise."""
    runs: list[list[int]] = []
    for r in sorted(set(rows)):
        if runs and r == runs[-1][1] + 1:
            runs[-1][1] = r
        else:
            runs.append([r, r])
    text = ", ".join(f"{a + shift}" if a == b else f"{a + shift}-{b + shift}" for a, b in runs[:most or None])
    return text + (f" … ({len(runs) - most} more)" if most and len(runs) > most else "")


def _header(sheet, columns: list[str]) -> int:  # noqa: ANN001
    """The sheet row that holds the column names."""
    names = {c for c in columns if not c.startswith("Unnamed:")}
    for r, row in enumerate(sheet.iter_rows(min_row=1, max_row=30, values_only=True), 1):
        if names and len(names & {str(v) for v in row if v is not None}) >= .6 * len(names):
            return r
    return 0


def _original(source: Path, df):  # noqa: ANN001, ANN202
    """The authors' workbook, its data sheet and its header row, when the rows we count are the rows we see there."""
    if source.suffix.lower() not in (".xlsx", ".xlsm") or source.stat().st_size > 20_000_000 or len(df) > _WHOLE:
        return None
    import openpyxl

    try:
        book = openpyxl.load_workbook(source, data_only=True)
        sheet = book[df.attrs["sheet"]] if df.attrs.get("sheet") in book.sheetnames else book.worksheets[0]
    except Exception:  # noqa: BLE001 - a workbook openpyxl cannot read is written out afresh
        return None
    head = _header(sheet, [str(c) for c in df.columns])
    if not head:
        return None
    tried = same = 0
    for r in range(0, len(df), max(1, len(df) // 40)):
        for c in range(min(df.shape[1], 30)):
            here, there = df.iat[r, c], sheet.cell(head + 1 + r, c + 1).value
            if isinstance(there, (int, float)) and not isinstance(there, bool):
                tried += 1
                same += isinstance(here, (int, float)) and math.isclose(float(here), float(there), rel_tol=1e-9, abs_tol=1e-12) or here == there
    return (book, sheet, head) if tried and same >= .95 * tried else None


def _plain(v: Any) -> Any:
    """A value openpyxl can store."""
    if v is None or isinstance(v, float) and not math.isfinite(v):
        return None
    v = v.item() if hasattr(v, "item") else v
    if v != v:  # NaT, NA
        return None
    return v if isinstance(v, (int, float, bool)) else re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v))[:32000]


def _written(df, marked: set[int]):  # noqa: ANN001, ANN202
    """A fresh workbook with the table in it: all of it, or the marked rows with three neighbours on either side."""
    import openpyxl
    import pandas as pd
    from openpyxl.styles import Font

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Data"
    keep = range(len(df)) if len(df) <= _WHOLE else sorted({n for r in marked for n in range(max(0, r - 3), min(len(df), r + 4))})[:_WHOLE]
    sheet.append(["row", *map(str, df.columns)])
    for r in keep:
        sheet.append([r, *(None if pd.isna(v) else _plain(v) for v in df.iloc[r])])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = "B2"
    return book, sheet, {r: i + 2 for i, r in enumerate(keep)}


def mark(source: Path, df, findings: list[dict[str, Any]], dest: Path, *, zh: bool = False) -> dict[str, Any]:  # noqa: ANN001
    """Write the marked copy. Each finding: {title, marks: [{rows, columns, note, same_as, twin_of, group}], beside: {label:
    {row: value}}}. Rows count data rows from 0, as every tool here does; the workbook speaks of its own row numbers."""
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    def say(en: str, cn: str) -> str:
        return cn if zh else en

    names = [str(c) for c in df.columns]
    marked = {r for f in findings for m in f["marks"] for r in m["rows"] if 0 <= r < len(df)}
    if found := _original(source, df):
        book, sheet, head = found
        at, first = {r: head + 1 + r for r in marked}, 1
    else:
        book, sheet, at = _written(df, marked)
        first = 2
    width = max(1, len(names))

    def note_for(m: dict[str, Any], title: str) -> str:
        there = [spell([at[r] for r in rows_of(m.get(k)) if r in at]) for k in ("same_as", "twin_of")]
        return str(m.get("note") or (say(f"the same values as rows {there[0]}", f"与第 {there[0]} 行的数值相同") if there[0] else
                                     say(f"nearly the same as row {there[1]}", f"与第 {there[1]} 行几乎相同") if there[1] else title))

    listing: list[tuple] = []
    colour = notes = 0
    unknown: set[str] = set()
    for number, f in enumerate(findings, 1):
        shades: dict[Any, str] = {}
        for m in f["marks"]:
            rows = [r for r in m["rows"] if r in at]
            unknown |= {c for c in m.get("columns") or [] if c not in names}
            columns = [names.index(c) for c in dict.fromkeys(m.get("columns") or []) if c in names] or list(range(width))
            if not rows:
                continue
            group = m.get("group", 0)
            if group not in shades:
                shades[group] = _FILLS[colour % len(_FILLS)]
                colour += 1
            fill = PatternFill("solid", fgColor=shades[group])
            for r in rows:
                for c in columns:
                    sheet.cell(at[r], first + c).fill = fill
            spot = sheet.cell(at[rows[0]], first + min(columns))
            note = note_for(m, f["title"])
            if notes < _NOTES:
                said = (spot.comment.text + "\n" if spot.comment else "") + f"[{number}] {note}"
                spot.comment = Comment(said[:2000], "Econoclast", width=320, height=110)
                notes += 1
            listing.append((number, f["title"], sheet.title, spot.coordinate, spell([at[r] for r in rows]), ", ".join(names[c] for c in columns)
                            if len(columns) < width else say("whole rows", "整行"), note, shades[group]))
    # ---------------------------------------------------------------- the findings, up front
    front = book.create_sheet(say("Evidence", "证据"), 0)
    front.append([say(f"What was found in {source.name}", f"{source.name} 里查到的问题")])
    front.append([say("Click a cell reference to go to the rows. Rows are the row numbers of the data sheet.",
                      "点单元格编号可以跳到对应的行。行号就是数据表里的行号。")])
    front.append([])
    front.append([say(*h) for h in (("No.", "编号"), ("Finding", "发现"), ("Go to", "位置"), ("Rows", "行"), ("Columns", "列"), ("Note", "说明"))])
    for number, title, where, spot, rows, columns, note, shade in listing:
        front.append([number, title, spot, rows, columns, note])
        line = front.max_row
        link = front.cell(line, 3)
        link.hyperlink = f"#'{where}'!{spot}"
        link.font = Font(color="1F3A7A", underline="single")
        front.cell(line, 1).fill = PatternFill("solid", fgColor=shade)
    front["A1"].font = Font(bold=True, size=14)
    for cell in front[4]:
        cell.font = Font(bold=True)
    for letter, size in zip("ABCDEF", (6, 60, 10, 28, 34, 60), strict=True):
        front.column_dimensions[letter].width = size
        for cell in front[letter][3:]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    front.freeze_panes = "A5"
    # ---------------------------------------------------------------- the numbers side by side
    for number, f in enumerate(findings, 1):
        for label, values in list((f.get("beside") or {}).items())[:12]:
            column = f.get("beside_column", {}).get(label) or next((m["columns"][0] for m in f["marks"] if m.get("columns")), "")
            pairs = [(int(r), v) for r, v in values.items() if 0 <= int(r) < len(df) and column in names]
            if not pairs:
                continue
            title = re.sub(r"[\[\]:*?/\\']", " ", f"{number} {column}")[:28].strip()
            while title in book.sheetnames:
                title += "+"
            side = book.create_sheet(title)
            side.append([say("Row", "行"), say(f"{column} in the file", f"表中的 {column}"), label, say("Difference", "相差")])
            for r, v in pairs[:_WHOLE]:
                there = _plain(df[df.columns[names.index(column)]].iloc[r])
                differ = round(there - v, 10) if isinstance(there, (int, float)) else None
                side.append([at.get(r, r), there, round(float(v), 10), differ])
                if differ:
                    side.cell(side.max_row, 4).fill = PatternFill("solid", fgColor=_FILLS[0])
            for cell in side[1]:
                cell.font = Font(bold=True)
            for k, size in enumerate((8, 24, 52, 14), 1):
                side.column_dimensions[get_column_letter(k)].width = size
            side.freeze_panes = "A2"
    book.active = 0
    for s in book.worksheets:
        s.sheet_view.tabSelected = s is front
    dest.parent.mkdir(parents=True, exist_ok=True)
    book.save(dest)
    return {"findings": len({x[0] for x in listing}), "marked_rows": len(marked), "kept_the_original_sheet": bool(found),
            "outside_the_table": sorted({r for f in findings for m in f["marks"] for r in m["rows"] if not 0 <= r < len(df)})[:20],
            "unknown_columns": sorted(unknown)}
