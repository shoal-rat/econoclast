#!/usr/bin/env python3
"""The README's sample reports: two retracted papers, one with its data and one without. No agent and no network.

  .venv/bin/python tools/dev/sample_reports.py [folder] [--media]

Claude Opus 5.6 did both hunts through the MCP tools, in the session that wrote this script, knowing that the papers
had been retracted. The script plays them again: every number comes out of the files and the screens when it runs, and
the judgments and their wording are Claude's. The folder is the one real_cases.py fills, plus the two papers as
shu-2012.pdf and giorcelli-2019.pdf, which are not ours to hand out. ``--media`` refreshes docs/media/<lang>/ (needs
PyMuPDF, the ``pdf`` extra).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "dev"))

from real_cases import ARMS, SIZES, firms  # noqa: E402

from econoclast.arsenal.tools import Arsenal  # noqa: E402
from econoclast.case.store import Case  # noqa: E402

PNAS_NOTICE = "PNAS (2021). Retraction for Shu et al. https://doi.org/10.1073/pnas.2115397118"
COLADA_98 = "Simonsohn, U., Simmons, J., & Nelson, L. (2021). Evidence of fraud in an influential field experiment about " \
            "dishonesty. Data Colada 98. https://datacolada.org/98"
COLADA_109 = "Simonsohn, U., Simmons, J., & Nelson, L. (2023). Clusterfake. Data Colada 109. https://datacolada.org/109"
CRIMSON = "The Harvard Crimson (2024, March 15). Report on the Harvard Business School investigation. " \
          "https://www.thecrimson.com/article/2024/3/15/gino-harvard-investigation-report"
KRISTAL = "Kristal, A. S., et al. (2020). Signing at the beginning versus at the end does not decrease dishonesty. PNAS, " \
          "117(13), 7103–7107. https://doi.org/10.1073/pnas.1911695117"
AER_NOTICE = "American Economic Review (2026). Retraction, 116(12), 4779–4780. https://doi.org/10.1257/aer.2026notice"
CANTONI = "Cantoni, D. (2026). The Long-Term Effects of Management and Technology Transfers: Comment. American Economic " \
          "Review, 116(12), 4769–4778. https://doi.org/10.1257/aer.20250473"

ODOMETER = '''"""Take the insurance file apart: the two fonts, the rounding, the miles driven."""
import json
import pandas as pd
import xlrd
from scipy import stats

path = "data/driving.xls"
sheet_format = xlrd.open_workbook(path, formatting_info=True)
sheet = sheet_format.sheet_by_index(0)
d = pd.read_excel(path)
d["font"] = [sheet_format.font_list[sheet_format.xf_list[sheet.cell_xf_index(r, 2)].font_index].name for r in range(1, sheet.nrows)]
before, after = "Odom Reading 1 (Previous)", "Odom Reading 1 (Update)"

def effect(x):
    top, bottom = (x.loc[x["OMR Version"] == k, "Diff All"] for k in ("Sign Top", "Sign Bottom"))
    return {"top": top.mean(), "bottom": bottom.mean(), "difference": top.mean() - bottom.mean(),
            "se": (top.var() / len(top) + bottom.var() / len(bottom)) ** .5}

miles = pd.concat([d[f"Odom Reading {k} (Update)"] - d[f"Odom Reading {k} (Previous)"] for k in range(1, 5)]).dropna()
halves = [d.loc[d.font == f, before].sort_values().to_numpy() for f in ("Calibri", "Cambria")]
json.dump({
    "effect": effect(d), "fonts": d.font.value_counts().to_dict(),
    "gap": [float((halves[1] - halves[0]).min()), float((halves[1] - halves[0]).max())],
    "thousands_before": {f: int((x[before] % 1000 == 0).sum()) for f, x in d.groupby("font")},
    "thousands_after": int((d[after] % 1000 == 0).sum()),
    "bins": [int(((miles >= k) & (miles < k + 2500)).sum()) for k in range(0, 70000, 2500)],
    "cars": len(miles), "most": float(miles.max()), "uniform_p": float(stats.kstest(d[after] - d[before], "uniform", (0, 50000)).pvalue),
}, open("out/odometer.json", "w"), indent=1)
'''


def begin(paper: str, lang: str) -> tuple[Case, Arsenal]:
    case = Case.create(paper=paper, lang=lang, note="sample")
    case.update_meta(audit_protocol="adaptive_v1", started=time.time(), backend_used="MCP", requested_model="Claude Opus 5.6")
    case.emit("case.opened", backend="mcp", paper=paper, lang=lang)
    return case, Arsenal(case)


def finish(case: Case, result: dict) -> Case:
    if "error" in result:
        sys.exit(result["error"])
    case.update_meta(status="done", ended=time.time())
    case.emit("case.closed", status="done")
    return case


def signing(lang: str, folder: Path) -> Case:
    """With data: Shu, Mazar, Gino, Ariely & Bazerman (2012), PNAS. Retracted in 2021."""
    zh = lang == "zh"

    def say(en: str, cn: str) -> str:
        return cn if zh else en

    case, ars = begin("https://doi.org/10.1073/pnas.1209746109", lang)

    def narrate(en: str, cn: str) -> None:
        case.emit("narrate", who="sicarius", text=say(en, cn))

    ars.proclaim("classis", say("fetch the paper", "取论文"))
    shutil.copy(folder / "shu-2012.pdf", case.path("paper", "shu-2012.pdf"))
    case.emit("acquired", what="paper", ok=True, file="paper/shu-2012.pdf", filetype="pdf")
    ars.proclaim("scriptorium", say("read it as the forger would have written it", "照造假者的思路读一遍"))
    ars.read_paper("paper/shu-2012.pdf")
    ars.mark_target(
        say("Signing a form at the top instead of the bottom makes people report more honestly",
            "把签名从表格末尾移到开头，人们会填得更诚实"),
        design=say("one field experiment with an insurer, two laboratory experiments", "一项与保险公司合作的实地实验，两项实验室实验"),
        table=say("Experiment 3 and Experiment 1", "实验 3 和实验 1"), coefficient=2427.8,
        sample=say("13,488 policies with 20,741 cars; 101 people in the laboratory", "13,488 份保单、20,741 辆车；实验室 101 人"),
        data_availability=say("Public since 2020, on OSF", "2020 年起在 OSF 公开"),
        paper_title="Signing at the beginning makes ethics salient and decreases dishonest self-reports in comparison to signing at the end",
        decisive_test=say("Whether 13,488 separate customers wrote these numbers", "这些数字是不是 13,488 位客户各自填写的"))
    ars.proclaim("horreum", say("the data", "取数据"))
    narrate("The rerun's authors posted the original spreadsheets. If I had to invent customers, I would copy real ones and blur them.",
            "重做实验的作者公开了原始表格。如果要我编造客户，我会复制真实客户，再把数字弄模糊。")
    for file, guid in (("driving.xls", "wph5v"), ("tax-study-1.xlsx", "2ehzt")):
        shutil.copy(next(folder.rglob(file)), case.path("data", file))
        case.emit("acquired", what="data", ok=True, url=f"https://osf.io/{guid}/", n_files=1, tables=[f"data/{file}"])
        ars.inspect_dataset(f"data/{file}")
    road = ars.forensics_data("data/driving.xls", "OMR Version", outcome="Diff All", id_columns=["Policy # (masked)"])
    lab = ars.forensics_data("data/tax-study-1.xlsx", "Cond", outcome="SumDeduction", id_columns=["P#"])
    copies = next(f for f in road["flags"] if f["test"] == "noisy-copies")
    moved = next(f for f in lab["flags"] if f["test"] == "disturbed-rows")["effect"]
    everyone, others, odd = moved["all_rows"], moved["without_them"], moved["only_them"]

    ars.proclaim("fabrica", say("reproduce the headline, then take the file apart", "先复算核心结果，再把文件拆开"))
    for sub in ("code", "out"):
        case.path(sub).mkdir(exist_ok=True)
    case.path("code", "odometer.py").write_text(ODOMETER, encoding="utf-8")
    subprocess.run([sys.executable, "code/odometer.py"], cwd=case.root, check=True)
    x = json.loads(case.path("out", "odometer.json").read_text())
    e, fonts, heaped = x["effect"], x["fonts"], x["thousands_before"]
    ars.reproduce(say("Extra miles reported when signing first", "先签名多报的里程"), 2427.8, round(e["difference"], 1),
                  reproduced_se=round(e["se"], 1), script="code/odometer.py", output="out/odometer.json")
    ars.reproduce(say("Expenses claimed, signing last minus first (dollars)", "报销额，后签名减先签名（美元）"), 4.35,
                  round(everyone["difference"], 2), reproduced_se=round(everyone["difference"] / everyone["t"], 2))
    ars.reproduce(say("The same without the ten disturbed rows", "同一结果，去掉十行被动过的数据"), 4.35, round(others["difference"], 2),
                  reproduced_se=round(others["difference"] / others["t"], 2))
    narrate("The published effect reproduces to the decimal. So the question is whether the customers do.",
            "论文的效应能精确复算出来。那么问题就只剩下：这些客户是不是真的。")
    ars.inflict_wound(
        "falsum", say("Half of the 13,488 customers are the other half with a random number added",
                      "13,488 位客户里，有一半是另一半加上随机数得来的"), "critical",
        say(f"The first odometer column is typed in two fonts: {fonts['Calibri']:,} numbers in Calibri, {fonts['Cambria']:,} in Cambria. Sort "
            f"each set and lay them side by side: at every one of the {fonts['Calibri']:,} ranks the Cambria number is larger, by {x['gap'][0]:.0f} "
            f"to {x['gap'][1]:.0f} miles. None of 200 random splits of the file comes close. Among policies with three cars, "
            f"{copies['issue'].split(' ')[0]} of {copies['issue'].split(' ')[2]} have a near-twin on all three odometers; chance allows "
            f"{copies['evidence']['expected']:.0f}. People round: {heaped['Calibri']:,} of the Calibri readings end in 000. Only "
            f"{heaped['Cambria']} of the Cambria ones do.",
            f"第一列里程表读数用了两种字体：Calibri 有 {fonts['Calibri']:,} 个，Cambria 有 {fonts['Cambria']:,} 个。各自排序后并排对照，全部 "
            f"{fonts['Calibri']:,} 个名次上 Cambria 的数都更大，差距在 {x['gap'][0]:.0f} 到 {x['gap'][1]:.0f} 英里之间。随机把文件一分为二 200 次，"
            f"没有一次能接近这种吻合。有三辆车的保单里，{copies['issue'].split(' ')[2]} 份中有 {copies['issue'].split(' ')[0]} 份能找到三个读数都极为"
            f"接近的另一份，而随机情况下只应有约 {copies['evidence']['expected']:.0f} 份。人会取整：Calibri 的读数里有 {heaped['Calibri']:,} 个以 "
            f"000 结尾，Cambria 只有 {heaped['Cambria']} 个。"),
        confidence=.99, evidence_kind="computation", artifacts=["code/odometer.py", "out/odometer.json", "out/forensics_data_driving.json"],
        remedy=say("The insurer's own export of the odometer readings.", "保险公司自己导出的里程表读数。"),
        investigation={
            "decision": "manipulation", "act_status": "fabrication",
            "act": say("Took one set of customers, added a random number up to 1,000 to each reading, and pasted the result in as new customers.",
                       "取一批客户，给每个读数加上不超过 1,000 的随机数，再当作新客户贴回表里。"),
            "attribution": say("The file does not say who did it, and this report does not either.", "文件看不出是谁做的，本报告也不下结论。"),
            "rebuttal": say("Noise added to protect privacy would blur each customer once. It would not turn one customer into two, or stop "
                            "the second one from rounding.",
                            "如果是为了保护隐私而加噪声，每位客户只会被模糊一次，不会一个变成两个，也不会让第二个人从此不再取整。"),
            "odds": {"fabrication": .99, "error": .01}})
    ars.inflict_wound(
        "falsum", say("The miles driven came out of a random number generator", "行驶里程出自随机数生成器"), "critical",
        say(f"Annual mileage piles up around a typical value and tails off. Here {x['cars']:,} cars are spread evenly from 0 to 50,000 miles, "
            f"and then there is nobody: the highest is {x['most']:,.0f}. A uniform distribution between 0 and 50,000 fits the first car of "
            f"all 13,488 policies (p = {x['uniform_p']:.2f}). A year later {x['thousands_after']} of the 13,488 readings end in 000, about "
            f"what chance gives. Before, it was {sum(heaped.values()):,}.",
            f"正常的年行驶里程会集中在某个常见值附近，再向两边递减。这里的 {x['cars']:,} 辆车却从 0 到 50,000 英里均匀分布，再往上一辆也没有，最高是 "
            f"{x['most']:,.0f}。用 0 到 50,000 的均匀分布去拟合全部 13,488 份保单的第一辆车，完全吻合（p = {x['uniform_p']:.2f}）。一年后的读数里只有 "
            f"{x['thousands_after']} 个以 000 结尾，和纯属巧合差不多，而之前有 {sum(heaped.values()):,} 个。"),
        confidence=.99, quote="The difference was 2,427.8 miles per car", location=say("Experiment 3", "实验 3"),
        evidence_kind="computation", artifacts=["code/odometer.py", "out/odometer.json"],
        investigation={
            "decision": "manipulation", "act_status": "fabrication",
            "act": say("Generated the second reading as the first plus a random number between 0 and 50,000.",
                       "第二次读数是用第一次读数加上 0 到 50,000 之间的随机数生成的。"),
            "rebuttal": say("A cap on implausible mileage would cut a tail. It would not flatten everything below it.",
                            "如果只是剔除了离谱的里程，被切掉的应当是尾巴，不会让下面的分布整个变平。"),
            "odds": {"fabrication": .99, "error": .01}})
    ars.inflict_wound(
        "falsum", say("In Experiment 1 the effect sits in rows that were moved", "实验 1 的效应集中在被挪动过的行里"), "critical",
        say(f"The sheet is sorted by participant number, except for a handful of rows. Excel keeps a record of the order in which it "
            f"calculates formulas, and in that record several of those rows still sit elsewhere: row 70 between rows 3 and 4, rows 67 and "
            f"72 between 17 and 18. Two participant numbers are also used twice. In these rows signing last raises claimed expenses by "
            f"${odd['difference']:.2f}. In the whole file it is ${everyone['difference']:.2f} (t = {everyone['t']:.1f}). Without them it is "
            f"${others['difference']:.2f} (t = {others['t']:.1f}).",
            f"表格按参与者编号排序，只有少数几行例外。Excel 会记住公式的计算顺序，在这份记录里，其中几行仍然待在别处：第 70 行原本夹在第 3 和第 4 行"
            f"之间，第 67 和第 72 行原本在第 17 和第 18 行之间。还有两个编号各用了两次。单看这些行，后签名的人多报 {odd['difference']:.2f} 美元；"
            f"整份数据是 {everyone['difference']:.2f} 美元（t = {everyone['t']:.1f}）；去掉它们只剩 {others['difference']:.2f} 美元"
            f"（t = {others['t']:.1f}）。"),
        confidence=.95, evidence_kind="computation", artifacts=["out/forensics_data_tax-study-1.json"],
        investigation={
            "decision": "manipulation", "act_status": "alteration",
            "act": say("Moved rows from one condition to another, or edited them, by hand.", "手工把几行从一组挪到另一组，或者直接改了它们。"),
            "attribution": say("A Harvard investigation that covered this paper and three others found research misconduct. The "
                               "researcher it named denies it.",
                               "哈佛大学对这篇和另外三篇论文的调查认定存在学术不端，被点名的研究者予以否认。"),
            "rebuttal": say("A sorting slip scatters rows without looking at their values. These are extreme, in opposite directions, and on "
                            "the convenient side each time.",
                            "排序失误不会挑数值。这几行却都是极端值，而且在两组里方向相反，每一次都对结论有利。"),
            "odds": {"alteration": .95, "error": .04}})
    ars.proclaim("forum", say("what happened when others tried", "别人重做的结果如何"))
    ars.field_notes(
        say("behavioural science", "行为科学"), say("The setting is an insurer's yearly form, on which customers report the odometer reading of each car.",
                                "研究场景是保险公司每年寄给客户的申报表，客户在上面填写每辆车的里程表读数。"),
        real_mechanism=say("In 2020 a team that included all five original authors ran the laboratory experiments again and found no effect of "
                           "where people sign.",
                           "2020 年，一个包括全部五位原作者在内的团队重做了实验室实验，没有发现签名位置有任何影响。"),
        sources=[PNAS_NOTICE, COLADA_98, COLADA_109, CRIMSON, KRISTAL])
    ars.proclaim("palatium", say("was it chance, or a choice", "是巧合还是有意为之"))
    ars.parry("abacus", say("The printed means follow from the posted files", "论文印出的均值与公开文件一致"))
    ars.proclaim("curia", say("the verdict", "裁决"), "error_or_fraud")
    reasons = {
        "fabrication": say("Copied customers and generated mileage, each shown by two independent traces in the same file.",
                           "客户是复制的，里程是生成的，同一份文件里各有两处互相独立的痕迹。"),
        "alteration": say("Experiment 1 holds rows that sat elsewhere when their formulas were entered, and they carry its result.",
                          "实验 1 里有几行在录入公式时位于别处，而结果正是靠它们撑起来的。"),
        "omission": say("No sign of a hidden study or a dropped group. Nobody has published a full list of what was run.",
                        "没有发现被隐瞒的实验或被删掉的分组，不过也没有人公布过完整的实验清单。"),
        "copying": say("The copies come from inside the file. Nothing points to another study's data.",
                       "复制的来源就在文件内部，没有迹象表明用了别人的数据。"),
        "error": say("A slip does not add noise to a copy, stop at 50,000 or choose which rows to move.",
                     "失误不会给副本加噪声，不会恰好停在 50,000，也不会挑着行来挪。"),
    }
    return finish(case, ars.pronounce_verdict(
        say("The insurance customers were manufactured in a spreadsheet, and the laboratory result rests on moved rows.",
            "保险客户是在电子表格里造出来的，实验室结果靠的是被挪动的行。"),
        say("Two experiments in one paper, two different methods of faking. The published numbers reproduce exactly, which shows how little "
            "a successful replication of the arithmetic proves. PNAS retracted the paper in 2021. Experiment 2 was not examined for this report.",
            "同一篇论文里的两项实验，用了两种不同的造假手法。论文的数字能精确复算出来，这恰好说明复算成功本身证明不了多少。PNAS 已在 2021 年撤回这篇论文。"
            "本报告没有检查实验 2。"),
        say("The insurer's original export, showing 13,488 separate customers with these readings.",
            "保险公司的原始导出文件，能证明确实有 13,488 位不同的客户填了这些读数。"),
        [say("Experiment 3 and Experiment 1 reproduce from the posted files", "实验 3 和实验 1 的结果都能用公开文件复算出来")],
        "fabricated", .99,
        say(f"Half of the insurance customers are copies of the other half with up to 1,000 miles added, and every car's yearly mileage was "
            f"drawn evenly between 0 and 50,000. In Experiment 1, ten disturbed rows carry the effect: without them it falls from "
            f"${everyone['difference']:.2f} to ${others['difference']:.2f}.",
            f"一半的保险客户是另一半的副本，每个读数加了不超过 1,000 英里；每辆车的年里程都是在 0 到 50,000 之间均匀抽取的。实验 1 的效应靠十行被动过的"
            f"数据撑着，去掉它们，差距从 {everyone['difference']:.2f} 美元降到 {others['difference']:.2f} 美元。"),
        {"fabrication": .99, "alteration": .95, "omission": .1, "copying": .02, "error": .01}, reasons))


def managers(lang: str, folder: Path) -> Case:
    """Without data: Giorcelli (2019), American Economic Review. Retracted in December 2026."""
    zh = lang == "zh"

    def say(en: str, cn: str) -> str:
        return cn if zh else en

    case, ars = begin("https://doi.org/10.1257/aer.20170619", lang)

    def narrate(en: str, cn: str) -> None:
        case.emit("narrate", who="sicarius", text=say(en, cn))

    ars.proclaim("classis", say("fetch the paper", "取论文"))
    shutil.copy(folder / "giorcelli-2019.pdf", case.path("paper", "giorcelli-2019.pdf"))
    case.emit("acquired", what="paper", ok=True, file="paper/giorcelli-2019.pdf", filetype="pdf")
    ars.proclaim("scriptorium", say("read the tables first", "先读表格"), "no_data")
    ars.read_paper("paper/giorcelli-2019.pdf")
    ars.mark_target(
        say("Italian firms that sent managers to the United States in the 1950s did better for at least fifteen years",
            "上世纪五十年代派管理人员赴美培训的意大利企业，此后至少十五年业绩都更好"),
        design=say("difference-in-differences after an unexpected budget cut", "利用一次意外的预算削减做双重差分"),
        table=say("Tables 1 and 2", "表 1 和表 2"),
        sample=say("6,065 firms, with balance sheets from five years before the program to fifteen years after",
                   "6,065 家企业，资产负债表从计划开始前五年到结束后十五年"),
        data_availability=say("The raw balance sheets are not public", "原始资产负债表没有公开"),
        paper_title="The Long-Term Effects of Management and Technology Transfers",
        decisive_test=say("Whether the printed tables are possible, and whether the archives hold what the paper describes",
                          "印出的表格在数学上是否可能，档案馆里是否真有论文所说的材料"))
    ars.proclaim("horreum", say("is there any data at all", "到底有没有数据"), "no_data")
    narrate("No raw data. Then the printed tables have to speak: a mean, a minimum and a maximum already limit the standard deviation.",
            "没有原始数据，那就让印出来的表格说话：有了均值、最小值和最大值，标准差的上限就定死了。")
    rows = firms()
    first = ars.table_forensics(say("Tables 1 and 2, spread against range", "表 1、表 2：标准差与取值范围"), summary_rows=rows)
    n = len(first["flags"])
    count = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")[n]
    top = first["flags"][0]["largest_possible"]
    groups = [("Plants per firm", "1.33", "1.25 1.45 1.62 1.10"), ("Employees per firm", "47.67", "41.27 59.89 66.47 31.32"),
              ("Annual sales", "1015.63", "915.63 945.78 1293.44 897.88"), ("Value added", "491.55", "507.55 558.41 633.28 359.30")]
    for (name, total, parts), cn in zip(groups, ("工厂数", "雇员数", "年销售额", "增加值"), strict=True):
        ars.table_forensics(say(f"Table 1, four groups of firms: {name}", f"表 1，四组企业合并：{cn}"),
                            groups=[{"n": k, "mean": m} for k, m in zip((809, 1190, 1625, 2441), parts.split(), strict=True)],
                            pooled={"n": 6065, "mean": total})
    cells = {(name, arm): v for name, *vals in (("Annual sales", 958.43, 1709.43, 954.67, 1679.19),)
             for arm, v in zip(("m1", "s1", "m2", "s2"), vals, strict=True)}
    second = ars.table_forensics(say("Table 2, standard errors", "表 2：标准误"), balance_rows=[
        dict(label=ARMS[2].split(",")[0] + ", annual sales", mean1=cells["Annual sales", "m1"], sd1=cells["Annual sales", "s1"], n1=SIZES[2],
             mean2=cells["Annual sales", "m2"], sd2=cells["Annual sales", "s2"], n2=SIZES[3], se="4.94")])
    need = second["flags"][0]["variance_the_controls_must_explain"]
    ars.inflict_wound(
        "abacus", say(f"{count.title()} standard deviations in Tables 1 and 2 cannot exist", f"表 1 和表 2 里有 {n} 个标准差不可能存在"), "high",
        say(f"Table 1 says that 6,065 firms had between 1 and 5 plants, 1.33 on average, with a standard deviation of 1.58. Put every firm at "
            f"one extreme or the other and the most you can get is {top:.2f}. Table 2 repeats the problem for plants in five of its six groups "
            f"and for productivity in two. No data are needed to see it: these numbers do not describe any set of firms.",
            f"表 1 写着：6,065 家企业各有 1 到 5 家工厂，平均 1.33 家，标准差 1.58。可是哪怕让每家企业都落在两个极端，标准差最多也只有 {top:.2f}。"
            f"表 2 的六组里，工厂数有五组出现同样的问题，生产率有两组。不需要任何数据就能看出来：世上没有一批企业能算出这些数字。"),
        confidence=.97, quote="the population of 6,065 Italian firms eligible to apply", location=say("Introduction", "引言"),
        evidence_kind="computation", artifacts=["out/ledger_01.json"],
        remedy=say("The firm-level file behind Table 1.", "表 1 背后的企业层面数据。"),
        investigation={
            "decision": "suspected_manipulation", "act_status": "fabrication",
            "rebuttal": say("The minimum and maximum could come from a trimmed sample. The paper does not say so, and one trimming rule would "
                            "have to explain two variables and seven groups.",
                            "也许最小值和最大值取自截尾后的样本。但论文没有这样说，而且同一条截尾规则要能同时解释两个变量和七个分组。"),
            "odds": {"fabrication": .6, "error": .35}})
    ars.inflict_wound(
        "abacus", say("A standard error in Table 2 is about 25 times too small", "表 2 有一个标准误小了约 25 倍"), "medium",
        say(f"For annual sales of firms that asked for machines, the printed spreads and group sizes put the standard error near 125. The table "
            f"prints 4.94. The regression has only region effects, and they would have to explain {need:.1%} of all differences in sales.",
            f"申请机器设备的企业，按印出的标准差和样本量推算，年销售额差异的标准误应在 125 左右，表里却是 4.94。这个回归只控制了地区，而地区要解释掉销售额 "
            f"{need:.1%} 的差异才行。"),
        confidence=.8, evidence_kind="computation", artifacts=[second["artifact"]],
        investigation={"decision": "unresolved", "odds": {"fabrication": .4, "error": .5}})
    ars.proclaim("forum", say("ask the archives", "去问档案馆"), "archive")
    narrate("The paper stands on documents from Italian archives. Somebody went to look for them.",
            "这篇论文的根基是意大利档案馆里的文件。已经有人去找过它们。")
    ars.field_notes(
        say("economic history", "经济史"), say("The setting is the U.S. productivity program in postwar Italy.", "研究场景是战后美国在意大利推行的生产率计划。"),
        institutions=say("The program was real and is well documented. Its own 1960 report counts the missions and who went on them.",
                         "这项计划确有其事，留下了不少记录。主办方 1960 年的报告列出了每一批赴美考察团和参加者。"),
        sources=[AER_NOTICE, CANTONI])
    notes = case.path("notes", "sources.md")
    notes.write_text(f"""# What the journal published, read on 26 December 2026

