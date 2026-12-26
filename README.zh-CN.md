<p align="center">
  <img src="docs/assets/icon.png" width="92" alt="">
</p>
<h1 align="center">Econoclast</h1>
<p align="center"><strong>复算论文里的关键数字，找出足以推翻结论的假设。</strong></p>
<p align="center">面向经济学、历史学与人文社科研究的桌面论文审计工具</p>
<p align="center">
  <a href="README.md">English</a> &nbsp;·&nbsp;
  <a href="#一次真实复算">一次真实复算</a> &nbsp;·&nbsp;
  <a href="#快速上手">快速上手</a> &nbsp;·&nbsp;
  <a href="#批量审查">批量审查</a> &nbsp;·&nbsp;
  <a href="docs/media/ravenna-roast-zh.mp4">观看中文演示 ↗</a>
</p>

<p align="center">
  <img src="docs/media/zh/theatre.jpg" width="920" alt="拉文纳马赛克上的论文审计现场。宫门前展示正在接受检验的论文主张，右侧按时间记录调查过程。">
</p>

**如果这篇论文错了，最可能错在哪里？** 给 Econoclast 一篇论文，也可以指定一句你最想追问的话。它能沿着脚注回查史料，重跑复现包里的程序，或在拿不到原始数据时，直接从表格和图形推算哪些结果不可能同时成立。

