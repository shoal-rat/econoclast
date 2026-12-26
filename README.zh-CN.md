<p align="center">
  <img src="docs/assets/icon.png" width="96" alt="">
</p>
<h1 align="center">Econoclast</h1>
<p align="center"><strong>把剩下的 token，花在一篇你不信的论文上。</strong></p>
<p align="center">面向经济学、商科和人文社科的学术打假工具，<br>用你自己的 Claude Code 或 Codex 来跑。</p>
<p align="center">
  <a href="https://github.com/shoal-rat/econoclast/actions/workflows/ci.yml"><img src="https://github.com/shoal-rat/econoclast/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT 许可"></a>
  <img src="https://img.shields.io/badge/agent-Claude%20Code%20%7C%20Codex-c9a23a.svg" alt="支持 Claude Code 和 Codex">
</p>
<p align="center">
  <a href="README.md">English</a> &nbsp;·&nbsp;
  <a href="#开始查第一篇">开始查第一篇</a> &nbsp;·&nbsp;
  <a href="docs/media/zh/sample-report.pdf">看一份样例报告（PDF）</a> &nbsp;·&nbsp;
  <a href="docs/media/ravenna-roast-zh.mp4">看一场行刺</a>
</p>

你一定遇到过这样的论文：系数漂亮得过分，样本只有 20 个国家，却没说为什么是这 20 个，数据“可向作者索取”，发了邮件没有回音。真要查清楚，得搭进去一个星期。

把它交给 Econoclast。它先站在造假者的位置想一遍：换作是我，这篇论文要怎么造？然后照着去找痕迹，查网上的资料，查论文里的表格，查复现包，也查别人的论文。最后告诉你有没有造假、把握多大、凭什么这么说，写成一份可以直接拿给别人看的 PDF。

<p align="center">
  <a href="docs/media/zh/sample-report.pdf"><img src="docs/media/zh/report.jpg" width="920" alt="样例报告的两页：带判定的摘要、已完成的检验，以及每种造假和无意错误各自的概率与理由"></a>
  <br><sub>样例报告。论文是虚构的，造假是我们埋进去的，痕迹和数字由检测程序真实算出，判定文字为演示而写。</sub>
</p>

## 每篇论文，你会拿到什么

- **一个判定**：造假、篡改操纵、疑似造假，或未见造假。证据确凿时，它会直说。
- **五个概率，每个都写明理由**：凭空编造、篡改数据、隐瞒或挑选结果、抄袭或挪用、无意错误。
- **是失误，还是故意。** 失误有高有低，还能重演出来。造假总往同一个方向偏，而且有人花过心思遮掩。
- **一份学术格式的 PDF**，有摘要、方法、逐条发现、复算表格、局限和参考文献，中英文都可以。
- **全部证据。** 用到的脚本、数据和引文都在同一个文件夹里，关键的一步你可以自己重做。

## 先学会造假，再去打假

它动手的第一步是设计这场骗局，然后逐招去验。下面每一种手法，我们都在 100 份合成数据里埋过一遍：

| 造假的人会…… | Econoclast 去找…… | 抓到 |
|:--|:--|--:|
| 复制受访者，再加一点噪声 | 相似得超出巧合的行 | 100 / 100 |
| 复制一批人，抬高他们的结果 | 同一个人出现两次，只差一个固定的数 | 100 / 100 |
| 整段粘贴数据 | 重复出现的数据块 | 100 / 100 |
| 把碍事的样本挪到另一组 | 错位的编号，以及 Excel 自己留下的计算记录 | 100 / 100 |
| 给原本的整数加噪声 | 噪声底下还看得见的刻度 | 100 / 100 |
| 用一轮调查编出另一轮 | 能由别的列推出来的列 | 97 / 100 |
| 只留下对自己有利的国家 | 把其余国家补回去之后的结果 | 100 / 100 |

100 份诚实的问卷，一份都没有误报。随机抽国家的 100 个样本，误报 1 个。这些都是合成数据，每份只埋一种手法，真正老练的造假者会更难抓。你可以自己跑一遍：`python tools/dev/forgery_trials.py`。

它还会上网比对，看数字、句子和整列数据是不是从别人那里拿来的，核实参考文献是否真的存在，再翻出论文的早期版本，看哪些结果悄悄消失了。

## 没有公开数据？这才是常态

这些领域的论文大多不公开数据。可印出来的数字，仍然要服从算术、概率和现实：

- 40 个人里的 17.3%，凑得出整数个人吗？各组合并起来，对得上总体均值和标准差吗？
- 实验组和对照组是不是像得过头，连随机分组都做不到？十二个检验怎么个个显著？
- 那一年、那个地方、那点经费，真能收集到这样的样本吗？
- 同一个人群，官方统计和同类调查是怎么说的？
- 数据源里有 60 个国家，论文为什么只用 20 个？全部放进去会怎样？

## 你的专业，可以这样问

| | 让它去查 |
|:--|:--|
| **经济学** | 哪些国家、年份或企业被剔除了？补回来结论还在吗？复现包真能跑出表 3 吗？ |
| **管理、金融、会计、营销** | 量表的均值和标准差可能同时成立吗？实验是不是成功得过头？手工收集的样本，是不是冲着答案挑的？ |
| **社会学、政治学、心理学、教育学** | 有没有复制或编造的问卷和访谈？受访者像不像论文声称的那群人？ |
| **历史、文学、区域研究** | 档案里真是这么写的吗？引文有没有掐头去尾，译文有没有走样，史料是不是根本不存在？ |

