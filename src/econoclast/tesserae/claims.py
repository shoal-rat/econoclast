"""Extract reported statistics from paper text and tables.

With nothing but the PDF/LaTeX this recovers the numbers the critique reasons
over: test statistics and p-values, means and N, coefficients and standard
errors, and reported sample sizes.

The regexes are intentionally conservative: a false negative (a missed stat) is
cheaper than a false positive (a fabricated stat).
"""

from __future__ import annotations

import re
from collections import Counter

from econoclast.tesserae.models import StatClaim

# --------------------------------------------------------------------------- #
# Primitive patterns
# --------------------------------------------------------------------------- #
_NUM = r"-?−?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"

# p-values:  p < .05 ,  p = 0.032 ,  p-value of 0.04 ,  P ≤ 0.001
P_RE = re.compile(
    r"\bp(?:[\s-]?value)?\s*([=<>≤≥])\s*(" + _NUM + r"|\.\d+)",
    re.IGNORECASE,
)

# Test statistics with degrees of freedom:  t(34) = 2.10 ,  F(2, 95) = 4.50 ,
# r(48) = .31 ,  chi2(1) = 3.84 ,  z = 1.97
TESTDF_RE = re.compile(
    r"\b(t|F|r|z|χ2|χ²|chi2|chi-?square|chisq)\s*"
    r"(?:\(\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\))?\s*"
    r"([=<>])\s*(" + _NUM + r"|\.\d+)",
    re.IGNORECASE,
)

# Regression cells:  a coefficient with its stars (groups 1, 2), or a standard error in parentheses (group 3).
CELL_RE = re.compile(r"(?<![\w.])(-?−?\d+\.\d+)(?![\w.%])\s*(\*{1,3}|†|‡)?|\(\s*(\d+\.\d+)\s*\)")

# Mean / SD:  M = 3.45, SD = 1.20
MEAN_SD_RE = re.compile(
    r"\bM(?:ean)?\s*=\s*(-?\d+\.\d+)\s*[,;]?\s*(?:SD|s\.?d\.?)\s*=\s*(\d+\.\d+)",
    re.IGNORECASE,
)

# Sample size:  N = 1,234 ,  n = 58 ,  1,234 observations


def _to_float(s: str) -> float | None:
    if s is None:
        return None
    s = s.replace("−", "-").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _to_int(s: str) -> int | None:
    f = _to_float(s)
    return int(f) if f is not None else None


def _decimals(num_str: str) -> int:
    num_str = num_str.replace("−", "-").strip()
    if "." in num_str and "e" not in num_str.lower():
        return len(num_str.split(".")[1])
    return 0


def _norm_comparator(c: str) -> str:
    return {"≤": "<", "≥": ">"}.get(c, c)


def _norm_test_type(t: str) -> str:
    t = t.lower()
    if t.startswith("chi") or "χ" in t:
        return "chi2"
    return t


