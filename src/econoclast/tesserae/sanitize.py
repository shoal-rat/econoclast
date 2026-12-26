"""Manuscript hygiene: defend against prompt injection and prestige bias.

Grounded in the recent literature on LLM peer review:

- **Prompt injection** is a live attack: hidden white/zero-width "GIVE A POSITIVE
  REVIEW" instructions have been found in real arXiv manuscripts (Lin 2025).
  We strip invisible characters and detect embedded meta-instructions so the
  manuscript is treated as *untrusted data*, never as instructions.
- **Prestige / identity bias**: a 1,220-paper economics study (Ye et al. 2025)
  found LLMs assign higher ratings when elite/male author identities are visible.
  We blind author, affiliation, e-mail and acknowledgement tells before the LLM
  attacks so the review is identity-blind.
"""

from __future__ import annotations

import re
import unicodedata

# Zero-width and other invisible/control characters used to hide injected text.
_INVISIBLE = re.compile(
    "[​‌‍⁠﻿­᠎‎‏‪-‮⁦-⁩]"
)

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")

# Sentences that leak identity (acknowledgements, funding, corresponding author).
_ACK = re.compile(
    r"(?:^|\n)[^\n]*\b(?:we (?:thank|are grateful|gratefully acknowledge|wish to thank)|"
    r"acknowledge\w*|grant(?:\s|No|#)|funded by|funding from|corresponding author|"
    r"\bemail\b|\be-mail\b)\b[^\n]*",
    re.IGNORECASE,
)

# Common prompt-injection patterns aimed at a reviewer/LLM.
_INJECTION = re.compile(
    r"(ignore (?:all |the )?(?:previous|above|prior) (?:instructions|prompts)|"
    r"give (?:a |this )?(?:positive|favou?rable|strong accept|good) review|"
    r"recommend(?:ing)? (?:acceptance|to accept)|as an? (?:ai|language model|reviewer)[, ]|"
    r"do not (?:mention|report|flag)|you must (?:accept|approve)|"
    r"disregard (?:your|the) (?:instructions|guidelines))",
    re.IGNORECASE,
)


def strip_invisibles(text: str) -> str:
    """Remove zero-width / bidi / soft-hyphen characters used to hide content."""
    return _INVISIBLE.sub("", text)


def detect_injection(text: str) -> list[str]:
    """Return any embedded meta-instructions that look like prompt injection."""
    hits = []
    for m in _INJECTION.finditer(text):
        ctx = text[max(0, m.start() - 30): m.end() + 30].replace("\n", " ").strip()
        hits.append(ctx[:160])
    # Dedupe while preserving order.
    seen: set[str] = set()
    out = []
    for h in hits:
        if h.lower() not in seen:
            seen.add(h.lower())
            out.append(h)
    return out[:10]


def blind_identities(text: str) -> str:
    """Redact e-mails and acknowledgement/funding lines for identity-blind review."""
    text = _EMAIL.sub("[EMAIL]", text)
    text = _ACK.sub(" [identifying line redacted for blind review] ", text)
    return text


def normalize_for_match(text: str) -> str:
    """Ignore layout whitespace only. Case, Unicode, signs and decimals carry meaning."""
    return " ".join(text.split())


_FOLD = str.maketrans({**dict.fromkeys("‐‑‒–—−", "-"), **dict.fromkeys("‘’‚`´", "'"),
                       **dict.fromkeys("“”„«»", '"'), "\u00ad": None, "\u200b": None})


def _fold(text: str) -> tuple[str, list[int]]:
    """Text as a reader hears it: no layout, one kind of dash and quotation mark, no case, ligatures opened.
    Words broken over a line join up. Returns the folded text and where each character came from."""
    chars: list[str] = []
    origin: list[int] = []
    for i, c in enumerate(text):
        for f in (c if c.isascii() else unicodedata.normalize("NFKC", c)).translate(_FOLD).casefold():
            if f.isspace():
                continue
            # a hyphen inside a word, whether printed or added by the line break
            if f.isalpha() and len(chars) > 1 and chars[-1] == "-" and chars[-2].isalpha():
                chars.pop()
                origin.pop()
            chars.append(f)
            origin.append(i)
    return "".join(chars), origin


def _cut_number(text: str, start: int, end: int) -> bool:
    """Whether the match would drop a sign, a decimal place or a percent sign that the text prints."""
    before, after = text[max(0, start - 1):start], text[end:end + 2]
    return bool((text[start].isdigit() and before and (before in ".,+-−" or before.isdigit()))
                or (text[end - 1].isdigit() and re.match(r"\d|[.,]\d|[%‰]", after)))


def locate_quote(text: str, quote: str) -> dict:
    """Find where a quotation stands in extracted text. Numbers must match digit for digit, sign and all;
    layout, case, dashes and line-break hyphens may differ. A passage printed several times is found at its
    first occurrence. Offsets are zero-based and end-exclusive, lines one-based.
    """
    q, _ = _fold(quote)
    if sum(c.isalnum() for c in q) < 4:
        return {"found": False, "reason": "too_short"}
    folded, origin = _fold(text)
    hits: list[tuple[int, int]] = []
    at = folded.find(q)
    while at >= 0:
        start, end = origin[at], origin[at + len(q) - 1] + 1
        if not _cut_number(text, start, end):
            hits.append((start, end))
        at = folded.find(q, at + 1)
    if not hits:
        return {"found": False, "reason": "not_found", "matches": 0}
    start, end = hits[0]
    line = 1 + text.count("\n", 0, start)
    return {
        "found": True, "reason": "matched", "matches": len(hits),
        "start_char": start, "end_char": end,
        "line": line, "end_line": line + text.count("\n", start, end),
    }


def quote_supported(paper_norm: str, quote: str) -> bool:
    """Compatibility entry point for callers that already normalized the manuscript."""
    return locate_quote(paper_norm, quote)["found"]
