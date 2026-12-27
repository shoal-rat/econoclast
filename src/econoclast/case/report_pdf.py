"""The hunt as a paper: an academic report in PDF, written for every case.

Abstract, the claim, methods, the probability of each kind of fraud with its reasons, findings with
their evidence, re-estimation, limitations and references, in the case's language. Latin text is set
in STIX (it ships with matplotlib); Chinese uses the system's Song typeface, embedded.
"""

from __future__ import annotations

import re
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from econoclast import __version__
from econoclast.case.presentation import _label
from econoclast.world import PLANTS, SCREENS, blade, percent

_RED, _BLUE, _GREY = "#8e2a2b", "#1f3a7a", "#6b6459"
_SEVERITY = {"critical": ("critical", "致命"), "high": ("serious", "严重"), "medium": ("moderate", "中等"),
             "low": ("minor", "轻微"), "info": ("note", "提示")}
_OUTCOME = {"match": ("match", "吻合"), "close": ("close", "接近"), "mismatch": ("does not match", "不符")}
# TrueType Chinese faces the PDF writer can embed: (path, regular index, bold index)
_SONG = (("/System/Library/Fonts/Supplemental/Songti.ttc", 6, 1), ("/System/Library/Fonts/STHeiti Light.ttc", 1, 1),
         ("C:/Windows/Fonts/simsun.ttc", 0, 0), ("C:/Windows/Fonts/msyh.ttc", 0, 0),
         ("/usr/share/fonts/truetype/arphic/uming.ttc", 0, 0), ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0, 0))

