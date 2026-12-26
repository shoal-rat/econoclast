# Routing research audits with GPT-6.3 Astra

Run `econoclast batch papers.csv --lang zh --astra-max --preview` and inspect the manifest. Resume the
printed ID with `econoclast batch --resume ID --jobs 2 --astra-max` for two simultaneous papers.
See [batch modes and permissions](batch-audit.md) for a single job with independent reviewers and for
the offline arithmetic screen. That screen uses only local files and has no model, figure
interpretation or verdict.

New Max audits default to web research. Use `--no-research` for supplied materials only. Both
modes use the model service. A single job follows `subagents`. With more than one job the
queue disables additional reviewers. Resuming a queue preserves its original mode.

The CSV `data` field can select a local file or directory. The queue stages regular files in
`offerings/` without following symlinks. Research mode also downloads materials through
`fetch_dataset` and `public_series`. On Mac, `prepare_environment` installs compatible Python
wheels for the case and `run_submission` can run a program in a separate offline working
copy. See [running code and converting data](replication.md#the-authors-own-code).

## What changed

The default task asks which central claim survives and which evidence could overturn the answer.
Eight scene names remain for navigation and replay. The agent can go straight to a decisive check,
skip data acquisition if no data exist, and revisit the original after finding a contradiction.
Only actual visits are shown. A visit does not count as a successful check.

- `read_paper` records the edition label. Use `detail=True` for the extended outline. A detector hit in
  references does not select an estimator. `mark_target` uses the confirmed design, estimator,
  availability and optional `decisive_test`. The same edition and target can be reread without
  dropping evidence. Changing either starts a new scope, with earlier events preserved.
- Request comma-separated checks with `proclaim(station, note, focus)`. Explicit focus replaces design
  hints. A targeted question about plots, injected noise or missing data adds the corresponding methods. Current topics include `archive`, `qualitative`, `did`, `iv`, `rct`, `rdd`, `matching`, `panel_fe`,
  `structural`, `statistics`, `versions`, `data`, `no_data`, `noise`, `figures`, `manipulation` and `robustness`.
  For a historical assignment rule, first seek the dated directive and contrary cases. For an oral
  account, trace the speaker, source selection, translation, surrounding passage and rival reading.
- New Codex cases specifying `gpt-6.3-astra` use `adaptive_v1`. Record the target, relevant
  edition and quotation lines, assessment and the observation that would overturn it. Missing
  materials limit the scope of the report. The case retains the recorded findings without
  automatically checking for later changes to files.
- For quantitative claims, separate direction, meaningful scale, identification and policy scope.
  Record the generating script, case-relative input and output paths, file sizes, command,
  environment, tolerance and assumptions with `reproduce`. If publication arithmetic is the
  only feasible calculation, state which rows were checked and what remains unresolved.
- Investigate what was changed, by whom, with what evidence of intent. Rank competing explanations
  and give evidence for and against each. [Conditional probabilities](mechanism-probabilities.md)
  can overlap. A private assessment can establish an act from the evidence before an official ruling.
  A collaboration event alone cannot authenticate the reviewers' independence.
- Resume uses `codex exec resume` with the current checks and access limits, and can recover from the
  case files if the thread is unavailable. The Max profile continues to use the configured CLI and
  account. No API migration or persistent-mode support is implied.

## Without a replication package

Supply the paper alone, plus authorized comparison files if available. A useful Chinese claim for
the CSV is “按原始口径核对表图，检查采集量、物理上下界和异常噪声。逐图核验关键数据点、图例和置信区间，
与案内早期版本核对重复图形和改动，列出证据及足以推翻判断的记录。”

1. Reconstruct denominators, subgroup totals, discrete support and row-level bounds. Compare with
   independent rosters, survey throughput, dated population counts and legal or physical limits,
   preserving units, year, definitions and revision history. Record source URLs, editions and
   the location of relevant evidence in attachments or online sources retrieved in research mode.
2. Use `table_constraints` on a transcribed, unweighted sample. Give the page, row, units and
   basis for the limits. Check rounding places, the SD denominator and whether the range is exact.
   An optional positive step denotes a grid starting at the lower endpoint. A successful necessary
   check alone does not validate the source. Grid searches can be inconclusive. Preserve the source
   and diagnostic JSON when recording a finding.
3. With bounded latent X and Y = X + e, the variance discrepancy gives a conditional minimum noise
   scale only under zero sample mean error, zero sample covariance and no clipping. Population
   independence does not ensure these sample conditions. If the same bounds hold for published Y,
   extra noise cannot rescue impossible moments. Compare identifiable records across releases.
   Test rounding, masking, confidentiality, alternate denominators, coding and measurement errors.
4. Use `inspect_figure(path="paper/input.pdf", page=3, box=[0.1,0.2,0.9,0.7])`. Pages are 1-based.
   Coordinates are fractions of the displayed page from its top left. Omit the box for the whole
   page. Use `other`, `other_page`, `other_box` for a second authorized panel. Keep case-relative copies for evidence cited in the report.
   Compare original plots first, then interiors excluding axes. Inspect source credits, captions,
   dates and reproduction rights. Distinguish reused data, an authorized reprint, an undisclosed
   image substitution and who is responsible. A visual match alone cannot decide plagiarism.
5. The tool returns PNG views and a local receipt. It compares normalized RGB edge maps, pooling
   2×2 maxima after a contrast floor of 8/255. It reports weighted intersection over union for six
   orientations and the three largest 8×8 grid differences after alignment. The original renders
   remain in `out/`. Inspect each crop for axis scaling, annotation loss and rasterization effects.
   Low-detail panels can be inconclusive. There is no automatic internet reverse image search.
   Mac uses Quartz. Other systems need an available supported renderer. Encrypted PDFs and
   sources over 64 MiB need a smaller authorized extract. For an image-only scan, identify
   the edition, page and region inspected and state which quotations could not be located.

## Official guidance and local implementation

| OpenAI source | Application here |
|---|---|
| [GPT-6.3 Astra prompting best practices](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.3-astra) | Keep the stable goal and evidence contracts. Drop fixed stage quotas. Compare identical tasks at the same effort and record blockers. |
| [Prompt engineering](https://developers.openai.com/api/docs/guides/prompt-engineering) | Give independent judgment, falsification goals, legal alternatives when blocked and an explicit completion check. Report only substantive changes. |
| [Rethinking skills and prompts](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra) | Return local design-specific checks as needed. Keep detailed probability and artifact schemas in tools. |
| [Model optimization](https://developers.openai.com/api/docs/guides/model-optimization) | Specify real cases and acceptance criteria before the comparison. Separate original-only findings from later evidence. Record misses, costs and attribution limits. |
| [Non-interactive Codex](https://developers.openai.com/codex/noninteractive/) | Invoke the installed CLI via exec and JSON events. Distinguish requested effort from observed turn metadata. |

These sources guide orchestration. Thresholds, statistical assumptions, integrity rules and the
Chinese investigation directive are local research choices. A combined A/B test cannot attribute
changes to one prompt sentence. Reserve independent case families before estimating calibration.
