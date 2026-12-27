"""The family tree as a picture, and the page that holds it with the list of papers."""

from __future__ import annotations

import html
import unicodedata
from collections import Counter
from typing import Any

INK, SOFT, LINE, LAPIS, GOLD, PORPHYRY = "#14254b", "#6b6250", "#cbbd98", "#1f4e8c", "#b98a2b", "#6d2436"

WORDS = {
    "en": {"papers": "papers", "advisor": "Advisors", "student": "Students", "coauthor": "Writes most with", "saved": "downloaded",
           "ok": "downloaded", "doubtful": "check: may be another paper", "blocked": "no open copy found", "network": "connection lost",
           "pending": "waiting", "title": "Paper", "year": "Year", "who": "Authors", "state": "State", "people": "people", "tree": "Family tree",
           "retracted": "RETRACTED", "data": "data", "teacher": "advisor", "together": "papers together", "empty": "Nobody on the tree yet.",
           "unit": "No department named", "note": "Papers marked “no open copy found” are usually behind a paywall. "
           "Open the DOI with your library's access and put the PDF into the papers folder."},
    "zh": {"papers": "篇论文", "advisor": "导师", "student": "学生", "coauthor": "合作最多", "saved": "已下载",
           "ok": "已下载", "doubtful": "待核对，可能不是这一篇", "blocked": "没找到公开版本", "network": "网络中断",
           "pending": "等待下载", "title": "论文", "year": "年份", "who": "作者", "state": "状态", "people": "人", "tree": "谱系图",
           "retracted": "已撤稿", "data": "数据", "teacher": "导师", "together": "篇合著", "empty": "谱系图上还没有人。",
           "unit": "未注明院系", "note": "标着“没找到公开版本”的，多半在付费墙后面。可以用学校图书馆的权限打开 DOI，"
           "把 PDF 放进 papers 文件夹。"},
}


def _width(text: str) -> float:
    return sum(1.0 if unicodedata.east_asian_width(c) in "WF" else 0.55 for c in text)


def _cut(text: str, room: float) -> str:
    out, used = "", 0.0
    for c in text:
        used += _width(c)
        if used > room - 1:
            return out.rstrip() + "…"
        out += c
    return out


def _text(x: float, y: float, s: str, *, size: int = 14, fill: str = INK, anchor: str = "start", bold: bool = False,
          room: float = 0) -> str:
    shown = _cut(s, room / size) if room else s
    tip = f"<title>{html.escape(s)}</title>" if shown != s else ""
    weight = ' font-weight="700"' if bold else ""
    return (f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"'
            f'{weight}>{html.escape(shown)}{tip}</text>')


def _branch(x1: float, y1: float, x2: float, y2: float, color: str = LINE, width: float = 1.5) -> str:
    mid = (x1 + x2) / 2
    return (f'<path d="M{x1:.0f} {y1:.0f}C{mid:.0f} {y1:.0f} {mid:.0f} {y2:.0f} {x2:.0f} {y2:.0f}" fill="none" '
            f'stroke="{color}" stroke-width="{width}"/>')


def _tally(d: dict[str, Any]) -> dict[str, tuple[int, int]]:
    """Papers and downloaded papers per person."""
    n: Counter[str] = Counter()
    got: Counter[str] = Counter()
    for p in d["papers"]:
        for who in p["by"]:
            n[who] += 1
            got[who] += bool(p.get("file"))
    return {k: (n[k], got[k]) for k in n}


def _svg(w: int, h: float, parts: list[str], label: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h:.0f}" role="img" aria-label="{html.escape(label)}" '
            f'font-family="Georgia, \'Songti SC\', \'Noto Serif CJK SC\', serif">' + "".join(parts) + "</svg>")


def tree(meta: dict[str, Any], d: dict[str, Any]) -> str:
    """One scholar: teachers on the left, students on the right, companions below. An institution: its departments and
    their people, with an arc from each teacher to the student who works there too."""
    t = WORDS["zh" if meta.get("lang") == "zh" else "en"]
    core = [p for p in d["people"] if p.get("collect")]
    if not core:
        return ""
    return _one(meta, d, core[0], t) if len(core) == 1 else _many(meta, d, core, t)


