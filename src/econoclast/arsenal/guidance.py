"""On-demand methods for the current audit question."""

from __future__ import annotations

import re

# Stable scene IDs also serve old cases and direct MCP clients. No visit is a prerequisite.
STATION_ORDERS = {
    "classis": "Locate the intended edition and load it with read_paper.",
    "scriptorium": "Use mark_target for the claim, design, units and decisive test.",
    "forum": "Test reverse causation (inversio), assumptions (theoria) and real-world feasibility (mundus).",
    "horreum": "Trace records, sampling and omissions. Without data, reconstruct publication constraints.",
    "fabrica": "Rebuild the decisive result. Compare estimates, SEs and tolerance with reproduce.",
    "palatium": "Attack identification. Test omitted outcomes, negative controls or a rival interpretation.",
    "aula": "Hold the estimand fixed and stress-test assumptions. Find sign and materiality reversals.",
    "curia": "Use review_claim for the assessment and pronounce_verdict for the report.",
}


GUIDES = {
    "did": "Check the actual treatment map, dates and comparison support against a roster or directive. "
           "Test pre-trends, anticipation, spillovers, changes in composition and timing heterogeneity. "
           "Quantify the untreated trend difference that reverses the effect. Check effective clusters.",
    "iv": "Map assignment to exposure. Check first-stage strength and weak-IV intervals. Bound direct paths "
          "that break exclusion. Identify compliers and test the implications of monotonicity.",
    "rdd": "Verify the cutoff rule and running variable against source records. Test sorting, covariate jumps, "
           "other policies at the threshold, bandwidths and placebo cutoffs. Separate local and global claims.",
    "rct": "Compare allocation records with the protocol, baseline counts and follow-up. Check attrition bounds, "
           "treatment receipt, randomization units, spillovers and ITT versus treatment-on-treated.",
    "matching": "Test overlap, post-match balance, extreme weights and sensitivity to an omitted confounder. "
                "Compare common-support estimates to the target population.",
    "panel_fe": "Recover the within-unit contrast. Check sample turnover, time-varying shocks, collinearity "
                "and the independent assignment units behind uncertainty estimates.",
    "structural": "Identify which moments discipline the parameter. Rebuild a counterfactual changing the least "
                  "identified assumption. Test whether policy ranking survives and state the welfare units.",
    "archive": "Trace the claim back to dated registers, shelfmarks, image provenance and independent copies. "
               "Test the actual assignment or sampling rule against exceptions. Compare surrounding pages, "
               "other editions and transcription conventions before identifying any substitution or omission.",
    "qualitative": "Trace speaker, audience, date, genre, translation and selection to the source. Restore the "
                   "surrounding passage. Search the excluded corpus for a counterexample or rival reading. "
                   "Use review_claim.sources for extracts.",
    "no_data": "Rebuild denominators, variances, accounting totals, subgroup identities and dates from tables "
               "and plotted points. Compare against dated census or archival counts, survey capacity, price "
               "units and feasible rates. Test missingness, weights and definition changes. Bound the smallest "
               "correction needed. Label observed versus assumed bounds. Use table_constraints for hard ranges.",
    "noise": "Predict what additive jitter, masking or record swapping would change: variance and covariance, "
             "grid violations, clipped endpoints and residual dependence across releases. Check pre-noise "
             "definitions, privacy disclosures, measurement error, weights and rounding. Compare linked versions "
             "when available. Estimate the noise scale under each assumption.",
    "figures": "Use inspect_figure to read the original and compare the plotted marks, not just captions. "
               "Digitize decisive values with axis units, scale and pixel uncertainty. Check impossible CIs, "
               "repeated traces, edits, inconsistent labels, transformations and image seams. Compare the plotted areas "
               "against other panels and earlier publications. Examine chronology, attribution, "
               "shared templates, common data and permissions. Measure the impact on the claim.",
    "statistics": "Use abacus or forensics_paper to locate constraints. Recalculate the decisive cells from the "
                  "original, allowing rounding, missingness and multiple searches. Test one joint explanation "
                  "across tables, then try to break it on a reserved cell.",
    "versions": "Use compare_versions on dated editions or the analysis plan. Track outcomes, silent exclusions, "
                "nulls, changed hypotheses and effect sizes. Distinguish a documented change from its author "
                "or motive, and a missing version from a negative comparison.",
    "data": "Compare raw records, the dictionary and submitted code. Check IDs, duplicate joins, missing "
            "codes, attrition, exclusions and weights. Rebuild counts before and after each disputed step. "
            "Re-run without it and measure the change.",
    "manipulation": "Name a specific fabrication, alteration or suppressed result. Predict its trace in the source, "
                    "formula history, timestamped logs or preregistration. Test collection feasibility and compare "
                    "with a common processing error. Recover omitted observations and measure their leverage.",
    "robustness": "Define the estimand, minimum meaningful effect, reference, controls and plausible alternatives "
                  "before varying assumptions. Report sign and materiality thresholds separately. Record failures "
                  "and uncertainty. A share of specifications is descriptive.",
}

