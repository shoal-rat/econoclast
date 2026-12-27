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
  <a href="docs/media/en/report-without-data.pdf">Read a report (PDF)</a> &nbsp;·&nbsp;
  <a href="docs/media/ravenna-roast-en.mp4">Watch a hunt</a>
</p>

In December 2026 the *American Economic Review* [retracted](https://www.aeaweb.org/articles?id=10.1257/aer.2026notice) a paper about Italian firms in the 1950s. Its first table had been in print since 2019. It says that 6,065 firms owned between 1 and 5 plants each, 1.33 on average, with a standard deviation of 1.58. No set of firms can do that. With that average and that range, the most you can get is 1.11.

You don't need the archives to see it. You need somebody to do the sum. Econoclast does that one and about forty others on any paper you don't believe. Then your own agent asks how *it* would have faked the paper, and goes looking for exactly those traces: online, in the tables, in the replication files and in other people's work. At the end it tells you whether the paper was faked, how sure it is, and why, in a PDF you can hand to someone else.

<p align="center">
  <a href="docs/media/en/report-with-data.pdf"><img src="docs/media/en/report.jpg" width="920" alt="Two pages from reports on retracted papers: a title page with abstract and ruling, and a table giving a probability and a reason for each kind of fraud and for an honest mistake"></a>
  <br><sub>From the reports on two retracted papers: <a href="docs/media/en/report-with-data.pdf">one with its data</a> and <a href="docs/media/en/report-without-data.pdf">one without</a>. Claude Opus 5.6 hunted both through the MCP tools and knew about the retractions. The numbers are computed from the papers and their files; the rulings and probabilities are its own judgment.</sub>
</p>

## What you get for each paper

- **A ruling:** fabricated, manipulated, suspicious or clean. When the evidence is conclusive, it says so.
- **Five probabilities, each with its reason:** made up, tampered with, hidden or hand-picked, taken from others, honest mistake.
- **Slip or lie.** Mistakes fall on both sides and can be replayed. Fraud keeps pointing the same way, and somebody took care to cover it.
- **An academic PDF** with an abstract, methods, findings, re-estimated tables, limitations and references, in English or Chinese.
- **The evidence:** every script, dataset and quote it relied on, in one folder, so you can rerun the decisive check yourself. When it has the authors' data, you also get a copy with the suspicious cells coloured and annotated, and a short note ready for PubPeer.

## Tested on real scandals

For this test there was no agent, no web and no news. Each check got one spreadsheet, or two printed tables, and had to find what was wrong with it.

| The paper | What it was given | What it found |
|:--|:--|:--|
| **People are more honest if they sign at the top**<br>PNAS 2012, [retracted 2021](https://doi.org/10.1073/pnas.2115397118) | The insurance file, 13,488 customers | The odometer readings are typed in two fonts, 6,744 in each. Sort both halves and they match all the way down, never 1,000 miles apart: one half was made from the other. The miles driven look like the chart below. |
| The same paper, first experiment | The lab file, 101 people | Excel remembers that several rows used to sit somewhere else. Ten rows were moved, renumbered or entered twice. Without them the effect falls from $4.35 to $2.32 and is no longer significant. |
| **Deadlines cure procrastination**<br>Psychological Science 2002, [retracted 2026](https://retractionwatch.com/2026/09/03/procrastination-study-duke-dan-ariely-psychological-science-data-colada-tampering-retraction/) | The grade sheet, 99 students | 78 final grades follow one formula. Another 13 miss it by exactly 4, 6, 10 or 20 points. As posted, students who spread out their deadlines score 3.8 points higher. With the formula restored, they score 1.4 lower. |
| The same paper, second study | The proofreading file, 60 people | Nine pairs of people found exactly the same number of errors in all three texts. In every pair the two ids are 10 apart. |
| **Sending managers to America pays off for fifteen years**<br>American Economic Review 2019, [retracted 2026](https://www.aeaweb.org/articles?id=10.1257/aer.2026notice) | Two printed tables, no data | Eight standard deviations too large for their own minimum and maximum. |
| **AI helps scientists discover 44% more materials**<br>Preprint 2024, [disowned by MIT in 2025](https://economics.mit.edu/news/assuring-accurate-research-record) | Two printed tables, no data | One table splits the lab's 1,018 scientists into two groups. Put them back together and they are a year younger than in the other table, yet have worked there two and a half years longer. |

<p align="center">
  <img src="docs/media/en/miles.svg" width="920" alt="Histogram of the yearly mileage of 20,741 cars: about a thousand cars in every bar from 0 to 50,000 miles, and none beyond">
</p>

**What about honest papers?** The signing and the deadline experiments were both rerun later, and the new data are public too. The same checks went through all eight of those datasets and raised no serious flag.

Most of these traces were first found by people, above all by [Data Colada](https://datacolada.org), and we wrote several of the checks with their files open. So the table shows that the checks work. For fakes that nobody had seen, there are the blind tests below. [What is known about each case, who disputes it, and how to rerun the table](docs/real-cases.md)

## Then we gave it papers nobody had seen

Other agents wrote 24 complete papers and drew lots for which to fake. The answers were sealed before the first hunt, and for some papers the hunter got nothing but the printed tables.

| | Papers | What it said |
|:--|--:|:--|
| Faked | 17 | 16 named as fabricated or manipulated, 1 called suspicious |
| Honest, most with a small slip planted | 7 | 7 cleared |

It recognised a "Chinese factory survey" as Michigan data from the 1980s with the wages multiplied by 2.86, and a "northern county" as London in 1899. The one it did not quite dare to name was a survey written entirely by a random number generator. When a new one came up in the second round, it did.

It also hunted five retracted papers from the real world: two it called fabricated, three suspicious. [Every paper, every ruling and what the tests cannot show](docs/blind-tests.md)

## Think like the forger

The agent starts by planning the fraud: copy some respondents and blur them with noise, move the awkward rows to the other arm, build one survey wave out of another, keep only the countries that agree. Then it tests for each move.

To measure that part, we planted seven such tricks in 100 synthetic datasets each. Every trick was caught at least 97 times out of 100. Of 100 honest surveys none was flagged, and of 100 country samples drawn at random, one. Run the trials yourself with `python tools/dev/forgery_trials.py`.

**It opens the files your field uses:** Stata, EViews, SPSS, SAS, R, Excel and CSV, with the code beside them in Stata, EViews, SPSS, SAS, R or Python. You do not need a licence for any of them.

**Data invented with a few lines of code can be played back.** Such code tends to start with a seed, and people keep picking the same ones: 42, 123, the current year. The agent replays what NumPy, Python, R and Stata draw after more than ten thousand of them and lays it beside every column. When one fits, you get the line of code that wrote the "survey", and the cells somebody touched up afterwards. On 347 public datasets it spoke up twice, and both were tables whose manual says they are simulated.

**And when it finds nothing, it tells you what that is worth.** It plants forgeries in copies of the same file and reports the smallest one it would have caught: copied respondents from five rows on, say, or outcomes typed over by hand not at all.

It also searches online for numbers, sentences and columns taken from someone else's work, checks that the references exist, and compares earlier versions of the paper for results that quietly disappeared.

## No public data? That is the normal case

Most papers in these fields never release their data. The printed numbers still have to obey arithmetic, chance and the real world:

- Can the standard deviation fit between the minimum and the maximum? Can 17.3% of 40 people exist?
- Do the groups add up to the reported mean? Do the standard errors follow from the sample sizes?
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

On Apple silicon with macOS 14+ there is also a [DMG](https://github.com/shoal-rat/econoclast/releases). Take the latest release. The app is not notarized, so the first launch needs right-click, then Open. [More on builds](docs/releases.md)

### What it costs

On the previous release, eight finished hunts with Claude Code used about $2 to $10 of tokens each at API prices, and most took 10 to 16 minutes. A subscription covers that within its limits. If you hit a limit mid-hunt, resume later and it picks up where it stopped.

With Codex, hunts default to `gpt-6.3-astra` at maximum effort and take longer: half an hour is typical, and the longest of our blind tests took 53 minutes. If you have both agents, choose with `--backend claude` or `--backend codex`.

**To find out where to spend, screen a whole folder first.** This checks the printed numbers on your machine and uses no tokens at all:

```bash
econoclast batch ./papers --screen
```

Then queue the suspicious ones for full hunts. [Batch guide](docs/batch-audit.md)

## Start from a name

Is there one author you wonder about, or a whole department? Give the name and where they work, or just the institution:

```bash
econoclast stemma "Full Name" --at "University" --since 2015
econoclast stemma --at "Department of Economics, Some University" --since 2020
```

<p align="center">
  <img src="docs/media/en/stemma.svg" width="920" alt="A family tree of an example university: three departments, their people, how many of each person's papers were downloaded, and arcs from advisors to their former students">
  <br><sub>An example with invented names. The arcs lead from advisors to former students who work there too.</sub>
</p>

The agent draws the academic family tree first: advisors, students, colleagues, and which papers belong to this person rather than to a namesake. Then the papers are downloaded one by one, each checked against its title page, and you can send the whole folder to be screened or hunted. In the app, choose *A scholar* or *An institution*. [How it works, and what it cannot get](docs/stemma.md)

## Watch it work

<p align="center">
  <img src="docs/media/en/theatre.jpg" width="920" alt="The app during a hunt: a hooded assassin crosses the forum of a Ravenna mosaic towards the Emperor's statue, with a chronicle of findings on the right">
</p>

The agent appears as the *Sicarius*, a hooded assassin who steps out of a Ravenna mosaic to test the Emperor's decree, the paper's main claim. Ships land when data arrive, the forge lights up when code runs, and guards fall when a defence fails. (The hunt pictured is the retracted paper on Italian firms.) For the comic version, watch [the Ravenna Roast](docs/media/ravenna-roast-en.mp4) (2 min 21 s, sound on).

## Before you go public

Reports stay on your computer. The probabilities are the agent's judgment. In [blind tests](docs/blind-tests.md) they pointed the right way, but 24 papers are too few to promise that 90% means nine times in ten. A successful replication does not clear a paper either: altered data reproduce perfectly. So before you post, rerun the decisive check from the case folder and read the quotes in context. A finding someone else can reproduce is far harder to wave away.

The agent browses the web, downloads files and runs its own code. If your material is confidential, use `--no-research` (Codex only), which limits it to the files you supply and still sends them to the model service. [What the agent can access](docs/autonomy.md)

## Know a trick we miss?

Your agent isn't limited to our tools either. It can import every estimator and test in Econoclast, rewrite them, or build the one your paper needs and run it across every specification. What works, it can keep for the next hunt; `econoclast instruments` shows you the shelf.

Fraud hunters get better by trading tricks. Open an issue with the move and the trace it leaves. Better still, send a pull request with a synthetic dataset that has the trick planted and an honest twin that does not. [Contributing](CONTRIBUTING.md)

**Docs:** [reading a report](docs/interpreting-reports.md) · [the tools](docs/arsenal.md) · [collecting papers](docs/stemma.md) · [how the probabilities work](docs/mechanism-probabilities.md) · [papers without data](docs/astra-routing.md#without-a-replication-package) · [specification curves](docs/replication.md) · [architecture](docs/architecture.md) · [the world of the mosaic](docs/world.md)

[MIT licensed](LICENSE), except one small file adapted from [rngdetect](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector) under [Apache 2.0](docs/licenses/Apache-2.0.txt). Papers, datasets and images keep their own terms. To cite it: shoal-rat, *Econoclast*, with this repository's URL and the version or commit you used.
