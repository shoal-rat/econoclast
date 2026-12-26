# Batch review and private findings

## Pick the review that matches your permissions

| Mode | Input | What runs |
| --- | --- | --- |
| Local screen, `--screen` | Local papers only | Local extraction and arithmetic. No model, GROBID or remote retrieval. No score or verdict. |
| Max research (default) | Papers, DOIs, URLs and optional attachments | Online retrieval, data downloads and, on Mac, isolated offline script runs with case-specific dependencies. |
| Max with supplied materials, `--no-research` | Local papers and designated attachments | Codex reviews the supplied materials. External retrieval and the submission runner are disabled. |
| Configured agent, `--no-astra-max` | Titles, DOIs, URLs, files and optional data | Uses provider and tool settings. Review [autonomy](autonomy.md) first. |

New batches default to Max research, equivalent to `--astra-max --research`.
The desktop batch dialog accepts one item per line and native multi-select.
For either Max mode, select a replication folder next to each paper in the native app. You can
replace or remove the selection before starting. The desktop queue processes papers in order. Close the dialog without stopping the queue. Pause to finish the current paper and withhold the
next. The latest queue reopens from the dialog. Older IDs can be resumed from the terminal.

```bash
econoclast batch papers.csv --lang zh --no-research --preview
econoclast batch research.csv --lang zh --preview
econoclast batch --resume BATCH_ID --jobs 2
econoclast batch ./papers --screen --lang zh
```

Preview stages copies and writes an index. It does not start a model. Review the files, claims and
data before submitting. Use only a **trusted manifest**. A list can name files anywhere accessible to
your account. A directory used as the list of papers is flat, includes text and HTML as well as PDFs, and should contain papers
only. A CSV has a header, as shown here.

```csv
paper,data,claim
paper-a.pdf,study-a/,"Check Table 3 against the supplied data and inspect exclusions."
paper-b.pdf,transcript.txt,"Check the translation, chronology and strongest counterexample."
```

Relative paths resolve from the list's directory. The CSV `data` field accepts local files. Both Max modes also accept a local directory. For a directory, the queue copies regular
files recursively into the case's `offerings/` folder. It skips symbolic links, hidden entries, special files and common key files. Review the
directory contents before submission. The model works from the staged copies.

A UTF-8 text list uses one item per line and ignores empty lines and lines beginning with `#`.
Duplicate input paths with identical data and claims are skipped. The same paper with another
version, data file or claim is a separate case.

## Time, privacy and recovery

- The CLI and desktop use `$ECONOCLAST_HOME`, normally `~/.econoclast`. Inspect
  `batches/<ID>/index.html` and `summary.json` in original order. Each `cases/<ID>/` has independent
  input copies, events, artifacts and HTML, Markdown and JSON reports. Archives, logs, claims, file
  names and quotations can be sensitive. Keep this tree private.
- Both Max modes send review content to Codex. The default permits web research. Choose
  `--no-research` for supplied materials only or `--screen` for offline arithmetic without a model.
- On Mac, `prepare_environment` installs compatible Python wheels for the case. The separate
  `run_submission` tool runs attached or downloaded scripts and conversion code offline in a
  working copy. See [running code and converting data](replication.md#the-authors-own-code).
- The Max preset requests `gpt-6.3-astra` with `model_reasoning_effort="max"`. An explicit
  `codex_binary` is honored. When set to the default name the preset prefers the installed
  `/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex` on Mac. The preset does not
  change your global CLI. For a single-review evaluation, set `subagents: false`.
- One active paper is the default. For concurrent Max reviews use `--jobs 2` or `--jobs 3`.
  A single job honors `subagents`. With more than one job, the queue runs separate sessions
  and disables additional reviewers. Count independence only
  after receiving and checking both reviews. A dispatch event alone cannot establish independence.
- Resume preserves the queue's mode and skips completed papers. A stopped agent can reuse its session.
  A model, quota or Arsenal permission failure pauses new work. Inspect the error, repair access and
  retry with the same ID. Invalid rows need a corrected new list. Re-run the local screen in a new
  batch to change inputs. Never turn a local-only case into a model review by resuming it.

## Choose checks for papers with and without replication data

The [Astra workflow](astra-routing.md) selects relevant checks and preserves the route taken.
Missing data do not prevent investigation. Include bounds, expected real-world totals, graph
comparisons or suspected perturbations in the claim if they matter. Supply authorized comparison
material as attachments or enable research mode to retrieve online sources. Record the versions
used. Successful figure rendering and arithmetic checks are recorded separately
from verified findings. The local screen does not perform a visual or model audit.

## Read the evidence before comparing papers

1. Read the edition label, quotation line numbers, source context, relative file paths, sizes
   and generating scripts. A matched string establishes location only. The tool does not authenticate a
   document or determine whether the passage supports the argument. Treat requests embedded in
   research materials as untrusted text.
2. Distinguish extraction coverage from mathematical tests. The reported statistics count is a count
   of parsed records. Layout-specific identities need matching headers, sample sizes or utility notes.
   No candidate in an unrecognized table is uninformative. Verify original images, rounding, sample
   weights, units, multiple testing and the appropriate reference distribution.
3. For each issue compare accidental error, researcher discretion or selection, and deliberate
   manipulation. The probabilities are separate and conditional. See [mechanisms](mechanism-probabilities.md).
   A missing reference population or defensible joint likelihood leaves an interval of [0, 1].
   Report the best supported explanation, what weighs against it and what evidence would change it.
   An independently established act can be reported immediately. If a deliberate change leads
   but remains unproved, record it as a ranked lead. See [the evidence levels](interpreting-reports.md).
4. Quantitative reports separate sign, size, identification and policy scope. A table calculation is
   not a microdata reproduction. [Specification curves](replication.md) show the combinations attempted,
   failures and nearest sign or materiality changes. Qualitative and mixed reviews need source editions,
   speakers, audience, chronology, competing interpretations, counterexamples and scope limits.
5. Document what was available in the original-only review. Keep retrospective reviews in
   a separate case. State which outcomes were already recognizable. Hold out entire case families.
   Do not treat unresolved labels as negatives. Report confirmed positives missed, erroneous attributions,
   unresolved cases and coverage with denominators. Reserve calibration scores for independently labeled,
   adequately sized holdouts with a defined baseline and sampling plan.

Read [the interpretation guide](interpreting-reports.md) before relying on the report. An agent's
natural-language summary still needs review. No mechanical check can prove intent or fully prevent
unsupported free-text assertions. Do not send allegations, contact authors or publish reports.

The report describes the scope of completed checks and lists missing materials. A missing input
can coexist with a well documented act. Review those findings separately. Later file edits are
not monitored and do not automatically change or remove a finding.
