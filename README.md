<p align="center">
  <img src="docs/assets/icon.png" width="96" alt="">
</p>
<h1 align="center">Econoclast</h1>
<p align="center"><strong>Spend your spare tokens on a paper you don't believe.</strong></p>
<p align="center">Academic fraud hunting for economics, business, the social sciences and the humanities,<br>run by your own Claude Code or Codex.</p>
<p align="center">
  <a href="https://github.com/shoal-rat/econoclast/actions/workflows/ci.yml"><img src="https://github.com/shoal-rat/econoclast/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/agent-Claude%20Code%20%7C%20Codex-c9a23a.svg" alt="Runs on Claude Code or Codex">
</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> &nbsp;·&nbsp;
  <a href="#hunt-your-first-paper">Hunt your first paper</a> &nbsp;·&nbsp;
  <a href="docs/media/en/sample-report.pdf">Read a sample report (PDF)</a> &nbsp;·&nbsp;
  <a href="docs/media/ravenna-roast-en.mp4">Watch a hunt</a>
</p>

You know the paper. The coefficient is a little too good, the sample is 20 countries for no stated reason, and the data are "available on request". Checking it properly would cost you a week.

Give it to Econoclast instead. It asks how *it* would have faked that paper, then goes looking for exactly those traces: online, in the tables, in the replication files, and in other people's papers. At the end it tells you whether the paper was faked, how sure it is, and why, in a PDF you can hand to someone else.

<p align="center">
  <a href="docs/media/en/sample-report.pdf"><img src="docs/media/en/report.jpg" width="920" alt="Two pages of a sample report: the abstract with the ruling, the checks performed, and a table giving a probability and a reason for each kind of fraud and for an honest mistake"></a>
  <br><sub>A sample report on an invented paper. We planted the fraud; the screens found it and computed the numbers. The verdict text was written for the demo.</sub>
</p>

## What you get for each paper

- **A ruling:** fabricated, manipulated, suspicious or clean. When the evidence is conclusive, it says so.
- **Five probabilities, each with its reason:** made up, tampered with, hidden or hand-picked, taken from others, honest mistake.
- **Slip or lie.** Mistakes fall on both sides and can be replayed. Fraud keeps pointing the same way, and somebody took care to cover it.
- **An academic PDF** with an abstract, methods, findings, re-estimated tables, limitations and references, in English or Chinese.
- **The evidence:** every script, dataset and quote it relied on, in one folder, so you can rerun the decisive check yourself.

## Think like the forger

The agent starts by planning the fraud. Then it tests for each move. We planted the ones below in 100 synthetic datasets each:

| A forger would… | Econoclast looks for… | Caught |
|:--|:--|--:|
| copy respondents and blur them with noise | rows closer together than chance allows | 100 / 100 |
| copy people and raise their outcome | the same person twice, a constant apart | 100 / 100 |
| paste a block of rows | blocks that repeat | 100 / 100 |
| move awkward rows to the other arm | ids out of sequence, and Excel's own calculation record | 100 / 100 |
| add noise to numbers that were round | the grid still visible under the noise | 100 / 100 |
| build one survey wave out of another | columns that follow from other columns | 97 / 100 |
| keep only the countries that agree | what happens when the others are put back | 100 / 100 |

It flagged none of 100 honest surveys, and 1 of 100 country samples drawn at random. These are synthetic datasets with one trick each, so expect a careful forger to be harder to catch. Run the trials yourself with `python tools/dev/forgery_trials.py`.

It also searches online for numbers, sentences and columns taken from someone else's work, checks that the references exist, and compares earlier versions of the paper for results that quietly disappeared.

## No public data? That is the normal case

Most papers in these fields never release their data. The printed numbers still have to obey arithmetic, chance and the real world:

- Can 17.3% of 40 people exist? Do the groups add up to the reported mean and standard deviation?
- Are the treatment and control groups more alike than randomization would make them? Did every one of twelve tests come out significant?
- Could anyone have collected this sample, in that place, that year, on that budget?
- What do official statistics and comparable surveys say about the same population?
- The source covers 60 countries. Why does the paper use 20, and what happens with all of them?

## Made for your field

| | Ask it… |
|:--|:--|
| **Economics** | Which countries, years or firms were dropped, and does the result survive with them back? Does the replication package really produce Table 3? |
| **Business, management, finance, marketing** | Can these scale means and standard deviations exist? Are these experiments too successful to be true? Was the hand-collected sample chosen for its answer? |
| **Sociology, politics, psychology, education** | Were interviews copied or invented? Do the respondents look like the population they claim to come from? |
| **History, literature, area studies** | Does the archive say what the author says it says? Was the quotation cut, the translation bent or the source invented? |

