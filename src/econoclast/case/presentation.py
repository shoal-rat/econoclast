"""One bilingual set of evidence labels for the HTML, Markdown and desktop views."""

from __future__ import annotations

from econoclast.case.audit import sensitivity_lines

_LABELS = {
    "confirmed_error": ("Confirmed error or act", "已证实错误或行为"),
    "credible_concern": ("Credible concern", "可信疑点"),
    "reasonable_dispute": ("Reasonable dispute", "合理争议"),
    "insufficient_evidence": ("Insufficient evidence · excluded from score", "缺少证据 · 不计分"),
    "error": ("Random or inadvertent error", "随机误差或无意错误"),
    "selection": ("Method choice or selective reporting", "方法选择或选择性报告"),
    "manipulation": ("Intentional manipulation", "刻意操纵"),
    "suspected_manipulation": ("Leading hypothesis of deliberate manipulation, unproved", "首要假说为刻意操纵，尚未证实"),
    "alteration": ("Verified alteration", "已核实改动"),
    "fabrication": ("Verified fabrication", "已核实伪造"),
    "omission": ("Verified omission", "已核实遗漏"),
    "basis": ("Evidence ranking and impact", "判断依据、置信程度与影响"),
    "unresolved": ("Cause unresolved", "成因未定"),
    "unassessed": ("Mechanisms unassessed", "尚未比较成因"),
    "withdrawn": ("Assessment withdrawn", "原判断已撤回"),
    "direction": ("Direction", "效应方向"), "magnitude": ("Magnitude", "实际量级"),
    "identification": ("Identification", "识别可信度"), "policy_scope": ("Policy scope", "政策外推"),
    "context": ("Source context", "史料与语境"), "interpretation": ("Interpretation", "阐释"),
    "counterexample": ("Counterexample", "反例"), "scope": ("Scope", "适用范围"),
    "alternative": ("Rival account", "竞争解释"), "falsifier": ("Discriminating test", "可证伪判据"),
    "uncertainty": ("Uncertainty", "不确定性"), "reconciliation": ("Reconciliation", "复核分歧与裁定"),
    "intent": ("Intent inference", "故意推断"), "attribution": ("Attribution", "可确定的责任归属"),
    "act": ("Observed act", "可证行为"), "limits": ("Unidentified", "尚不可识别"),
    "change": ("What would change the assessment", "改变判断所需的证据"), "rebuttal": ("Rebuttal", "反驳与回应"),
    "prediction": ("Prediction", "预期痕迹"), "test": ("Test", "检验"),
    "support": ("For", "支持证据"), "against": ("Against", "反证"),
    "target_missing": ("Target missing", "尚未确定主张"),
    "paper_unverified": ("Paper version unverified", "原文版本未核实"),
    "claim_review_missing": ("Claim review missing", "缺少主张复核"),
    "claim_quote_unverified": ("Claim quote unverified", "主张引文未核实"),
    "source_changed": ("Source changed", "来源已变化"),
    "primary_source_missing": ("Primary evidence missing", "缺少一手材料"),
    "review_superseded": ("Changed target or edition", "审计对象或版本已改变"),
    "no_independent_review": ("No independent review", "未完成独立复核"),
    "parallel_review_self_reported": ("Parallel review self-reported", "并行复核仅有自述"),
    "reproduction_missing": ("No reproduction recorded", "缺少复现记录"),
    "reproduction_incomplete": ("Incomplete run record", "复现记录不完整"),
    "hypotheses_missing": ("Missing competing tests", "部分问题未比较竞争假说"),
    "legacy_finding": ("Legacy finding", "旧版发现"),
}


def _label(key: str, zh: bool) -> str:
    return _LABELS.get(key, (key, key))[int(zh)]


def _reference(item: dict) -> str:
    return f"{item['path']} · {item['bytes']} B"


def _trace(s: dict) -> str:
    return f"{s['citation']} · L{s['line']}–{s['end_line']} · “{s['quote']}” · {s['context']} · {_reference(s['artifact'])}"