_REFS = {
    "grim": "Brown, N. J. L., & Heathers, J. A. J. (2017). The GRIM test: A simple technique detects numerous anomalies in "
            "the reporting of results in psychology. Social Psychological and Personality Science, 8(4), 363–369.",
    "pcurve": "Simonsohn, U., Nelson, L. D., & Simmons, J. P. (2014). P-curve: A key to the file-drawer. Journal of "
              "Experimental Psychology: General, 143(2), 534–547.",
    "stars": "Brodeur, A., Lé, M., Sangnier, M., & Zylberberg, Y. (2016). Star Wars: The empirics strike back. American "
             "Economic Journal: Applied Economics, 8(1), 1–32.",
    "carlisle": "Carlisle, J. B. (2017). Data fabrication and other reasons for non-random sampling in 5087 randomised, "
                "controlled trials in anaesthetic and general medical journals. Anaesthesia, 72(8), 944–952.",
    "simonsohn": "Simonsohn, U. (2013). Just post it: The lesson from two cases of fabricated data detected by statistics "
                 "alone. Psychological Science, 24(10), 1875–1888.",
    "excess": "Ioannidis, J. P. A., & Trikalinos, T. A. (2007). An exploratory test for an excess of significant findings. "
              "Clinical Trials, 4(3), 245–253.",
    "digits": "Mosimann, J. E., Wiseman, C. V., & Edelman, R. E. (1995). Data fabrication: Can people generate random "
              "digits? Accountability in Research, 4(1), 31–55.",
    "benford": "Nigrini, M. J. (2012). Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection. "
               "Wiley.",
    "duplicates": "Kuriakose, N., & Robbins, M. (2016). Don't get duped: Fraud through duplication in public opinion "
                  "surveys. Statistical Journal of the IAOS, 32(3), 283–291.",
    "neighbours": "Facco, E., d'Errico, M., Rodriguez, A., & Laio, A. (2017). Estimating the intrinsic dimension of "
                  "datasets by a minimal neighborhood information. Scientific Reports, 7, 12140.",
    "seeds": "Metascience Observatory (2026). rngdetect: screen published tables, spreadsheets and figures for values reproduced by "
             "seeded random-number generators. https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector",
    "curve": "Simonsohn, U., Simmons, J. P., & Nelson, L. D. (2020). Specification curve analysis. Nature Human "
             "Behaviour, 4(11), 1208–1214.",
}
# what each kind of check did, and the literature it stands on
_METHODS = {
    "paper": ("Printed statistics", "论文统计数字",
              "Statistics were extracted from the text and tested against each other: means against sample sizes, stars and "
              "p-values against test statistics, bunching just past the usual thresholds, estimates that repeat.",
              "从正文提取统计数字并互相核对：均值与样本量能否对上，星号和 p 值与检验统计量是否一致，结果是否扎堆在显著性门槛边上，"
              "估计值是否重复出现。", ("grim", "pcurve", "stars")),
    "table": ("Printed tables", "表格核算",
              "Table cells were tested against arithmetic and chance: percentages of whole people, spreads that fit their own "
              "minimum and maximum, standard errors that follow from the SDs, parts and totals, groups "
              "that must pool to the overall mean and SD, spreads that are too alike, arms that are too balanced, independent "
              "estimates that agree or succeed too often. No data are needed.",
              "用算术和概率检验表格里的数：百分比能否对应整数个人，标准差是否容得进自己的最小值和最大值，标准误能否由标准差推出，分项与合计是否相符，各组能否合并出总体均值和标准差，离散程度是否过于"
              "相似，两组是否平衡得过头，独立估计是否过于一致或成功得太频繁。这一步不需要原始数据。",
              ("simonsohn", "carlisle", "excess")),
    "data": ("Raw data", "原始数据筛查",
             "The dataset was searched for a forger's moves: copied blocks, copies with noise added, rows moved between arms, "
             "totals typed over, columns made from other columns, output of a random number generator (the sequences of NumPy, "
             "Python, R and Stata after common seeds were replayed against every column), gaps in the ids, unusual digits, and what an Excel file remembers in its fonts and its calculation order. For suspicious rows the effect was "
             "re-estimated with and without them.",
             "在数据里逐一寻找造假者会用的手法：整段复制、复制后加噪声、把行挪到另一组、手工改写总分、由另一列推出的列、随机数生成的数据（用常见种子重放 NumPy、Python、R 和 Stata 的随机序列，与每一列比对）、"
             "编号缺口、异常的数字分布，以及 Excel 文件在字体和计算顺序里留下的记录。对可疑的行，分别在保留和剔除时重新估计效应。",
             ("simonsohn", "duplicates", "neighbours", "digits", "benford", "seeds")),
    "planted": ("Planted forgeries", "埋假测试",
                "To learn what the screens could have missed, forgeries were planted in copies of the same file in growing doses, five "
                "times each. The smallest dose caught at least four times out of five is the limit reported under Limitations.",
                "为了弄清筛查会漏掉什么，在同一份数据的副本里埋入各种造假，由少到多，每种剂量重复五次。五次里至少被发现四次的最小剂量，"
                "就是“局限”一节报告的检出下限。", ()),
    "match": ("Comparison with a source", "来源比对",
              "The paper or its data were compared with another source: shared runs of numbers, identical estimates, copied "
              "passages, columns in the same order with noise added, distributions closer than two samples can be.",
              "把论文或数据与其他来源比对：成串相同的数字、相同的估计值、照抄的段落、顺序相同但加了噪声的列，以及相似得超出抽样误差的分布。", ()),
    "selection": ("Sample choice", "样本挑选",
                  "The units the authors left out were put back and the headline re-estimated on their sample, on everything "
                  "available and on the omitted units, then compared with random samples of the same size.",
                  "把作者没有使用的国家、年份或个体补回来，分别用论文样本、全部可用样本和被漏掉的样本重新估计，再与大量同样大小的随机样本比较。", ()),
    "versions": ("Earlier versions", "版本比对", "Editions were compared for rewritten claims, dropped results and changed estimates.",
                 "比对不同版本，查找改写的结论、消失的结果和变动的估计值。", ()),
    "code": ("Authors' code", "作者代码审计", "Every drop, filter, recode, trim, merge and weight in the code was listed and compared "
             "with the text.", "列出代码里每一处剔除、筛选、重编码、截尾、合并和加权，并与正文对照。", ()),
    "references": ("References", "参考文献核查", "Each cited work was looked up.", "逐条查证引用的文献是否存在。", ()),
    "abacus": ("Arithmetic", "算术核对", "Reported numbers that cannot all be true were looked for.", "查找不可能同时成立的数字。", ()),
    "razor": ("Added theory", "多余的理论", "The paper's richer model was compared with a simpler one.",
              "把论文的复杂模型与更简单的模型比较。", ()),
    "diagnostic": ("Figures and bounds", "图像与取值边界", "Figure panels were aligned and compared, and printed moments held against "
                   "their possible range.", "对齐并比较图中各部分，检查印出的矩是否超出可能范围。", ()),
}


def _screens(tests: list[str], zh: bool) -> str:
    names = Counter(SCREENS.get(t, (t.replace("-", " "), t))[zh] for t in tests)
    return ("、" if zh else ", ").join(name + (f" × {n}" if n > 1 else "") for name, n in names.items())


def _status(word: str, zh: bool) -> str:
    known = {"compatible": ("possible as printed", "数值可以成立"), "incompatible": ("impossible as printed", "数值不可能成立"),
             "rendered": ("looked at", "已查看原图"), "insufficient_detail": ("not enough detail to test", "信息不足，无法检验")}
    return known[word][zh] if word in known else word.replace("_", " ")


