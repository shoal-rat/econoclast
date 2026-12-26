"""One bilingual set of evidence labels for the HTML, Markdown and desktop views."""

from __future__ import annotations

from econoclast.case.audit import sensitivity_lines
from econoclast.world import FRAUD_KINDS, band_for

_LABELS = {
    "confirmed_error": ("Confirmed error or act", "已证实错误或行为"),
    "credible_concern": ("Credible concern", "可信疑点"),
    "reasonable_dispute": ("Reasonable dispute", "合理争议"),
    "insufficient_evidence": ("Open question", "待查"),
    "error": ("Random or inadvertent error", "随机误差或无意错误"),
    "selection": ("Method choice or selective reporting", "方法选择或选择性报告"),
    "manipulation": ("Deliberate manipulation", "刻意造假"),
    "suspected_manipulation": ("Suspected manipulation", "疑似刻意造假"),
    "suspected": ("Suspected manipulation", "疑似刻意造假"),
    "alteration": ("Alteration", "篡改"),
    "fabrication": ("Fabrication", "伪造"),
    "copying": ("Copied from others", "抄袭挪用"),
    "omission": ("Suppressed result", "隐瞒结果"),
    "basis": ("Evidence", "判断依据"),
    "direction": ("Direction", "效应方向"), "magnitude": ("Magnitude", "实际量级"),
    "identification": ("Identification", "识别可信度"), "policy_scope": ("Policy scope", "政策外推"),
    "context": ("Source context", "史料与语境"), "interpretation": ("Interpretation", "阐释"),
    "counterexample": ("Counterexample", "反例"), "scope": ("Scope", "适用范围"),
    "alternative": ("Rival account", "竞争解释"), "falsifier": ("Discriminating test", "可证伪判据"),
    "uncertainty": ("Uncertainty", "不确定性"), "reconciliation": ("Reconciliation", "复核分歧与裁定"),
    "intent": ("Why it was deliberate", "为何是故意"), "attribution": ("Who", "责任归属"),
    "act": ("What was done", "做了什么"), "limits": ("Still open", "尚未查清"),
    "change": ("What would change the assessment", "改变判断所需的证据"), "rebuttal": ("Innocent explanation, tested", "无辜解释及其检验"),
    "prediction": ("Prediction", "预期痕迹"), "test": ("Test", "检验"),
    "support": ("For", "支持证据"), "against": ("Against", "反证"),
    "target_missing": ("No claim marked", "尚未确定主张"),
    "reproduction_missing": ("Result not rerun", "尚未复算结果"),
}


def _label(key: str, zh: bool) -> str:
    return _LABELS.get(key, (key, key))[int(zh)]


def _reference(item: dict) -> str:
    return f"{item['path']} · {item['bytes']} B"


def _trace(s: dict, zh: bool) -> str:
    where = f"L{s['line']}–{s['end_line']}" if s.get("line") else "原文未定位" if zh else "passage not located"
    parts = (s.get("citation"), where, f"“{s['quote']}”" if s.get("quote") else "", s.get("context"),
             _reference(s["artifact"]) if s["artifact"].get("path") else "")
    return " · ".join(x for x in parts if x)


def audit_lines(audit: dict, viae: dict | None, reproductions: list[dict], zh: bool) -> list[str]:
    lines = []
    if audit.get("provisional"):
        lines.append("临时报告 · 尚未宣判，以下是已经查到的。" if zh else "Provisional · no verdict yet. This is what was found so far.")
    route = audit.get("route") or {}
    if route.get("decisive_test"):
        lines.append(("关键检验 · " if zh else "Decisive test · ") + route["decisive_test"])
    if route.get("focus"):
        lines.append(("核查重点 · " if zh else "Focus · ") + route["focus"])
    if route.get("visits"):
        lines.append(("实际到访 · " if zh else "Actual visits · ") +
                     " → ".join(v["station"] for v in route["visits"]))
    if audit.get("gaps"):
        lines.append(("还没做 · " if zh else "Not done yet · ") + " · ".join(_label(g, zh) for g in audit["gaps"]))
    if audit.get("model"):
        lines.append(" · ".join(f"{k}={v}" for k, v in audit["model"].items()))
    version = audit.get("version") or {}
    if version.get("source"):
        lines.append(("文献 · " if zh else "Source · ") + version.get("location", version["source"]))
    for c in audit.get("comparisons", []):
        lines.append(f"{c['earlier']} → {c['later']} · " + " / ".join(_reference(m) for m in c.get("manifest") or []))
    for item in audit.get("diagnostics", []):
        lines.append(f"{item['test']} · {item['locator']} · {item['status']}")
        lines.extend(_reference(m) for m in item["manifest"])
    r = audit.get("review")
    if r:
        if r.get("quote") and (r.get("anchor") or {}).get("line"):
            lines.append(f"“{r['quote']}” · L{r['anchor']['line']}–{r['anchor']['end_line']}")
        lines.extend(f"{_label(k, zh)} · {v}" for k, v in r["axes"].items())
        lines.extend(f"{_label(k, zh)} · {r[k]}" for k in ("alternative", "falsifier", "uncertainty") if r.get(k))
        lines.extend(_trace(s, zh) for s in r["sources"])
        lines.extend(" · ".join(x for x in (v["role"], v["finding"], v["basis"]) if x) for v in r["reviews"])
        if r.get("reconciliation"):
            lines.append(f"{_label('reconciliation', zh)} · {r['reconciliation']}")
    for rec in reproductions:
        lines.append(f"{rec['what']} · {rec['paper_value']} (SE {rec.get('paper_se')}) → "
                     f"{rec['reproduced_value']} (SE {rec.get('reproduced_se')}) · {rec['verdict']} · {rec.get('note', '')}")
        if rec.get("command"):
            lines.append(f"{rec['command']} · {rec['environment']} · seed={rec['seed']} · tolerance={rec['tolerance']}")
        lines.extend(_reference(m) for m in rec.get("manifest", []))
    if viae:
        lines.extend(sensitivity_lines(viae.get("summary") or {}, zh))
    return lines


