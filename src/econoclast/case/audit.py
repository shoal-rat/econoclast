"""Case-level claim review and issue-level competing explanations for the private Tabula."""

from __future__ import annotations

from collections import Counter

from econoclast.case.grounding import artifact_ref, check_source_quote
from econoclast.case.models import Parry, Wound
from econoclast.case.store import Case

CLASSES = ("confirmed_error", "credible_concern", "reasonable_dispute", "insufficient_evidence")
CAUSES = ("error", "selection", "manipulation")
ACTIONS = ("alteration", "fabrication", "omission")
LEAD = "suspected_manipulation"
AXES = {
    "quantitative": ("direction", "magnitude", "identification", "policy_scope"),
    "qualitative": ("context", "interpretation", "counterexample", "scope"),
}
AXES["mixed"] = AXES["quantitative"] + AXES["qualitative"]


def investigation_schema() -> dict:
    """Compact field reference for both backends."""
    return {
        "decision": [*CAUSES, LEAD, "unresolved"],
        "fields": ["act", "attribution", "intent", "limits", "change"],
        "hypotheses": {cause: {"prediction": "text", "test": "text", "support": "text", "against": "text",
                               "strength": "none|weak|moderate|strong|direct"} for cause in CAUSES},
        "act_status": list(ACTIONS),
        "basis": "ranking and impact",
        "rebuttal": "strongest objection and test",
        "trace_fields": ["path", "citation", "quote", "context"],
        "formats": {
            "suspected_manipulation": "basis, rebuttal, strength >= moderate",
            "act_status": "basis, rebuttal, result_trace, process_trace, confirmed_error",
            "manipulation": "rebuttal, result_trace, process_trace, intent_trace, direct, confirmed_error",
            "traces": "top-level fields, distinct passages in at least two UTF-8 files",
        },
        "calibration": {"reference_class": "text", "evidence": "joint pattern", "prior_source": "path",
                        "likelihood_source": "path", "priors": "event -> [low, high]",
                        "joint_lr": "event -> [low, high]"},
    }


def _need(record: dict, keys: tuple[str, ...]) -> None:
    if not isinstance(record, dict):
        raise ValueError("Expected a mapping")
    for key in keys:
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError(f"Missing text for {key}")


def _trace(case: Case, source: dict) -> dict:
    _need(source, ("path", "citation", "quote", "context"))
    match = check_source_quote(case.root, source["path"], source["quote"])
    if not match["found"]:
        raise ValueError("Source quotation: " + match["reason"])
    return {k: source[k] for k in ("citation", "quote", "context")} | match


def claim_review(case: Case, track: str, axes: dict, alternative: str, falsifier: str, uncertainty: str,
                 sources: list[dict], review_mode: str, reviews: list[dict], reconciliation: str,
                 anchor: dict, quote: str) -> dict:
    if track not in AXES or review_mode not in ("parallel", "single", "unavailable"):
        raise ValueError("Invalid track or review_mode")
    _need(axes, AXES[track])
    if not all(s.strip() for s in (alternative, falsifier, uncertainty, reconciliation)):
        raise ValueError("Specify a rival, a discriminating check, limitations and reconciliation")
    if not case.target().get("claim"):
        raise ValueError("Call mark_target before review_claim")
    for r in reviews:
        _need(r, ("role", "finding", "basis"))
    if review_mode == "parallel":
        if not {"investigator", "challenger"} <= {r["role"] for r in reviews}:
            raise ValueError("Parallel review requires investigator and challenger records")
        if any(len([r for r in reviews if r["role"] == role]) != 1 for role in ("investigator", "challenger")):
            raise ValueError("Provide one summary per independent role")
        if len({r["finding"].strip() for r in reviews if r["role"] in ("investigator", "challenger")}) < 2:
            raise ValueError("Record each separate review")
    if quote and not anchor.get("found"):
        raise ValueError("Unverified headline quote: " + anchor.get("reason", "missing"))
    return {"track": track, "claim": case.target()["claim"], "quote": quote, "anchor": anchor,
            "axes": {k: axes[k] for k in AXES[track]}, "alternative": alternative,
            "falsifier": falsifier, "uncertainty": uncertainty, "review_mode": review_mode,
            "reviews": [{k: r[k] for k in ("role", "finding", "basis")} for r in reviews],
            "reconciliation": reconciliation, "sources": [_trace(case, s) for s in sources],
            "version": case.meta().get("paper_version")}