拉文纳马赛克上的刺客 *Sicarius* 是你的调查员。数据到手，仓库里堆起陶罐。程序开跑，工坊里落下铁锤。八个场景可以按需要来回走，最后的[私人报告](#读懂审计报告)会列出调查发现、相关计算，以及哪些新材料会改变判断。

## 一次真实复算

**提高最低工资，真的增加了快餐店的就业量吗？**

1992 年，新泽西州提高最低工资。Card 与 Krueger 在政策前后调查了新泽西州和宾夕法尼亚州东部的快餐店。论文[表 3 第 3 行](https://davidcard.berkeley.edu/papers/min-wage-ff-nj.pdf#page=10)报告，两地就业变化相差 **每店 2.76 个全职当量（FTE）**。

用作者的[公开调查资料](https://davidcard.berkeley.edu/data_sets.html)和项目里的[复算脚本](tools/dev/card_krueger.py)，按每轮有记录的门店分别计算均值。

| 每店平均就业量（FTE） | 政策前 | 政策后 | 变化 |
|:--|--:|--:|--:|
| 新泽西州 | 20.4394 | 21.0274 | +0.5880 |
| 宾州东部 | 23.3312 | 21.1656 | −2.1656 |
| **两地变化之差** | | | **+2.7536** |

复算值与论文接近。更值得追问的是，**两地差距的大部分来自宾州就业下降**。如果新泽西没有提高最低工资，它的就业趋势真的会与宾州相同吗？

- **换个口径，结果有多大？** 改变样本范围、兼职权重和关店处理方式后，八种设定的点估计介于每店 **+2.33 到 +3.01** 个 FTE 之间。其中两种设定按门店聚类计算的近似 95% 置信区间包含零。
- **多大的趋势差异会让结论翻转？** 假设即使没有这项政策，新泽西每店也会比宾州多增长 δ 个 FTE。调整后的估计为 `2.7536 − δ`。当 δ 超过 **1.7536**，增幅就低于每店一个 FTE。超过 **2.7536**，估计值转负。
- **接下来查什么？** 两轮调查无法检验政策前的平行趋势。要判断上述差异是否现实，可以追查更早的工资单和可比地区的就业记录。按门店聚类也无法处理影响全州的共同冲击。

<details>
<summary><strong>自己复算这张表，无需调用模型</strong></summary>

按下方说明从源码安装后，在项目根目录运行。

```bash
python tools/dev/card_krueger.py
```

首次运行会下载[调查压缩包](https://davidcard.berkeley.edu/data_sets/njmin.zip)，随后可使用本地缓存。计算结果保存在 `dist/real-audit/card/RESULT.md` 和同目录的 `summary.json`。

主计算涉及 410 家门店、794 条门店观测。两期都有记录的平衡样本包含 384 家门店。公开压缩包的说明指向专著 *Myth and Measurement* 第 2 章，尚无法确认它与 1994 年论文制表时使用的数据版本完全一致。每店一个 FTE 是用于说明实际量级的示例门槛。

这组数字来自独立脚本复算。它展示了如何审计一项结论，不能用来估算模型识别造假的准确率。

</details>

## 可以追查哪些问题

| 手头的材料 | 具体问题 | 报告里可以核对什么 |
|:--|:--|:--|
| 原文、数据和代码 | 哪一次合并、剔除或加权改变了核心系数？ | 原程序输出、独立复算，以及最容易让方向或量级翻转的设定 |
| 只有论文 | 样本量、均值、标准差和取值范围能否同时成立？ | 舍入误差、可行范围，以及在指定假设下至少需要加入多大噪声 |
| 图表和早期版本 | 同一张图是否换了标签，局部数据点是否被改动？ | 原页裁图、翻转或旋转后的重合区域、局部差异和发表顺序 |
| 档案、访谈或译文 | 原话放回上下文，还能支持作者的解释吗？ | 版本、说话人、语境、遗漏的反例，以及竞争性解释 |
| 涉嫌伪造或隐瞒的结果 | 哪项检查能区分无意错误、选择性报告与刻意操纵？ | 各种解释的可检验预测、反证、影响范围，以及行为与责任的分别判断 |

图像比对需要提供或检索到可供比较的图，工具本身不做全网反向搜图。加噪下界取决于数据生成假设。详见[没有复现包时的检查方法](docs/astra-routing.md#without-a-replication-package)。

## 快速上手

**从当前源码安装** · Python 3.10 及以上。以下命令适用于 macOS 或 Linux，请在项目根目录执行。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
econoclast doctor
```

运行 `econoclast` 即可打开桌面应用。使用 Apple 芯片和 macOS 14 及以上系统，也可以从[正式版](https://github.com/shoal-rat/econoclast/releases/latest)或[按提交号标记的预览版](https://github.com/shoal-rat/econoclast/releases)下载 DMG 和 SHA-256 校验文件。应用采用临时签名，磁盘映像未签名，两者均未经 Apple 公证。详见[构建和发布说明](docs/releases.md)。

**先做一次本地初筛。** 将论文放在同一层级的 `papers` 目录里。初筛会检查文中可提取的数字，全程离线，无需模型账号，不生成评分或裁决。

```bash
econoclast batch ./papers --screen --lang zh
```

**审查一项具体主张。** 先登录 Codex，确认账号可使用 `gpt-6.3-astra` 的 `max` 推理档位。将下面的路径和问题换成自己的研究材料。

```bash
econoclast hunt paper.pdf --data ./replication --lang zh \
  --claim "表 3 的核心系数在哪些合理的样本剔除规则下会变号？"
```

没有复现包时，省略 `--data` 即可。只想使用所附材料时，添加 `--no-research`。两种 Max 模式都会把审查内容发送给模型服务。

| 模式 | 怎样选择 | 访问范围 |
|:--|:--|:--|
| **Max 联网研究** | 新审计默认开启 | 联网检索、下载论文与数据，在 Mac 上可隔离运行脚本 |
| **Max 仅用附件** | `--no-research` | 使用本地材料，关闭外部检索和投稿代码执行工具 |
| **本地初筛** | `batch --screen` | 只做本地数值检查 |
| **自选代理** | `batch --no-astra-max` 或指定 `--backend claude` | 采用代理配置，可能拥有较广的终端与网络权限 |

> [!IMPORTANT]
> Max 联网研究模式可以下载研究材料，并为单篇论文安装兼容的 Python 依赖包。Mac 上的 `run_submission` 在**独立工作副本中离线运行**选定的 Python、R 或 Shell 程序及数据转换脚本。能否运行取决于本机环境与依赖。涉及保密或受限材料时，请先阅读[访问权限说明](docs/autonomy.md)。

## 批量审查

桌面端支持多选论文，并为每篇分别指定复现包目录。需要重复使用同一份审查清单时，可以保存为 UTF-8 CSV。只有 `paper` 列必填，相对路径以清单所在目录为准。

```csv
paper,data,claim
wages.pdf,wages-package/,"多大的地区趋势差异会使估计值转负？"
history.pdf,registers/,"哪些有日期的档案记录与论文声称的分配规则冲突？"
survey.pdf,,"量表有明确上下限，文中报告的标准差是否可能？"
```

```bash
econoclast batch papers.csv --lang zh --preview
econoclast batch --resume BATCH_ID --jobs 2
```

预览会把材料复制进各自的案卷，打印批次编号，暂不启动模型。将第二行的 `BATCH_ID` 换成实际编号即可开始审查。中断后用同一编号续跑，系统会沿用原模式并跳过已完成的论文。

**什么时候适合并行？** 深查一篇时，如果模型支持且已开启子代理，可以让调查者和反证者分别复核。批量处理时，`--jobs 2` 或 `--jobs 3` 可让 Max 同时审查两到三篇论文，此时每篇不再额外派出复核者。桌面队列按顺序执行。[查看批处理指南 →](docs/batch-audit.md)

## 读懂审计报告

<p align="center">
  <img src="docs/media/zh/tabula.jpg" width="820" alt="Tabula 审计报告展示结论脆弱度、研究诚信判断和逐条发现。">
  <br><sub>早期桌面版报告截图。相关计算可在案卷中查看。</sub>
</p>

**0–100 分衡量论文结论的脆弱程度。** 得分 60 不等于有 60% 的造假概率。

报告逐项标注已证实的错误或行为、可信疑点、合理争议或证据不足。查实的篡改可以直接写入私人报告，无需等待期刊撤稿。谁做了这件事、是否知情、是否故意，需要分别判断。无意错误、选择性报告与刻意操纵可能并存，各自的条件概率区间无需加总为 100%。

| 默认保存在 `~/.econoclast/` 下 | 内容 |
|:--|:--|
| `batches/<ID>/index.html` 和 `summary.json` | 按输入顺序列出批次进度、待核问题和报告链接 |
| `cases/<ID>/tabula.html`、`tabula.md` 和 `tabula.json` | 可读报告与结构化结果 |
| `cases/<ID>/code/` 和 `out/` | 本次检查生成的脚本、复算结果、裁图和诊断记录 |

请保留原始输入。案卷记录材料位置与文件大小，后续替换文件不会触发自动复核。使用 `econoclast cases` 查找案卷编号，使用 `econoclast unpack CASE_ID` 恢复已归档的材料。

## 深入了解

无需调用模型也能运行设定曲线，命令为 `econoclast replicate spec.yaml -o out/`。已有 Claude Code 会话可用 `claude mcp add econoclast -- econoclast arsenal` 接入 [MCP 工具](docs/arsenal.md)。

[报告解读](docs/interpreting-reports.md) · [机制概率](docs/mechanism-probabilities.md) · [设定文件格式](docs/replication.md) · [系统架构](docs/architecture.md) · [拉文纳的场景与术语](docs/world.md) · [参与贡献](CONTRIBUTING.md)

用于学术研究时，请引用 **shoal-rat，*Econoclast***，注明[仓库地址](https://github.com/shoal-rat/econoclast)和实际使用的发行版或提交号。软件采用 [MIT 许可](LICENSE)。论文、数据和图像遵循各自的授权条款。
