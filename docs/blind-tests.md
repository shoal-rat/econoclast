# Blind tests

[简体中文](blind-tests.zh-CN.md)

How good is Econoclast at papers it has never seen? This page has the measurements, including what it missed.

## How the hunts were tested

1. **Somebody else sets the paper.** Separate agents, who never saw Econoclast's code, wrote complete papers: PDF, tables, figures and usually data and code. They drew lots for each one: faked, or honest with one innocent slip. They started from real public datasets, so the data look like data. The fakers were told to cover their tracks.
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

**The miss.** The invented survey had been made with care: rounded ages, plausible links between answers, some refusals. The hunter noticed that one interviewer was in two homes at once 413 times, concluded that the clock was made up, and stopped there. It never asked whether people in the same village resembled each other. They did not, on any question. That question is now a check of its own.

The hunts also broke things that our own tests had not: the code audit failed in every call, and the arithmetic check misread tables that print standard errors on a separate row. Both are fixed.