def inquiry(case: Case, record: dict | None, grounded: bool) -> dict:
    """A severity or a small p-value is never a likelihood ratio or an attribution."""
    from econoclast.case.odds import estimate

    if not record:
        return {"probability": estimate(None), "decision": "unassessed", "manifest": []}
    _need(record, ("act", "attribution", "intent", "limits", "change", "decision"))
    decision = record["decision"]
    if decision not in (*CAUSES, LEAD, "unresolved"):
        raise ValueError("Choose error, selection, suspected_manipulation, manipulation or unresolved")
    action = record.get("act_status") or ""
    if action and action not in ACTIONS:
        raise ValueError("act_status is alteration, fabrication or omission. Omit for a mismatch alone.")
    if record.get("basis") is not None and not isinstance(record["basis"], str):
        raise ValueError("basis must be text")
    hypotheses = record.get("hypotheses")
    if not isinstance(hypotheses, dict) or set(hypotheses) != set(CAUSES):
        raise ValueError("Test error, selection and manipulation for the same observation")
    fields = ("prediction", "test", "support", "against", "strength")
    for h in hypotheses.values():
        _need(h, fields)
        if h["strength"] not in ("none", "weak", "moderate", "strong", "direct"):
            raise ValueError("Use none, weak, moderate, strong or direct evidence strength")
    traces = {}
    manifest = []
    for key in ("result", "process", "intent"):
        trace = record.get(key + "_trace")
        if trace:
            traces[key] = _trace(case, trace)
            manifest.append(traces[key]["artifact"])
    if (action or decision != "unresolved") and not grounded:
        raise ValueError("Provide grounded observations before preferring a cause")
    strength = hypotheses["manipulation"]["strength"]
    if action or decision in (LEAD, "manipulation"):
        if not case.meta().get("paper_version"):
            raise ValueError("Read and verify the paper version before assigning conduct")
        _need(record, ("rebuttal",))
    if action or decision == LEAD:
        _need(record, ("basis",))
    if decision == LEAD and strength not in ("moderate", "strong", "direct"):
        raise ValueError("Explain what specifically favors manipulation over the tested alternatives")
    if action or decision == "manipulation":
        # Proof of an operation is distinct from proof of intent. Assess source independence separately.
        required = ["result", "process"]
        if decision == "manipulation":
            required.append("intent")
            if strength != "direct":
                raise ValueError("For a leading but unproved hypothesis use suspected_manipulation")
        if any(k not in traces for k in required):
            raise ValueError("Supply " + ", ".join(k + "_trace" for k in required))
        evidence = [traces[k] for k in required]
        if len({t["artifact"]["path"] for t in evidence}) < 2:
            raise ValueError("Corroborate the claim with another record")
        for i, t in enumerate(evidence):
            for other in evidence[:i]:
                if (t["artifact"]["path"] == other["artifact"]["path"]
                        and t["start_char"] < other["end_char"] and other["start_char"] < t["end_char"]):
                    raise ValueError("Use non-overlapping evidence for the result, process and intent")
    calibration = record.get("calibration")
    probability = estimate(calibration)
    if probability["method"] == "bounded_bayes":
        if not grounded:
            raise ValueError("Unverified observation: leave probabilities unidentified")
        # Local copies of the reference evidence are required for an inspectable conditional interval.
        for key in ("prior_source", "likelihood_source"):
            manifest.append(artifact_ref(case.root, calibration[key]))
    return {"decision": decision, "hypotheses": {k: {f: v[f] for f in fields} for k, v in hypotheses.items()},
            **{k: record[k] for k in ("act", "attribution", "intent", "limits", "change")},
            "act_status": action, "basis": record.get("basis") or "",
            "rebuttal": record.get("rebuttal", ""), "traces": traces, "manifest": manifest,
            "calibration": calibration, "probability": probability}


def adjudicate(w: Wound, kind: str, assessment: dict, grounded: bool) -> None:
    if kind not in CLASSES:
        raise ValueError(f"Unknown classification. Choose one of {CLASSES}")
    if not grounded:
        kind = "insufficient_evidence"
    if kind == "confirmed_error" and assessment["decision"] == "unassessed":
        kind = "credible_concern"
    if (assessment.get("act_status") or assessment["decision"] == "manipulation") and kind != "confirmed_error":
        raise ValueError("Use confirmed_error for an established act. Record its cause separately.")
    if assessment["decision"] == LEAD and kind not in ("confirmed_error", "credible_concern"):
        raise ValueError("Ground a manipulation lead in a demonstrated observation or a credible concern")
    w.data.update(classification=kind, inquiry=assessment)


