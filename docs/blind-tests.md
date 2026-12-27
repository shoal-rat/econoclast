# Blind tests

[简体中文](blind-tests.zh-CN.md)

How good is Econoclast at papers it has never seen? This page has the measurements, including what it missed.

## How the hunts were tested

1. **Somebody else sets the paper.** Separate agents, who never saw Econoclast's code, wrote complete papers: PDF, tables, figures and usually data and code. They drew lots for each one: faked, or honest, some of those with one innocent slip. They started from real public datasets, so the data look like data. The fakers were told to cover their tracks.
2. **The answer is sealed.** Each paper came with a key saying what was done and where. The keys were encrypted and the papers shuffled before the first hunt.
3. **The hunter gets only what a reader gets.** The paper, its files if it has any, no web, and no word on how many are fake.
4. **The pass line was fixed before any key was opened:** no honest paper called fake; at least 80% of the fakes called fabricated or manipulated; the act named correctly in at least 80% of those; and probabilities to match.

Every miss changed the tool, and the next round used new papers.

## Round one: twelve papers

Codex hunted all twelve. Claude Code repeated three of them through MCP and reached the same rulings.

| What the paper was | Ruling | Chance of fraud it gave |
|:--|:--|--:|
| 92 households that contradict the result quietly dropped | manipulated | 96% |
| Nine men dropped under cover of two stated rules | manipulated | 99% |
| Six awkward states missing from every regression, never mentioned | manipulated | 99% |
| 100 school pass rates moved to strengthen a coefficient | manipulated | 99.9% |
| Five firms' scrap rates lowered, tables only | manipulated | 86% |
| A "new second sample" made from the first, shuffled and rescaled | fabricated | 99.9% |
| A "2016 survey" made from the 1988 one | fabricated | 99.9% |
| A 1981 table that is the 1975 table divided by 60 | manipulated | 85% |
| **A whole survey out of a random number generator** | **suspicious** | **77%** |
| Honest, two digits swapped | clean | 2% |
| Honest, a number left over from an earlier draft | clean | 6% |
| Honest, a mean mistyped | clean | 4% |

**The miss.** The invented survey had been made with care: rounded ages, plausible links between answers, some refusals. The hunter noticed that one interviewer was in two homes at once 413 times, concluded that the clock was made up, and stopped there. It never asked whether people in the same village resembled each other. They did not, on any question. That question is now a check of its own. With it, two more hunts of the same paper both said fabricated (88% and 85%), which counts for less than a new paper would.

The hunts also broke things that our own tests had not: the code audit failed in every call, and the arithmetic check misread tables that print standard errors on a separate row. Both are fixed.

## Round two: twelve new papers

Eight fakes and four honest papers, four of the twelve in Chinese. For six of them the hunter got only the PDF, with no data. **All twelve rulings were right, and every fake was named for what it was.**

| What the paper was | Ruling | Chance of fraud it gave |
|:--|:--|--:|
| Thirteen villages dropped for their results, explained by a size rule that did not exist | manipulated | 99.5% |
| A "Chinese manufacturing survey" that is a 1980s file on Michigan firms, wages multiplied by 2.86 | fabricated | 97% |
| A two-wave survey out of a random number generator | fabricated | 84% |
| Traffic deaths lowered in 114 state-years after a law was passed | manipulated | 94% |
| A "northern county" that is Yule's London of 1899, rescaled, tables only | fabricated | >99.9% |
| A shop experiment that never took place, tables only | fabricated | 60% |
| Fifty-six claims removed for their outcomes, called incomplete, tables only | manipulated | 93% |
| Exam scores raised for 56 students who came to class, tables only | manipulated | 90% |
| Honest, two digits swapped | clean | 7% |
| Honest | clean | 9% |
| Honest, a number left over from an earlier draft, tables only | clean | 3% |
| Honest, tables only | clean | 7% |

The invented survey is the kind of paper that got away in round one. The shop experiment was the closest call: the hunter showed that its reliability score of 0.91 was made up, and did not see that the whole experiment was.

Claude Code repeated three of these too. Over both rounds it ruled on six papers and got six right.

**Both rounds together:** 17 fakes, of which 16 were called fabricated or manipulated and one suspicious; 7 honest papers, all called clean.

## Real papers

Papers made for a test are tidier than life, so ten published ones went through the same offline hunt, with whatever data are public.

**Five were retracted.** What the hunter said, next to what is officially known:

