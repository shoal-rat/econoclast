#!/usr/bin/env python3
"""The README's sample hunt: an invented paper with fraud planted in it. No agent and no network.

  .venv/bin/python tools/dev/demo_case.py [--media]

The data, the screens and every number they return are real. The narration and the verdict are written
here, where a hunt would have the agent's own. ``--media`` also refreshes docs/media/<lang>/sample-report.pdf
and report.jpg (needs PyMuPDF, the ``pdf`` extra).
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from econoclast.arsenal.tools import Arsenal  # noqa: E402
from econoclast.case.store import Case  # noqa: E402
from test_fraud_screens import countries, survey  # noqa: E402

PAPER = """Mobile Credit and Rural Income (an invented paper)

Abstract
Access to mobile credit raises household income. In a randomized field experiment with 440 households the income index
rises by {effect} points ({se}). A panel of 20 countries confirms the result: one more unit of mobile credit raises growth
by {coef} ({cse}).

Data
We interviewed 440 households drawn at random. Among the 40 households enrolled last, 17.3 percent are headed by women.
The country panel includes every country with available data between 2000 and 2009.
"""


def planted() -> tuple[pd.DataFrame, pd.DataFrame]:
    """400 honest households without any effect, then 40 copies: blurred, all treated, all 6 points better off."""
    rng, honest = np.random.default_rng(7), survey(214)
    fake = honest.iloc[rng.choice(len(honest), 40, replace=False)].copy()
    for col, sd in (("income", 300), ("score", .4), ("hours", .3)):
        fake[col] = np.round(fake[col] + rng.normal(0, sd, 40), 1)
    fake["id"], fake["treat"], fake["y"] = np.arange(401, 441), 1, np.round(fake.y + 6, 2)
    return honest, pd.concat([honest, fake], ignore_index=True)


def gap(d: pd.DataFrame) -> tuple[float, float]:
    a, b = d.y[d.treat == 1], d.y[d.treat == 0]
    return round(float(a.mean() - b.mean()), 2), round(float(np.sqrt(a.var() / len(a) + b.var() / len(b))), 2)


def hunt(lang: str) -> Case:
    zh = lang == "zh"

    def say(en: str, cn: str) -> str:
        return cn if zh else en

    honest, data = planted()
    world = countries(4)
    picked = list(world.groupby("country").slope.first().sort_values().index[-20:])
    case = Case.create(paper="mobile-credit.txt", lang=lang, note="demo")
    case.update_meta(audit_protocol="adaptive_v1", started=time.time(), backend_used="demo")
    case.emit("case.opened", backend="demo", paper="mobile-credit.txt", lang=lang)
    ars = Arsenal(case)

    def narrate(en: str, cn: str) -> None:
        case.emit("narrate", who="sicarius", text=say(en, cn))

    ars.proclaim("classis", say("fetch the paper", "取论文"))
    from econoclast.viae.selection import audit_selection

    printed = audit_selection(world, "country", picked, "growth", "aid", draws=200)["used"]
    (effect, se), (clean, clean_se) = gap(data), gap(honest)
    case.path("paper", "mobile-credit.txt").write_text(
        PAPER.format(effect=effect, se=se, coef=round(printed["coef"], 2), cse=round(printed["se"], 2)), encoding="utf-8")
    case.emit("acquired", what="paper", ok=True, file="paper/mobile-credit.txt", filetype="txt")
    ars.proclaim("scriptorium", say("read it as the forger would have written it", "照造假者的思路读一遍"))
    narrate("If I had to fake this, I would copy real households, blur them and put them all in the treated arm.",
            "如果由我来造假，我会复制真实的家庭，加一点噪声，再全部塞进处理组。")
    ars.read_paper("paper/mobile-credit.txt")
    ars.mark_target(say("Access to mobile credit raises household income", "获得移动信贷能提高家庭收入"),
                    design=say("randomized experiment, then a country panel", "随机实验，外加跨国面板"), table="Table 3",
                    coefficient=effect, std_error=se, sample=say("440 households; 20 countries", "440 户家庭；20 个国家"),
                    paper_title="Mobile Credit and Rural Income (an invented paper)",
                    decisive_test=say("Re-estimate without the near-twins and with every country",
                                      "剔除近似重复的家庭、补回全部国家后重新估计"))
    ars.table_forensics("Table 1", percentages=[{"label": say("headed by women", "女性户主"), "percent": "17.3", "n": 40}])
    ars.inflict_wound("abacus", say("17.3 percent of 40 households is not a whole household", "40 户的 17.3% 凑不成整数户"), "medium",
                      say("7 of 40 is 17.5 percent and 6 of 40 is 15.0 percent. No count gives 17.3.",
                          "40 户里有 7 户是 17.5%，有 6 户是 15.0%，没有任何户数能得出 17.3%。"), confidence=.95,
                      quote="17.3 percent are headed by women", location=say("Data section", "数据部分"),
                      evidence_kind="computation", artifacts=["out/ledger_01.json"],
                      investigation={"decision": "error", "odds": {"fabrication": .4, "error": .5}})
    ars.parry("palimpsestus", say("No earlier version exists to compare", "没有更早的版本可以比对"))
    ars.proclaim("horreum", say("the data", "取数据"))
    narrate("The authors posted the survey, and the country source is public. I want both.",
            "作者公开了问卷数据，跨国数据的来源也是公开的。两份都要。")
    data.to_csv(case.path("data", "households.csv"), index=False)
    world.drop(columns="slope").to_csv(case.path("data", "countries.csv"), index=False)
    for file in ("households.csv", "countries.csv"):
        case.emit("acquired", what="data", ok=True, url=f"https://example.org/{file}", n_files=1, tables=[f"data/{file}"])
    ars.inspect_dataset("data/households.csv")
    found = ars.forensics_data("data/households.csv", treatment="treat", outcome="y", id_columns=["id"])
    copies = next(f for f in found["flags"] if f["test"] == "noisy-copies")
    expected = copies["evidence"]["expected"]
    ars.proclaim("fabrica", say("reproduce Table 3, then take the copies out", "复算表 3，再剔除副本"))
    ars.reproduce(say("Table 3, income index", "表 3，收入指数"), effect, effect, se, se)
    ars.reproduce(say("The same without households 401 to 440", "同一估计，剔除第 401–440 户"), effect, clean, se, clean_se)
    ars.inflict_wound("falsum", say("The last 40 households are copies with noise added", "最后 40 户是复制后加噪声的"), "critical",
                      say(f"{copies['effect']['rows']} rows have a near-twin; chance allows {expected:g}. Households 401 to 440 repeat "
                          f"earlier ones with small changes, all of them treated, all about 6 points better off. With them the effect is "
                          f"{effect} ({se}); without them it is {clean} ({clean_se}).",
                          f"有 {copies['effect']['rows']} 行存在近乎相同的另一行，随机情况下只应有 {expected:g} 行。第 401–440 户是前面家庭"
                          f"的翻版，只做了微小改动，全部在处理组，收入指数都高出约 6 分。保留它们，效应是 {effect}（{se}）；剔除后只剩 "
                          f"{clean}（{clean_se}）。"), confidence=.96, quote="We interviewed 440 households drawn at random",
                      location=say("Data section", "数据部分"), evidence_kind="computation", artifacts=["data/households.csv"],
                      remedy=say("The authors release the original questionnaires of households 401 to 440.",
                                 "请作者公开第 401–440 户的原始问卷。"),
                      investigation={"decision": "manipulation", "act_status": "fabrication",
                                     "act": say("Copied 40 households, blurred income, score and hours, and raised the outcome.",
                                                "复制 40 户，给收入、得分和工时加上噪声，再抬高结果变量。"),
                                     "intent": say("Every copy sits in the treated arm and moves the same way, and the noise hides the copying.",
                                                   "所有副本都落在处理组，变动方向一致，而噪声正好掩盖了复制。"),
                                     "rebuttal": say("A merge that repeats rows leaves exact copies in both arms. It does not add noise.",
                                                     "合并出错会留下完全相同的行，而且两组都有，不会给数据加噪声。"),
                                     "odds": {"fabrication": .96, "error": .02}})
    ars.proclaim("forum", say("is the setting real", "现实里说得通吗"))
    ars.parry("theoria", say("The credit-constraint story is standard and plausible", "信贷约束的机制在文献中很常见，也讲得通"))
    ars.proclaim("palatium", say("which countries, and which were left out", "用了哪些国家，又漏了哪些"))
    narrate("The paper says every country with data. The source has sixty.", "论文说用了所有有数据的国家，而来源里有六十个。")
    chosen = ars.audit_selection("data/countries.csv", "country", picked, "growth", "aid")
    full, out = chosen["everything_available"], chosen["left_out"]
    ars.inflict_wound("canistrum", say("40 countries with data were left out, and they erase the result",
                                       "有数据的 40 个国家被漏掉，补回后结果消失"), "high",
                      say(f"The source covers 60 countries. On the paper's 20 the coefficient is {printed['coef']:.2f}; on all 60 it is "
                          f"{full['coef']:.2f} (t = {full['t']:.1f}); on the omitted 40 it is {out['coef']:.2f}. Of 4,000 random sets of 20 "
                          "countries, none did as well as the paper's.",
                          f"来源覆盖 60 个国家。论文选的 20 国系数为 {printed['coef']:.2f}，全部 60 国为 {full['coef']:.2f}（t = {full['t']:.1f}），"
                          f"被漏掉的 40 国为 {out['coef']:.2f}。随机抽取 4,000 组 20 国，没有一组比论文这组更有利。"),
                      confidence=.93, quote="includes every country with available data", location=say("Data section", "数据部分"),
                      evidence_kind="computation", artifacts=["out/selection.json"],
                      remedy=say("State the rule that kept 20 countries and report all 60.", "说明保留这 20 国的规则，并报告全部 60 国的结果。"),
                      investigation={"decision": "manipulation", "act_status": "omission",
                                     "act": say("Kept the 20 most favourable countries and wrote that none was left out.",
                                                "只留下最有利的 20 国，却写明没有遗漏。"), "odds": {"omission": .93, "error": .04}})
    survey(1234, 600).to_csv(case.path("data", "public_survey.csv"), index=False)
    ars.match_source("data/households.csv", "data/public_survey.csv", say("the public household survey", "公开的住户调查"))
    ars.parry("tuba", say("The wording claims no more than the tables show", "措辞没有超出表格所示"))
    ars.proclaim("curia", say("the verdict", "裁决"), "error_or_fraud")
    reasons = {
        "fabrication": say(f"40 households repeat earlier ones with noise on top, against {expected:g} expected by chance. All are treated, "
                           "all gain, and the effect exists only because of them.",
                           f"40 户是前面家庭加噪声的翻版，而随机情况下只应有 {expected:g} 行这样的巧合。它们全在处理组、全部获益，论文的效应完全靠它们撑起来。"),
        "alteration": say("Raising the copies' outcomes is counted above. The 400 original rows show no edits: ids run on, digits are "
                          "ordinary and no row is out of place.",
                          "抬高副本的结果变量已计入上一项。原有 400 行没有改动痕迹：编号连续、数字分布正常、没有错位的行。"),
        "omission": say("The source has 60 countries, the paper used 20 and says it used all. No random draw of 20 did as well.",
                        "来源有 60 国，论文只用了 20 国，却声称全部使用。随机抽 20 国，没有一次能同样有利。"),
        "copying": say("Nothing was shared with the closest public survey: no rows, no columns, no distributions.",
                       "与最接近的公开调查逐一比对，没有共同的行、列或分布。"),
        "error": say("A bad merge repeats rows exactly and in both arms. It does not add noise, pick one arm or choose countries. The "
                     "17.3 percent alone could be a slip.",
                     "合并出错会原样重复，两组都有，不会加噪声、不会只选一组，也不会挑国家。单看 17.3% 那一处，倒可能是笔误。"),
    }
    result = ars.pronounce_verdict(
        say("The income gain comes from 40 invented households, and the country evidence from 20 chosen countries.",
            "收入增长来自 40 户编造的家庭，跨国证据来自挑选过的 20 个国家。"),
        say("Two independent traces, in two datasets, point the same way. Take out the copies and the experiment shows nothing; put the "
            "countries back and the panel shows nothing.",
            "两份数据、两处独立的痕迹指向同一个方向。去掉副本，实验没有效果；补回国家，面板也没有效果。"),
        say("Original questionnaires for households 401 to 440, or a country rule written down before the estimates.",
            "第 401–440 户的原始问卷，或者在估计之前就写明的选国规则。"),
        [say("Table 3 reproduces from the posted data", "用公开的数据能复算出表 3")], "fabricated", .96,
        say(f"40 of the 440 households are earlier households copied with noise added, all of them treated and all about 6 points better "
            f"off. Without them the effect falls from {effect} to {clean}. A slip does not choose a side, and it does not cover its tracks.",
            f"440 户中有 40 户是把前面的家庭复制后加了噪声，全部在处理组，收入指数都高出约 6 分。剔除后，效应从 {effect} 降到 {clean}。"
            "失误不会只偏向一边，更不会掩盖自己的痕迹。"),
        {"fabrication": .96, "alteration": .12, "omission": .93, "copying": .03, "error": .02}, reasons)
    if "error" in result:
        sys.exit(result["error"])
    case.update_meta(status="done", ended=time.time())
    case.emit("case.closed", status="done")
    return case


def media(case: Case, lang: str) -> None:
    import pymupdf
    from PIL import Image

    out = ROOT / "docs" / "media" / lang
    shutil.copy(case.path("tabula.pdf"), out / "sample-report.pdf")
    doc = pymupdf.open(case.path("tabula.pdf"))
    title = "判定与概率" if lang == "zh" else "Was it faked?"
    ruling = next(i for i, p in enumerate(doc) if i and title in p.get_text())
    pages = [doc[i].get_pixmap(dpi=110) for i in (0, ruling)]
    w, h, edge = pages[0].width, pages[0].height, 18
    sheet = Image.new("RGB", (2 * w + 3 * edge, h + 2 * edge), "#d9d3c4")
    for i, p in enumerate(pages):
        sheet.paste(Image.frombytes("RGB", (p.width, p.height), p.samples), (edge + i * (w + edge), edge))
    sheet.save(out / "report.jpg", quality=86, optimize=True, progressive=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--media", action="store_true", help="refresh the README's sample report")
    args = ap.parse_args()
    for language in ("en", "zh"):
        demo = hunt(language)
        if args.media:
            media(demo, language)
        print(language, demo.root)