def _checks(events: list[dict], zh: bool) -> list[tuple[str, str, str]]:
    """(method, material, result) for every check that was run; a repeated check keeps its last result."""
    def say(en: str, cn: str) -> str:
        return cn if zh else en

    rows: dict[tuple[str, str], tuple[str, str, str]] = {}
    for e in events:
        about = e.get("about") if e["kind"] == "intel" else ""
        kind, what, result = about, "", ""
        if about == "forensics":
            kind, what = e.get("scope", "data"), e.get("file", "") or say("the paper", "全文")
            result = (say(f"{e['n_flags']} flagged: ", f"{e['n_flags']} 处异常：") + _screens(e.get("tests") or [], zh)
                      if e.get("n_flags") else say("nothing flagged", "未见异常"))
        elif about == "planted":
            what, seen = e.get("file", ""), [f for f in e.get("forgeries") or [] if f.get("seen_from")]
            result = say(f"{len(seen)} of {e.get('n_tried', 0)} forgeries would have been seen", f"{e.get('n_tried', 0)} 种造假里，{len(seen)} 种会被发现")
        elif about == "abacus":
            what = say("the paper", "全文")
            result = say(f"{e['n_checked']} statistics, {e['n_flags']} impossible", f"{e['n_checked']} 项统计，{e['n_flags']} 处不可能成立")
        elif about == "match":
            what = e.get("source", "")
            result = say(f"{e['hits']} passages or columns alike", f"{e['hits']} 处相同") if e.get("hits") else say("nothing shared", "没有相同之处")
        elif about == "selection":
            what = say(f"{e['used']} of {e['available']} units used", f"可用 {e['available']} 个，论文用了 {e['used']} 个")
            share = e.get("share")
            result = say("hand-picked", "有意挑选") if e.get("suspect") else say("holds with the others back", "补回后依然成立")
            if share is not None:
                least = f"{share:.1%}" if share else "<0.1%"
                result += say(f"; {least} of random samples do as well", f"；随机样本中仅 {least} 能同样有利")
        elif about == "versions":
            what = f"{e.get('earlier')} → {e.get('later')}"
            result = say(f"{e['rewritten']} rewritten, {e['removed']} removed, {e['added']} added",
                         f"改写 {e['rewritten']} 处，删除 {e['removed']} 处，新增 {e['added']} 处")
        elif about == "code":
            what = say(f"{e['n_files']} files", f"{e['n_files']} 个文件")
            result = say(f"{e['n_steps']} steps that change the data", f"{e['n_steps']} 处改动数据的步骤")
        elif about == "references":
            what = say(f"{e['n']} works", f"{e['n']} 条文献")
            result = say(f"{e['unresolved']} not found", f"{e['unresolved']} 条查不到")
            if not e["n"]:
                what, result = say("the reference list", "参考文献"), say("no entries recognised, not checked", "未能识别条目，没有核查")
        elif about == "razor":
            result = {"keep": say("the richer model earns its place", "多加的变量站得住"), "shave": say("the plain model does as well", "简单模型同样好"),
                      "marginal": say("too close to call", "难分高下")}.get(e.get("verdict"), str(e.get("verdict", "")))
        elif about == "diagnostic":
            what, result = str(e.get("locator", "")), _status(str(e.get("status", "")), zh)
        if what.startswith("/"):
            what = what.rsplit("/", 1)[-1]  # a reader needs the file's name, not somebody's disk
        if kind in _METHODS and result:
            rows.pop((kind, what), None)
            rows[(kind, what)] = (kind, what, result)
    return list(rows.values())


def _sources(d: dict, events: list[dict]) -> list[str]:
    """What the investigator relied on, in the order it came up."""
    review = (d.get("audit") or {}).get("review") or {}
    found = [*((d.get("field") or {}).get("sources") or []), *(s.get("citation") for s in review.get("sources", []))]
    for w in d["wounds"]:
        found += [t.get("citation") for t in ((w["data"].get("inquiry") or {}).get("traces") or {}).values()]
    found += [e.get("url") for e in events if e["kind"] == "acquired" and e.get("what") == "data" and e.get("ok")]
    found += [e.get("source") for e in events if e.get("about") == "match"]
    return list(dict.fromkeys(str(x).strip() for x in found if x and str(x).strip()))


# ------------------------------------------------------------------ typesetting
@lru_cache(maxsize=1)
def _fonts():  # noqa: ANN202
    """Register the typefaces; returns which characters the Latin one can draw."""
    import matplotlib
    from reportlab.lib import textsplit
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import paragraph

    # its two line breakers know the Japanese stops only: keep Chinese punctuation off the start of a line too
    for breaker in (paragraph, textsplit):
        breaker.ALL_CANNOT_START += "".join(c for c in "，；：！？》”’" if c not in breaker.ALL_CANNOT_START)

    folder = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    names = {"Ec": "STIXGeneral", "Ec-Bold": "STIXGeneralBol", "Ec-Italic": "STIXGeneralItalic",
             "Ec-BoldItalic": "STIXGeneralBolIta", "Ec-Mono": "DejaVuSansMono"}
    for name, file in names.items():
        pdfmetrics.registerFont(TTFont(name, str(folder / f"{file}.ttf")))
    pdfmetrics.registerFontFamily("Ec", normal="Ec", bold="Ec-Bold", italic="Ec-Italic", boldItalic="Ec-BoldItalic")
    song = {"Song": "", "Song-Bold": ""}
    for path, regular, bold in _SONG:
        if not Path(path).is_file():
            continue
        try:
            for name, index in (("Song", regular), ("Song-Bold", bold)):
                pdfmetrics.registerFont(TTFont(name, path, subfontIndex=index))
            song = {"Song": "Song", "Song-Bold": "Song-Bold"}
            break
        except Exception:  # noqa: BLE001, S112 - a face this writer cannot embed; try the next
            continue
    if not song["Song"]:  # no usable face: name Adobe's Song and let the reader's viewer supply it
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        song = {"Song": "STSong-Light", "Song-Bold": "STSong-Light"}
    latin = set(pdfmetrics.getFont("Ec").face.charToGlyph)
    mono = set(pdfmetrics.getFont("Ec-Mono").face.charToGlyph)
    return latin, mono, song


