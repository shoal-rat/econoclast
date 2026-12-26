<p align="center">
  <img src="docs/assets/icon.png" width="92" alt="">
</p>
<h1 align="center">Econoclast</h1>
<p align="center"><strong>Reproduce a result. Find the assumption that would overturn it.</strong></p>
<p align="center">A desktop research auditor for economics, history and the social sciences</p>
<p align="center">
  <a href="README.zh-CN.md">简体中文</a> &nbsp;·&nbsp;
  <a href="#a-replication-in-numbers">Worked example</a> &nbsp;·&nbsp;
  <a href="#quickstart">Quickstart</a> &nbsp;·&nbsp;
  <a href="#batch-review">Batch review</a> &nbsp;·&nbsp;
  <a href="docs/media/ravenna-roast-en.mp4">Watch the demo ↗</a>
</p>

<p align="center">
  <img src="docs/media/en/theatre.jpg" width="920" alt="The Ravenna mosaic shows the audit in progress, with the claim at the palace and a chronological record of the agent’s work on the right.">
</p>

**What would have to be true for a published conclusion to fail?** Give Econoclast a paper and, optionally, the claim you care about. It can trace a quotation back to its source, rerun a replication package, or reconstruct a numerical constraint from a table when the underlying data are missing.

On the Ravenna mosaic, the figure of the *Sicarius* follows the investigation. A shipment arrives at the warehouse when data are acquired. The forge lights up when code runs. The eight locations are available in any order, and the [case report](#reading-the-report) links the findings to the work behind them.

## A replication in numbers

**Did a higher minimum wage raise employment?** Card and Krueger surveyed fast-food restaurants in New Jersey and eastern Pennsylvania before and after the 1992 increase. [Table 3, row 3](https://davidcard.berkeley.edu/papers/min-wage-ff-nj.pdf#page=10) reports a relative gain of **2.76 full-time equivalents (FTEs) per store**.

Using the [public survey archive](https://davidcard.berkeley.edu/data_sets.html), the project's [replication script](tools/dev/card_krueger.py) reconstructs the calculation from the available stores in each wave.

| Mean FTEs per store | Before | After | Change |
|:--|--:|--:|--:|
| New Jersey | 20.4394 | 21.0274 | +0.5880 |
| Eastern Pennsylvania | 23.3312 | 21.1656 | −2.1656 |
| **Difference in changes** | | | **+2.7536** |

The estimate is close to the printed number. **Most of the gap comes from the fall in Pennsylvania.** That makes the choice of comparison group central to the interpretation.

- **Magnitude.** Across eight sample and employment definitions, estimates range from **+2.33 to +3.01** FTEs per store. Two of the eight approximate 95% intervals clustered by store include zero.
- **Identification.** Suppose New Jersey would have outgrown Pennsylvania by δ FTEs per store even without the policy. The adjusted estimate is `2.7536 − δ`. A gap above **1.7536** takes it below one FTE. Above **2.7536**, the sign flips.
- **Next test.** Earlier payroll records could help estimate that trend gap. Two survey waves cannot establish it, and clustering by store misses shocks shared across a state.

<details>
<summary><strong>Reproduce the calculation without a model</strong></summary>

After installing from source, run this from the repository root.

```bash
python tools/dev/card_krueger.py
```

The first run downloads the [survey ZIP](https://davidcard.berkeley.edu/data_sets/njmin.zip). Later runs can use the cached archive. See `dist/real-audit/card/RESULT.md` and `summary.json` in the same directory.

The main calculation uses 794 store observations from 410 stores. The balanced panel has 384 stores. The archive's README refers to Chapter 2 of *Myth and Measurement*. We could not establish whether the published table used this exact release. The one-FTE cutoff is illustrative. This is a deterministic calculation. It does not measure a model's ability to detect misconduct.

</details>

## What can you investigate?

| Starting point | Question | Work to inspect |
|:--|:--|:--|
| Paper and replication package | Which merge, exclusion or weighting decision moves the coefficient? | A rerun, an independent calculation and the nearest sign or magnitude change |
| Paper alone | Can the reported sample size, mean, standard deviation and range coexist? | Rounding bounds, feasible values and a conditional lower bound on added noise |
| Figures and earlier editions | Did a panel reappear under a different label or with altered points? | Page crops, aligned comparisons, localized differences and publication dates |
| Archives, interviews or translated texts | Does the passage support the claim in its original setting? | Edition, speaker, surrounding text, omitted cases and a competing reading |
| A suspected manipulation | What distinguishes a coding mistake, selective reporting and deliberate alteration? | Competing predictions, tests, counterexamples and separate assessments of the act and responsibility |

For figure comparisons, supply the second panel or locate it during research. The tool compares images you identify. It has no reverse-image search. A noise bound depends on the assumed data-generating process. See the [methods and limitations](docs/astra-routing.md#without-a-replication-package).

## Quickstart

**From the current source checkout** · Python 3.10+ · macOS, Linux or Windows. The commands below use a macOS or Linux shell.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
econoclast doctor
```

Run `econoclast` to open the desktop app. On Apple silicon with macOS 14+, you can also install the [stable release](https://github.com/shoal-rat/econoclast/releases/latest) or choose a [preview by commit](https://github.com/shoal-rat/econoclast/releases). Each build includes a DMG and its SHA-256 checksum. The app is ad-hoc signed. The disk image is unsigned and neither is notarized. See [builds and releases](docs/releases.md).

**Try it locally.** Place papers in a flat directory named `papers`. Screening checks reported numbers without a model, network access, score or verdict.

```bash
econoclast batch ./papers --screen
```

**Audit one claim.** Sign in to Codex with access to `gpt-6.3-astra` at `max` reasoning effort. Replace the filename and question with your own.

```bash
econoclast hunt paper.pdf --data ./replication \
  --claim "Which plausible sample restriction would reverse the sign in Table 3?"
```

Omit `--data` if you have no replication package. Use `--no-research` to restrict Max to supplied materials. Both Max modes send review content to the model service.

| Mode | How to select it | Access |
|:--|:--|:--|
| **Max research** | Default for new audits | Web research, paper and dataset downloads, optional isolated script execution on Mac |
| **Max with supplied materials** | `--no-research` | Local inputs sent to Codex, external retrieval and the submission runner disabled |
| **Local screen** | `batch --screen` | Local arithmetic only |
| **Configured agent** | `batch --no-astra-max` or explicit `--backend claude` | Uses the agent configuration, which can grant broad shell and network access |

> [!IMPORTANT]
> In Max research mode the agent can download study materials and install compatible Python wheels for the case. On macOS, `run_submission` runs selected Python, R or shell programs and conversion scripts **offline in a separate working copy**. Available runtimes and packages determine which scripts will run. Review [access settings](docs/autonomy.md) before using confidential or restricted materials.

## Batch review

Select papers in the desktop app and attach a replication folder to each one as needed. For a repeatable queue, save a UTF-8 CSV with one research question per row. Only `paper` is required. Relative paths start at the CSV's directory.

```csv
paper,data,claim
wages.pdf,wages-package/,"How much differential growth would reverse the estimate?"
history.pdf,registers/,"Which dated entries contradict the proposed assignment rule?"
survey.pdf,,"Are the reported variances feasible under the stated scale?"
```

```bash
econoclast batch papers.csv --preview
econoclast batch --resume BATCH_ID --jobs 2
```

Preview stages inputs and prints a batch ID without starting the model. Substitute that ID for `BATCH_ID`. Resume keeps the original mode and skips completed papers.

For an independent second look, run one paper at a time. When enabled and available, separate investigator and challenger sessions can test competing explanations. With `--jobs 2` or `--jobs 3`, Max reviews papers in parallel and disables additional reviewers within each case. The desktop queue runs sequentially. [Batch guide →](docs/batch-audit.md)

## Reading the report

<p align="center">
  <img src="docs/media/en/tabula.jpg" width="820" alt="An example Tabula report showing the score, integrity assessment and individual findings.">
  <br><sub>Earlier desktop capture. Open the case files for the underlying calculations.</sub>
</p>

**The 0–100 score measures fragility of the claim.** Read it alongside the issue-level findings. A score of 60 does not imply a 60% chance of fraud.

The report classifies each finding as a confirmed error or act, a credible concern, a reasonable dispute, or a gap in the evidence. An investigator can name a demonstrated alteration before a journal ruling. Identifying the person responsible and inferring intent are separate questions. Error, selection and manipulation may coexist, so their conditional probability intervals can overlap.

| Under `~/.econoclast/` | What you get |
|:--|:--|
| `batches/<ID>/index.html` and `summary.json` | Queue status, gaps and links to reports in input order |
| `cases/<ID>/tabula.html`, `tabula.md` and `tabula.json` | Human-readable findings and structured output |
| `cases/<ID>/code/` and `out/` | Scripts, calculations, figure crops and diagnostic records from completed checks |

Keep the original inputs. The case records locations and file sizes without monitoring later file changes. Use `econoclast cases` to find a case and `econoclast unpack CASE_ID` to restore archived material.

## Go deeper

Run `econoclast replicate spec.yaml -o out/` for a specification curve without an agent, or connect the [MCP server](docs/arsenal.md) to your own session with `claude mcp add econoclast -- econoclast arsenal`.

[Read a report](docs/interpreting-reports.md) · [Mechanism probabilities](docs/mechanism-probabilities.md) · [Specification format](docs/replication.md) · [Architecture](docs/architecture.md) · [The Ravenna mosaic](docs/world.md) · [Contribute](CONTRIBUTING.md)

For research use, cite **shoal-rat, *Econoclast*** with the [repository URL](https://github.com/shoal-rat/econoclast) and the release or commit you used. The software is available under the [MIT License](LICENSE). Papers, datasets and images retain their own terms.
