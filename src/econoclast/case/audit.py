"""What the Sicarius concluded about each finding (which act, by whom, why) and about the claim as a whole.

The Sicarius judges; this module records. Evidence it could locate is marked as found, evidence it could not
locate is marked as missing, and the judgment goes into the case either way.
"""

from __future__ import annotations

from collections import Counter

from econoclast.case.grounding import artifact_ref, check_source_quote
from econoclast.case.models import Wound
from econoclast.case.score import read_odds
from econoclast.case.store import Case
from econoclast.world import FRAUD_KINDS

CLASSES = ("confirmed_error", "credible_concern", "reasonable_dispute", "insufficient_evidence")
CAUSES = ("error", "selection", "manipulation")
ACTIONS = ("alteration", "fabrication", "omission", "copying")
LEAD = "suspected_manipulation"
_ALIASES = {"fraud": "manipulation", "fabricated": "fabrication", "falsification": "alteration",
            "altered": "alteration", "plagiarism": "copying", "copied": "copying", "omitted": "omission", "suppression": "omission",
            "suspected_fraud": LEAD, "suspected": LEAD, "suspicious": LEAD}
_TEXT = ("act", "attribution", "intent", "limits", "change", "basis", "rebuttal")
AXES = ("direction", "magnitude", "identification", "policy_scope",
        "context", "interpretation", "counterexample", "scope")


def investigation_schema() -> dict:
    """Every field is optional: fill in what you know."""
    return {
        "decision": [*CAUSES, LEAD, "unresolved"],
        "act_status": [*ACTIONS],
        "act": "what was done, in one plain sentence",
        "attribution": "who was in a position to do it, and what ties them to it",
        "intent": "why it was deliberate: direction, effort, repetition, concealment",
        "odds": {k.key: f"0 to 1: {k.en.lower()}" for k in FRAUD_KINDS},
        "basis": "the evidence that decided it, strongest first",
        "rebuttal": "the best innocent explanation and the test that broke it",
        "change": "the record that would overturn this",
        "hypotheses": {cause: {"prediction": "text", "test": "text", "support": "text", "against": "text",
                               "strength": "none|weak|moderate|strong|direct"} for cause in CAUSES},
        "result_trace / process_trace / intent_trace": {"path": "file in the case", "citation": "text",
                                                        "quote": "verbatim passage", "context": "text"},
        "calibration": {"priors": "event -> number or [low, high]", "joint_lr": "event -> number or [low, high]",
                        "reference_class": "text", "evidence": "text", "prior_source": "text",
                        "likelihood_source": "text"},
    }


def _text(value) -> str:  # noqa: ANN001
    return value.strip() if isinstance(value, str) else "" if value is None else str(value)


def _trace(case: Case, source: dict) -> dict:
    """Locate a passage in a local source. One it cannot locate is kept, marked as not found."""
    source = source if isinstance(source, dict) else {"quote": _text(source)}
    kept = {k: _text(source.get(k)) for k in ("citation", "quote", "context")}
    path = _text(source.get("path"))
    match = check_source_quote(case.root, path, kept["quote"]) if path else {"found": False, "reason": "no_path"}
    return {"artifact": {"path": path, "bytes": 0}, **kept, **match}


def claim_review(case: Case, track: str, axes: dict, alternative: str, falsifier: str, uncertainty: str,
                 sources: list[dict], review_mode: str, reviews: list[dict], reconciliation: str,
                 anchor: dict, quote: str) -> dict:
    axes = axes if isinstance(axes, dict) else {}
    return {"track": track, "claim": case.target().get("claim", ""), "quote": quote, "anchor": anchor,
            "axes": {k: _text(axes[k]) for k in (*AXES, *(k for k in axes if k not in AXES)) if _text(axes.get(k))},
            "alternative": _text(alternative), "falsifier": _text(falsifier), "uncertainty": _text(uncertainty),
            "review_mode": review_mode, "reconciliation": _text(reconciliation),
            "reviews": [{k: _text(r.get(k)) for k in ("role", "finding", "basis")} for r in reviews
                        if isinstance(r, dict)],
            "sources": [_trace(case, s) for s in sources], "version": case.meta().get("paper_version")}