def _one(meta: dict[str, Any], d: dict[str, Any], me: dict[str, Any], t: dict[str, str]) -> str:
    names = {p["id"]: p for p in d["people"]}
    up = [names[x["from"]] for x in d["links"] if x["to"] == me["id"] and x["kind"] == "advisor"]
    down = [names[x["to"]] for x in d["links"] if x["from"] == me["id"] and x["kind"] == "advisor"]
    row, top, w = 25, 62, 960
    tall = max(len(up), len(down), 3) * row
    mid = top + tall / 2
    n, got = _tally(d).get(me["id"], (0, 0))
    out = []
    for x, anchor, people, key in ((250, "end", up, "advisor"), (710, "start", down, "student")):
        out.append(_text(x, 30, f"{t[key]} · {len(people)}", size=14, fill=SOFT, anchor=anchor))
        start = mid - (len(people) - 1) * row / 2
        for i, p in enumerate(people):
            y = start + i * row
            out.append(_branch(x + 8, y, 392, mid) if key == "advisor" else _branch(568, mid, x - 8, y))
            out.append(_text(x, y + 5, p["name"], anchor=anchor, room=235))
    out.append(f'<rect x="392" y="{mid - 34:.0f}" width="176" height="68" rx="5" fill="#fbf4e2" stroke="{GOLD}" stroke-width="2"/>')
    out.append(_text(480, mid - 5, me["name"], size=17, anchor="middle", bold=True, room=166))
    out.append(_text(480, mid + 17, f"{got}/{n} {t['papers']}", size=13, fill=SOFT, anchor="middle"))
    y = top + tall + 48
    friends = Counter(a for p in d["papers"] if me["id"] in p["by"] for a in set(p["authors"]) if not _is(me, a)).most_common(8)
    if friends:
        out.append(_text(250, y, t["coauthor"], size=14, fill=SOFT, anchor="end"))
        most = friends[0][1]
        for i, (name, k) in enumerate(friends):
            yy = y + i * row
            out.append(f'<rect x="264" y="{yy - 11:.0f}" width="{max(4, 260 * k / most):.0f}" height="13" rx="3" fill="{LAPIS}"/>')
            out.append(_text(264 + max(4, 260 * k / most) + 10, yy, f"{k}  {name}", room=360))
        y += len(friends) * row
    return _svg(w, y + 10, out, f"{t['tree']}: {me['name']}")


def _is(me: dict[str, Any], author: str) -> bool:
    from econoclast.stemma import same_person

    return any(same_person(n, author) for n in (me["name"], *me.get("aliases", [])))


def _many(meta: dict[str, Any], d: dict[str, Any], core: list[dict[str, Any]], t: dict[str, str]) -> str:
    tally = _tally(d)
    units: dict[str, list[dict[str, Any]]] = {}
    for p in core:
        units.setdefault(p.get("unit") or "", []).append(p)
    names = {p["id"]: p for p in d["people"]}
    most = max([tally.get(p["id"], (0, 0))[0] for p in core] + [1])
    row, y, w = 24, 34, 960
    out, at, hubs, ends = [], {}, [], []
    for unit, people in units.items():
        first = y
        for p in sorted(people, key=lambda p: -tally.get(p["id"], (0, 0))[0]):
            n, got = tally.get(p["id"], (0, 0))
            at[p["id"]] = y
            out.append(_text(452, y + 5, p["name"], room=210))
            full = 170 * n / most
            out.append(f'<rect x="672" y="{y - 6}" width="{max(2, full):.0f}" height="12" rx="3" fill="#dccfa9"/>')
            if got:
                out.append(f'<rect x="672" y="{y - 6}" width="{max(3, 170 * got / most):.0f}" height="12" rx="3" fill="{LAPIS}"/>')
            out.append(_text(672 + max(2, full) + 7, y + 5, f"{got}/{n}", size=12, fill=SOFT))
            y += row
        hub = (first + y - row) / 2
        hubs.append(hub)
        out += [_branch(424, hub, 446, at[p["id"]]) for p in people]
        label = f"{unit or t['unit']} · {len(people)}"
        ends.append(410 - min(_width(label) * 14, 225))
        if len(units) > 1:
            out.append(_text(418, hub + 5, label, anchor="end", fill=PORPHYRY, room=225))
        y += 12
    root = (hubs[0] + hubs[-1]) / 2
    out += [_branch(176, root, end, h) for h, end in zip(hubs, ends, strict=True)] if len(units) > 1 else [_branch(176, root, 424, hubs[0])]
    lines = _wrap(meta.get("institution") or meta.get("name") or "", 11)
    out += [_text(168, root + 5 + (i - (len(lines) - 1) / 2) * 21, s, size=17, bold=True, anchor="end") for i, s in enumerate(lines)]
    for x in d["links"]:
        a, b = at.get(x["from"]), at.get(x["to"])
        if x["kind"] == "advisor" and a is not None and b is not None:
            bend = min(20 + abs(a - b) * 0.25, 52)
            tip = f"{names[x['from']]['name']} → {names[x['to']]['name']} ({t['teacher']})"
            out.append(f'<path d="M892 {a}C{892 + bend:.0f} {a} {892 + bend:.0f} {b} 892 {b}" fill="none" stroke="{PORPHYRY}" '
                       f'stroke-width="1.6"><title>{html.escape(tip)}</title></path><circle cx="892" cy="{b}" r="3.2" fill="{PORPHYRY}"/>')
    return _svg(w, y + 6, out, f"{t['tree']}: {meta.get('institution')}")


