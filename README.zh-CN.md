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
  <a href="docs/media/zh/report-without-data.pdf">看一份报告（PDF）</a> &nbsp;·&nbsp;
  <a href="docs/media/ravenna-roast-zh.mp4">看一场行刺</a>
</p>

2026 年 12 月，《美国经济评论》[撤回](https://www.aeaweb.org/articles?id=10.1257/aer.2026notice)了一篇讲战后意大利企业的论文。它的表 1 从 2019 年起就白纸黑字印在那里：6,065 家企业，每家有 1 到 5 个工厂，平均 1.33 个，标准差 1.58。可是均值和上下限一旦定了，标准差最多只能到 1.11。世上没有哪批企业能算出 1.58。

要看出这一点，不用去翻意大利的档案，只要有人肯算一下。这道题 Econoclast 会替你算，另外还有四十来道。算完之后，你自己的 Claude Code 或 Codex 接手：先站在造假者的位置想一遍，换作是我，这篇论文要怎么造？再照着去找痕迹，查网上的资料，查表格，查复现包，也查别人的论文。最后告诉你有没有造假、把握多大、凭什么这么说，写成一份可以直接拿给别人看的 PDF。

<p align="center">
  <a href="docs/media/zh/report-with-data.pdf"><img src="docs/media/zh/report.jpg" width="920" alt="两篇已撤稿论文的检测报告各取一页：左边是带判定的标题页和摘要，右边是每种造假和无意错误各自的概率与理由"></a>
  <br><sub>两篇已撤稿论文的检测报告：<a href="docs/media/zh/report-with-data.pdf">一篇有数据</a>，<a href="docs/media/zh/report-without-data.pdf">一篇没有数据</a>。由 Claude Opus 5.6 通过 MCP 工具查出，它事先知道论文已被撤回；数字都从论文和数据文件里算出，判定和概率则是它自己的判断。</sub>
</p>

## 每篇论文，你会拿到什么

- **一个判定**：造假、篡改操纵、疑似造假，或未见造假。证据确凿时，它会直说。
- **五个概率，每个都写明理由**：凭空编造、篡改数据、隐瞒或挑选结果、抄袭或挪用、无意错误。
- **是失误，还是故意。** 失误有高有低，还能重演出来。造假总往同一个方向偏，而且有人花过心思遮掩。
- **一份学术格式的 PDF**，有摘要、方法、逐条发现、复算表格、局限和参考文献，中英文都可以。
- **全部证据。** 用到的脚本、数据和引文都在同一个文件夹里，关键的一步你可以自己重做。拿得到作者数据时，还会附一份标注版：可疑的格子涂了色、写了批注，另有一段可以直接发到 PubPeer 的短评。

## 拿真实的造假案来考它

这一关没有智能体，不联网，也不看新闻。每次只给检测程序一份电子表格，或者两张印出来的表，让它自己找毛病。

| 论文 | 给它看的 | 它发现了什么 |
|:--|:--|:--|
| **先签名，人就更诚实**<br>PNAS 2012，[2021 年撤稿](https://doi.org/10.1073/pnas.2115397118) | 保险公司那份数据，13,488 位客户 | 里程表读数用了两种字体，各 6,744 个。两半分别排序再并排一放，从头到尾一一对应，相差从不超过 1,000 英里：一半是照着另一半造出来的。至于行驶里程，看下面的图。 |
| 同一篇论文的实验 1 | 实验室数据，101 人 | Excel 还记得有几行原先不在现在的位置。被挪动、改号或重复录入的一共十行，去掉它们，效应从 4.35 美元降到 2.32 美元，不再显著。 |
| **设个截止日期就能治拖延**<br>Psychological Science 2002，[2026 年撤稿](https://retractionwatch.com/2026/09/03/procrastination-study-duke-dan-ariely-psychological-science-data-colada-tampering-retraction/) | 成绩单，99 名学生 | 78 个总评成绩都服从同一条公式，另有 13 个恰好差了 4、6、10 或 20 分。按现有成绩，把截止日期分散开的学生高出 3.8 分；按公式改回去，他们反而低 1.4 分。 |
| 同一篇论文的研究 2 | 校对任务数据，60 人 | 有九对参与者，在三篇文章里找出的错误数完全相同，而且每一对的编号都正好相差 10。 |
| **派经理去美国取经，企业受益十五年**<br>《美国经济评论》2019，[2026 年撤稿](https://www.aeaweb.org/articles?id=10.1257/aer.2026notice) | 两张印出来的表，没有数据 | 有八个标准差，超出了各自最小值和最大值所允许的上限。 |
| **AI 让科学家多发现 44% 的新材料**<br>2024 年预印本，[2025 年麻省理工声明不予采信](https://economics.mit.edu/news/assuring-accurate-research-record) | 两张印出来的表，没有数据 | 一张表把实验室的 1,018 名科学家分成两组。两组合起来，比另一张表里的同一批人年轻了一岁，工龄却长了两年半。 |

<p align="center">
  <img src="docs/media/zh/miles.svg" width="920" alt="20,741 辆车年行驶里程的直方图：从 0 到 50,000 英里，每根柱子都在一千辆上下，再往上一辆也没有">
</p>

**那诚实的论文呢？** 签名实验和截止日期实验后来都有人重做，新数据也公开了。同一套检测程序把这八份数据全部过了一遍，没有一处严重警报。

这些破绽大多是人先发现的，其中 [Data Colada](https://datacolada.org) 的功劳最大，我们有好几项检验就是对着这些文件写出来的。所以这张表只能说明检验管用。遇到没人识破过的假论文会怎样，看下面的盲测。[每个案子的来龙去脉、谁有异议、怎样自己重跑](docs/real-cases.zh-CN.md)

## 再给它一批谁都没见过的论文

另外几个智能体写了 24 篇完整的论文，哪篇造假由抽签决定。答案先加密封存，再开始查；有些论文只给它印出来的表格。

| | 篇数 | 它怎么判 |
|:--|--:|:--|
| 造假的 | 17 | 16 篇明确判为造假或篡改，1 篇判为疑似 |
| 诚实的，多数埋了一处小失误 | 7 | 7 篇全部放行 |

有一份“中国制造业企业调查”，它认出是八十年代美国密歇根州的数据，工资乘了 2.86；有一个“北方某郡”，它认出是 1899 年的伦敦。唯一没敢把话说死的，是一份完全由随机数生成的问卷。第二轮又碰上一份同类的，这次它抓住了。

我们还让它查了五篇已经撤稿的真实论文：两篇判为造假，三篇判为疑似。[每一篇的判定，以及这些成绩说明不了什么](docs/blind-tests.zh-CN.md)

## 先学会造假，再去打假

它动手的第一步是设计这场骗局：复制一批受访者再加点噪声，把碍事的样本挪到另一组，用一轮调查编出另一轮，只留下对自己有利的国家。然后逐招去验。

为了量一量这一步的本事，我们把七种手法各埋进 100 份合成数据，每一种至少抓到 97 份。100 份诚实的问卷没有一份误报，随机抽国家的 100 个样本误报了 1 个。你可以自己跑一遍：`python tools/dev/forgery_trials.py`。

**你们常用的文件它都能直接打开**：Stata、EViews、SPSS、SAS、R、Excel 和 CSV，配套的 Stata、EViews、SPSS、SAS、R、Python 代码也看得懂，电脑上不用装这些软件。

**用几行代码编出来的数据，能倒带重放。** 这种代码往往先设一个随机种子，而大家爱用的就那几个：42、123、当年的年份。刺客会把一万多个种子在 NumPy、Python、R、Stata 里吐出的随机数重放一遍，跟每一列对照。对上了，你拿到的就是写出这份“调查”的那行代码，连事后又手改过哪几个格子都看得出来。拿 347 份公开数据试过，它只开了两次口，而那两张表的说明书上都写着：模拟数据。

**什么都没查到时，它会告诉你这句“没查到”值多少。** 它在同一份数据的副本里亲手埋假，看最少改多少行会被自己抓住。比如复制受访者，五行就露馅；而手工改高结果，可能一行也看不出来。

它还会上网比对，看数字、句子和整列数据是不是从别人那里拿来的，核实参考文献是否真的存在，再翻出论文的早期版本，看哪些结果悄悄消失了。

## 没有公开数据？这才是常态

这些领域的论文大多不公开数据。可印出来的数字，仍然要服从算术、概率和现实：

- 标准差塞得进最小值和最大值之间吗？40 个人里的 17.3%，凑得出整数个人吗？
- 各组合并起来，对得上总体均值吗？标准误和样本量对得上吗？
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

Apple 芯片、macOS 14 及以上的 Mac 也可以下载 [DMG](https://github.com/shoal-rat/econoclast/releases)。下载最新版即可。应用没有经过 Apple 公证，第一次打开要右键点“打开”。[构建说明](docs/releases.md)

### 要花多少

上一版用 Claude Code 完成的八次调查，按 API 价格折算，每次用掉约 2 到 10 美元的 token，多数在 10 到 16 分钟之间。订阅用户在额度内不另付费。中途用完额度也没关系，恢复后可以从停下的地方接着查。

用 Codex 时，默认是最高推理档位的 `gpt-6.3-astra`，查得也更久：一般半小时左右，盲测里最长的一次用了 53 分钟。两个都装了，就用 `--backend claude` 或 `--backend codex` 来选。

**想知道 token 该花在哪篇，先把整个文件夹筛一遍。** 初筛只在本机核对印出来的数字，一个 token 都不用：

```bash
econoclast batch ./papers --screen --lang zh
```

再把可疑的排进队列彻查。[批量审查指南](docs/batch-audit.md)

## 只有一个名字，也能查

想查某位作者，或者一整个系？写上姓名和单位就行，只写机构也可以：

```bash
econoclast stemma "姓名" --at "某某大学" --since 2015 --lang zh
econoclast stemma --at "某某大学经济学院" --since 2020 --lang zh
```

<p align="center">
  <img src="docs/media/zh/stemma.svg" width="920" alt="一所示例大学的学术谱系图：三个院系、各自的成员、每人的论文下载了多少，弧线从导师连到同校任教的学生">
  <br><sub>示例图，人名都是虚构的。弧线从导师连向如今在同校任教的学生。</sub>
</p>

刺客会先理清学术谱系：师从谁，带过哪些学生，同事有谁，哪些论文是本人写的，哪些其实出自同名的人。然后把论文一篇一篇下载下来，逐一核对首页标题，最后整个文件夹都可以直接送去初筛或彻查。在图形界面里，选“一位学者”或“一个机构”。[具体怎么做，哪些拿不到](docs/stemma.md)

## 看它干活

<p align="center">
  <img src="docs/media/zh/theatre.jpg" width="920" alt="调查进行中的界面：拉文纳马赛克上，蒙面刺客穿过广场走向皇帝的雕像，右侧是逐条记录的发现">
</p>

替你调查的是刺客 *Sicarius*。他从拉文纳的马赛克里走出来，去检验皇帝的诏书，也就是论文的核心结论。数据到手，船就靠岸；代码开跑，工坊就亮起炉火；哪道防线守不住，哪个卫兵就倒下。图中查的是那篇讲意大利企业的撤稿论文。想看搞笑版，这里有一段[拉文纳吐槽大会](docs/media/ravenna-roast-zh.mp4)，记得开声音。

## 公开之前

报告只留在你的电脑上。概率是刺客看完证据后的判断。[盲测](docs/blind-tests.zh-CN.md)里它的方向都对，但 24 篇太少，还不能保证它说“90%”就十次对九次。也别因为一篇论文复现成功就放过它：改过的数据，照样能完美复现。所以发出去之前，请从案卷里把关键的检验亲手重做一遍，把引文放回原文读一读。别人也能重做出来的发现，对方才最难抵赖。

它会上网、下载文件、运行自己写的代码。材料需要保密时，请加上 `--no-research`（仅限 Codex），它就只看你给的文件，但这些文件仍会发送给模型服务。[它能访问什么](docs/autonomy.md)

## 有我们没想到的招数？

你的刺客也不必只用我们备好的工具。Econoclast 的估计量和检验，它都能直接调用，也能改写；不够用，就针对这篇论文现写一个，照样放进所有设定里跑一遍。好用的可以留给以后的调查，运行 `econoclast instruments` 就能看到它攒下了什么。

打假的本事，是互相切磋出来的。欢迎开 issue，写明手法和它会留下的痕迹。更好的办法是提一个 PR，附上一份埋了这种手法的合成数据，再配一份诚实的对照。[参与贡献](CONTRIBUTING.md)

**文档：** [怎么读报告](docs/interpreting-reports.md) · [工具一览](docs/arsenal.md) · [按人名收集论文](docs/stemma.md) · [概率怎么来的](docs/mechanism-probabilities.md) · [没有数据时怎么查](docs/astra-routing.md#without-a-replication-package) · [设定曲线](docs/replication.md) · [系统架构](docs/architecture.md) · [马赛克里的世界](docs/world.md)

[MIT 许可](LICENSE)，其中一个小文件改写自 [rngdetect](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector)，沿用 [Apache 2.0](docs/licenses/Apache-2.0.txt)。论文、数据和图像遵循各自的授权条款。引用时请写明 shoal-rat，*Econoclast*，附上本仓库地址和所用的版本或提交号。