def inquiry(case: Case, record: dict | None) -> dict:
    """The Sicarius's judgment of one finding, taken as given."""
    from econoclast.case.odds import estimate

    if not record:
        return {"probability": estimate(None), "decision": "unassessed", "manifest": []}
    words = [_text(record.get(k)).lower().replace(" ", "_").replace("-", "_") for k in ("decision", "act_status")]
    decision, action = (_ALIASES.get(w, w) for w in words)
    if decision in ACTIONS:  # "decision: fabrication" names the act, and a deliberate one
        decision, action = "manipulation", action or decision
    if decision not in (*CAUSES, LEAD):
        decision = "unresolved"
    if action not in ACTIONS:
        action = ""
    fields = ("prediction", "test", "support", "against", "strength")
    given = record.get("hypotheses") if isinstance(record.get("hypotheses"), dict) else {}
    hypotheses = {k: {f: _text(given[k].get(f)) for f in fields} for k in CAUSES if isinstance(given.get(k), dict)}
    traces = {key: _trace(case, record[key + "_trace"]) for key in ("result", "process", "intent")
              if record.get(key + "_trace")}
    manifest = [t["artifact"] for t in traces.values() if t["found"]]
    calibration, note = record.get("calibration"), ""
    try:
        probability = estimate(calibration)
    except ValueError as exc:
        calibration, probability, note = None, estimate(None), f"calibration left out: {exc}"
    for key in ("prior_source", "likelihood_source"):
        try:
            manifest.append(artifact_ref(case.root, (calibration or {})[key]))
        except (KeyError, TypeError, ValueError, OSError):
            continue  # a citation, not a local file
    return {"decision": decision, "act_status": action, "hypotheses": hypotheses,
            **{k: _text(record.get(k)) for k in _TEXT}, "traces": traces, "manifest": manifest,
            "odds": read_odds(record.get("odds") if isinstance(record.get("odds"), dict) else None),
            "calibration": calibration, "probability": probability, "note": note}


def close_audit(case: Case, wounds: list[Wound]) -> dict:
    """What was checked, what was found, and what still has no answer."""
    meta, events = case.meta(), case.events()
    review = next((e["review"] for e in reversed(events) if e.get("about") == "claim_review"), None)
    gaps = [] if case.target().get("claim") else ["target_missing"]
    if not any(e["kind"] == "speculum" for e in events):
        gaps.append("reproduction_missing")
    # A named act leads the report, however small its effect on the estimate.
    priority = []
    for w in sorted(wounds, key=lambda w: (bool(w.conduct), w.weight), reverse=True):
        if w.severity in ("high", "critical") or w.conduct:
            a = w.data.get("inquiry") or {}
            priority.append({"id": w.id, "title": w.title, "severity": w.severity,
                             "classification": w.data.get("classification", ""),
                             "confidence": round(w.effective_confidence, 2),
                             **{k: a.get(k, "") for k in ("decision", "act_status", "act", "attribution", "basis")}})
    snapshot = {}
    if meta.get("audit_protocol") == "adaptive_v1":
        snapshot = {"protocol": "adaptive_v1", "target": case.target(), "title": meta.get("title"),
                    "end_seq": events[-1]["seq"] if events else -1}
    return {**snapshot, "version": meta.get("paper_version"), "review": review, "priority": priority, "gaps": gaps,
            "diagnostics": [{k: e[k] for k in ("test", "locator", "status", "manifest")}
                            for e in events if e.get("about") == "diagnostic"],
            "classes": dict(Counter(w.data["classification"] for w in wounds if w.data.get("classification"))),
            "model": {k: meta[k] for k in ("backend_used", "requested_model", "requested_reasoning_effort",
                                           "model", "cli_turns", "review_mode", "case_materials_only", "research") if meta.get(k)},
            "comparisons": [{k: e.get(k) for k in ("earlier", "later", "manifest", "rewritten", "removed", "added")}
                            for e in events if e.get("about") == "versions"]}


def sensitivity_lines(summary: dict, zh: bool = False) -> list[str]:
    s = summary.get("sensitivity")
    if not s:
        return []
    def label(en: str, cn: str) -> str:
        return cn if zh else en

    lines = [f"{label('Fitted / attempted', '成功 / 尝试')} {summary['n_specs_run']} / {summary['n_specs_attempted']} · "
             f"{label('failed', '失败')} {summary['n_specs_failed']} · "
             f"{label('positive / zero / negative', '正 / 零 / 负')} {s['positive']} / {s['zero']} / {s['negative']} · "
             f"{label('95% intervals including zero', '95% 区间含零')} {s['ci95_includes_zero']}"]
    if summary.get("sampled"):
        lines.append(label("Sampled grid", "抽样设定") + f" / {summary.get('n_specs_enumerated')}")
    if s.get("min_effect") is not None:
        lines.append(f"{label('Minimum meaningful effect', '实际门槛')} {s['min_effect']} {s['effect_unit']} · "
                     f"{label('met', '达标')} {s['share_meeting_min_effect']:.1%}")
    for kind, title in (("reference", label("Reference", "基准")),
                        ("nearest_sign_flip", label("Closest sign flip", "最近方向翻转")),
                        ("nearest_threshold_flip", label("Closest threshold crossing", "最近跨越门槛"))):
        item = s.get(kind)
        if item:
            lines.append(f"{title} · {item['coef']:.5g} {s['effect_unit']} · 95% {item['ci95']} · "
                         f"n={item['n']} · {item.get('changes') or item['spec']}")
    lines.append(f"{label('Sign / threshold flips vs reference', '相对基准的方向 / 门槛翻转数')} "
                 f"{s['sign_flips'] if s['sign_flips'] is not None else '—'} / "
                 f"{s['threshold_flips'] if s['threshold_flips'] is not None else '—'}")
    return lines
