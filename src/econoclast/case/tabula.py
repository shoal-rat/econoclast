"""The Tabula: the hunt written down, as Markdown, JSON and one self-contained HTML page."""

from __future__ import annotations

import base64
import html
import json
from datetime import datetime
from pathlib import Path

from econoclast.case.audit import close_audit
from econoclast.case.models import Wound
from econoclast.case.presentation import (
    audit_lines,
    current_score,
    finding_lines,
    priority_lines,
    ruling_line,
    screen_lines,
)
from econoclast.case.score import compute_fragility, rule
from econoclast.case.store import Case
from econoclast.log import get_logger
from econoclast.world import SEVERITY_LATIN, blade, percent

log = get_logger("tabula")
_SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def tabula_data(case: Case) -> dict:
    meta = case.meta()
    verdict = case.verdict() or {}
    # Use the evaluated closure snapshot even after packing, rather than promoting stale raw events.
    wounds = ([Wound.from_dict(w) for w in verdict["findings"]] if "findings" in verdict else case.wounds())
    wounds.sort(key=lambda w: (_SEV_ORDER.get(w.severity, 5), -w.weight))
    local = bool(meta.get("screen_only") or meta.get("status") == "screened")
    audit = verdict.get("audit", {})
    provisional = not local and not verdict and meta.get("audit_protocol") == "adaptive_v1"
    if provisional:
        audit = {**close_audit(case, wounds), "provisional": True}
    frag = {} if local else verdict.get("fragility") or compute_fragility(wounds)
    adaptive = audit.get("protocol") == "adaptive_v1"
    events = case.events()
    if adaptive and not provisional:
        # The runner may deliver its final recap after the verdict. Keep only that recap
        # and the evidence available at closure, even when exporting the report later.
        end = audit["end_seq"]
        next_target = next((e["seq"] for e in events
                            if e["seq"] > end and e.get("about") in ("paper", "target")), None)
        events = [e for e in events if (e["seq"] <= end and e["kind"] != "final")
                  or (e["kind"] == "final" and e["seq"] > end and (next_target is None or e["seq"] < next_target))]
    speculum = [e for e in events if e.get("kind") == "speculum"]
    viae = next((e for e in reversed(events) if e.get("kind") == "viae" and e.get("status") == "done"), None)
    chart = viae and {k: viae.get(k) for k in ("summary", "preferred", "points")}
    if adaptive and viae and viae.get("plot_written"):
        chart["plot_record"] = next((m for m in viae.get("manifest", []) if m["path"] == "out/spec_curve.png"), None)
    final = next((e.get("text") for e in reversed(events) if e.get("kind") == "final"), "")
    zh = meta.get("lang") == "zh"
    ruling = verdict.get("ruling") or ({} if local else rule(wounds))
    findings = [w.to_dict() for w in wounds]
    for item in findings:
        item["evidence_lines"] = finding_lines(item, zh)
    screen = meta.get("screen") if meta.get("status") == "screened" else None
    if local and not screen:
        audit_text = ["初筛未完成" if zh else "Screen incomplete"]
    elif screen:
        audit_text = screen_lines(screen, zh)
    else:
        audit_text = audit_lines(audit, viae, speculum, zh)
    return {
        "priority": priority_lines(audit, zh), "audit": audit, "audit_lines": audit_text, "screen": screen,
        "id": case.id,
        "title": audit.get("title") or meta.get("title") or meta.get("paper_input"),
        "paper_input": meta.get("paper_input"),
        "lang": meta.get("lang", "en"),
        "backend": "local" if local else meta.get("backend_used") or meta.get("backend"),
        "target": audit["target"] if adaptive and not provisional else case.target(),
        "fragility": current_score(frag), "ruling": ruling, "ruling_line": ruling_line(ruling, zh),
        "verdict": verdict,
        "wounds": findings,
        "parries": ([e["parry"] for e in events if e["kind"] == "parry"] if adaptive
                    else [p.to_dict() for p in case.parries()]),
        "speculum": [{k: v for k, v in e.items() if k not in ("kind", "ts", "seq")} for e in speculum],
        "viae": chart,
        "final": final,
        "field": _field(case),
        "evidence": list({e["source"]: {k: e.get(k) for k in ("file", "source", "rows", "findings")}
                          for e in events if e.get("about") == "evidence"}.values()),
    }