def _rich(text, zh: bool = False, bold: bool = False) -> str:  # noqa: ANN001
    """Plain text (with the agent's `code` and **bold**) as reportlab markup, each run in a face that can draw it."""
    latin, mono, song = _fonts()
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", "", str(text or "").replace("\r", ""))
    out = []
    for part in re.split(r"(`[^`\n]+`|\*\*[^*\n]+\*\*)", text):
        code = len(part) > 2 and part[0] == part[-1] == "`"
        strong = bold or (len(part) > 4 and part.startswith("**") and part.endswith("**"))
        body = part[1:-1] if code else part[2:-2] if strong and not bold and part.startswith("**") else part
        run, face = "", None
        for ch in body:
            wide = "\u2e80" <= ch <= "\u9fff" or "\uf900" <= ch <= "\ufaff" or "\uff00" <= ch <= "\uffef"
            if wide or (zh and ch in "“”‘’—…·"):
                want = song["Song-Bold"] if strong else song["Song"]
            elif code or ord(ch) not in latin and ch != "\n":
                want = "Ec-Mono" if ord(ch) in mono else song["Song"]
            else:
                want = None
            if want != face:
                out.append(_run(run, face, strong))
                run, face = "", want
            run += ch
        out.append(_run(run, face, strong))
    return "".join(out)


def _run(text: str, face: str | None, strong: bool) -> str:
    if not text:
        return ""
    piece = escape(text).replace("\n", "<br/>")
    return f'<font name="{face}">{piece}</font>' if face else f"<b>{piece}</b>" if strong else piece


