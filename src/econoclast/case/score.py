"""The fragility score: how badly the Emperor is hurt.

Each wound weighs severity times grounded confidence. The deepest wound counts in
full and every further one counts less (x0.7 each, deepest first), then the total is
saturated. So the score is driven by how deep the worst wounds go, not by how many
blades were swung: one high wound grazes, a few high wounds wound, and only several
critical wounds fell the Emperor. An *integrity* wound (a reported number that cannot
be true, a result that does not reproduce) can never leave the decree merely grazed, and
a deep wound that names fabrication, alteration or manipulation brings the Emperor down.
"""

from __future__ import annotations

import math

from econoclast.case.models import Wound
from econoclast.world import (
    FRAUD_KEYS,
    FRAUD_KINDS,
    INTEGRITY_BLADES,
    RULINGS,
    band_for,
    blade,
    seal,
)

# Blades whose deep wounds mean a reported number cannot be trusted (they floor the score);
# all INTEGRITY_BLADES feed the seal.
_INTEGRITY_BLADES = {"abacus", "speculum", "falsum", "palimpsestus"}


DECAY = 0.7
PROVEN = ("fabrication", "alteration", "omission", "copying", "manipulation")  # a named act breaks the seal
FATAL = ("fabrication", "alteration", "copying", "manipulation")  # and one of these, struck deep, fells the Emperor


def compute_fragility(wounds: list[Wound]) -> dict:
    weights = sorted((w.weight for w in wounds), reverse=True)
    raw = sum(v * DECAY ** i for i, v in enumerate(weights))
    score = round(100 * (1 - math.exp(-raw / 12.0)), 1)

    deep = [w for w in wounds if w.severity in ("high", "critical") and w.effective_confidence >= 0.6]
    integrity = any(w.blade in _INTEGRITY_BLADES or w.conduct for w in deep)
    if integrity:
        score = max(score, 45.0)
    if any(w.conduct in FATAL for w in deep):
        score = max(score, 80.0)

    band = band_for(score)
    integ = [w for w in wounds if w.blade in INTEGRITY_BLADES or w.conduct]
    honest = [w for w in integ if (w.data.get("inquiry") or {}).get("decision") == "error"]  # a mistake breaks no seal
    if any((w in deep and w not in honest) or (w.conduct in PROVEN and w.effective_confidence >= 0.6) for w in integ):
        seal_key = "fractum"
    elif any(w.conduct or w in deep or (w.severity not in ("info", "low") and w not in honest) for w in integ):
        seal_key = "dubium"
    else:
        seal_key = "integrum"
    sl = seal(seal_key)
    by_blade: dict[str, float] = {}
    by_severity: dict[str, int] = {}
    for w in wounds:
        by_blade[w.blade] = round(by_blade.get(w.blade, 0.0) + w.weight, 2)
        by_severity[w.severity] = by_severity.get(w.severity, 0) + 1

    return {
        "score": score,
        "band": band.key,
        "band_latin": band.latin,
        "band_en": band.en,
        "band_zh": band.zh,
        "blurb_en": band.blurb_en,
        "blurb_zh": band.blurb_zh,
        "pose": band.pose,
        "integrity": integrity,
        "seal": sl.key,
        "seal_latin": sl.latin,
        "seal_en": sl.en,
        "seal_zh": sl.zh,
        "seal_blurb_en": sl.blurb_en,
        "seal_blurb_zh": sl.blurb_zh,
        "integrity_wounds": len(integ),
        "n_wounds": len(wounds),
        "raw_weight": round(raw, 2),
        "by_blade": dict(sorted(by_blade.items(), key=lambda kv: kv[1], reverse=True)),
        "by_severity": by_severity,
    }


def blade_label(key: str, lang: str = "en") -> str:
    b = blade(key)
    if b is None:
        return key
    return f"{b.latin} · {b.zh if lang == 'zh' else b.en}"


def read_odds(odds: dict | None) -> dict[str, float]:
    """Probabilities for the kinds of fraud, as shares or percentages."""
    out = {}
    for key, value in (odds or {}).items():
        try:
            p = float(str(value).strip().rstrip("%"))
        except ValueError:
            continue
        if key in FRAUD_KEYS and p == p and p >= 0:
            out[key] = round(min(1.0, p / 100 if p > 1 or str(value).strip().endswith("%") else p), 4)
    return out


def rule(wounds: list[Wound], call: str = "", confidence: float | None = None, case: str = "",
         odds: dict | None = None, reasons: dict | None = None) -> dict:
    """The fraud ruling on the whole paper: the Sicarius's own call, or the strongest one its wounds support."""
    named = sorted((w for w in wounds if w.conduct), key=lambda w: (w.conduct in PROVEN, w.effective_confidence, w.weight),
                   reverse=True)
    if not call:
        if named:
            call = {"fabrication": "fabricated", "copying": "fabricated", "suspected": "suspicious"}.get(named[0].conduct, "manipulated")
        elif any(w.blade == "falsum" and w.severity in ("high", "critical") for w in wounds):
            call = "suspicious"
        else:
            return {}
    r = next(r for r in RULINGS if r.key == call)
    odds = read_odds(odds)
    if confidence is None and odds:
        worst = max((p for k, p in odds.items() if k != "error"), default=0.0)
        confidence = 1 - worst if call == "clean" else worst
    if confidence is None and named:
        confidence = named[0].effective_confidence
    return {"call": r.key, "en": r.en, "zh": r.zh, "case": case.strip(),
            "confidence": None if confidence is None else round(max(0.0, min(1.0, float(confidence))), 2),
            "odds": [{"kind": k.key, "en": k.en, "zh": k.zh, "p": odds[k.key],
                      "why": str((reasons or {}).get(k.key) or "").strip()} for k in FRAUD_KINDS if k.key in odds],
            "acts": [{"id": w.id, "title": w.title, "conduct": w.conduct,
                      "confidence": round(w.effective_confidence, 2)} for w in named]}
