# 真实案例

[English](real-cases.md)

README 里用来考验检测程序的，都是后来被撤稿或被所在大学否认的论文。这一页写清楚每个案子目前知道些什么、由谁查明、谁有异议，以及检测程序单凭自己能看出什么。

有三条原则。只收期刊或大学已经正式处理的论文。只说论文或数据有什么问题，至于是谁做的，以官方结论为准。作者如有异议，一律写明。

## 自己重跑一遍

```bash
git clone https://github.com/shoal-rat/econoclast && cd econoclast
uv venv && uv pip install -e ".[dev,pdf]"
.venv/bin/python tools/dev/real_cases.py        # 下载到 ./real-cases
```

签名实验的文件由脚本从 OSF 下载。截止日期实验的文件在 Data Colada 的 [ResearchBox 7135](https://researchbox.org/7135)（CC BY 4.0），请用浏览器下载，解压到 `real-cases/`。印刷表格里的数字已经写在脚本里。

检测程序不调用模型，不花 token，也不会去读论文正文、新闻或这个页面。

## 先签名，人就更诚实

Shu、Mazar、Gino、Ariely 与 Bazerman（2012），“Signing at the beginning makes ethics salient and decreases dishonest self-reports in comparison to signing at the end”，*PNAS*。[doi:10.1073/pnas.1209746109](https://doi.org/10.1073/pnas.1209746109)

**现状。** 2021 年撤稿（[声明](https://doi.org/10.1073/pnas.2115397118)）。2020 年，一个包括全部五位作者在内的团队发表了六项研究，没能重复出实验室结果（[论文](https://doi.org/10.1073/pnas.1911695117)），同时公开了原始数据。

**保险公司实验。** 证据最早见于 [Data Colada 98](https://datacolada.org/98)。检测程序在公开文件里标出：

- `mixed-fonts`：第一列里程表读数，6,744 个是 Calibri 字体，6,744 个是 Cambria。各自排序后并排对照，每个名次都只差 6 到 986 英里。
- `noisy-copies`：649 份有三辆车的保单里，549 份能找到三个读数都极为接近的另一份。随机情况下大约只有 6 份。
- `flat-change`：一年的行驶里程从 0 到 50,000 英里均匀分布，到此为止。
- `vanished-rounding`：起初有 1,397 个读数以 000 结尾，一年后只剩 10 个。

**实验 1。** 证据最早见于 [Data Colada 109](https://datacolada.org/109)。哈佛大学对这篇和另外三篇论文的调查[认定存在学术不端](https://www.thecrimson.com/article/2024/3/15/gino-harvard-investigation-report)；其中对这一篇，委员会是[二比一](https://poetsandquants.com/2024/03/14/harvard-business-schools-damning-unsealed-report-on-francesca-gino/)的意见。被点名的研究者否认有任何不端。检测程序标出了顺序错乱的行、各用了两次的两个编号，以及 Excel 仍按旧位置计算公式的几行。涉及的十行里，两组相差 19.35 美元；整份文件相差 4.35 美元（t = 3.3）；去掉这十行，只剩 2.32 美元（t = 1.9）。

实验 2 只有轻微提示，我们不对它下任何结论。

## 设个截止日期就能治拖延

Ariely 与 Wertenbroch（2002），“Procrastination, deadlines, and performance: Self-control by precommitment”，*Psychological Science*。

**现状。** 2026 年 9 月应 Wertenbroch 请求撤稿（[Retraction Watch](https://retractionwatch.com/2026/09/03/procrastination-study-duke-dan-ariely-psychological-science-data-colada-tampering-retraction/)）。Ariely 表示数据不可信，但说不清是怎么造成的。Wertenbroch 表示自己从未接触过数据。

**成绩单。** 证据最早见于 [Data Colada 139](https://datacolada.org/139)。`retyped-totals` 找出了 91 个总评成绩中 78 个所服从的公式，并列出不符合的 13 个，每个都恰好差 4、6、10 或 20 分。在自己设定截止日期的学生里，按公开文件，把日期分散开的人高出 3.8 分（t = 3.2）；按公式改回去，他们反而低 1.4 分（t = −1.0）。

**校对实验。** 证据最早见于 [Data Colada 138](https://datacolada.org/138)，同时发表的还有 Hyndman 与 Bisin 的重复实验，没有发现原来的效应。检测程序标出九对参与者，三篇文章里找出的错误数完全相同，编号总是相差 10（`answer-twins`）；估计的分钟数没人取整（`unrounded-guesses`）；同一批人的三次测量几乎互不相关（`unrelated-repeats`）。

## 派经理去美国取经

Giorcelli（2019），“The long-term effects of management and technology transfers”，《美国经济评论》109(1)。[doi:10.1257/aer.20170619](https://doi.org/10.1257/aer.20170619)

**现状。** 2026 年 12 月撤稿（[声明](https://www.aeaweb.org/articles?id=10.1257/aer.2026notice)）。主编给出两条理由。第一，同期刊出的 [Cantoni 评论](https://www.aeaweb.org/articles?id=10.1257/aer.20250473)指出，史料不支持论文关于历史背景的三项说法。第二，作者提供的档案图片真实性存在严重疑问：字体专家检查了十张，在其中九张里发现了数字时代的文字。**作者对撤稿提出异议。**

**印出来的表格说明了什么。** 这部分是我们自己算的，不在期刊的撤稿理由之内。

- 表 1 里，每家企业的工厂数均值 1.33，最小 1，最大 5，标准差 1.58。可能的最大值是 √((5 − 1.33) × (1.33 − 1)) = 1.10；就算每一处四舍五入都往有利于论文的方向取，也只有 1.11。
- 表 2 还有七处：六个组里有五个组的工厂数，以及两个组的生产率，都超出了表 1 的取值范围所允许的上限。

无辜的解释是：最小值和最大值取自截尾后的样本。但论文没有提到这一点。另外，表 1 各组的均值确实能合并出总体均值。

同一作者的其他论文也受到质疑，但在写这一页时还没有期刊作出结论，所以这里不用。

## 材料实验室里的 AI

Toner-Rodgers（2024），“Artificial intelligence, scientific discovery, and product innovation”，[arXiv:2412.17866](https://arxiv.org/abs/2412.17866) 第一版。

**现状。** 2025 年 5 月，[麻省理工学院声明](https://economics.mit.edu/news/assuring-accurate-research-record)对数据的来源、可靠性和有效性，以及研究的真实性都没有信心。arXiv 随后撤下论文。校方没有公布审查细节。

**印出来的表格说明了什么。** 表 A12 把表 1 的 1,018 名科学家分成两组：447 人回答了问卷，571 人没有。两组合起来，理应还原成全体：

| | 答卷者 | 未答卷者 | 合并 | 表 1 |
|:--|--:|--:|--:|--:|
| 年龄 | 42.87 | 46.12 | 44.69 | 45.78 |
| 在公司的年数 | 8.33 | 10.58 | 9.59 | 7.12 |
| 每年专利申请 | 0.15 | 0.27 | 0.22 | 0.16 |
| 每年产品原型 | 0.27 | 0.32 | 0.30 | 0.20 |

两张表统计的时间也许不同。可是时间差只会让年龄和工龄朝同一个方向变，这里却是一个降、一个升。

这项检验在我们读到这篇论文之前就已经在 Econoclast 里了。

## 诚实的那一边

签名实验和截止日期实验都有人重做，数据也已公开：Kristal 等人的六项研究（[OSF](https://osf.io/3javq/)），以及 Hyndman 与 Bisin 的两份文件（在上面的 ResearchBox 里）。八份数据都没有触发严重警报。其中一份有三处轻微提示：若干完全相同或几乎相同的答卷，以及一条只对部分样本变动的付款规则。

## 这些测试说明不了什么

- 有几项检验是在别人已经找出破绽之后，对着这些文件写出来的。它们能说明检测程序对真实文件管用，说明不了遇到未知的假论文有多大机会抓住。
- [`forgery_trials.py`](../tools/dev/forgery_trials.py) 把七种手法各埋进 100 份合成数据，量的是对这七种手法的灵敏度，而且每次只有一种。
- 两份样例报告（[有数据](media/zh/report-with-data.pdf)、[没有数据](media/zh/report-without-data.pdf)）由 Claude Opus 5.6 通过 MCP 工具写成，它事先知道论文已经撤稿。报告里的判定和概率是它自己的判断，不代表期刊。《美国经济评论》给出的是上面那两条理由，并表示主编对论文的结果不再有信心。[`sample_reports.py`](../tools/dev/sample_reports.py) 可以重新生成。

如果这一页有错误或已经过时，请[开一个 issue](https://github.com/shoal-rat/econoclast/issues)。