def _wrap(text: str, room: float) -> list[str]:
    words = text.split() if " " in text else [text[i:i + int(room)] for i in range(0, len(text), int(room))]
    lines = [""]
    for word in words:
        if lines[-1] and _width(lines[-1] + " " + word) > room * 0.82:
            lines.append("")
        lines[-1] = (lines[-1] + " " + word).strip()
    return lines[:5]


def page(meta: dict[str, Any], d: dict[str, Any]) -> str:
    zh = meta.get("lang") == "zh"
    t, e = WORDS["zh" if zh else "en"], html.escape
    names = {p["id"]: p["name"] for p in d["people"]}
    title = " · ".join(x for x in (meta.get("name"), meta.get("institution")) if x)
    saved = sum(bool(p.get("file")) for p in d["papers"])
    rows = []
    for p in sorted(d["papers"], key=lambda p: (-(p.get("year") or 0), p["title"])):
        name = e(p["title"])
        if p.get("file"):
            from urllib.parse import quote

            name = f'<a href="papers/{quote(p["file"])}">{name}</a>'
        if p.get("retracted"):
            name += f' <b class="bad">{t["retracted"]}</b>'
        extra = [f'<a href="https://doi.org/{e(x)}">{e(x)}</a>' for x in p.get("dois", [])[:1]]
        extra += [f'<a href="{e(x)}">{t["data"]}</a>' for x in p.get("data", [])[:1] if x.startswith("https://")]
        who = ", ".join(p["authors"][:6]) + (" …" if len(p["authors"]) > 6 else "") or ", ".join(names.get(x, "") for x in p["by"])
        rows.append(f'<tr><td>{p.get("year") or ""}</td><td>{name}<br><small>{e(p.get("venue") or "")} {" · ".join(extra)}</small></td>'
                    f'<td>{e(who)}</td><td class="{p["state"]}">{t[p["state"]]}</td></tr>')
    said = f"<p>{e(meta['summary'])}</p>" if meta.get("summary") else ""
    return f"""<!doctype html><html lang="{'zh' if zh else 'en'}"><meta charset="utf-8"><title>{e(title)} · Stemma</title>
<meta name="viewport" content="width=device-width"><style>
body{{font:16px/1.55 Georgia,"Songti SC","Noto Serif CJK SC",serif;color:{INK};background:#fffdf7;max-width:1080px;margin:36px auto;padding:0 24px}}
h1{{font-size:29px;margin:0}}.sub{{color:{SOFT};margin:4px 0 22px}}svg{{width:100%;height:auto;display:block;margin:8px 0 26px}}
table{{width:100%;border-collapse:collapse}}td,th{{padding:9px 12px 9px 0;text-align:left;vertical-align:top;border-bottom:1px solid #e6dcc3}}
th{{color:{SOFT};font-weight:400}}td:nth-child(3){{width:27%}}td:nth-child(4){{width:15%}}small,small a{{color:{SOFT}}}a{{color:{LAPIS}}}
.blocked,.network,.doubtful,.bad{{color:{PORPHYRY}}}</style>
<h1>{e(title)}</h1><p class="sub">Stemma · {t['tree']} · {sum(bool(p.get('collect')) for p in d['people'])} {t['people']} · {saved}/{len(d['papers'])} {t['saved']}</p>
{said}{tree(meta, d) or f"<p>{t['empty']}</p>"}
<table><tr><th>{t['year']}</th><th>{t['title']}</th><th>{t['who']}</th><th>{t['state']}</th></tr>
{chr(10).join(rows)}</table>{f'<p class="sub">{t["note"]}</p>' if any(p['state'] == 'blocked' for p in d['papers']) else ''}</html>"""