## 名篇也一样查

下面是用 Claude Code 跑出的真实结果，使用的是上一版，当时还没有造假判定和概率：

| 论文 | 查出了什么 |
|:--|:--|
| Card 与 Krueger（1994），最低工资 | 核心数字能复算出来，“没有减少就业”站得住。宣传的就业*增长* 13%，靠的是少数几家宾州大店。 |
| Acemoglu、Johnson 与 Robinson（2001），殖民起源 | 0.94 复算到小数点后两位都一致。但 64 个死亡率里有 36 个借自别的国家，768 种设定中只有 42% 的正向效应经得起弱工具变量检验。 |
| Acemoglu、Gitmez 与 Shadmehr（2026），自动化与镇压 | 数学推导没有问题。“自动化终将走向镇压”这个结论，来自一条关于镇压如何起作用的假设。 |

不想用模型，也可以[亲手复算 Card 与 Krueger 的表 3](docs/worked-example.zh-CN.md)。

## 开始查第一篇

需要 Python 3.10 及以上，以及已经登录的 [Claude Code](https://claude.com/claude-code) 或 Codex。不用另外准备 API key，直接用你现有的订阅。

```bash
pip install "econoclast @ git+https://github.com/shoal-rat/econoclast"
```

**用图形界面。** 运行 `econoclast`，粘贴链接、DOI 或标题，也可以把 PDF 拖进去。

**用终端。** 指定一篇论文。如果你怀疑的是某一句话，把它也写上：

```bash
econoclast hunt paper.pdf --lang zh --claim "表 3 说援助提高了经济增长"
```

**用你正开着的会话。** 把 Econoclast 作为 MCP 接入 Claude Code 或 Codex：

```bash
claude mcp add econoclast -- econoclast arsenal
codex mcp add econoclast -- econoclast arsenal
```

然后直接说：“用 econoclast 查一下这篇论文有没有造假：*链接*。”工具、指令和 PDF 报告都一样，图形界面里还能看到实时进展。

Apple 芯片、macOS 14 及以上的 Mac 也可以下载 [DMG](https://github.com/shoal-rat/econoclast/releases)。请选最新的预发布版，稳定版 2.1.0 还没有造假判定和 PDF 报告。应用没有经过 Apple 公证，第一次打开要右键点“打开”。[构建说明](docs/releases.md)

### 要花多少

上一版用 Claude Code 完成的八次调查，按 API 价格折算，每次用掉约 2 到 10 美元的 token，多数在 10 到 16 分钟之间。订阅用户在额度内不另付费。中途用完额度也没关系，恢复后可以从停下的地方接着查。

用 Codex 时，默认是最高推理档位的 `gpt-6.3-astra`。两个都装了，就用 `--backend claude` 或 `--backend codex` 来选。

**想知道 token 该花在哪篇，先把整个文件夹筛一遍。** 初筛只在本机核对印出来的数字，一个 token 都不用：

```bash
econoclast batch ./papers --screen --lang zh
```

再把可疑的排进队列彻查。[批量审查指南](docs/batch-audit.md)

## 看它干活

<p align="center">
  <img src="docs/media/zh/theatre.jpg" width="920" alt="调查进行中的界面：拉文纳马赛克上，蒙面刺客站在宫门前，一名卫兵已经倒下，右侧是逐条记录的发现">
</p>

替你调查的是刺客 *Sicarius*。他从拉文纳的马赛克里走出来，去检验皇帝的诏书，也就是论文的核心结论。数据到手，船就靠岸；代码开跑，工坊就亮起炉火；哪道防线守不住，哪个卫兵就倒下。图中查的是那篇虚构的样例论文。想看搞笑版，这里有一段[拉文纳吐槽大会](docs/media/ravenna-roast-zh.mp4)，记得开声音。

## 公开之前

报告只留在你的电脑上。概率是刺客看完证据后的判断，没有用已知真假的论文校准过。所以发出去之前，请从案卷里把关键的检验亲手重做一遍，把引文放回原文读一读。别人也能重做出来的发现，对方才最难抵赖。

它会上网、下载文件、运行自己写的代码。材料需要保密时，请加上 `--no-research`（仅限 Codex），它就只看你给的文件，但这些文件仍会发送给模型服务。[它能访问什么](docs/autonomy.md)

## 有我们没想到的招数？

打假的本事，是互相切磋出来的。欢迎开 issue，写明手法和它会留下的痕迹。更好的办法是提一个 PR，附上一份埋了这种手法的合成数据，再配一份诚实的对照。[参与贡献](CONTRIBUTING.md)

**文档：** [怎么读报告](docs/interpreting-reports.md) · [工具一览](docs/arsenal.md) · [概率怎么来的](docs/mechanism-probabilities.md) · [没有数据时怎么查](docs/astra-routing.md#without-a-replication-package) · [设定曲线](docs/replication.md) · [系统架构](docs/architecture.md) · [马赛克里的世界](docs/world.md)

[MIT 许可](LICENSE)。论文、数据和图像遵循各自的授权条款。引用时请写明 shoal-rat，*Econoclast*，附上本仓库地址和所用的版本或提交号。
