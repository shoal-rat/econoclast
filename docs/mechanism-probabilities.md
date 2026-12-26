# Conditional probabilities for competing mechanisms

Assess one observation at a time. A transcription mistake can coexist with selective
reporting or a deliberate edit. A documented numerical error supports a statement
about the result. Attribution to a person and conclusions about intent require
additional, independently checked evidence.

## What is being estimated

The three binary events are `error` (an unintentional error contributed), `selection`
(method choice or selective reporting contributed), and `manipulation` (deliberate
fabrication or alteration contributed). Each comparison is against the absence of
that event, with other mechanisms allowed on either side. The three posterior
probabilities can sum to more or less than one. They do not identify how often
mechanisms co-occur or the probability of at least one mechanism.

For each event H, specify a prior interval for p = P(H) in a relevant reference
population, and an interval for a **single** joint likelihood ratio

```text
L = P(whole evidence pattern | H) / P(whole evidence pattern | absence of H)
q = P(H | whole evidence pattern) = p L / (1 - p + p L)
```

The computation evaluates interval corners. The posterior is nondecreasing in each
argument wherever its denominator is positive. Bounds cover all combinations of
the supplied intervals. This can be conservative if some combinations are infeasible.
Corner cases with zero evidence mass are excluded. If all corners have zero mass,
the calibration is invalid. The output is a sensitivity interval conditional on these
assumptions. It has no guaranteed coverage of a real-world source of misconduct.

## What to supply

Call `investigation_schema()` for the full input contract. For each hypothesis,
record a prediction, a test with source locations, evidence for and against, and
its strength. Identify the act, responsibility, intent, limits and a result that
would change the assessment. In `inflict_wound`, place optional calibration under
`investigation.calibration`. This illustrative fragment uses **synthetic** inputs.

```json
{
  "reference_class": "Synthetic records screened by the same protocol",
  "evidence": "Two related diagnostics both triggered in the same record",
  "prior_source": "notes/synthetic-base-rates.txt",
  "likelihood_source": "notes/synthetic-joint-rates.txt",
  "priors": {"selection": [0.2, 0.4]},
  "joint_lr": {"selection": [0.5, 2]}
}
```

These example file names are placeholders. For a calibrated finding,
`prior_source` and `likelihood_source` must point to verifiable, nonempty,
regular files inside the case, without symlink traversal. Preserve authorized
records, release date, page or table, exact definitions and calculations.
The case lists relative paths and file sizes. Reviewers assess authenticity,
coding accuracy and applicability to this case. If the calibration materials
are missing, report that limitation and leave the affected interval at [0, 1].

- Use the same sampling frame, diagnostic procedure and event definitions
  in both records. Account for how the case came to attention, including
  screening and publication. Avoid counting selection into the sample twice.
- Estimate joint rates from independently labeled, comparable examples.
  Account for uncertainty, missing labels, temporal shifts and differential
  ascertainment. Multiple flags from one table or repeated computations on one
  dataset may depend on one another. Multiplying their separate ratios would
  require additional assumptions. This input accepts one joint ratio per event.
- A p-value, a missing replication package, a model confidence score or a
  fragility score cannot supply this ratio. If the calibration is unavailable,
  omit the affected event and record the gap in `limits`. Keep private
  evidence local and minimize personal information.

## Reading the result

In the illustration, `selection` has bounds [1/9, 4/7]. The other two events each
retain [0, 1], meaning the inputs do not identify them. A neutral likelihood
ratio of one leaves the specified prior unchanged. The method is `bounded_bayes`
when at least one event has both inputs and the shared source context.
`calibrated` lists those events. Otherwise the method is `unidentified`.
Missing joint evidence or missing source context also leaves all intervals
at [0, 1]. Malformed bounds or unsupported fields raise validation errors.

A narrow interval alone cannot justify an attribution. In addition to checking
calibration, distinguish the result, process and intent traces and document
the strongest rebuttal and what would overturn the assessment. Preserve
alternative explanations when evidence is ambiguous. A recorded decision
indicates the best-supported interpretation, allowing coexistence.

The ranked decision `suspected_manipulation` concerns the existing manipulation event. It does not
add a fourth event or assign a posterior. `act_status` records the observable operation separately.
The most likely cause may be clear even when trustworthy probability bounds are unavailable.

## Offline verification

Run `python -m pytest -q tests/test_odds.py`. Tests cover hand-calculated
posterior values, changes in base rates, overlapping mechanisms, missing
or partial inputs, invalid bounds and attempted duplication of evidence.

The unit tests verify arithmetic. They provide no estimate of real-paper detection accuracy or calibration.