def audit_lines(audit: dict, viae: dict | None, reproductions: list[dict], zh: bool) -> list[str]:
    lines = []
    if audit.get("provisional"):
        lines.append("草稿 · 尚未结案，未评分。" if zh else "Draft · no verdict or score yet.")
    route = audit.get("route") or {}
    if route.get("decisive_test"):
        lines.append(("关键检验 · " if zh else "Decisive test · ") + route["decisive_test"])
    if route.get("focus"):
        lines.append(("核查重点 · " if zh else "Focus · ") + route["focus"])
    if route.get("visits"):
        lines.append(("实际到访 · " if zh else "Actual visits · ") +
                     " → ".join(v["station"] for v in route["visits"]))
    if audit:
        lines.append("私人报告。脆弱度衡量主张受影响的程度。各机制可并存，概率区间分别计算，无需加总。" if zh else
                     "Private report. Fragility measures impact on the claim. Mechanism probabilities are separate and may overlap.")
    if audit.get("classes"):
        lines.append(" · ".join(f"{_label(k, zh)} × {v}" for k, v in audit["classes"].items()))
    if audit.get("gaps"):
        lines.append(("待核查 · " if zh else "Gaps · ") + " · ".join(_label(g, zh) for g in audit["gaps"]))
    if audit.get("model"):
        lines.append(" · ".join(f"{k}={v}" for k, v in audit["model"].items()))
    version = audit.get("version") or {}
    if version.get("source"):
        lines.append(("文献 · " if zh else "Source · ") + version.get("location", version["source"]))
    if audit.get("file_verification") == "not_performed":
        lines.append("按登记的路径与引文出具，未核验文件后续变化。" if zh else
                     "Based on recorded paths and quotations. Later file changes are not tracked.")
    for c in audit.get("comparisons", []):
        lines.append(f"{c['earlier']} → {c['later']} · " + " / ".join(_reference(m) for m in c.get("manifest") or []))
    for item in audit.get("diagnostics", []):
        lines.append(f"{item['test']} · {item['locator']} · {item['status']}")
        lines.extend(_reference(m) for m in item["manifest"])
    r = audit.get("review")
    if r:
        if r.get("quote"):
            lines.append(f"“{r['quote']}” · L{r['anchor']['line']}–{r['anchor']['end_line']}")
        lines.extend(f"{_label(k, zh)} · {v}" for k, v in r["axes"].items())
        lines.extend(f"{_label(k, zh)} · {r[k]}" for k in ("alternative", "falsifier", "uncertainty"))
        lines.extend(_trace(s) for s in r["sources"])
        lines.append(("复核方式 · " if zh else "Reported review mode · ") + r["review_mode"])
        lines.extend(f"{v['role']} · {v['finding']} · {v['basis']}" for v in r["reviews"])
        lines.append(f"{_label('reconciliation', zh)} · {r['reconciliation']}")
    for rec in reproductions:
        lines.append(f"{rec['what']} · {rec['paper_value']} (SE {rec.get('paper_se')}) → "
                     f"{rec['reproduced_value']} (SE {rec.get('reproduced_se')}) · {rec['verdict']} · {rec.get('note', '')}")
        if rec.get("command"):
            lines.append(f"{rec['command']} · {rec['environment']} · seed={rec['seed']} · "
                         f"tolerance={rec['tolerance']} · script_run_observed={rec['script_run_observed']}")
        lines.extend(_reference(m) for m in rec.get("manifest", []))
    if viae:
        lines.extend(sensitivity_lines(viae.get("summary") or {}, zh))
    return lines


def finding_lines(w: dict, zh: bool) -> list[str]:
    data = w.get("data") or {}
    if "classification" not in data:
        return []
    a = data["inquiry"]
    lines = [f"{_label(data['classification'], zh)} · {_label(a['decision'], zh)}"]
    if data.get("changed"):
        return lines + [("失效证据 · " if zh else "Invalidated evidence · ") + ", ".join(data["changed"])]
    anchor = data.get("anchor") or {}
    if anchor.get("found"):
        page = f"PDF p.{anchor['page']} · " if anchor.get("page") else ""
        lines.append(f"{w.get('location') or anchor.get('section', '')} · {page}L{anchor['line']}–{anchor['end_line']}")
    elif anchor.get("reason"):
        lines.append(anchor["reason"])
    lines.extend(_reference(m) for m in data.get("manifest", []))
    if a.get("act_status"):
        lines.append(_label(a["act_status"], zh))
    for k in ("act", "basis", "attribution", "intent", "rebuttal"):
        if a.get(k):
            lines.append(f"{_label(k, zh)} · {a[k]}")
    for key, trace in a.get("traces", {}).items():
        lines.append(f"{key} · {_trace(trace)}")
    p = a["probability"]
    for k, (low, high) in p["intervals"].items():
        h = a.get("hypotheses", {}).get(k)
        label = f"{_label(k, zh)} · {low:.2%}–{high:.2%}" if k in p["calibrated"] else f"{_label(k, zh)} · [0, 1]"
        if k not in p["calibrated"]:
            label += " · " + _label("limits", zh)
        if h:
            label += f" · {h['strength']}"
        lines.append(label)
        if h:
            lines.extend(f"{_label(f, zh)} · {h[f]}" for f in ("prediction", "test", "support", "against"))
    if p["calibrated"]:
        cal = a["calibration"]
        lines.append(f"{cal['reference_class']} · {cal['evidence']}")
        lines.append(f"Prior {cal['priors']} · Joint LR {cal['joint_lr']}")
        lines.append(f"{cal['prior_source']} · {cal['likelihood_source']}")
    for k in ("limits", "change"):
        if a.get(k):
            lines.append(f"{_label(k, zh)} · {a[k]}")
    return lines


