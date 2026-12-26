# Mille Viae: a thousand roads

Use the same specification in the CLI and the `mille_viae` tool. Start from the published
table, edition and population, record any deviations, and explain which alternatives could
credibly identify the same quantity. Keep design-critical variables fixed. A change of sample
can change the target population, even if the statistical model is unchanged.

## 1. Declare the comparison before looking at estimates

```yaml
data: data.csv
outcome: log_downloads
treatment: post_reform
required_controls: [prior_downloads]       # present in every regression
controls_pool: [size, age]                 # independently optional here
fixed_effects: [[unit], [unit, week]]
cluster: [unit]                            # use "" to include unclustered robust inference
sample_filters: ["", "year >= 2020"]       # "" means full sample
estimator: ols                             # ols | iv | logit
preferred_sign: 1                          # direction explicitly claimed by the paper
min_effect: 0.05                           # illustrative, supply a substantive rationale
effect_unit: "log points per reform"
reference:                                 # match the paper where possible
  controls: [size]                         # optional controls only
  fe: [unit, week]
  cluster: unit
  filter: ""
```

- Give `min_effect` only with a documented decision threshold, a nonempty `effect_unit`
  and a direction of +1 or −1. A coefficient meets the threshold if
  `preferred_sign × coefficient >= min_effect`. For a reduction of at least two days,
  set `preferred_sign: -1`, `min_effect: 2` and `effect_unit: days`. Use the coefficient
  scale, e.g. log odds for logit. Explain any conversion to levels, money or welfare separately.
- **Migration:** explicit FE, cluster and sample lists now contain exactly the admissible choices.
  To recover the former automatic alternatives add `[]` to `fixed_effects`, `""` to `cluster`
  and `""` to `sample_filters`. Omitted lists default to no FE, unclustered robust covariance
  and full sample. Review every filter locally before execution. Pandas query expressions require
  trusted input.
- The default reference uses all optional controls, the last FE choice, first cluster and first
  sample. Each reference choice must be in the grid. Without an explicit `preferred_sign`, the
  legacy directional summaries describe the sample median (`sign_source: median`).
- `controls_mode: auto` uses all subsets through six optional controls. Larger pools use
  none, all, individual controls and leave-one-out choices. Other modes are `allnone`,
  `incremental` (prefixes) and `powerset`. For constraints across dimensions that make the
  product inappropriate, run separate grids, retain each output and explain the restrictions.

## 2. Run and interpret

```bash
econoclast replicate spec.yaml -o out/
```

`out/viae.json` contains the configuration without its local data path, the individual
specifications, their estimates and approximate pointwise 95% normal intervals. In
`spec_curve.summary`, `n_specs_enumerated` is the available grid size before sampling.
The cap (`max_specs`, default 2000) includes the reference, with remaining choices sampled
without replacement using seed 0. Compare attempts, valid estimates and failures. Inspect
`spec_curve.failures` for invalid filters, insufficient data and unusable fits. If no fit
succeeds the command reports the reasons and stops. A failed reference or a grid with only the reference available leaves
flip counts unavailable. Check `n_comparisons` before assessing stability.

Read `spec_curve.summary.sensitivity` alongside `spec_curve.png`:

1. Count positive, zero and negative estimates. Compare how often the interval includes zero
   and how often the point estimate meets the declared minimum. `ci95_reaches_min_effect` counts
   intervals entirely at or beyond the minimum in the claimed direction. `ci95_below_min_effect`
   counts those entirely below it. The rest straddle the threshold.
2. `sign_flips` counts strictly opposite signs relative to a nonzero reference. A zero estimate
   is separate. `threshold_flips` counts changes in the yes/no decision on the minimum.
   `nearest_sign_flip` and `nearest_threshold_flip` give the first minimum-distance example
   among successful attempts. Each control or FE toggle costs one, as does each switch of
   cluster or sample rule. Ties follow grid order. Inspect the reported changes, coefficient
   difference, intervals and sample sizes. The nearest tested switch may have no substantive
   justification, and a sampled grid may miss closer switches.
3. Results share data. Percentages describe the fitted choices only. Pointwise intervals do
   not test the difference between specifications or adjust for selection. A split at p=.05
   alone creates no finding. A change accompanied by disjoint pointwise intervals can produce
   an informational note with zero score weight. Separately assess identification, rival
   mechanisms and transport to other populations before discussing policy.