{AER_NOTICE}
- The editor no longer has confidence in the results and conclusions.
- Eleven document images were supplied; nine raised concerns. A font specialist reported on ten: nine contain text set in
  the digital era, and in the tenth some text was probably replaced.
- The editor obtained the originals behind two images. Neither matched.
- The author contests the retraction.

{CANTONI}
- The official report of 1960 lists 178 missions. 13 plausibly concerned management, with 360 participants, mostly workers.
- No evidence that the program was limited to five provinces.
- The application records and the balance sheets of the 6,065 firms could not be located in the archives cited.
""", encoding="utf-8")
    ars.inflict_wound(
        "falsum", say("Documents shown as 1950s originals are set in modern computer type", "作为五十年代原件展示的文件，用的是现代电脑字体"), "critical",
        say("The journal's editor sent images supplied by the author to an independent font specialist. The specialist's report covers ten of "
            "them. Nine contain text set in the digital era, and in the tenth some text was probably replaced. The editor also obtained the "
            "originals behind two images, and neither matched. This report relies on the published notice and did not examine the images.",
            "期刊主编把作者提供的图片交给独立的字体专家鉴定。专家的报告涉及其中十张：九张含有数字时代才排得出来的文字，第十张的部分文字很可能被替换过。"
            "主编还找到了其中两张对应的档案原件，两张都对不上。以上依据期刊公布的撤稿声明，本报告没有自行鉴定图片。"),
        confidence=.95, evidence_kind="source", artifacts=["notes/sources.md"], location=AER_NOTICE.split(" https")[0],
        investigation={
            "decision": "manipulation", "act_status": "alteration",
            "act": say("Historical documents were typeset on a computer, or had their text replaced.", "历史文件是用电脑重新排版的，或者被替换了文字。"),
            "attribution": say("The notice does not say who made the images. The author contests the retraction.",
                               "撤稿声明没有说图片是谁制作的。作者对撤稿提出异议。"),
            "rebuttal": say("A clean transcript would be innocent if it were labelled as one, and it would match the original.",
                            "如果只是誊清的抄件并且写明了，那没有问题，但内容也应当与原件一致。"),
            "odds": {"alteration": .95, "error": .04}})
    ars.inflict_wound(
        "mundus", say("The program's own records show a different program", "计划的官方记录与论文说的不是一回事"), "critical",
        say("The paper has 1,275 managers from five provinces trained in the United States. A comment in the same journal went back to the "
            "official 1960 report: of 178 missions, 13 plausibly concerned management, with 360 participants, most of them workers. It found "
            "no trace of a limit to five provinces, which is the experiment the whole paper rests on.",
            "论文说有五个省的 1,275 名管理人员赴美受训。同一期刊发表的评论文章核对了 1960 年的官方报告：178 批考察团里，可能与管理有关的只有 13 批，共 "
            "360 人，而且多数是工人。评论也没有找到计划只限五个省的任何记录，而整篇论文的识别策略恰恰建立在这一点上。"),
        confidence=.9, evidence_kind="source", artifacts=["notes/sources.md"], location=CANTONI.split(" https")[0],
        investigation={"decision": "manipulation", "act_status": "fabrication", "odds": {"fabrication": .88, "error": .08}})
    ars.inflict_wound(
        "speculum", say("Nobody else can find the 6,065 balance sheets", "别人找不到那 6,065 家企业的资产负债表"), "high",
        say("The same comment looked for the firms' applications and balance sheets in the archives the paper cites and could not locate them. "
            "Without them no number in the paper can be checked.",
            "同一篇评论到论文注明的档案馆查找企业的申请材料和资产负债表，都没有找到。没有这些材料，论文里的任何数字都无从核对。"),
        confidence=.85, evidence_kind="source", artifacts=["notes/sources.md"], location=CANTONI.split(" https")[0],
        investigation={"decision": "suspected_manipulation", "act_status": "fabrication", "odds": {"fabrication": .8, "error": .1}})
    ars.proclaim("curia", say("the verdict", "裁决"), "error_or_fraud")
    reasons = {
        "fabrication": say("Tables with impossible entries, records nobody else can locate, and a program that its organisers describe differently.",
                           "表格里有不可能存在的数字，原始记录别人找不到，主办方对这项计划的记载也与论文不同。"),
        "alteration": say("An independent specialist found digital-era type in nine of ten images of historical documents.",
                          "独立专家在十张历史文件图片中的九张里发现了数字时代的字体。"),
        "omission": say("Nothing here turns on a hidden result, and without the raw data a dropped sample could not be tested.",
                        "目前的证据都与隐瞒结果无关；没有原始数据，也无法检验是否删过样本。"),
        "copying": say("No sign that the figures come from another study. Only the main tables were compared.",
                       "没有迹象表明数字来自别的研究，不过只比对过主要表格。"),
        "error": say("Slips could explain a wrong table entry. They do not typeset a 1950s letter on a modern computer.",
                     "笔误可以解释个别表格数字，却不会用现代电脑排出一封五十年代的信。"),
    }
    return finish(case, ars.pronounce_verdict(
        say("The tables contain numbers no set of firms can produce, and the documents behind them do not hold up.",
            "表格里有任何企业样本都算不出的数字，支撑它们的历史文件也站不住脚。"),
        say("The arithmetic comes from the printed page alone, and anyone could have done it in 2019. The findings on images and archives belong to "
            "the journal and to the published comment. The American Economic Review retracted the paper in December 2026 because its editor no "
            "longer had confidence in the results. The author contests the retraction.",
            "算术部分只用到印出来的表格，2019 年任何人都可以做。关于图片和档案的发现属于期刊和已发表的评论。《美国经济评论》在 2026 年 12 月撤回了这篇论文，"
            "理由是主编对其结果不再有信心。作者对撤稿提出异议。"),
        say("The original documents and the firm-level file, open to an independent reader.", "向独立第三方开放原始文件和企业层面的数据。"),
        [say("The group averages in Table 1 add up to the overall averages", "表 1 各组均值能合并出总体均值"),
         say("The numbers of applicants add up to 6,065", "各组企业数加起来正好是 6,065")],
        "fabricated", .93,
        say(f"{count.title()} standard deviations in the first two tables are mathematically impossible. According to the journal, nine of ten document images "
            "contain digital-era type, and a published comment could not find the archival records or the program the paper describes. The "
            "author contests the retraction.",
            f"前两张表里有 {n} 个标准差在数学上不可能存在。期刊称，十张文件图片中有九张含有数字时代的字体；已发表的评论也没能在档案中找到论文所用的记录，"
            "以及论文所描述的那种计划。作者对撤稿提出异议。"),
        {"fabrication": .9, "alteration": .95, "omission": .15, "copying": .05, "error": .05}, reasons))


def miles(case: Case, lang: str, out: Path) -> None:
    """The README's picture: a year of driving that is flat up to 50,000 miles and then stops."""
    x, zh = json.loads(case.path("out", "odometer.json").read_text()), lang == "zh"
    left, base, step, tall = 40, 300, 30, 170 / max(x["bins"])
    ink, grey, blue = "#2b2620", "#6b6459", "#1f3a7a"
    words = ((f"{x['cars']:,} 辆车一年各开了多少英里", "数据来自一篇已撤稿的 PNAS 论文，每根柱子代表 2,500 英里", f"开得最多的一辆：{x['most']:,.0f} 英里",
              "再往上，一辆也没有") if zh else
             (f"How far {x['cars']:,} cars drove in a year", "Data behind a retracted PNAS paper. Each bar covers 2,500 miles.",
              f"The most anyone drove: {x['most']:,.0f} miles", "Beyond that, nobody"))
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 350" role="img" aria-label="{words[0]}" '
           'font-family="Georgia, \'Songti SC\', \'Noto Serif CJK SC\', SimSun, serif">',
           '<rect width="920" height="350" rx="8" fill="#fbf8f1"/>',
           f'<text x="{left}" y="42" font-size="22" font-weight="700" fill="{ink}">{words[0]}</text>',
           f'<text x="{left}" y="66" font-size="14" fill="{grey}">{words[1]}</text>']
    for i, n in enumerate(x["bins"]):
        if n:
            h = n * tall
            svg.append(f'<path fill="{blue}" d="M{left + i * step + 1} {base}v-{h - 4:.1f}q0-4 4-4h{step - 10}q4 0 4 4v{h - 4:.1f}z"/>')
            if i in (0, 10):
                svg.append(f'<text x="{left + (i + .5) * step}" y="{base - h - 7:.0f}" font-size="12" text-anchor="middle" fill="{grey}">{n:,}</text>')
    edge = left + 20 * step
    svg += [f'<path d="M{left} {base + .5}H{left + 28 * step}" stroke="{ink}"/>',
            f'<path d="M{edge + .5} {base}V110" stroke="{ink}" stroke-dasharray="3 3"/>',
            f'<text x="{edge + 10}" y="122" font-size="14" fill="{ink}">{words[2]}</text>',
            f'<text x="{edge + 10}" y="{base - 14}" font-size="14" fill="{ink}">{words[3]}</text>']
    svg += [f'<text x="{left + k * 4 * step}" y="{base + 22}" font-size="13" text-anchor="middle" fill="{grey}">{k * 10000:,}</text>' for k in range(8)]
    out.write_text("\n".join([*svg, "</svg>"]) + "\n", encoding="utf-8")