def scope_score(frag: dict, audit: dict) -> dict:
    """Keep the original numeric score, without treating incomplete coverage as survival."""
    if audit.get("provisional"):
        return {}
    limited = {"target_missing", "hypotheses_missing", "parallel_review_self_reported"} if (
        audit.get("protocol") == "adaptive_v1") else set()
    if not frag or not (audit.get("withdrawn") or set(audit.get("gaps", ())) & (limited | {
        "paper_unverified", "claim_review_missing", "claim_quote_unverified", "primary_source_missing",
        "reproduction_missing", "reproduction_incomplete",
    })):
        return frag
    return {**frag, "limited": True, "band_latin": "Fragilitas",
            "band_zh": "证据有限", "band_en": "Limited evidence",
            "blurb_zh": "分数只计已记录的问题，缺少材料不能验证原结论。",
            "blurb_en": "The score covers recorded findings. Missing evidence leaves the claim unverified."}


def priority_lines(audit: dict, zh: bool) -> list[str]:
    if audit.get("withdrawn"):
        return ["需重新核验，原结论已撤回。" if zh else "Assessment withdrawn. Recheck source materials."]
    records = audit.get("priority", [])
    if not records:
        return []
    lines = ["优先复核 · 分数仅覆盖本案登记的问题，审查范围不同的分数不可直接比较。" if zh else
             "Priority review · the score covers recorded findings. Check scope before comparing scores."]
    for item in records:
        label = _label(item.get("act_status") or item["classification"], zh)
        lines.append(" · ".join((label, item["title"], _label(item["decision"], zh))))
        if item.get("act_status") or item["decision"] in ("manipulation", "suspected_manipulation"):
            for key in ("act", "basis", "attribution"):
                if item.get(key):
                    lines.append(f"{_label(key, zh)} · {item[key]}")
    return lines


def screen_lines(screen: dict, zh: bool) -> list[str]:
    """Explain a specific candidate, and distinguish missing coverage from a clear result."""
    n, m, flags = screen["checked"], screen["table_checks"], screen["flags"]
    lines = [("仅本地初筛，需核对原表。未审定因果、行为或意图。" if zh else
              "Local screen only. Verify each candidate in context. Causality and intent unassessed."),
             (f"解析 {n} 项统计记录 · 核验 {m} 项表内关系 · {len(flags)} 处待核" if zh else
              f"{n} statistical records · {m} table checks · {len(flags)} candidates")]
    if not m:
        lines.append("未识别适用的表格布局，须人工核查原表。" if zh else
                     "No supported table layout recognized. Check the original tables manually.")
    for item in flags:
        test = item.get("test")
        if test == "bounded_sd":
            detail = (f"样本标准差刊值 {item['reported_sd']:g}，含均值舍入的理论上限 "
                      f"{item['sd_upper_bound']:.5g}。须核实同一未加权样本与计数边界。" if zh else
                      f"Reported SD {item['reported_sd']:g}, maximum {item['sd_upper_bound']:.5g}. "
                      + item["assumptions"])
        elif test == "cara_ce":
            lo, hi = item["ce_range"]
            detail = (f"等概率金额的确定性等价刊值 {item['reported_ce']:g}，复算 {item['ce']:.2f}，"
                      f"允许参数舍入后为 [{lo:.2f}, {hi:.2f}]。须核实币种、列位和表注。" if zh else
                      f"Reported CE {item['reported_ce']:g}, calculated {item['ce']:.2f}, "
                      f"rounded-parameter range [{lo:.2f}, {hi:.2f}]. " + item["assumptions"])
        elif test == "F_tail" and zh:
            lo, hi = item["p_range"]
            detail = (f"按所列自由度并允许舍入，F 分布右尾概率为 [{lo:.6g}, {hi:.6g}]。"
                      "须核实检验口径和原始输出。")
        else:
            detail = item.get("issue") or item.get("caveat") or str(item)
        where = item.get("where") if test != "cara_ce" else ""
        lines.append(" · ".join(str(x) for x in (test, where, item.get("raw"), detail) if x))
    if screen["version"].get("source"):
        lines.append(("文献 · " if zh else "Source · ") + screen["version"]["source"])
    return lines
