# The real cases

[简体中文](real-cases.zh-CN.md)

The README tests Econoclast's checks on papers that were later retracted or disowned. This page says what is known about each one, who established it, who disputes it, and what the checks see on their own.

Three rules hold throughout. A paper is here only if a journal or a university has acted on it. We say what is wrong with the paper or its data, and leave the question of who did it to the official findings. And when an author objects, we say so.

## Rerun the table

```bash
git clone https://github.com/shoal-rat/econoclast && cd econoclast
uv venv && uv pip install -e ".[dev,pdf]"
.venv/bin/python tools/dev/real_cases.py        # downloads into ./real-cases
```

The script downloads the signing files from OSF. The deadline files are in Data Colada's [ResearchBox 7135](https://researchbox.org/7135) (CC BY 4.0): download the box in a browser and unpack it into `real-cases/`. The cells of the printed tables are in the script.

The checks need no model and no tokens. They do not read the paper, the news or this page.

## Signing at the top

Shu, Mazar, Gino, Ariely & Bazerman (2012), "Signing at the beginning makes ethics salient and decreases dishonest self-reports in comparison to signing at the end", *PNAS*. [doi:10.1073/pnas.1209746109](https://doi.org/10.1073/pnas.1209746109)

**Status.** Retracted in 2021 ([notice](https://doi.org/10.1073/pnas.2115397118)). In 2020 a team that included all five authors reported six studies in which the laboratory result did not replicate ([paper](https://doi.org/10.1073/pnas.1911695117)) and posted the original data.

**The insurance study.** The evidence was published in [Data Colada 98](https://datacolada.org/98). In the posted file our checks flag:

- `mixed-fonts`: the first odometer column has 6,744 numbers in Calibri and 6,744 in Cambria. Sorted side by side they differ by 6 to 986 miles at every rank.
- `noisy-copies`: 549 of 649 policies with three cars have a near-twin on all three readings. Chance would give about 6.
- `flat-change`: a year of driving is spread evenly from 0 to 50,000 miles and stops there.
- `vanished-rounding`: 1,397 readings end in 000 at the start, 10 a year later.

**The first experiment.** The evidence was published in [Data Colada 109](https://datacolada.org/109). A Harvard investigation that covered this paper and three others [found research misconduct](https://www.thecrimson.com/article/2024/3/15/gino-harvard-investigation-report). On this paper the committee [was split two to one](https://poetsandquants.com/2024/03/14/harvard-business-schools-damning-unsealed-report-on-francesca-gino/). The researcher it named denies any misconduct. Our checks flag rows out of order, two ids used twice, and rows whose formulas Excel still calculates in their old places. The ten rows involved show a gap of $19.35 between the two arms. The whole file shows $4.35 (t = 3.3), and without those rows it is $2.32 (t = 1.9).

The second experiment has only minor flags, and we make no claim about it.

## Deadlines

Ariely & Wertenbroch (2002), "Procrastination, deadlines, and performance: Self-control by precommitment", *Psychological Science*.

**Status.** Retracted in September 2026 at Wertenbroch's request ([Retraction Watch](https://retractionwatch.com/2026/09/03/procrastination-study-duke-dan-ariely-psychological-science-data-colada-tampering-retraction/)). Ariely has said that the data cannot be trusted and that he is not sure how this happened. Wertenbroch has said that he never had access to the data.

**The grade sheet.** The evidence was published in [Data Colada 139](https://datacolada.org/139). Our `retyped-totals` check finds the formula that 78 of 91 final grades follow and lists the 13 that break it, each by 4, 6, 10 or 20 points. Among the students who set their own deadlines, those who spread them out score 3.8 points higher in the posted file (t = 3.2). With the formula restored they score 1.4 points lower (t = −1.0).

**The proofreading study.** The evidence was published in [Data Colada 138](https://datacolada.org/138), next to a replication by Hyndman and Bisin that did not find the effect. Our checks flag nine pairs of people with the same number of errors found in all three texts, ids always 10 apart (`answer-twins`); estimates of minutes that nobody rounded (`unrounded-guesses`); and three measures of the same people that barely correlate (`unrelated-repeats`).

## Managers sent to America

Giorcelli (2019), "The long-term effects of management and technology transfers", *American Economic Review* 109(1). [doi:10.1257/aer.20170619](https://doi.org/10.1257/aer.20170619)

**Status.** Retracted in December 2026 ([notice](https://www.aeaweb.org/articles?id=10.1257/aer.2026notice)). The editor gives two reasons. A [comment by Cantoni](https://www.aeaweb.org/articles?id=10.1257/aer.20250473) in the same issue finds that the historical record does not support three of the paper's claims about its setting. And there are serious concerns about the images of archival documents that the author supplied: a font specialist found digital-era text in nine of the ten images examined. **The author contests the retraction.**

**What the printed tables show.** This part is our own arithmetic. It is not among the journal's reasons.

- Table 1 gives plants per firm a mean of 1.33, a minimum of 1, a maximum of 5 and a standard deviation of 1.58. The largest possible value is √((5 − 1.33) × (1.33 − 1)) = 1.10, or 1.11 if every rounding goes the paper's way.
- Table 2 has seven more: plants per firm in five of its six groups, and productivity in two groups, measured against the range in Table 1.

An innocent explanation would be a minimum and maximum taken from a trimmed sample. The paper does not mention one. The group averages in Table 1 do add up to the overall averages.

Other papers by the same author have been questioned. No journal had ruled on them when this page was written, so they are not used here.

## AI in the materials lab

Toner-Rodgers (2024), "Artificial intelligence, scientific discovery, and product innovation", [arXiv:2412.17866](https://arxiv.org/abs/2412.17866), first version.

**Status.** In May 2025 [MIT said](https://economics.mit.edu/news/assuring-accurate-research-record) it had no confidence in the provenance, reliability or validity of the data, nor in the veracity of the research. arXiv withdrew the paper. MIT did not publish the details of its review.

**What the printed tables show.** Table A12 splits the 1,018 scientists of Table 1 into the 447 who answered a survey and the 571 who did not. The two groups together must give back the whole:

| | Respondents | Others | Together | Table 1 |
|:--|--:|--:|--:|--:|
| Age | 42.87 | 46.12 | 44.69 | 45.78 |
| Years at the firm | 8.33 | 10.58 | 9.59 | 7.12 |
| Patent filings a year | 0.15 | 0.27 | 0.22 | 0.16 |
| Prototypes a year | 0.27 | 0.32 | 0.30 | 0.20 |

The tables may refer to different dates. That would move age and years at the firm in the same direction, and here one goes down while the other goes up.

This check was already in Econoclast before we read the paper.

## The honest side

The signing and the deadline experiments were both rerun, and the data are public: six studies by Kristal and colleagues ([OSF](https://osf.io/3javq/)) and two files by Hyndman and Bisin (in the ResearchBox). None of the eight datasets raises a serious flag. One raises three minor ones: some identical and nearly identical answer sheets, and a payment rule that changes for part of the sample.

## What this does not show

- Several checks were written with these files open, after others had found the traces. The table says that the checks work on real files, not how often they would catch an unknown fake.
- [`forgery_trials.py`](../tools/dev/forgery_trials.py) plants seven tricks in 100 synthetic datasets each. It measures sensitivity to those seven tricks, one at a time.
- The two sample reports ([with data](media/en/report-with-data.pdf), [without](media/en/report-without-data.pdf)) were written by Claude Opus 5.6 through the MCP tools. It knew about the retractions. The rulings and probabilities in them are its own judgment, not a journal's. The *American Economic Review* gives the two reasons above and says that its editor no longer has confidence in the results. [`sample_reports.py`](../tools/dev/sample_reports.py) rebuilds them.

If something on this page is wrong or out of date, please [open an issue](https://github.com/shoal-rat/econoclast/issues).