REPORTS = {"with-data": signing, "without-data": managers}


def media(cases: dict[str, Case], lang: str) -> None:
    """Copy the reports, put a page of each side by side for the README, and draw its chart."""
    import pymupdf
    from PIL import Image

    out, pages = ROOT / "docs" / "media" / lang, []
    for name, case in cases.items():
        shutil.copy(case.path("tabula.pdf"), out / f"report-{name}.pdf")
        doc = pymupdf.open(case.path("tabula.pdf"))
        ruling = next(i for i, p in enumerate(doc) if i and ("每种情形的概率和理由" if lang == "zh" else "Probability of each explanation") in p.get_text())
        pages.append(doc[ruling if pages else 0].get_pixmap(dpi=110))  # one title page, one ruling
    w, h, edge = pages[0].width, pages[0].height, 18
    sheet = Image.new("RGB", (2 * w + 3 * edge, h + 2 * edge), "#d9d3c4")
    for i, p in enumerate(pages):
        sheet.paste(Image.frombytes("RGB", (p.width, p.height), p.samples), (edge + i * (w + edge), edge))
    miles(cases["with-data"], lang, out / "miles.svg")
    sheet.save(out / "report.jpg", quality=86, optimize=True, progressive=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", default="real-cases", type=Path)
    ap.add_argument("--media", action="store_true", help="refresh the README's sample reports")
    args = ap.parse_args()
    for language in ("en", "zh"):
        hunts = {name: hunt(language, args.folder) for name, hunt in REPORTS.items()}
        if args.media:
            media(hunts, language)
        for hunt in hunts.values():
            print(language, hunt.root)