def _cutoff(events: list[dict]) -> int:
    return next((e["seq"] for e in reversed(events) if e.get("about") in ("paper", "target")), -1)


def current_parries(case: Case) -> list[Parry]:
    """Keep older checks in the log, without counting them for a new edition or target."""
    if case.meta().get("audit_protocol") != "adaptive_v1":
        return case.parries()
    events = case.events()
    cutoff = _cutoff(events)
    return [Parry(**e["parry"]) for e in events if e["seq"] > cutoff and e["kind"] == "parry"]


def close_audit(case: Case, wounds: list[Wound]) -> dict:
    """Summarize the recorded checks and their limits for the current claim."""
    meta, events = case.meta(), case.events()
    version = meta.get("paper_version")
    # Compare sequence numbers as well as the claim text. Returning to the same wording after
    # a change of table or target does not reinstate earlier checks.
    adaptive = meta.get("audit_protocol") == "adaptive_v1"
    cutoff = _cutoff(events)
    current = [e for e in events if e["seq"] > cutoff]
    scoped = current if adaptive else events
    review = next((e["review"] for e in reversed(scoped) if e.get("about") == "claim_review"), None)
    if adaptive:
        ids = {e["wound"]["id"] for e in current if e["kind"] == "wound"}
        wounds[:] = [w for w in wounds if w.id in ids]
    gaps: list[str] = []
    if not version:
        gaps.append("paper_unverified")
    if not case.target().get("claim"):
        gaps.append("target_missing")
    if not review or review.get("claim") != case.target().get("claim"):
        review = None
        gaps.append("claim_review_missing")
    else:
        if not review["quote"]:
            gaps.append("claim_quote_unverified")
        if review["track"] != "quantitative" and not review["sources"]:
            gaps.append("primary_source_missing")
        if review["review_mode"] != "parallel":
            gaps.append("no_independent_review")
        elif len({e["who"] for e in current if e["kind"] == "spawn" and e.get("who")}) < 2:
            gaps.append("parallel_review_self_reported")
    if review and review["track"] != "qualitative" and not any(e["kind"] == "speculum" for e in current):
        gaps.append("reproduction_missing")
    if any(e["kind"] == "speculum" and not e.get("traceable") for e in current):
        gaps.append("reproduction_incomplete")
    for w in wounds:
        if "classification" not in w.data:
            gaps.append("legacy_finding")
        elif w.data["inquiry"]["decision"] == "unassessed":
            gaps.append("hypotheses_missing")
    # A minor effect on the estimand does not erase a documented act or a supported lead.
    priority = []
    for w in wounds:
        kind = w.data.get("classification")
        if kind not in ("confirmed_error", "credible_concern"):
            continue
        a = w.data["inquiry"]
        if (w.severity in ("high", "critical") or a.get("act_status")
                or a["decision"] in ("manipulation", LEAD)):
            priority.append({"id": w.id, "title": w.title, "severity": w.severity, "classification": kind,
                             **{k: a.get(k, "") for k in ("decision", "act_status", "act", "attribution", "basis")}})
    snapshot = {}
    if adaptive:
        snapshot = {"protocol": "adaptive_v1", "target": case.target(), "title": meta.get("title"),
                    "end_seq": events[-1]["seq"] if events else -1}
        snapshot["diagnostics"] = [{k: e[k] for k in ("test", "locator", "status", "manifest")}
                                   for e in current if e.get("about") == "diagnostic"]
        snapshot["field_record"] = any(e.get("about") == "field" for e in current)
    return {**snapshot, "file_verification": "not_performed",
            "version": version, "review": review, "target_seq": cutoff, "priority": priority, "gaps": list(dict.fromkeys(gaps)),
            "classes": dict(Counter(w.data.get("classification", "legacy") for w in wounds)),
            "model": {k: meta[k] for k in ("backend_used", "requested_model", "requested_reasoning_effort",
                                           "model", "cli_turns", "review_mode", "case_materials_only", "research") if meta.get(k)},
            "comparisons": [{k: e.get(k) for k in ("earlier", "later", "manifest", "rewritten", "removed", "added")}
                            for e in scoped if e.get("about") == "versions"]}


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
