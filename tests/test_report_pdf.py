"""The academic PDF: every verdict comes with one, in the case's language, with a reason for each probability."""

from __future__ import annotations

import re

import pytest
from pypdf import PdfReader

from econoclast.arsenal.tools import Arsenal
from econoclast.case import report_pdf
from econoclast.case.store import Case
from econoclast.case.tabula import write_tabula
from econoclast.world import FRAUD_KEYS

ODDS = {"fabrication": 0.91, "alteration": 0.37, "omission": 0.12, "copying": 0.04, "error": 0.03}


def hunted(lang: str) -> Arsenal:
    zh = lang == "zh"
    case = Case.create(paper="paper.txt")
    case.update_meta(lang=lang)
    case.path("paper.txt").write_text("Aid raises growth by 0.612 (0.081) in 20 countries.", encoding="utf-8")
    tools = Arsenal(case)
    tools.read_paper("paper.txt")
    tools.mark_target("援助提高经济增长" if zh else "Aid raises growth", table="Table 3")
    tools.table_forensics("Table 1", percentages=[{"label": "women", "percent": "17.3", "n": 40}])
    tools.inflict_wound("falsum", "四十人是复制的" if zh else "Forty people are copies", "critical",
                        "结果变量都高 3 分 <b>&" if zh else "All three points higher <b>&", artifacts=["paper.txt"], confidence=0.9,
                        investigation={"decision": "manipulation", "act_status": "fabrication", "act": "`copy` **twice**"})
    tools.reproduce("Table 3, column 2", 0.612, 0.463, paper_se=0.081, reproduced_se=0.077)
    return tools


def close(tools: Arsenal, why: str) -> dict:
    return tools.pronounce_verdict("H", "A", "C", ["held-token"], "fabricated", 0.91, "case-token", ODDS,
                                   {k: f"{why} {k}" for k in FRAUD_KEYS})


def text_of(case: Case) -> str:
    return re.sub(r"\s+", "", "\n".join(p.extract_text() for p in PdfReader(case.path("tabula.pdf")).pages))


@pytest.mark.parametrize("lang,why,words", [
    ("en", "because", ["Abstract", "The claim under test", "Methods", "Was it faked?", "Findings", "Re-estimation", "What held up",
                       "Limitations", "References", "Honest mistake", "Forty people are copies", "Table 3, column 2"]),
    ("zh", "理由是", ["摘要", "检验对象", "方法", "判定与概率", "发现", "复算与稳健性", "经受住检验的部分", "局限", "参考文献",
                   "无意错误", "四十人是复制的"])])
@pytest.mark.parametrize("own_face", [True, False])
def test_every_verdict_comes_with_an_academic_pdf(monkeypatch, lang, why, words, own_face):
    if not own_face:  # a machine without a Chinese typeface still gets its report
        monkeypatch.setattr(report_pdf, "_SONG", ())
    report_pdf._fonts.cache_clear()
    tools = hunted(lang)
    result = close(tools, why)
    assert result["report"]["pdf"] == "tabula.pdf" and str(tools.case.path("tabula.pdf")) in result["next"]
    text = text_of(tools.case)
    for word in [*words, "case-token", "held-token", *(f"{p:.0%}" for p in ODDS.values()), *(f"{why} {k}" for k in FRAUD_KEYS)]:
        assert re.sub(r"\s+", "", word) in text, word
    report_pdf._fonts.cache_clear()


def test_a_hunt_without_a_verdict_still_gets_a_pdf():
    tools = hunted("en")
    assert write_tabula(tools.case)["pdf"] == "tabula.pdf"
    text = text_of(tools.case)
    assert "hasnotreachedaverdict" in text and "Wasitfaked?Aforensic" in text and "Rulingsofar:fabricated" in text and "because" not in text


def test_a_typesetting_failure_never_costs_the_verdict(monkeypatch):
    monkeypatch.setattr(report_pdf, "write_pdf", lambda *a, **k: 1 / 0)
    tools = hunted("en")
    result = close(tools, "because")
    assert "pdf" not in result["report"] and tools.case.verdict()["ruling"]["call"] == "fabricated"


def test_the_app_typesets_the_pdf_of_an_older_case(monkeypatch):
    from econoclast.app.api import Api

    tools = hunted("en")
    close(tools, "because")
    pdf = tools.case.path("tabula.pdf")
    pdf.unlink()
    opened = []
    monkeypatch.setattr(Api, "open_external", lambda self, case_id, rel: opened.append(rel) or {"ok": True})
    assert Api().open_pdf(tools.case.id)["ok"] and pdf.read_bytes()[:5] == b"%PDF-" and opened == ["tabula.pdf"]


def test_a_chinese_stop_never_starts_a_line():
    """reportlab breaks Chinese in two places, one for plain paragraphs and one for mixed ones."""
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph

    from econoclast.case import report_pdf

    report_pdf._fonts()
    style = ParagraphStyle("t", fontName="Ec", fontSize=10, wordWrap="CJK")
    for text in ("没有这些材料，论文里的任何数字都无从核对；" * 6, "没有这些材料，表 1 里的任何数字，都无从核对；" * 6):
        for width in range(180, 240):
            p = Paragraph(report_pdf._rich(text, True), style)
            p.wrap(width, 900)
            for line in p.blPara.lines[1:]:
                words = line[1] if isinstance(line, tuple) else [w.text for w in line.words]
                assert "".join(words)[:1] not in "，；：。、"
