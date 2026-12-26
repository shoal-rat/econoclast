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


def locate_quote(text: str, quote: str) -> dict:
    """Locate a unique continuous quotation in extracted text, never a partial paraphrase.

    Offsets are zero-based and end-exclusive, lines one-based. A match establishes
    occurrence only. Its interpretation still needs the surrounding passage.
    """
    q = normalize_for_match(quote)
    if sum(c.isalnum() for c in q) < 12:
        return {"found": False, "reason": "too_short"}
    pattern = r"\s+".join(re.escape(word) for word in q.split())
    # Don't match the suffix of a word or silently remove a number's minus sign,
    # decimal places or percent unit. CJK clauses need no separating spaces.
    if q[0].isascii() and q[0].isalnum():
        pattern = r"(?<![A-Za-z0-9_])" + pattern
    if q[0].isdigit():
        pattern = r"(?<![.,+\-−])" + pattern
    if q[-1].isascii() and q[-1].isalnum():
        pattern += r"(?![A-Za-z0-9_])"
    if q[-1].isdigit():
        pattern += r"(?![.,]\d|[%‰])"
    matches = re.finditer(pattern, text)
    first = next(matches, None)
    if first is None:
        return {"found": False, "reason": "not_found", "matches": 0}
    count = 1 + sum(1 for _ in matches)
    if count > 1:
        return {"found": False, "reason": "ambiguous", "matches": count}
    start, end = first.span()
    line = 1 + text.count("\n", 0, start)
    return {
        "found": True, "reason": "matched", "matches": 1,
        "start_char": start, "end_char": end,
        "line": line, "end_line": line + text.count("\n", start, end),
    }


def quote_supported(paper_norm: str, quote: str) -> bool:
    """Compatibility entry point for callers that already normalized the manuscript."""
    return locate_quote(paper_norm, quote)["found"]