## Famous papers get the same treatment

Real hunts with Claude Code, on the previous release (before rulings and probabilities were added):

| Paper | What it found |
|:--|:--|
| Card & Krueger (1994), minimum wages | The headline reproduces. "No job loss" holds up. The advertised 13% *gain* in employment rests on a few large Pennsylvania stores. |
| Acemoglu, Johnson & Robinson (2001), colonial origins | 0.94 reproduces to the decimal. But 36 of the 64 mortality rates are borrowed from other countries, and only 42% of 768 specifications give a positive effect that survives weak-instrument tests. |
| Acemoglu, Gitmez & Shadmehr (2026), automation and repression | The math is right. The conclusion that automation ends in repression comes from one assumption about how repression works. |

You can also [rework Card & Krueger's Table 3 by hand](docs/worked-example.md), with no model involved.

## Hunt your first paper

You need Python 3.10+ and either [Claude Code](https://claude.com/claude-code) or Codex, installed and logged in. There is no API key to set up: hunts run on the plan you already pay for.

```bash
pip install "econoclast @ git+https://github.com/shoal-rat/econoclast"
```

**In the app.** Run `econoclast`, then paste a link, a DOI or a title, or drop in a PDF.

**In the terminal.** Point it at a paper, and at the one claim you doubt if you have one:

```bash
econoclast hunt paper.pdf --claim "Aid raises growth in Table 3"
```

**In the session you already have open.** Add Econoclast to Claude Code or Codex as an MCP server:

```bash
claude mcp add econoclast -- econoclast arsenal
codex mcp add econoclast -- econoclast arsenal
```

Then say: "Use econoclast to check whether this paper is faked: *link*." You get the same tools, the same orders and the same PDF, and the app shows the hunt live.

On Apple silicon with macOS 14+ there is also a [DMG](https://github.com/shoal-rat/econoclast/releases). Take the newest pre-release: the stable 2.1.0 predates the ruling and the PDF report. The app is not notarized, so the first launch needs right-click, then Open. [More on builds](docs/releases.md)

### What it costs

On the previous release, eight finished hunts with Claude Code used about $2 to $10 of tokens each at API prices, and most took 10 to 16 minutes. A subscription covers that within its limits. If you hit a limit mid-hunt, resume later and it picks up where it stopped.

With Codex, hunts default to `gpt-6.3-astra` at maximum effort. If you have both agents, choose with `--backend claude` or `--backend codex`.

**To find out where to spend, screen a whole folder first.** This checks the printed numbers on your machine and uses no tokens at all:

```bash
econoclast batch ./papers --screen
```

Then queue the suspicious ones for full hunts. [Batch guide](docs/batch-audit.md)

## Watch it work

<p align="center">
  <img src="docs/media/en/theatre.jpg" width="920" alt="The app during a hunt: a hooded assassin at the palace gate of a Ravenna mosaic, one guard fallen, and a chronicle of findings on the right">
</p>

The agent appears as the *Sicarius*, a hooded assassin who steps out of a Ravenna mosaic to test the Emperor's decree, the paper's main claim. Ships land when data arrive, the forge lights up when code runs, and guards fall when a defence fails. (The hunt pictured is the invented sample paper.) For the comic version, watch [the Ravenna Roast](docs/media/ravenna-roast-en.mp4) (2 min 21 s, sound on).

## Before you go public

Reports stay on your computer. The probabilities are the agent's judgment and have not been calibrated against papers of known guilt. So before you post, rerun the decisive check from the case folder and read the quotes in context. A finding someone else can reproduce is far harder to wave away.

The agent browses the web, downloads files and runs its own code. If your material is confidential, use `--no-research` (Codex only), which limits it to the files you supply and still sends them to the model service. [What the agent can access](docs/autonomy.md)

## Know a trick we miss?

Fraud hunters get better by trading tricks. Open an issue with the move and the trace it leaves. Better still, send a pull request with a synthetic dataset that has the trick planted and an honest twin that does not. [Contributing](CONTRIBUTING.md)

**Docs:** [reading a report](docs/interpreting-reports.md) · [the tools](docs/arsenal.md) · [how the probabilities work](docs/mechanism-probabilities.md) · [papers without data](docs/astra-routing.md#without-a-replication-package) · [specification curves](docs/replication.md) · [architecture](docs/architecture.md) · [the world of the mosaic](docs/world.md)

[MIT licensed](LICENSE). Papers, datasets and images keep their own terms. To cite it: shoal-rat, *Econoclast*, with this repository's URL and the version or commit you used.