def write_pdf(d: dict, events: list[dict], path: Path, root: Path | None = None) -> Path:
    """Typeset the report of one case. ``d`` is what `tabula_data` returns."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import (
        Flowable,
        Image,
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
    )

    zh = d.get("lang") == "zh"
    _, _, song = _fonts()

    def say(en: str, cn: str) -> str:
        return cn if zh else en

    base = dict(fontName="Ec", fontSize=10.5, leading=17 if zh else 14.5, spaceAfter=6, alignment=TA_JUSTIFY,
                wordWrap="CJK" if zh else None, allowWidows=0, allowOrphans=0)
    body = ParagraphStyle("body", **base)
    small = ParagraphStyle("small", parent=body, fontSize=9, leading=13.5 if zh else 12, spaceAfter=0, alignment=0)
    centre = ParagraphStyle("centre", parent=body, alignment=TA_CENTER, fontSize=10, textColor=HexColor(_GREY), spaceAfter=3)
    title = ParagraphStyle("title", parent=body, fontName="Ec-Bold", fontSize=17, leading=24, alignment=TA_CENTER, spaceAfter=8)
    h1 = ParagraphStyle("h1", parent=body, fontName="Ec-Bold", fontSize=13, leading=18, spaceBefore=12, spaceAfter=5,
                        alignment=0, keepWithNext=1)
    h2 = ParagraphStyle("h2", parent=h1, fontSize=11, leading=16, spaceBefore=8, spaceAfter=3)
    caption = ParagraphStyle("caption", parent=small, spaceBefore=6, spaceAfter=4, keepWithNext=1)
    quote = ParagraphStyle("quote", parent=body, leftIndent=16, rightIndent=16, fontSize=10, leading=15 if zh else 13.5)
    entry = ParagraphStyle("entry", parent=small, leftIndent=20, firstLineIndent=-20, spaceAfter=3)
    abstract = ParagraphStyle("abstract", parent=body, leftIndent=18, rightIndent=18, fontSize=10, leading=16 if zh else 13.5)
    width = A4[0] - 50 * mm - 12  # the frame keeps 6 points on each side

    class Bar(Flowable):
        def __init__(self, p: float, colour: str) -> None:
            super().__init__()
            self.p, self.colour, self.width, self.height = p, colour, 26 * mm, 8

        def draw(self) -> None:
            self.canv.setFillColor(HexColor("#e4dfd3"))
            self.canv.rect(0, 0, self.width, 5, stroke=0, fill=1)
            self.canv.setFillColor(HexColor(self.colour))
            self.canv.rect(0, 0, self.width * self.p, 5, stroke=0, fill=1)

    story: list = []
    counts = {"section": 0, "table": 0, "figure": 0}

    def para(text, style=body, bold: bool = False) -> Paragraph:  # noqa: ANN001
        return Paragraph(_rich(text, zh, bold), style)

    def add(text, style=body) -> None:  # noqa: ANN001
        for block in re.split(r"\n\s*\n", str(text or "").strip()):
            if block.strip():
                story.append(para(block.strip(), style))

    def section(en: str, cn: str) -> None:
        counts["section"] += 1
        story.append(para(f"{counts['section']}  {say(en, cn)}", h1, bold=True))

    def table(head: list[str], rows: list[list], widths: list[float], name: str) -> None:
        counts["table"] += 1
        story.append(para(say(f"**Table {counts['table']}.** ", f"**表 {counts['table']}** ") + name, caption))
        cells = [[para(h, small, bold=True) for h in head]]
        cells += [[c if isinstance(c, Flowable) else para(c, small) for c in row] for row in rows]
        t = Table(cells, colWidths=[w * width for w in widths], repeatRows=1)
        t.setStyle([("LINEABOVE", (0, 0), (-1, 0), 1, HexColor("#222222")), ("LINEBELOW", (0, 0), (-1, 0), .5, HexColor("#222222")),
                    ("LINEBELOW", (0, -1), (-1, -1), 1, HexColor("#222222")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)])
        story.extend([t, Spacer(1, 8)])

    ruling, verdict, target = d.get("ruling") or {}, d.get("verdict") or {}, d.get("target") or {}
    audit, field, wounds = d.get("audit") or {}, d.get("field") or {}, d["wounds"]
    checks = _checks(events, zh)
    odds = ruling.get("odds") or []
    name = str(d.get("title") or d.get("paper_input") or d["id"]).strip()
    call = ruling.get("zh" if zh else "en", "")
    sure = percent(ruling['confidence']) if ruling.get("confidence") is not None else ""

    # numbered references: the audited paper first, then the investigator's sources, then the methods in use
    origin = str(d.get("paper_input") or "").split(" (a local file")[0]
    refs = [f"{name.rstrip('.')}. {origin}" if origin and origin != name else name, *_sources(d, events)]
    used = [k for k in _METHODS if any(c[0] == k for c in checks)]
    ran_curve = bool((d.get("viae") or {}).get("summary"))
    keys = list(dict.fromkeys(r for k in used for r in _METHODS[k][4])) + (["curve"] if ran_curve else [])
    cite = {k: len(refs) + i + 1 for i, k in enumerate(keys)}
    refs += [_REFS[k] for k in keys]

    # ---------------------------------------------------------------- title and abstract
    story.append(para(say(f"Was it faked? A forensic examination of “{name}”", f"《{name}》\n学术诚信检测报告"), title, bold=True))
    agent = " · ".join(str(x) for x in ((audit.get("model") or {}).get("requested_model"), d.get("backend")) if x)
    day = time.localtime(verdict.get("pronounced") or time.time())
    when = f"{day.tm_year} 年 {day.tm_mon} 月 {day.tm_mday} 日" if zh else time.strftime("%Y-%m-%d", day)
    story.append(para(f"Econoclast {__version__}" + (f" ({agent})" if agent else ""), centre))
    story.append(para(when + " · " + say("Case ", "案卷 ") + d["id"], centre))
    story.append(Spacer(1, 6))
    lines = []
    if target.get("claim"):
        lines.append(say(f"This report examines the claim that “{target['claim'].rstrip('.')}”.", f"本报告检验的结论是：“{target['claim'].rstrip('。')}”。"))
    if not verdict:
        lines.append(say("The hunt has not reached a verdict; what it found so far is below.", "调查尚未作出判定，以下是目前的发现。"))
    if call:
        lines.append(say(f"**{'Ruling' if verdict else 'Ruling so far'}: {call.lower()}" + (f" ({sure} confident)" if sure else "") + ".**",
                         f"**{'判定' if verdict else '暂时判定'}：{call}" + (f"（把握 {sure}）" if sure else "") + "。**"))
        lines.append(ruling.get("case") or verdict.get("headline") or "")
    else:
        lines.append(verdict.get("headline") or "")
    if odds:
        each = [f"{o['zh'] if zh else o['en'].lower()} {percent(o['p'])}" for o in odds]
        lines.append(say("The probability of each explanation: " + ", ".join(each) + ".", "各种情形的概率：" + "，".join(each) + "。"))
    deep = sum(w["severity"] in ("critical", "high") for w in wounds)
    lines.append(say(f"Checks run: {len(checks)}. Findings: {len(wounds)}, of which serious or worse: {deep}.",
                     f"共完成 {len(checks)} 项检验，记录 {len(wounds)} 条发现，其中严重及以上 {deep} 条。"))
    story.append(para(say("Abstract", "摘要"), ParagraphStyle("ah", parent=h2, alignment=TA_CENTER), bold=True))
    story.append(para((" " if not zh else "").join(x.strip() for x in lines if x.strip()), abstract))

    # ---------------------------------------------------------------- the claim
    section("The claim under test", "检验对象")
    add(say(f"The paper is “{name}” [1].", f"被检验的论文是《{name}》[1]。"))
    facts = [(say("Claim", "核心结论"), target.get("claim")), (say("Design", "研究设计"), target.get("design")),
             (say("Table", "所在表格"), target.get("table")), (say("Estimate", "系数"), target.get("coefficient")),
             (say("Standard error", "标准误"), target.get("std_error")), (say("Sample", "样本"), target.get("sample")),
             (say("Data", "数据情况"), target.get("data_availability")),
             (say("Decisive test", "关键检验"), target.get("decisive_test"))]
    facts = [[k, str(v)] for k, v in facts if v not in (None, "", [])]
    if facts:
        table([say("Item", "项目"), say("As reported", "论文所述")], facts, [.2, .8], say("The claim as the paper states it.", "论文对该结论的表述。"))
    for key in ("setting", "institutions", "claimed_mechanism", "real_mechanism", "magnitudes"):
        add(field.get(key))

    # ---------------------------------------------------------------- methods
    section("Methods", "方法")
    add(say("The investigation starts from the forger's side: how would one fake this paper, and what trace would each move "
            "leave? Each move is then tested. ", "调查从造假者的角度出发：要伪造这篇论文会怎么做，每一步会留下什么痕迹，再逐一检验。"))
    for k in used:
        en, cn, how_en, how_cn, sources = _METHODS[k]
        marks = f"[{', '.join(str(n) for n in sorted(cite[r] for r in sources))}]" if sources else ""
        add(f"**{say(en, cn)}**{say('. ', '：')}{say(how_en, how_cn)}{' ' if marks and not zh else ''}{marks}")
    if ran_curve:
        add(say(f"**Specification curve**. The headline was re-estimated under every defensible combination of controls, fixed "
                f"effects, clustering and sample. [{cite['curve']}]",
                f"**设定曲线**：在控制变量、固定效应、聚类方式和样本的各种合理组合下重新估计核心结果。[{cite['curve']}]"))
    if odds:
        add(say("**Probabilities**. Each probability is the investigator's judgment on the whole record: how common each explanation "
                "is to begin with, then how much better each trace fits it than its rivals, counting related traces once. The "
                "explanations can hold together, so they need not add up to 100%.",
                "**概率**：每个概率都是调查者综合全部证据后的判断。先看每种情形平时有多常见，再看每处痕迹更符合哪种解释，彼此相关的痕迹只算一次。"
                "几种情形可能同时成立，所以加起来不必等于 100%。"))
    if checks:
        table([say("Check", "检验"), say("Material", "材料"), say("Result", "结果")],
              [[say(*_METHODS[k][:2]), what, result] for k, what, result in checks], [.2, .36, .44],
              say("Checks performed.", "已完成的检验。"))

    # ---------------------------------------------------------------- ruling
    if call:
        section("Was it faked?", "判定与概率")
        story.append(para(f"{call}" + (say(f", {sure} confident", f"，把握 {sure}") if sure else ""), h2, bold=True))
        add(ruling.get("case"))
        if odds:
            table([say("Explanation", "情形"), say("Probability", "概率"), "", say("Why", "理由")],
                  [[o["zh"] if zh else o["en"], percent(o['p']), Bar(o["p"], _BLUE if o["kind"] == "error" else _RED), o.get("why") or "—"]
                   for o in odds], [.2, .14, .18, .48], say("Probability of each explanation, and why. They can coexist, so they need not add up to one. The last row is the "
                  "chance that whatever is wrong with the paper was not intended.", "每种情形的概率和理由。几种情形可以并存，合计不必等于一。"
                  "最后一行指的是：论文若有问题，问题并非有意造成的概率。"))
        add(verdict.get("headline"))
        add(verdict.get("assessment"))
        f = d.get("fragility") or {}
        if f.get("score") is not None:
            add(say(f"Fragility of the headline: {f['score']:g} out of 100 ({f.get('band_en', '')}). Integrity seal: {f.get('seal_en', '')}.",
                    f"核心结论的脆弱度为 {f['score']:g} / 100（{f.get('band_zh', '')}），诚信封印：{f.get('seal_zh', '')}。"))

    # ---------------------------------------------------------------- findings
    section("Findings", "发现")
    if not wounds:
        add(say("No finding was recorded.", "没有记录到问题。"))
    else:
        table([say("No.", "编号"), say("Finding", "发现"), say("Kind", "性质"), say("Severity", "程度"), say("Confidence", "把握")],
              [[f"F{i}", w["title"], _label(w.get("conduct") or (w["data"].get("inquiry") or {}).get("decision") or "", zh)
                if w.get("conduct") or (w["data"].get("inquiry") or {}).get("decision") == "error" else say(*_blade(w["blade"])),
                _SEVERITY.get(w["severity"], (w["severity"],) * 2)[zh], percent(w['effective_confidence'])] for i, w in enumerate(wounds, 1)],
              [.08, .47, .2, .12, .13], say("Summary of findings, most serious first.", "发现汇总，按严重程度排列。"))
    for i, w in enumerate(wounds, 1):
        data = w["data"]
        a, anchor = data.get("inquiry") or {}, data.get("anchor") or {}
        story.append(para(f"F{i}  {w['title']}", h2, bold=True))
        add(w.get("detail"))
        if w.get("quote"):
            where = " · ".join(str(x) for x in (w.get("location"), f"p. {anchor['page']}" if anchor.get("page") else "",
                                                 f"L{anchor['line']}" if anchor.get("line") else "") if x)
            lost = "" if w.get("verified") is not False else say(" (not found in the text as quoted)", "（原文中未找到这段引文）")
            story.append(para(f"“{w['quote']}”" + (f" [1, {where}]" if where else " [1]") + lost, quote))
        for key in ("act", "attribution", "intent", "basis", "rebuttal", "limits"):
            if a.get(key):
                add(f"**{_label(key, zh)}**{say('. ', '：')}{a[key]}")
        for key, h in (a.get("hypotheses") or {}).items():
            told = [f"{_label(f, zh)}{say(': ', '：')}{h[f]}" for f in ("prediction", "test", "support", "against") if h.get(f)]
            if told:
                add(f"**{_label(key, zh)}**{say('. ', '：')}" + say("; ", "；").join(told))
        for trace in (a.get("traces") or {}).values():
            if trace.get("quote"):
                src = " · ".join(x for x in (trace.get("citation"), (trace.get("artifact") or {}).get("path")) if x)
                story.append(para(f"“{trace['quote']}”" + (f" ({src})" if src else ""), quote))
        files = list(dict.fromkeys([*(w.get("artifacts") or []), *(m["path"] for m in data.get("manifest") or [])]))
        if files:
            add(f"**{say('Files', '证据文件')}**{say('. ', '：')}" + say(", ", "、").join(f"`{x}`" for x in files))
        if a.get("odds"):
            from econoclast.world import FRAUD_KINDS

            add(f"**{say('Probabilities', '概率')}**{say('. ', '：')}" + say(", ", "，").join(
                f"{k.zh if zh else k.en.lower()} {percent(a['odds'][k.key])}" for k in FRAUD_KINDS if k.key in a["odds"]))
        if w.get("remedy"):
            add(f"**{say('What would settle it', '如何澄清')}**{say('. ', '：')}{w['remedy']}")

    for x in d.get("evidence") or []:
        add(say(f"**Marked copy**. The rows behind these findings are coloured and annotated in a copy of the data: `{x['file']}`, "
                f"{x['rows']} rows.", f"**标注副本**：上述发现涉及的行已在数据副本中标色并加注，见 `{x['file']}`，共 {x['rows']} 行。"))

    # ---------------------------------------------------------------- re-estimation
    curve = (d.get("viae") or {}).get("summary") or {}
    picked = next((e for e in reversed(events) if e.get("about") == "selection" and e.get("estimates")), None)
    if d.get("speculum") or curve or picked:
        section("Re-estimation", "复算与稳健性")
    if d.get("speculum"):
        def number(x, se) -> str:  # noqa: ANN001
            return "—" if x is None else f"{x:g}" + (f" ({se:g})" if se is not None else "")

        table([say("Result", "结果"), say("Paper", "论文"), say("Recomputed", "复算"), say("Outcome", "结论")],
              [[r["what"], number(r["paper_value"], r.get("paper_se")), number(r["reproduced_value"], r.get("reproduced_se")),
                " · ".join(x for x in (say(*_OUTCOME.get(r.get("verdict", ""), ("", ""))), r.get("note", "")) if x)] for r in d["speculum"]],
              [.36, .16, .16, .32], say("Reported and recomputed values (standard errors in brackets).", "论文报告值与复算值（括号内为标准误）。"))
    if picked:
        rows = [(say("Units in the paper", "论文使用的样本"), "used"), (say("Everything available", "全部可用样本"), "everything_available"),
                (say("Units left out", "被漏掉的样本"), "left_out")]
        table([say("Sample", "样本"), say("Units", "个体数"), say("Coefficient", "系数"), say("SE", "标准误"), "t"],
              [[label, *(f"{e[k]:.{n}f}" for k, n in (("units", 0), ("coef", 3), ("se", 3), ("t", 2)))] for label, key in rows if (e := picked["estimates"].get(key))],
              [.36, .16, .16, .16, .16], say("The headline with the omitted units put back.", "补回被漏掉的样本后的核心结果。"))
    if curve:
        share = curve.get("share_significant_expected_sign")
        low, high, middle = (f"{v:.4g}" if isinstance(v := curve.get(k), (int, float)) else str(v) for k in ("min_coef", "max_coef", "median_coef"))
        if share is not None:
            add(say(f"Across {curve.get('n_specs_run', 0)} specifications the headline is significant in the claimed direction in "
                    f"{percent(share)}; the coefficient runs from {low} to {high} (median {middle}).",
                    f"在 {curve.get('n_specs_run', 0)} 种设定中，核心结果有 {percent(share)} 与论文同向且显著；系数介于 {low} 与 {high} "
                    f"之间，中位数为 {middle}。"))
        png = root / "out" / "spec_curve.png" if root else None
        if png and png.is_file() and ((d.get("viae") or {}).get("plot_record") or audit.get("protocol") != "adaptive_v1"):
            image = Image(str(png))
            scale = min(width / image.imageWidth, 100 * mm / image.imageHeight)
            image.drawWidth, image.drawHeight = image.imageWidth * scale, image.imageHeight * scale
            counts["figure"] += 1
            story.append(KeepTogether([image, para(say(f"**Figure {counts['figure']}.** Specification curve.",
                                                       f"**图 {counts['figure']}** 设定曲线。"), caption)]))

    # ---------------------------------------------------------------- what held, limits
    held = [*(verdict.get("survived") or []), *(f"{say(*_blade(p['blade']))}{say(': ', '：')}{p['note']}" for p in d.get("parries") or [])]
    if held:
        section("What held up", "经受住检验的部分")
        for x in dict.fromkeys(held):
            story.append(para(f"•  {x}", entry))
        story.append(Spacer(1, 4))
    section("Limitations", "局限")
    if audit.get("gaps"):
        add(say("Not done: ", "没有做到的检查：") + say(", ", "、").join(_label(g, zh).lower() if not zh else _label(g, zh) for g in audit["gaps"])
            + say(".", "。"))
    if not d.get("screen") and not any(e["kind"] == "acquired" and e.get("what") == "data" and e.get("ok") for e in events) \
            and not any(c[0] == "data" for c in checks):
        add(say("The authors' data were not available, so the case rests on the printed numbers, public sources and reconstructed "
                "samples.", "没有取得作者的原始数据，结论依据的是论文印出的数字、公开资料和重建的样本。"))
    planted = {e["file"]: e for e in events if e.get("about") == "planted" and e.get("forgeries")}
    for file, e in list(planted.items())[-2:]:
        def sight(f: dict) -> str:
            return say(f"from {f['seen_from']} rows on", f"{f['seen_from']} 行起可以发现") if f.get("seen_from") else \
                say(f"no, not even {f['largest_tried']} rows", f"发现不了，改动 {f['largest_tried']} 行也看不出")

        def bought(f: dict) -> str:
            shift = f.get("hidden_moves_headline_by_se")
            return "—" if shift is None else say(f"{shift:+.1f} standard errors with {f['hidden']} rows", f"改动 {f['hidden']} 行可移动 {shift:+.1f} 个标准误")

        name = file.rsplit("/", 1)[-1]
        table([say("Forgery", "造假手法"), say("Would it show?", "能否发现"), say("What could stay hidden", "藏得住的最大影响")],
              [[say(*PLANTS.get(f["forgery"], (f["forgery"],) * 2)), sight(f), bought(f)] for f in e["forgeries"]], [.4, .3, .3],
              say(f"What the screens would have seen in {name}, from forgeries planted in copies of it. The last column is how far "
                  "the largest unseen forgery moved the headline comparison.",
                  f"在 {name} 的副本里埋假后，筛查能发现什么。最后一列是未被发现的最大改动能让核心比较移动多少。"))
    if (audit.get("model") or {}).get("case_materials_only"):
        add(say("The investigation worked offline from the supplied files.", "本次调查只使用了所附材料，没有联网。"))
    if odds:
        add(say("The probabilities are judgments and were not calibrated against a population of papers with known outcomes.",
                "报告中的概率是判断，没有用一批已知真假的论文校准过。"))
    add(say("An automated investigator produced this report: rerun the decisive check before acting on it.",
            "本报告由自主调查程序生成，据此采取行动之前，请先亲自重做关键检验。"))
    if verdict.get("change_my_mind"):
        add(f"**{say('What would change the ruling', '什么证据会改变判定')}**{say('. ', '：')}{verdict['change_my_mind']}")

    for line in d.get("audit_lines", []) if d.get("screen") else []:
        story.append(para(f"•  {line}", entry))

    if verdict.get("public_comment"):
        section("A note for PubPeer or the editor", "可以发到 PubPeer 或寄给编辑的短评")
        for x in str(verdict["public_comment"]).splitlines():
            add(x)

    story.append(para(say("References", "参考文献"), h1, bold=True))
    for i, r in enumerate(refs, 1):
        story.append(para(f"[{i}]  {r}", entry))

    footer = f"Econoclast · {d['id']}"

    class Pages(Canvas):
        """Two passes, so every page knows how many there are."""

        def __init__(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003
            super().__init__(*args, **kwargs)
            self._pages: list[dict] = []

        def showPage(self) -> None:  # noqa: N802
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            for i, page in enumerate(self._pages, 1):
                self.__dict__.update(page)
                self.setFillColor(HexColor(_GREY))
                self.setFont("Ec", 8.5)
                self.drawString(25 * mm, 12 * mm, footer)
                self.drawRightString(A4[0] - 25 * mm, 12 * mm, f"{i} / {len(self._pages)}")
                super().showPage()
            super().save()

    tmp = path.with_suffix(".pdf.tmp")
    SimpleDocTemplate(str(tmp), pagesize=A4, leftMargin=25 * mm, rightMargin=25 * mm, topMargin=22 * mm, bottomMargin=22 * mm,
                      title=say(f"Forensic report: {name}", f"{name} 检测报告"), author="Econoclast", lang="zh-CN" if zh else "en",
                      ).build(story, canvasmaker=Pages)
    tmp.replace(path)
    return path


def _blade(key: str) -> tuple[str, str]:
    b = blade(key)
    return (b.hunts_en.split(":")[0], b.hunts_zh.split("：")[0]) if b else (key, key)