| The paper | What is on record | Ruling |
|:--|:--|:--|
| LaCour & Green, *Science* 2014 | [Retracted 2015](https://doi.org/10.1126/science.aac6638) after others [reported irregularities in the posted data](https://www.scunning.com/files/gov51/readings/broockman_kalla_aronow_irregularities_2015.pdf). LaCour did not agree to the retraction. | fabricated, 99% |
| Wang, Cheng, Chiou & Kung, *Judgment and Decision Making* 2012 | [Retracted 2013](https://journal.sjdm.org/11/101029/jdm101029.pdf) "after problems were discovered with the data", described in [Data Colada 1](https://datacolada.org/1). The corresponding author [said](https://retractionwatch.com/?p=15597) that an assistant who had left had not kept the questionnaires. | fabricated, 96% |
| Gino & Wiltermuth, *Psychological Science* 2014 | [Retracted 2023](https://doi.org/10.1177/09567976231187595). A Harvard committee [found misconduct](https://datacolada.org/storage_strong/Harvard-Report-on-Gino.pdf). The author disputes it. | suspicious, with 80% on altered data; manipulated, 80%, on a rerun with later rules |
| Heshmati & Tsionas, *Journal of Cleaner Production* 2023, no data supplied | [Retracted 2024](https://doi.org/10.1016/j.jclepro.2024.142408). Gaps in the data had been [filled in with Excel and not disclosed](https://retractionwatch.com/2024/02/05/no-data-no-problem-undisclosed-tinkering-in-excel-behind-economics-paper/). The author admits the filling and denies intent. | suspicious, with 41% on altered data |
| Sigirci & Wansink, *BMC Nutrition* 2015 | [Retracted 2017](https://doi.org/10.1186/s40795-017-0195-6) for unreliable analysis, which is not a finding of fraud. The authors disagree. | suspicious, with 99% on honest mistakes |

The hunter missed the filled gaps in the fourth paper: from the printed tables alone it saw that something was off, and not what. That miss is why there is now a check for panels completed with a ruler. The model may also have read about the first and third cases during training, so give those two less weight.

**Five others stand unretracted, and independent teams have reproduced their results.** The hunter called three of them clean, one suspicious and one manipulated. We do not name the papers, and we do not score these rulings. A successful reproduction shows that the data lead to the published numbers. It cannot show that the data are genuine: altered data reproduce perfectly. So nobody can say yet which of these rulings is right. We changed our minds about this after seeing the results: the original pass line counted reproduced papers as honest, and read that way, the one called manipulated would have failed it.

## The checks alone, on real data files

These run without a model. We planted forgeries in public datasets the checks had never seen, and also ran the untouched files.

| Planted | Caught |
|:--|--:|
| A pasted block of values | 39 of 42 |
| Copied respondents | 53 of 63 |
| Copied respondents, every answer shifted by the same step | 34 of 48 |
| Copied respondents with noise added | 8 of 28 |
| Totals typed over | 18 of 42 |
| A panel's gaps filled with a ruler | 10 of 11 |
| A second survey made from the first | 24 of 50 |

Of 131 untouched files, two raised a serious flag, and both really do contain duplicated rows. On first contact, before we fixed what these files taught us, it was 7 of 163. Splitting one honest survey into halves never looked like a copy (0 of 50).

A missed trace here is not a missed paper: the agent does its own digging, and in the hunts it found things no check looks for. Rerun this with `python tools/dev/real_data_trials.py`.

### Replaying random seeds

The search for `seed(42)` met 347 public data files that ship with R and Python packages. It flagged two, both from the R package `twang`: every one of
its flagged columns was said to follow `set.seed(1)`. The package manual agrees. It introduces both tables with "These data are simulated". In the smaller one,
`set.seed(1); runif(1000) > 0.5` gives the gender column back, 1,000 out of 1,000. None of the other 345 raised a flag.

The first version did raise a false one: a 0/1 column of 20 rows that matched a seed by luck. Twenty coin tosses come up in a given order once in
a million, and the search had compared a hundred million places. The chance is now worked out separately for coins, whole numbers and
uniform draws, so a short 0/1 column can no longer convict anybody.

Then we forged: in 26 of these files one column, or only its last quarter, was drawn again with a common seed. The search named the right
program and seed in 25. The one it missed had taken the place of a column called `subject`, which it had skipped as an id.

Rerun this on any folder of tables with `python tools/dev/real_data_trials.py --seeds FOLDER`.

## File formats

Stata: 158 real `.dta` files open. EViews: about ten public `.wf1` workfiles open, and where the same data also exist in Stata, all 92,552 cells match. R: 754 files give the same values as a second, independent reader. SPSS and SAS files open through the `pyreadstat` library. Untested on real files: the compressed kind of `.wf1` and the newer `.wf2`.

## What this does not show

- Twenty-four planted papers and ten real ones are a small sample. A longer run would find new ways to fail.
- The planted papers were faked by an AI. A patient human with a real laboratory may do better.
- "Clean" means that these hunts found no sign of fraud. It does not certify the data.
- The odds came out far apart for fakes and for honest papers. That is not the same as calibrated: with samples this small, "90%" has not been shown to be right nine times in ten.