def finding_lines(w: dict, zh: bool) -> list[str]:
    """What a wound rests on: the act it names first, then the evidence, the tests and the odds."""
    data = w.get("data") or {}
    a = data.get("inquiry") or {}
    act, decision = a.get("act_status"), a.get("decision", "")
    head = [act] if act else []
    if decision in ("error", "selection", "manipulation", "suspected_manipulation"):
        head.append(decision)
    if data.get("classification"):
        head.append(data["classification"])
    lines = [" · ".join(_label(k, zh) for k in head)] if head else []
    anchor = data.get("anchor") or {}
    if anchor.get("found"):
        page = f"PDF p.{anchor['page']} · " if anchor.get("page") else ""
        lines.append(f"{w.get('location') or anchor.get('section', '')} · {page}L{anchor['line']}–{anchor['end_line']}")
    lines.extend(_reference(m) for m in data.get("manifest", []))
    for k in ("act", "attribution", "intent", "basis", "rebuttal"):
        if a.get(k):
            lines.append(f"{_label(k, zh)} · {a[k]}")
    lines.extend(_trace(trace, zh) for trace in a.get("traces", {}).values())
    if a.get("odds"):
        lines.append(odds_line(a["odds"], zh))
    p = a.get("probability") or {"calibrated": [], "intervals": {}}
    for k in ("error", "selection", "manipulation"):
        h = a.get("hypotheses", {}).get(k) or {}
        odds = "{:.2%}–{:.2%}".format(*p["intervals"][k]) if k in p["calibrated"] else ""
        if odds or any(h.values()):
            lines.append(" · ".join(x for x in (_label(k, zh), odds, h.get("strength")) if x))
        lines.extend(f"{_label(f, zh)} · {h[f]}" for f in ("prediction", "test", "support", "against") if h.get(f))
    cal = a.get("calibration") if p["calibrated"] else None
    if cal:
        lines.append(" · ".join(str(x) for x in (cal.get("reference_class"), cal.get("evidence"), f"Prior {cal['priors']}",
                                                 f"Joint LR {cal['joint_lr']}", cal.get("prior_source"),
                                                 cal.get("likelihood_source")) if x))
    for k in ("limits", "change"):
        if a.get(k):
            lines.append(f"{_label(k, zh)} · {a[k]}")
    return lines


def odds_line(odds: dict, zh: bool) -> str:
    """各类概率 · 篡改数据 70% · 无意错误 10%"""
    kinds = sorted((k for k in FRAUD_KINDS if k.key in odds), key=lambda k: -odds[k.key])
    return " · ".join(["各类概率" if zh else "Probabilities", *(f"{k.zh if zh else k.en} {odds[k.key]:.0%}" for k in kinds)])


def ruling_line(ruling: dict, zh: bool) -> str:
    """造假判定 · 造假 · 把握 85%"""
    if not ruling:
        return ""
    parts = ["造假判定" if zh else "Fraud ruling", ruling["zh"] if zh else ruling["en"]]
    if ruling.get("confidence") is not None:
        parts.append(f"{'把握' if zh else 'confidence'} {ruling['confidence']:.0%}")
    return " · ".join(parts)


def current_score(frag: dict) -> dict:
    """Reports written while a missing check could blank the band get their band back."""
    if not frag.get("limited"):
        return frag
    b = band_for(frag["score"])
    return {k: v for k, v in frag.items() if k != "limited"} | {
        "band": b.key, "band_latin": b.latin, "band_en": b.en, "band_zh": b.zh,
        "blurb_en": b.blurb_en, "blurb_zh": b.blurb_zh, "pose": b.pose}


def priority_lines(audit: dict, zh: bool) -> list[str]:
    lines = []
    for item in audit.get("priority", []):
        kind = item.get("act_status") or (item.get("decision") if item.get("decision") in
                                          ("manipulation", "suspected_manipulation") else "")
        label = _label(kind, zh) if kind else {"critical": "致命" if zh else "Critical",
                                               "high": "严重" if zh else "High"}.get(item["severity"], "")
        lines.append(" · ".join(x for x in (label, item["title"]) if x))
        if kind:
            lines.extend(f"{_label(k, zh)} · {item[k]}" for k in ("act", "attribution", "basis") if item.get(k))
    return lines


def screen_lines(screen: dict, zh: bool) -> list[str]:
    """Explain a specific candidate, and distinguish missing coverage from a clear result."""
    n, m, flags = screen["checked"], screen["table_checks"], screen["flags"]
    lines = [("本地初筛，只看印出来的数字。要追到底，请放出刺客。" if zh else
              "Local screen of the printed numbers. Unleash the Sicarius to chase these down."),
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