To reproduce the planted sign reversal, magnitude-only crossing, honest null, stable positive
effect and IV uncertainty checks without a live agent, run
`python -m pytest -q tests/test_sensitivity.py`.

## Design-specific estimators

When the config carries the relevant columns, replication mode also runs the proper design checks.

For RDD (`running_var`, `cutoff`), it runs the **McCrary (2008) density test**: it bins the running
variable so the cutoff is a bin edge, fits a triangular-kernel local linear to the histogram on each
side, and tests the log-density jump `theta = log f(+) - log f(-)` with McCrary's standard error. A
jump warrants checking sorting, rounding and sampling at the threshold. Review the bandwidth scan.
For publication, confirm with `rddensity` (Cattaneo-Jansson-Ma); the local-linear estimator has
boundary bias, so the flag is deliberately conservative.

For staggered DiD, give a `cohort` column (each unit's first treated period, 0 for never-treated) or
the single-treatment fields (`unit`, `time`, `treated`, `treat_time`). It then computes:

- **Callaway and Sant'Anna (2021)** group-time effects ATT(g, t) from clean 2x2 comparisons against
  not-yet-treated units, aggregated into an overall effect and an event study, with a clustered
  bootstrap for standard errors and a pre-trend check on the leads.
- **Sun and Abraham (2021)** interaction-weighted event study, as an independent cross-check.
- A **Goodman-Bacon style** contrast: the plain two-way fixed-effects estimate against the
  Callaway-Sant'Anna overall effect. A large gap or a sign flip prompts a check of weighting,
  treatment dynamics and comparison groups. A gap alone cannot diagnose its cause.

## The authors' own code

New Max audits default to research mode. Use `--no-research` for a supplied-materials review
without online retrieval or the submission runner. Both modes use the model service.

1. **Get the inputs.** Attach a file or folder in the CSV `data` column. The queue stages it in
   `offerings/`. In research mode, `fetch_dataset(url)` returns a directory under `data/` and
   the program paths it found. `public_series` retrieves FRED and World Bank data.
2. **Prepare the case on Mac.** Call `prepare_environment(packages=["pandas", "openpyxl"])`
   with the packages your analysis uses. It installs compatible Python wheels under
   `runtime/python/` using uv or pip. Names and exact version pins are accepted. Call the tool
   with an empty list to inspect installed distributions. The separate shared workshop used
   by `fabrica_build` belongs to the configured-agent workflow.
3. **Run a program.** Pass the chosen attachment or a downloaded program to `run_submission`.
   Python, R and shell scripts use installed runtimes on macOS. The program runs offline in a
   fresh working copy with a five-minute timeout. Inspect the returned working directory,
   return code and console output. An unavailable runtime or dependency can prevent a rerun.
4. **Convert data.** Write a conversion script in `code/` and specify the selected input paths in
   `inputs`. For example, `run_submission(script="code/convert.py", inputs=["offerings/survey.xlsx"])`
   copies the script and workbook into the run directory. Read `offerings/survey.xlsx` there
   and write `out/survey.csv`. Use the returned file path from `outputs` for the next check.
   This keeps the original workbook intact.

Record the script, command, package versions, input and output locations. Distinguish an original
script run from an independent reconstruction. Compare releases, filtering, code paths and
rounding before interpreting discrepancies. For the assessment of intent and evidence quality,
see [Mechanism probabilities](mechanism-probabilities.md).

## What it is and isn't

- It runs *your* (or the agent's) specification of the multiverse: garbage in, garbage out. The agent
  should derive `outcome`/`treatment`/`controls` from the paper, not guess.
- OLS and logit support FE dummies and one-way clustering. For IV, use a single numeric
  endogenous treatment with excluded instruments. The 2SLS sandwich uses structural residuals
  and fitted regressors. Check instrument strength, exclusion, small cluster counts and any
  weak-identification concerns separately. The intervals assume asymptotic normality.
- RDD/DiD checks are **screening** tests; confirm with `rdrobust` and Callaway-Sant'Anna / Sun-Abraham.

**References:** Simonsohn, Simmons & Nelson (2020, *Nat. Hum. Behav.*, specification curve);
Steegen et al. (2016, multiverse analysis).