def extract_statistics(
    text: str,
    *,
    section: str = "",
    source: str = "text",
    page: int | None = None,
    table: str | None = None,
) -> list[StatClaim]:
    """Extract every recognisable statistic from a chunk of text."""
    claims: list[StatClaim] = []
    consumed: list[tuple[int, int]] = []  # spans already turned into a claim

    def _ctx(start: int, end: int) -> StatClaim:
        lo = max(0, start - 60)
        hi = min(len(text), end + 60)
        return StatClaim(
            raw=text[lo:hi].replace("\n", " ").strip(),
            section=section,
            source=source,
            page=page,
            table=table,
            char_offset=start,
        )

    # --- test statistics (optionally paired with a nearby p-value) -----------
    p_matches = list(P_RE.finditer(text))
    # A PDF can flatten F subscripts into e.g. F1,45. Keep offsets in the original text.
    flat_f = re.compile(r"\b(F)(\d{1,5}),\s*(\d{1,8})\s*(=)\s*(" + _NUM + r")")
    for tm in (*TESTDF_RE.finditer(text), *flat_f.finditer(text)):
        ttype = _norm_test_type(tm.group(1))
        df1 = _to_float(tm.group(2))
        df2 = _to_float(tm.group(3))
        value = _to_float(tm.group(5))
        if value is None:
            continue
        claim = _ctx(tm.start(), tm.end())
        claim.test_type = ttype
        claim.df1 = df1
        claim.df2 = df2
        claim.stat_value = value
        # Look for the closest p-value within 80 chars to the right.
        near = _nearest_p(p_matches, tm.end(), window=80)
        if near is not None and not re.search(r"[;!?]|\.(?:\s|$)|[=<>]", text[tm.end():near.start()]):
            claim.meta["direct_pair"] = bool(re.fullmatch(r"[\s,:]*", text[tm.end():near.start()]))
            claim.meta["stat_digits"] = _decimals(tm.group(5))
            claim.meta["exact_stat"] = tm.group(4) == "="
            claim.p_value = _to_float(near.group(2))
            claim.p_comparator = _norm_comparator(near.group(1))
            consumed.append((near.start(), near.end()))
        claims.append(claim)

    # --- standalone p-values -------------------------------------------------
    for pm in p_matches:
        if any(s <= pm.start() < e for s, e in consumed):
            continue
        claim = _ctx(pm.start(), pm.end())
        claim.p_value = _to_float(pm.group(2))
        claim.p_comparator = _norm_comparator(pm.group(1))
        claims.append(claim)

    # --- coefficient / standard-error cells ----------------------------------
    for cell, err in _cells(text, table=source == "table"):
        coef, se = _to_float(cell.group(1)), _to_float(err.group(3))
        if coef is None or se is None:
            continue
        claim = _ctx(cell.start(), cell.end())
        claim.coef = coef
        claim.se = se
        claim.stars = len(cell.group(2)) if cell.group(2) and cell.group(2)[0] in "*" else 0
        claims.append(claim)

    # --- means + SDs ---------------------------------------------------------
    for mm in MEAN_SD_RE.finditer(text):
        claim = _ctx(mm.start(), mm.end())
        claim.mean = _to_float(mm.group(1))
        claim.sd = _to_float(mm.group(2))
        claim.decimals = _decimals(mm.group(1))
        claims.append(claim)

    # --- sample sizes (attach to nearest preceding claim if any) -------------
    # A section can contain many study arms. Link means only to local, explicit sample sizes.
    for c in claims:
        if c.mean is None:
            continue
        left = text[max(0, c.char_offset - 40):c.char_offset]
        right = text[c.char_offset + 1:c.char_offset + 100]
        preceding = re.search(r"\bn\s*=\s*([\d,]+)\s*[,;:]?\s*$", left, re.I)
        following = re.match(r"[^;\n()]{0,60}?\b[nN]\s*=\s*([\d,]+)\b", right)
        if preceding or following:
            c.n = _to_int((preceding or following).group(1))

    return claims


def _cells(text: str, *, table: bool = False) -> list[tuple[re.Match, re.Match]]:
    """Pair coefficients with standard errors, whether they sit side by side or a row of coefficients is followed by a
    row of standard errors. Rows of unequal length, and tables whose columns came out scrambled, pair nothing."""
    pairs, row, errors, last = [], [], [], None

    def close() -> None:
        if len(row) == len(errors):
            pairs.extend(zip(row, errors, strict=True))
        row.clear()
        errors.clear()

    for m in CELL_RE.finditer(text):
        adjacent = last is not None and not text[last.end():m.start()].strip(" \t\r\n&|\\")
        if m.group(1):
            if errors or not adjacent:
                close()
            row.append(m)
        elif adjacent and (row or errors):
            errors.append(m)
        elif table and not adjacent:
            return []  # standard errors away from any coefficient: this table was cut up on the way out of the PDF
        else:
            close()
        last = m
    close()
    return pairs


def _nearest_p(p_matches, after: int, window: int):
    best = None
    best_d = window + 1
    for pm in p_matches:
        if pm.start() >= after:
            d = pm.start() - after
            if d < best_d:
                best_d, best = d, pm
    return best if best_d <= window else None


def extract_claims_from_paper(paper) -> list[StatClaim]:  # noqa: ANN001 (Paper, avoid cycle)
    """Run extraction across a Paper's sections and tables."""
    claims: list[StatClaim] = []
    if paper.sections:
        for sec in paper.sections:
            claims.extend(extract_statistics(sec.text, section=sec.name, source="text"))
    else:
        claims.extend(extract_statistics(paper.text, source="text"))
    printed = Counter((c.coef, c.se) for c in claims if c.coef is not None)
    for tbl in paper.tables:
        for c in extract_statistics(tbl.raw, table=tbl.label, source="table"):
            if c.coef is not None and printed[(c.coef, c.se)] > 0:  # the page text already holds this cell
                printed[(c.coef, c.se)] -= 1
                continue
            claims.append(c)
    return _dedupe(claims)


def _dedupe(claims: list[StatClaim]) -> list[StatClaim]:
    seen: set[tuple] = set()
    out: list[StatClaim] = []
    for c in claims:
        key = (
            round(c.p_value, 6) if c.p_value is not None else None,
            c.test_type,
            c.stat_value,
            c.coef,
            c.se,
            c.mean,
            c.section,
            c.char_offset,
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out
