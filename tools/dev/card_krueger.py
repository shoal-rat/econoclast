"""Private, reproducible check of Card & Krueger (AER 1994), p. 780.

Run from the project root with .venv/bin/python -B tools/dev/card_krueger.py.
Only the public survey archive is downloaded. Never execute archive code.
The table targets below were read visually from the published article.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

PAPER = "https://davidcard.berkeley.edu/papers/min-wage-ff-nj.pdf#page=10"
INDEX = "https://davidcard.berkeley.edu/data_sets.html"
DATA = "https://davidcard.berkeley.edu/data_sets/njmin.zip"
TITLE = "Card & Krueger (1994), American Economic Review 84(4), 772–793"
# Table 3 column iii (rows 3–5), Table 4 column i. Published target and standard error.
TARGETS = {"all": (2.76, 1.36), "paired": (2.75, 1.34), "temp_zero": (2.51, 1.35),
           "wage_sample": (2.33, 1.19)}
LABELS = {"all": "表 3 行 3，各期可用门店", "paired": "表 3 行 4，平衡样本",
          "temp_zero": "表 3 行 5，临时关闭置零", "wage_sample": "表 4 列 i，有工资记录或永久关闭",
          "pt40": "兼职权重 0.4", "pt60": "兼职权重 0.6",
          "no_mgr": "不计经理", "no_shore": "排除新泽西海岸门店"}


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def source(root):
    path = root / "source" / "njmin.zip"
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        import httpx

        response = httpx.get(DATA, timeout=40)
        response.raise_for_status()
        path.write_bytes(response.content)
    return path


def calculate():
    """Execute from the new case. This path can also be rerun independently offline."""
    blob = Path("data/njmin.zip").read_bytes()
    with ZipFile(BytesIO(blob)) as archive:
        raw = archive.read("public.dat")
        members = [{"path": item.filename, "bytes": item.file_size,
                    "archive_date": "-".join(f"{v:02d}" for v in item.date_time[:3])}
                   for item in archive.infolist() if not item.is_dir()]
    # Whitespace fields from check.sas INPUT, zero indexed here. Dot means missing.
    d = pd.read_csv(BytesIO(raw), sep=r"\s+", na_values=["."], header=None)
    if d.shape != (410, 46) or d.duplicated().any() or d.duplicated([3, 0]).any():
        raise ValueError("Check file layout or restaurant identifiers")
    nj, status = d[3], d[28]
    store = nj * 1000 + d[0]
    temporary = status.isin([2, 4, 5])
    before = d[11] + .5 * d[12] + d[13]
    after = d[31] + .5 * d[32] + d[33]
    if not (after[status == 3].eq(0).all() and after[temporary].isna().all()):
        raise ValueError("Re-check closure coding")
    paired = before.notna() & after.notna()
    wages = paired & ((status == 3) | (d[14].notna() & d[34].notna()))
    zero = after.mask(temporary, 0)
    panels = []
    summaries = {}

    def add(name, b, a, eligible=None):
        if eligible is not None:
            b, a = b.where(eligible), a.where(eligible)
        cells, changes = {}, {}
        for state, tag in enumerate(["PA", "NJ"]):
            sub = nj == state
            cells[tag] = [{"n": int(x[sub].count()), "mean": float(x[sub].mean())} for x in (b, a)]
            changes[tag] = cells[tag][1]["mean"] - cells[tag][0]["mean"]
        coefficient = changes["NJ"] - changes["PA"]
        summary = {"means": cells, "change": changes, "did": coefficient,
                   "stores": int((b.notna() | a.notna()).sum())}
        if b.notna().equals(a.notna()):
            # Independent verification of balanced difference-in-means standard errors.
            delta = a - b
            summary["paired_unpooled_se"] = float(np.linalg.norm(delta.groupby(nj).sem()))
        summaries[name] = summary
        for post, outcome in enumerate((b, a)):
            panels.append(pd.DataFrame({"variant": name, "store": store, "nj": nj, "post": post,
                                        "nj_post": nj * post, "fte": outcome}).dropna())

    add("all", before, after)
    add("paired", before, after, paired)
    add("temp_zero", before, zero, before.notna() & zero.notna())
    add("wage_sample", before, after, wages)
    # Table 5 motivates these perturbations. Apply them to Table 3's contrast.
    for name, weight in [("pt40", .4), ("pt60", .6)]:
        add(name, d[11] + weight * d[12] + d[13], d[31] + weight * d[32] + d[33])
    add("no_mgr", d[11] + .5 * d[12], d[31] + .5 * d[32])
    add("no_shore", before, after, d[9] == 0)
    pd.concat(panels).to_csv("data/stacked.csv", index=False)

    # Influence scan on whole paired stores, never deleting an observation from the headline fit.
    delta = (after - before).dropna()
    group = nj[delta.index]
    mu = delta.groupby(group).transform("mean")
    n = delta.groupby(group).transform("size")
    deletion = summaries["paired"]["did"] + (2 * group - 1) * (mu - delta) / (n - 1)
    pd.DataFrame({"store_removed": store[delta.index], "did": deletion}).to_csv("out/leave_one.csv", index=False)
    base = summaries["all"]
    results = {
        "publication": PAPER, "edition": TITLE, "data": DATA,
        "archive": {"path": "data/njmin.zip", "bytes": len(blob), "members": members},
        "sheet_id_count": int(d[0].nunique()), "store_count": int(store.nunique()),
        "repeated_sheet_numbers": d[0][d[0].duplicated()].tolist(),
        "status2_counts": status.value_counts().sort_index().to_dict(),
        "designs": summaries,
        "row3_round_each_state_change_first": round(base["change"]["NJ"], 2) - round(base["change"]["PA"], 2),
        "paired_leave_one_range": [float(deletion.min()), float(deletion.max())],
        "additive_nj_trend_to_zero": base["did"],
        "additive_nj_trend_to_one_fte": base["did"] - 1,
    }
    save(Path("out/arithmetic.json"), results)


def run():
    from econoclast.arsenal.tools import Arsenal
    from econoclast.case import Case
    from econoclast.viae import SpecConfig

    root = Path("dist/real-audit/card").resolve()
    path = source(root)
    os.environ.update(ECONOCLAST_HOME=str(root), ECONOCLAST_REGION_GUARD="0",
                      MPLCONFIGDIR=str(root / "mpl-cache"), PYTHONDONTWRITEBYTECODE="1")
    case = Case.create(paper=PAPER, data=DATA, lang="zh", note="本地独立计算，无实时 LLM 调查。")
    a = Arsenal(case)
    shutil.copyfile(path, case.path("data/njmin.zip"))
    shutil.copyfile(__file__, case.path("code/card_krueger.py"))
    env = {"Python": platform.python_version(),
           **{pkg: version(pkg) for pkg in ("econoclast", "pandas", "numpy", "statsmodels", "scipy")}}
    source_note = (
        f"{TITLE}\n{PAPER}\n{INDEX}\n{DATA}\n"
        "目视读表记录，仅录数值。正式版 p.780 表 3 列 iii，第 3 行 2.76 (1.36)，"
        "第 4 行 2.75 (1.34)，第 5 行 2.51 (1.35)。表 4 列 i 为 2.33 (1.19)。\n"
        "公开包 read.me 关联专著第 2 章，未将 1997 年归档文件认定为 1994 年排版使用的原始版本。\n"
    )
    case.path("paper/observations.txt").write_text(source_note, encoding="utf-8")
    a.mark_target("AER 表 3 两州就业变化之差为每店 +2.76 FTE。", "2×2 DiD", "p.780, Table 3 (iii), row 3",
                  2.76, 1.36, "FTE/store", "NJ × post", "NJ and eastern PA fast food, 1992",
                  "difference of changes in means", DATA, TITLE)
    command = [sys.executable, "-B", "code/card_krueger.py", "--calculate"]
    subprocess.run(command, cwd=case.root, check=True)
    stats = json.loads(case.path("out/arithmetic.json").read_text())
    designs = stats["designs"]
    cfg = {"data": "data/stacked.csv", "outcome": "fte", "treatment": "nj_post",
           "required_controls": ["nj", "post"], "cluster": ["store"],
           "sample_filters": [f"variant == '{key}'" for key in LABELS],
           "preferred_sign": 1, "min_effect": 1, "effect_unit": "FTE/store"}
    spec = case.path("spec.yaml")
    spec.write_text(SpecConfig.from_dict(cfg).to_yaml(), encoding="utf-8")
    readout = a.mille_viae(cfg)
    if not readout["ok"]:
        raise RuntimeError(readout["message"])
    cli = [sys.executable, "-B", "-m", "econoclast", "replicate", "spec.yaml", "-o", "cli"]
    process = subprocess.run(cli, cwd=case.root, capture_output=True, text=True)
    case.path("out/replicate.log").write_text(process.stdout + process.stderr, encoding="utf-8")
    process.check_returncode()
    curve = json.loads(case.path("out/viae.json").read_text())["spec_curve"]
    if curve != json.loads(case.path("cli/viae.json").read_text())["spec_curve"]:
        raise RuntimeError("CLI and Arsenal diverged")
    if len(curve["results"]) != len(LABELS) or curve["failures"]:
        raise RuntimeError("Incomplete grid")
    rows = []
    scope_notes = []
    for key, result in zip(LABELS, curve["results"], strict=True):
        direct = designs[key]["did"]
        if result["spec"]["filter"] != f"variant == '{key}'" or abs(direct - result["coef"]) > 1e-8:
            raise RuntimeError(f"Unmatched regression and arithmetic: {key}")
        printed = TARGETS.get(key)
        rows.append({"variant": key, "label": LABELS[key], "publication": printed,
                     "n_stores": designs[key]["stores"], "n_observations": result["n"],
                     "estimate": direct, "cluster_se": result["se"], "ci95": result["ci95"], "p": result["p"]})
        if printed:
            rec = a.reproduce(
                LABELS[key], printed[0], direct, printed[1], result["se"],
                script="code/card_krueger.py", inputs=["data/njmin.zip", "paper/observations.txt", "spec.yaml"],
                output="out/arithmetic.json", command=" ".join(command) + " && " + " ".join(cli),
                environment=str(env), seed="deterministic full grid", tolerance=.005,
                note="四格均值重算。SE 另按门店聚类，见 cli/viae.json。match 为数值近似，不能证明末位一致。")
            if not rec.get("traceable"):
                scope_notes.append(f"{LABELS[key]} 复算记录不完整")

    base = designs["all"]
    headline = f"每店两州相对变化为 +{base['did']:.6f} FTE，方向一致，末位有别。"
    identification = "两州两期无法检验平行趋势，也无法从两个州可靠推断州级冲击的不确定性。"
    scope = "1992 年新泽西和宾州东部受访快餐门店，不能直接外推全国、其他行业、长期就业或福利。"
    alternative = "跨州景气、季节性、样本构成或调查口径变化也可能产生就业差。"
    falsifier = (f"若无政策时新泽西相对宾州的差异趋势超过每店 {base['did']:.4f} FTE，"
                 "净效应将转负。应以额外政策前波次和独立工资单验证。")
    precision = "门店聚类区间只反映指定模型下的门店层面误差。各设定重复使用相同资料。"
    reviewed = a.review_claim(
        "quantitative", {"direction": headline, "magnitude": f"8 个设定范围 {curve['summary']['min_coef']:.3f}"
                         f" 至 {curve['summary']['max_coef']:.3f} FTE。1 FTE 是本次说明性门槛。",
                         "identification": identification, "policy_scope": scope},
        alternative, falsifier, precision,
        "目视查阅正式版表格，脚本独立计算四格均值和回归，两者数值一致。没有机器核验全文或独立同行复核。")
    if not reviewed.get("recorded"):
        scope_notes.append("主张复核记录不完整")
    issue = a.inflict_wound(
        "speculum", "公开数据的末位差异仍待解释", "info",
        "全可用样本的相对变化直接保留两位为 2.75。若先对州内变化分别舍入再相减，可得 2.76。"
        "但此路径的宾州变化为 −2.17，表内印为 −2.16，故不能据此锁定计算顺序。",
        evidence_kind="computation", artifacts=["code/card_krueger.py", "paper/observations.txt",
                                                 "data/njmin.zip", "out/arithmetic.json", "cli/viae.json"],
        classification="reasonable_dispute", investigation={
            "hypotheses": {
                "error": {"prediction": "舍入阶段或发布版差异可造成小偏差。",
                          "test": "对比州内先舍入与最终一次舍入，见 arithmetic.json。",
                          "support": "两种顺序相差 0.01。", "against": "同一顺序不能同时匹配所有印刷格。", "strength": "weak"},
                "selection": {"prediction": "改变入样标准可能改变报告量级。",
                              "test": "表 3 行 3–5 与表 4 列 i 分开计算。",
                              "support": "不同口径的点估计有差别。", "against": "这些口径已在文中列示。", "strength": "none"},
                "manipulation": {"prediction": "需要核验到明确、定向的原始记录改动及意图证据。",
                                 "test": "查公开包字段、重复编号和关闭编码。",
                                 "support": "无直接证据。", "against": "保留所有原始行即可得到相近量级。", "strength": "none"}},
            "act": "公开版四格均值之差与印刷末位不同。", "decision": "unresolved",
            "attribution": "无法定位到具体人员或加工环节。", "intent": "无法推断。",
            "limits": "缺乏原始制表脚本、版本链和可用的校准基准。", "change": "核对同版制表输入、舍入顺序和输出日志。"})
    if not issue.get("verified"):
        scope_notes.append("末位差异的材料覆盖有限")
    report = a.pronounce_verdict(headline, " ".join([identification, scope, precision]), falsifier,
                                ["方向在所列口径下保持为正。", "这一观察不能判定任何人的诚信。"])
    case.update_meta(status="done")
    summary = {"case": str(case.root.relative_to(root)), "computed_utc": datetime.now(timezone.utc).isoformat(),
               "environment": env, "paper": PAPER, "edition": TITLE, "data": DATA,
               "archive": stats["archive"], "table_note": {"path": "paper/observations.txt", "line": 5},
               "script": {"path": "code/card_krueger.py", "bytes": case.path("code/card_krueger.py").stat().st_size},
               "rows": rows, "audit_gaps": [*report.get("gaps", []), *scope_notes],
               "mechanism_bounds": issue.get("probability"),
               "cli_arsenal_equal": True, "arithmetic_regression_equal_within": 1e-8}
    save(case.path("out/comparison.json"), summary)
    save(root / "summary.json", summary)
    report_text(root, summary, stats)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def report_text(root, summary, stats):
    rows = summary["rows"]
    ref = rows[0]
    primary = ref["estimate"]
    cells = stats["designs"]["all"]["means"]
    path = summary["case"]
    lo, hi = stats["paired_leave_one_range"]
    lines = [
        "# Card 与 Krueger（1994）公开资料复算", "",
        f"**两州相对变化为每店 +{primary:.6f} FTE。** 正式版印为 +2.76，直接保留两位为 +{primary:.2f}。"
        "方向和量级接近。两州两期数据无法单独证明因果关系或判断作者意图。", "",
        f"目视核对[正式版 p.780 表 3、表 4]({PAPER})。数据来自[作者公开目录]({INDEX})的"
        f"[调查包]({DATA})。归档中的 read.me 对应专著第 2 章。未确认该公开版本与制表所用版本一致。"
        "没有留存论文全文，也没有把早期工作论文或演示回放当作正式版。", "",
        "## 样本与计算", "",
        "按 check.sas 的变量顺序读取 public.dat，点号为缺失。每店 FTE 为全职员工人数、经理人数和"
        "半数兼职员工人数之和。永久关闭 6 家计零，临时关闭 4 家通常视作缺失。"
        "410 条记录中编号 407 在两州各出现一次。用州和编号组合识别门店，保留两条记录。", "",
    ]
    for tag in ("NJ", "PA"):
        b, a = cells[tag]
        lines.append(f"- {tag} 政策前 {b['mean']:.6f}（{b['n']} 店），政策后 {a['mean']:.6f}（{a['n']} 店），"
                     f"变化 {a['mean'] - b['mean']:+.6f}。")
    lines.extend(["", "各州变化先保留两位后相减可得 0.59 − (−2.17) = 2.76，"
                  "但表中宾州变化为 −2.16。这个算例只说明计算顺序可能影响末位。原始制表过程尚未核实。", "",
                  "| 口径 | 门店 | 店次 | 原表（SE） | 复算 | 门店聚类 SE | 近似 95% 区间 |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for row in rows:
        printed = row["publication"]
        label = f"{printed[0]:.2f} ({printed[1]:.2f})" if printed else "扩展"
        lines.append(f"| {row['label']} | {row['n_stores']} | {row['n_observations']} | {label} | "
                     f"{row['estimate']:.5f} | {row['cluster_se']:.4f} | "
                     f"[{row['ci95'][0]:.3f}, {row['ci95'][1]:.3f}] |")
    above = sum(r["ci95"][0] > 1 for r in rows)
    positive = sum(r["ci95"][0] > 0 for r in rows)
    lines.extend(["", f"以政策前新泽西每店均值为分母，相对变化约 {primary / cells['NJ'][0]['mean']:.2%}。"
                  f"按门店聚类，{positive}/8 个区间下限高于零，{above}/8 个区间下限高于 1 FTE。"
                  "点估计超过门槛不代表能够排除更小的实际增幅。", "",
                  "四格均值的双重差分与含州、波次和交互项的回归逐项吻合。"
                  "前四行分别对应论文标出的样本。表 4 列 i 以两期工资齐全或永久关闭且有就业变化的门店估算。"
                  "其余设定借用表 5 的敏感性思路，应用于表 3 的两州均值差，未复刻表 5 的原回归。"
                  "各行标准误自行按门店聚类，未宣称重现原表的推断方法。", "",
                  "## 可证伪的边界", "",
                  f"- 各设定均高于说明性门槛每店 1 FTE。平衡样本逐店剔除后的估计范围为 [{lo:.4f}, {hi:.4f}]。"
                  "不同口径可能改变目标总体，不能把设定占比当作因果概率。",
                  f"- 若未受政策影响时新泽西相对宾州本会多增长 δ FTE，调整后为 {primary:.6f} − δ。"
                  f"δ 超过 {primary-1:.6f} 时低于 1 FTE，超过 {primary:.6f} 时转负。"
                  "这些是反事实临界值，现有两期记录不足以判断它们有多可能。",
                  "- 需要更多政策前波次、独立工资单和可比地区排查差异景气、季节性及样本构成。"
                  "州级政策只有一个处理州、一个比较州，门店聚类不能处理州级共同冲击。"
                  "结论限于 1992 年两地受访快餐门店，无法直接外推全国、其他行业、长期就业和福利。",
                  "- 缺乏机制校准，三项区间均为 [0,1]。没有清白或造假判定。"
                  "本次复算比较采用 0.005 FTE 的绝对容差。", "",
                  "## 复查", "",
                  f"计算时间 {summary['computed_utc']}。本次是确定性脚本实跑，无实时模型调用。"
                  "复算脚本通过 Python 子进程执行，不经 Fabrica，故其观察字段为 False。"
                  f"核查范围限制为 {', '.join(summary['audit_gaps'])}。", "",
                  f"- [逐项结果和环境]({path}/out/comparison.json) · [四格明细与输入清单]({path}/out/arithmetic.json)",
                  f"- [完整曲线]({path}/out/viae.json) · [逐店剔除]({path}/out/leave_one.csv) · [命令日志]({path}/out/replicate.log)",
                  f"- [案卷报告]({path}/tabula.html) · [运行脚本]({path}/code/card_krueger.py) · [设定]({path}/spec.yaml)",
                  f"- 调查包 `data/njmin.zip` 共 {summary['archive']['bytes']} 字节，未执行包内代码。"
                  "正式版读表记录见案卷 `paper/observations.txt` 第 5 行。",
                  "", "在项目根目录运行 `.venv/bin/python -B tools/dev/card_krueger.py`。首次需要公开调查包，"
                  "已缓存时离线执行。每次新建案卷，更新最近一次的摘要。"])
    (root / "RESULT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--calculate"]:
        calculate()
    elif not sys.argv[1:]:
        run()
    else:
        raise SystemExit("Run from project root without arguments.")