def _field(case: Case) -> dict | None:
    try:
        return json.loads(case.path("notes", "field.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write_tabula(case: Case) -> dict[str, str]:
    data = tabula_data(case)
    case.path("tabula.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    case.path("tabula.md").write_text(render_markdown(data), encoding="utf-8")
    case.path("tabula.html").write_text(render_html(data, case.root), encoding="utf-8")
    files = {"html": "tabula.html", "markdown": "tabula.md", "json": "tabula.json"}
    try:
        from econoclast.case.report_pdf import write_pdf

        write_pdf(data, case.events(), case.path("tabula.pdf"), case.root)
        files["pdf"] = "tabula.pdf"
    except Exception as exc:  # noqa: BLE001 - a typesetting problem must never cost the traveller the verdict
        log.warning("The PDF report could not be written: %s", exc)
    return files


# ------------------------------------------------------------------ markdown
_FOOT_ZH = "每道伤口都附着引文、脚本或数据，照着就能重做一遍。"
_FOOT_EN = "Every wound carries its quote, script or data. Follow it and you can redo the check yourself."


_NOTE = ("A note for PubPeer or the editor", "可以发到 PubPeer 或寄给编辑的短评")


def _marked(x: dict, zh: bool, tick: str = "") -> str:
    name = f"{tick}{x['file']}{tick}"
    return f"证据已经标在原始数据的副本里（{x['rows']} 行）：{name}" if zh else \
        f"The evidence is marked in a copy of the data ({x['rows']} rows): {name}"


def _plain(value: str) -> str:
    return html.escape(value).replace("[", "&#91;").replace("\n", " ")


def render_markdown(d: dict) -> str:
    zh = d.get("lang") == "zh"
    f = d["fragility"]
    v = d.get("verdict") or {}
    band = f.get("band_zh") if zh else f.get("band_en")
    lines = [f"# {d['title']}", ""]
    if f:
        lines.append(f"**{f.get('band_latin', '')} · {band}** · fragility {f['score']}/100")
    lines.append("")
    if d.get("ruling_line"):
        lines += ["## " + _plain(d["ruling_line"]), ""]
        if d["ruling"].get("case"):
            lines += [_plain(d["ruling"]["case"]), ""]
        if d["ruling"].get("odds"):
            lines += ["| " + ("可能的情形" if zh else "What may have happened") + " | " + ("概率" if zh else "Probability") + " |",
                      "|---|---:|", *(f"| {o['zh'] if zh else o['en']} | {percent(o['p'])} |" for o in d["ruling"]["odds"]), "",
                      *(f"- **{o['zh'] if zh else o['en']}**: {_plain(o['why'])}" for o in d["ruling"]["odds"] if o.get("why")), ""]
    for item in d.get("priority", []):
        lines += ["> **" + _plain(item) + "**", ""]
    if v.get("headline"):
        lines += [f"> {v['headline']}", ""]
    if v.get("assessment"):
        lines += [v["assessment"], ""]
    tgt = d.get("target") or {}
    if tgt.get("claim"):
        lines += ["## " + ("诏书（被检验的结论）" if zh else "The decree under test"), "", tgt["claim"], ""]
    if d.get("audit_lines"):
        lines += ["## " + ("证据与复核" if zh else "Evidence and review"), ""]
        lines.extend("- " + _plain(x) for x in d["audit_lines"])
        lines.append("")
    fld = d.get("field") or {}
    if fld.get("real_mechanism") or fld.get("setting"):
        lines += ["## " + ("真实世界" if zh else "The real world"), ""]
        for key in ("setting", "claimed_mechanism", "real_mechanism", "institutions", "magnitudes", "theory"):
            if fld.get(key):
                lines += [fld[key], ""]
        if fld.get("sources"):
            lines += [f"- {x}" for x in fld["sources"]] + [""]
    if not f:
        return "\n".join(lines) + "\n"
    lines += ["## " + ("伤口" if zh else "Wounds"), ""]
    if not d["wounds"]:
        lines.append("_None._")
    for w in d["wounds"]:
        b = blade(w["blade"])
        bl = f"{b.latin}" if b else w["blade"]
        mark = "" if w.get("verified") is not False else " (evidence unverified)"
        lines.append(f"### [{w['severity']}] {w['title']}")
        lines.append(f"*{bl} · {SEVERITY_LATIN.get(w['severity'], '')} · confidence "
                     f"{percent(w['effective_confidence'])}{mark}*")
        lines.append("")
        if w.get("quote"):
            lines += [f"> {w['quote']}", ""]
        if w.get("detail"):
            lines += [w["detail"], ""]
        if w.get("evidence_lines"):
            lines.extend("- " + _plain(x) for x in w["evidence_lines"])
            lines.append("")
        if w.get("artifacts"):
            lines += ["Artifacts: " + ", ".join(f"`{a}`" for a in w["artifacts"]), ""]
        if w.get("remedy"):
            lines += [f"**{'补救' if zh else 'Remedy'}:** {w['remedy']}", ""]
    for x in d.get("evidence") or []:
        lines += [_marked(x, zh, "`"), ""]
    if d["parries"]:
        lines += ["## " + ("挡下的刀" if zh else "Parried"), ""]
        for p in d["parries"]:
            b = blade(p["blade"])
            lines.append(f"- **{b.latin if b else p['blade']}**: {p['note']}")
        lines.append("")
    if v.get("change_my_mind"):
        lines += ["## " + ("什么能改变裁决" if zh else "What would change the verdict"), "", v["change_my_mind"], ""]
    if v.get("survived"):
        lines += ["## " + ("站得住的部分" if zh else "What survived"), ""] + [f"- {s}" for s in v["survived"]] + [""]
    if v.get("public_comment"):
        lines += ["## " + _NOTE[zh], "", *("> " + x for x in v["public_comment"].splitlines()), ""]
    lines += ["---", "_" + (_FOOT_ZH if zh else _FOOT_EN) + "_"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------- html
_CSS = """
:root{--gold:#c9a23a;--gold2:#e8cf7a;--lapis:#1f3a7a;--night:#0e1b3d;--porph:#5b1f4a;--red:#9e2a2b;
--marble:#efe8d8;--ink:#2a2018;--grout:#3a3128;--green:#2e7d4f}
*{box-sizing:border-box}body{overflow-wrap:anywhere;margin:0;background:var(--night);color:var(--ink);
font:17px/1.6 "Cormorant Garamond","Noto Serif SC",Georgia,serif}
.wall{max-width:900px;margin:32px auto;padding:14px;background:
repeating-linear-gradient(90deg,var(--gold) 0 9px,var(--grout) 9px 10px),var(--gold);
background-size:10px 10px}
.tab{background:var(--marble);padding:40px 46px;border:3px solid var(--grout)}
h1{font:600 30px/1.2 Cinzel,"Noto Serif SC",serif;letter-spacing:.04em;margin:0 0 6px;color:var(--night)}
h2{font:600 18px Cinzel,"Noto Serif SC",serif;letter-spacing:.12em;text-transform:uppercase;color:var(--porph);
border-bottom:2px solid var(--gold);padding-bottom:4px;margin-top:38px}
.band{display:flex;gap:22px;align-items:center;margin:18px 0;padding:18px;background:var(--night);color:var(--gold2)}
.score{font:700 54px Cinzel,serif}.latin{font:600 22px Cinzel,serif;letter-spacing:.08em}
.head{font-size:21px;font-style:italic;margin:14px 0}
.w{margin:18px 0;padding:16px 18px;background:#fff8ec;border-left:8px solid var(--red)}
.w.medium{border-color:#c8742a}.w.low{border-color:var(--lapis)}.w.info{border-color:#8a8178}
.w h3{margin:0 0 4px;font:600 19px "Cormorant Garamond","Noto Serif SC",serif}
.meta{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#7a6a58}
blockquote{margin:10px 0;padding:8px 14px;background:var(--marble);border-left:3px solid var(--gold);font-style:italic}
.ruling{margin:18px 0;padding:14px 18px;border:3px double var(--red);color:var(--red)}
.ruling b{font:600 22px Cinzel,"Noto Serif SC",serif;letter-spacing:.04em}.ruling p{margin:6px 0 0;color:var(--ink)}
.odds{display:grid;grid-template-columns:minmax(9em,38%) 1fr 3.2em;gap:3px 10px;align-items:center;margin-top:11px;
color:var(--ink);font-size:16px}.odds i{height:9px;background:#e2d8c2}.odds u{display:block;height:100%;background:var(--red)}
.odds.error u{background:var(--lapis)}.odds em{grid-column:1/-1;font-style:normal;font-size:15px;color:#5d5042}
.odds b{font:600 15px Cinzel,serif;text-align:right;letter-spacing:0}
.ruling.suspicious{border-color:#c8742a;color:#a85a1c}.ruling.clean{border-color:var(--green);color:var(--green)}
.unv{color:var(--red);font-size:13px}.rem{color:var(--green)}
.p{margin:8px 0}.p b{font-family:Cinzel,serif;color:var(--green)}
img{max-width:100%;border:3px solid var(--grout)}code{font-size:14px}
.foot{margin-top:40px;font-size:14px;color:#7a6a58;font-style:italic}
"""


def render_html(d: dict, root: Path | None = None) -> str:
    zh = d.get("lang") == "zh"
    e = html.escape
    f = d["fragility"]
    v = d.get("verdict") or {}
    parts = [f"<h1>{e(str(d['title']))}</h1>",
             f"<div class=meta>Econoclast · {datetime.now():%Y-%m-%d} · {e(str(d.get('backend') or ''))}</div>",
             ]
    if f:
        parts.append("<div class=band>"
             f"<div class=score>{f['score']:.0f}</div>"
             f"<div><div class=latin>{e(f.get('band_latin', ''))}</div>"
             f"<div>{e(f.get('band_zh') if zh else f.get('band_en', ''))} · "
             f"{e(f.get('blurb_zh') if zh else f.get('blurb_en', ''))}</div></div></div>")
    if d.get("ruling_line"):
        parts.append(f"<div class='ruling {e(d['ruling']['call'])}'><b>{e(d['ruling_line'])}</b>"
                     + (f"<p>{e(d['ruling']['case'])}</p>" if d["ruling"].get("case") else "")
                     + "".join(f"<div class='odds {e(o['kind'])}'><span>{e(o['zh'] if zh else o['en'])}</span><i><u style='width:"
                               f"{o['p']:.0%}'></u></i><b>{percent(o['p'])}</b>"
                               + (f"<em>{e(o['why'])}</em>" if o.get("why") else "") + "</div>" for o in d["ruling"].get("odds", []))
                     + "</div>")
    if d.get("priority"):
        parts.append("<aside class=w>" + "<br>".join(e(s) for s in d["priority"]) + "</aside>")
    if v.get("headline"):
        parts.append(f"<p class=head>{e(v['headline'])}</p>")
    if v.get("assessment"):
        parts.append(f"<p>{e(v['assessment'])}</p>")
    tgt = d.get("target") or {}
    if tgt.get("claim"):
        parts.append(f"<h2>{'诏书' if zh else 'The decree'}</h2><p>{e(tgt['claim'])}</p>")
    if d.get("audit_lines"):
        parts.append(f"<h2>{'证据与复核' if zh else 'Evidence and review'}</h2>")
        parts.append("<ul>" + "".join(f"<li>{e(x)}</li>" for x in d["audit_lines"]) + "</ul>")
    fld = d.get("field") or {}
    if fld.get("real_mechanism") or fld.get("setting"):
        parts.append(f"<h2>{'真实世界' if zh else 'The real world'}</h2>")
        for key in ("setting", "claimed_mechanism", "real_mechanism", "institutions", "magnitudes", "theory"):
            if fld.get(key):
                parts.append(f"<p>{e(fld[key])}</p>")
        if fld.get("sources"):
            parts.append("<ul>" + "".join(f"<li>{e(x)}</li>" for x in fld["sources"]) + "</ul>")
    if f:
        parts.append(f"<h2>{'伤口' if zh else 'Wounds'} ({len(d['wounds'])})</h2>")
    for w in d["wounds"]:
        b = blade(w["blade"])
        bl = f"{b.latin} · {b.zh if zh else b.en}" if b else w["blade"]
        unv = (f" <span class=unv>{'证据未核实' if zh else 'evidence unverified'}</span>"
               if w.get("verified") is False else "")
        parts.append(f"<div class='w {e(w['severity'])}'><h3>{e(w['title'])}</h3>"
                     f"<div class=meta>{e(bl)} · {e(SEVERITY_LATIN.get(w['severity'], ''))} · "
                     f"{percent(w['effective_confidence'])}{unv}</div>")
        if w.get("quote"):
            parts.append(f"<blockquote>{e(w['quote'])}</blockquote>")
        if w.get("detail"):
            parts.append(f"<p>{e(w['detail'])}</p>")
        if w.get("evidence_lines"):
            first, *rest = w["evidence_lines"]
            parts.append(f"<p><strong>{e(first)}</strong></p><ul>" + "".join(f"<li>{e(x)}</li>" for x in rest) + "</ul>")
        if w.get("artifacts"):
            parts.append("<p>" + ", ".join(f"<code>{e(a)}</code>" for a in w["artifacts"]) + "</p>")
        if w.get("remedy"):
            parts.append(f"<p class=rem><b>{'补救' if zh else 'Remedy'}:</b> {e(w['remedy'])}</p>")
        parts.append("</div>")
    for x in d.get("evidence") or []:
        parts.append(f"<p>{e(_marked(x, zh))}</p>")
    if d["parries"]:
        parts.append(f"<h2>{'挡下的刀' if zh else 'Parried'}</h2>")
        for p in d["parries"]:
            b = blade(p["blade"])
            parts.append(f"<div class=p><b>{e(b.latin if b else p['blade'])}</b> {e(p['note'])}</div>")
    png = root / "out" / "spec_curve.png" if root else None
    record = (d.get("viae") or {}).get("plot_record")
    if png and png.is_file() and (record or d.get("audit", {}).get("protocol") != "adaptive_v1"):
        b64 = base64.b64encode(png.read_bytes()).decode()
        parts.append(f"<h2>Mille Viae</h2><img alt='specification curve' src='data:image/png;base64,{b64}'>")
    if v.get("change_my_mind"):
        parts.append(f"<h2>{'什么能改变裁决' if zh else 'What would change the verdict'}</h2>"
                     f"<p>{e(v['change_my_mind'])}</p>")
    if v.get("survived"):
        parts.append(f"<h2>{'站得住的部分' if zh else 'What survived'}</h2><ul>"
                     + "".join(f"<li>{e(s)}</li>" for s in v["survived"]) + "</ul>")
    if v.get("public_comment"):
        parts.append(f"<h2>{_NOTE[zh]}</h2><blockquote style='white-space:pre-line'>{e(v['public_comment'])}</blockquote>")
    parts.append("<p class=foot>" + (_FOOT_ZH if zh else _FOOT_EN) + "</p>")
    return ("<!doctype html><html><head><meta charset=utf-8><meta name=viewport "
            "content='width=device-width,initial-scale=1'><title>Tabula · " + e(str(d["title"]))[:80]
            + "</title><style>" + _CSS + "</style></head><body><div class=wall><div class=tab>"
            + "".join(parts) + "</div></div></body></html>")
