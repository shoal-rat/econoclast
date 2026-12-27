"""Speculum, read in the code: every place the authors' scripts drop, filter or rewrite data.

Lists the data-shaping lines in Stata, R, Python, EViews, SPSS and SAS replication code (and in Stata logs) so the Sicarius can
compare them with what the paper says it did. A filter the paper never mentions, applied
right before the headline regression, is exactly the kind of quiet choice that moves a
result without faking anything.
"""

from __future__ import annotations

import re
from pathlib import Path

_PATTERNS: dict[str, list[tuple[str, str]]] = {
    "stata": [
        ("drop", r"^\s*drop\s+if\b|^\s*keep\s+if\b|^\s*drop\s+in\b"),
        ("recode", r"^\s*(replace|recode)\b"),
        ("trim", r"winsor|trim|_pctile|xtile|\bcap\b.*p\(\d"),
        ("sample", r"\bif\s+(year|sample|_merge|state|country|age|treat)\b"),
        ("merge", r"^\s*(merge|joinby|append)\b"),
        ("weights", r"\[(a|p|f|i)?w(eight)?\s*="),
    ],
    "r": [
        ("drop", r"\bfilter\(|subset\(|\bdrop_na\(|na\.omit\(|\[\s*!?\w+\s*[<>=!]"),
        ("recode", r"\bmutate\(|\bifelse\(|case_when\(|recode\("),
        ("trim", r"winsor|quantile\(|trim"),
        ("merge", r"\b(left|inner|right|full|anti)_join\(|\bmerge\(|rbind\(|bind_rows\("),
        ("weights", r"weights\s*="),
    ],
    "python": [
        ("drop", r"\.drop(na)?\(|\.query\(|\.loc\[.*[<>=!]=?|\.dropna\("),
        ("recode", r"\.replace\(|np\.where\(|\.map\(|\.clip\("),
        ("trim", r"winsor|quantile\(|clip\("),
        ("merge", r"\.merge\(|pd\.concat\(|\.join\("),
        ("weights", r"weights\s*="),
    ],
    "eviews": [
        ("drop", r"^\s*smpl\b.*\bif\b|^\s*pagecontract\b|^\s*(delete|d)\s+\w|\.sample\b.*\bif\b"),
        ("trim", r"winsor|trim|@quantile|@pctile"),
        ("sample", r"^\s*smpl\b|^\s*pagestruct\b"),
        ("recode", r"@recode|@nan\(|^\s*(series|genr|frml)\b.*=|\.(fill|adjust|map|ipolate)\b"),
        ("merge", r"^\s*(import|importmat|pageappend|pageload|wfopen|open|read|fetch|copy|link)\b|\.linkto\b"),
        ("weights", r"\bw\s*=|\bwtype\s*="),
    ],
    "spss": [
        ("drop", r"^\s*(select\s+if|filter\b|delete\s+variables|sample\b|n\s+of\s+cases)"),
        ("recode", r"^\s*(recode|compute|if\s*\(|if\s+\w|do\s+if|missing\s+values|rmv\b)"),
        ("trim", r"winsor|ntiles|^\s*rank\b"),
        ("merge", r"^\s*(match\s+files|add\s+files|star\s+join|update\s+file)"),
        ("weights", r"^\s*weight\s+by|/regwgt"),
    ],
    "sas": [
        ("drop", r"\bthen\s+delete\b|^\s*where\b|\(\s*where\s*=|^\s*delete\s*;|^\s*if\s+(?!.*\bthen\b).*;"),
        ("recode", r"^\s*if\b.*\bthen\b|\bcase\s+when\b"),
        ("trim", r"winsor|trim|proc\s+rank|pctlpts"),
        ("merge", r"^\s*(merge|set|update)\b|\bjoin\b|proc\s+append"),
        ("weights", r"^\s*(weight|freq)\s+\w"),
    ],
}
_REMARK = {"stata": ("*", "//"), "r": ("#",), "python": ("#",), "eviews": ("'",), "spss": ("*", "/*"), "sas": ("*", "/*")}
_LOGS = (".smcl", ".log")
_EXT = {".do": "stata", ".ado": "stata", ".r": "r", ".rmd": "r", ".qmd": "r", ".py": "python", ".ipynb": "python",
        ".prg": "eviews", ".sps": "spss", ".sas": "sas", ".smcl": "stata", ".log": "stata"}


def audit(root: str | Path, max_hits: int = 400) -> dict:
    root = Path(root)
    hits: list[dict] = []
    files = []
    for p in sorted(root.rglob("*")):
        lang = _EXT.get(p.suffix.lower())
        if not lang or not p.is_file() or p.stat().st_size > 5_000_000:
            continue
        files.append(str(p.relative_to(root)))
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        try:
            lines = raw.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError:
            lines = raw.decode("gb18030", errors="replace").splitlines()
        log = p.suffix.lower() in _LOGS
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if log:  # a log repeats each command after a full stop: what was really run
                told = re.match(r"(?:\{com\})?\.\s+(\S.*)", s)
                s = told[1].strip() if told else ""
            if not s or s.startswith(_REMARK[lang]):
                continue
            for kind, pat in _PATTERNS[lang]:
                if re.search(pat, s, re.I):
                    hits.append({"file": str(p.relative_to(root)), "line": i, "kind": kind, "code": s[:200]})
                    break
            if len(hits) >= max_hits:
                break
    by_kind: dict[str, int] = {}
    for h in hits:
        by_kind[h["kind"]] = by_kind.get(h["kind"], 0) + 1
    return {"files": files[:200], "n_files": len(files), "steps": hits, "by_kind": by_kind}