# Only the reviewer-selected design/estimator can trigger method-specific instructions automatically.
# A word in the bibliography (or an ordinary English 'did') is not a research design.
_PATTERNS = {
    "did": r"\b(?:DiD|DID|TWFE)\b|(?i:difference[- ]in[- ]differences?|event[- ]stud(?:y|ies))|双重差分|事件研究",
    "iv": r"\bIV\b|(?i:\b2sls\b|instrumental variable)|工具变量",
    "rdd": r"\bRD[D]?\b|(?i:regression discontinuity)|断点回归|回归不连续",
    "rct": r"(?i:\brct\b|randomi[sz]ed (?:trial|experiment|control|assignment))|随机(?:试验|实验|分配|对照)",
    "matching": r"(?i:propensity score|\bIPTW?\b|matching|synthetic control)|匹配|合成控制",
    "panel_fe": r"(?i:fixed effects|panel_fe)|固定效应",
    "structural": r"(?i:structural|discrete choice)|结构(?:模型|估计)",
    "archive": r"(?i:historical|archiv|manuscript)|档案|史料|手稿|经济史",
    "qualitative": r"(?i:qualitative|hermeneutic|interview|discourse|oral history)|质性|定性|访谈|话语|口述史",
}

_EXTRA = {
    "classis": "Use fetch_paper or an open repository.",
    "horreum": "Use find_data_links and public records.",
    "fabrica": "Use audit_code and fabrica_run.",
    "aula": "Use mille_viae for a specification curve.",
}
_LOCAL = {
    "classis": "Start with the attached paper.",
    "horreum": "Inspect offerings/.",
    "fabrica": "Save scripts in code/ and results in out/.",
    "aula": "Compute a sensitivity bound or counterexample.",
}
_RESEARCH = {
    "classis": _EXTRA["classis"],
    "horreum": "Locate and download records with find_data_links, fetch_dataset and public_series.",
    "fabrica": "Use prepare_environment and run_submission to convert data, reproduce results and test alternative inputs.",
    "aula": _LOCAL["aula"],
}


def station_orders(station: str, local: bool, research: bool = False) -> str:
    routes = _RESEARCH if research else _LOCAL if local else _EXTRA
    return (STATION_ORDERS[station] + " " + routes.get(station, "")).strip()


def focus_checks(focus: str = "", design: str = "", estimator: str = "") -> dict[str, str]:
    """An explicit focus overrides inference. Return the selected guides in order."""
    if focus.strip():
        keys = [k for k in re.split(r"[,\s，]+", focus.strip().lower()) if k in GUIDES]
    else:
        text = (design + " " + estimator)[:1000]
        keys = [s.strip().lower() for s in (design, estimator) if s.strip().lower() in GUIDES]
        keys.extend(k for k, pattern in _PATTERNS.items() if re.search(pattern, text))
    return {k: GUIDES[k] for k in dict.fromkeys(keys)}


_TOPICS = {
    "no_data": r"no (?:raw |micro)?data|without (?:a )?(?:replication (?:package|dataset)|microdata)|无(?:复现|原始)?数据|没有(?:复现|原始)?数据|仅有原文",
    "noise": r"\bjitter(?:ing)?\b|(?:added|additive|injected|artificial) noise|record swapping|噪[声音]|加噪|扰动|数据脱敏",
    "figures": r"\b(?:fig(?:ure)?s?\.?\s*\d|plots?\b|panels?\b|image (?:reuse|manipulation))|读图|图表|图像|图片|图形|图示|图\s*\d|抄图",
}


def target_checks(checks: dict[str, str], availability: str, *topics: str) -> dict[str, str]:
    """Use the user question and targeted claim, without scanning unrelated paper text."""
    text = " ".join((availability, *topics))
    selected = {key: GUIDES[key] for key, pattern in _TOPICS.items() if re.search(pattern, text, re.I)}
    if re.search(r"unavailable|not (?:available|provided|supplied)|未提供|不可得|无法获取|没有|缺失", availability, re.I):
        selected["no_data"] = GUIDES["no_data"]
    return {**selected, **checks}
