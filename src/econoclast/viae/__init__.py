"""Mille Viae, a thousand roads: re-estimate the result across every defensible specification.

This is the strike in the Throne Hall. It needs the data. Given a ``SpecConfig`` (which
the Sicarius fills in after reading the paper and the dataset's columns) it runs a
specification curve and, when the design calls for it, the McCrary density test,
bandwidth sensitivity, Callaway-Sant'Anna, Sun-Abraham and the Goodman-Bacon contrast,
then turns what it finds into wounds.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from econoclast.case.models import Wound
from econoclast.log import get_logger
from econoclast.viae.did import event_study
from econoclast.viae.io import load_table as _load
from econoclast.viae.models import SpecConfig, SpecCurve, SpecResult
from econoclast.viae.multiverse import run_multiverse
from econoclast.viae.rdd import mccrary_density_test, rdd_estimate
from econoclast.viae.staggered import bacon_diagnostic, sun_abraham

log = get_logger("replication")

__all__ = [
    "SpecConfig",
    "SpecCurve",
    "SpecResult",
    "run_multiverse",
    "run_replication",
    "viae_wounds",
    "template_config",
]


def run_replication(config: SpecConfig) -> dict[str, Any]:
    """Run every applicable replication check and return a structured result."""
    out: dict[str, Any] = {}
    curve = run_multiverse(config)
    out["spec_curve"] = curve.to_dict()
    out["spec_curve"]["config"] = {k: v for k, v in asdict(config).items() if k != "data"}

    if config.running_var and config.cutoff is not None:
        df = _load(config.data)
        out["rdd_manipulation"] = mccrary_density_test(df[config.running_var], float(config.cutoff))
        out["rdd_sensitivity"] = rdd_estimate(df, config.outcome, config.running_var, float(config.cutoff))

    # Staggered DiD: prefer a cohort column; otherwise synthesise one from a
    # single treatment time + a treated indicator.
    cohort_col = _resolve_cohort(config)
    if cohort_col is not None and config.unit and config.time:
        df = _load(config.data)
        if cohort_col == "_cohort" and "_cohort" not in df.columns:
            df["_cohort"] = (df[config.treated] > 0).astype(float) * float(config.treat_time)
        out["did_callaway_santanna"] = bacon_diagnostic(
            df, unit=config.unit, time=config.time, outcome=config.outcome, cohort=cohort_col)
        out["did_sun_abraham"] = sun_abraham(
            df, unit=config.unit, time=config.time, outcome=config.outcome, cohort=cohort_col)
    elif config.unit and config.time and config.treated and config.treat_time is not None:
        df = _load(config.data)
        out["did_event_study"] = event_study(
            df, unit=config.unit, time=config.time, outcome=config.outcome,
            treated=config.treated, treat_time=config.treat_time)

    return out


def _resolve_cohort(config: SpecConfig) -> str | None:
    if config.cohort:
        return config.cohort
    if config.unit and config.time and config.treated and config.treat_time is not None:
        return "_cohort"
    return None


def viae_wounds(result: dict[str, Any], artifact: str = "") -> list[Wound]:
    """Turn a replication result into computation wounds (empty when the result holds)."""
    arts = [artifact] if artifact else []
    findings: list[Wound] = []
    curve = result.get("spec_curve", {})
    summ = curve.get("summary", {})
    rows = curve.get("results", [])
    if len(rows) > 1:
        # A lone p-value or a split at .05 is not evidence that the effect changed.
        # Only annotate widely separated estimates. This is a descriptive screen,
        # not a test of their (correlated, selected) difference.
        low = min(r["coef"] + 1.96 * r["se"] for r in rows)
        high = max(r["coef"] - 1.96 * r["se"] for r in rows)
        sensitivity = summ.get("sensitivity", {})
        mixed_precision = 0 < summ.get("share_significant", 0) < 1
        if low < high and (mixed_precision or sensitivity.get("sign_flips")
                           or sensitivity.get("threshold_flips")):
            findings.append(Wound(
                blade="mille_viae", evidence_kind="computation", artifacts=arts,
                title="Estimates vary across specifications with non-overlapping pointwise intervals",
                severity="info", confidence=0.8,
                detail=(f"Across {len(rows)} fitted specifications the coefficient spans "
                        f"[{summ.get('min_coef')}, {summ.get('max_coef')}]. At least two approximate "
                        "95% intervals are disjoint. Shared data and differing target populations "
                        "limit causal comparisons."),
                remedy="Compare the exact controls, fixed effects, retained cases and identifying assumptions.",
                data=summ,
            ))

    rdd = result.get("rdd_manipulation", {})
    if rdd.get("ran") and rdd.get("suspect"):
        findings.append(Wound(
            blade="persona", evidence_kind="computation", artifacts=arts,
            title="Density of the running variable jumps at the cutoff (McCrary test)", severity="low", confidence=0.55,
            detail=(f"McCrary density test: log-density jump theta={rdd['theta']} "
                    f"(z={rdd['z']}, p={rdd['p']}). Sorting, heaping or sampling rules can produce a jump."),
            remedy="Compare bandwidths, rddensity estimates and covariate continuity at the cutoff.",
            data=rdd))
    sens = result.get("rdd_sensitivity", {})
    if sens.get("ran") and sens.get("sign_stable") is False:
        findings.append(Wound(
            blade="scutum", evidence_kind="computation", artifacts=arts, title="RDD point estimates vary in sign across bandwidths", severity="info", confidence=0.7,
            detail=f"Local jumps and uncertainty by bandwidth: {sens['estimates']}",
            remedy="Report the CCT optimal bandwidth and a bandwidth-sensitivity plot.",
            data=sens))

    # Staggered DiD via Callaway-Sant'Anna + the TWFE-vs-CS (Goodman-Bacon) check.
    bac = result.get("did_callaway_santanna", {})
    if bac.get("twfe_biased"):
        findings.append(Wound(
            blade="persona", evidence_kind="computation", artifacts=arts,
            title="TWFE and Callaway-Sant'Anna point estimates differ", severity="info", confidence=0.7,
            detail=(f"The plain two-way fixed-effects estimate is {bac.get('twfe')}, but the "
                    f"Callaway-Sant'Anna overall ATT is {bac.get('cs_overall')} "
                    f"(gap {bac.get('gap')}{', sign flip' if bac.get('sign_flip') else ''}). With "
                    "staggered timing, check weighting, treatment dynamics, comparison groups and uncertainty."),
            remedy="Compare heterogeneity-robust estimates from Callaway-Sant'Anna and Sun-Abraham.",
            data={k: bac.get(k) for k in ("twfe", "cs_overall", "cs_se", "gap", "sign_flip")}))
    if bac.get("cs_pretrend_violated"):
        findings.append(Wound(
            blade="persona", evidence_kind="computation", artifacts=arts,
            title="At least one Callaway-Sant'Anna lead interval excludes zero", severity="low", confidence=0.55,
            detail="Pointwise intervals cover individual leads. Anticipation and sample composition can affect them.",
            remedy="Compare the event-study plot with the joint lead test and its power.",
            data={"event_study": bac.get("event_study")}))

    did = result.get("did_event_study", {})
    if did.get("ran") and did.get("pretrend_violated") and not bac:
        findings.append(Wound(
            blade="persona", evidence_kind="computation", artifacts=arts,
            title="Pre-trends: lead coefficients are jointly non-zero", severity="high", confidence=0.7,
            detail=f"The joint test rejects zero pre-treatment leads (p={did.get('joint_pretrend_p')}).",
            remedy="Plot leads and lags. For staggered timing, compare Callaway-Sant'Anna and Sun-Abraham.",
            data={"leads": did.get("leads")}))

    return findings


def template_config(data_path: str) -> SpecConfig:
    """Generate a starter config by inspecting the dataset's columns."""
    df = _load(data_path)
    cols = list(df.columns)
    numeric = [c for c in cols if str(df[c].dtype).startswith(("int", "float"))]
    return SpecConfig(
        data=data_path,
        outcome=numeric[0] if numeric else (cols[0] if cols else "OUTCOME"),
        treatment=numeric[1] if len(numeric) > 1 else "TREATMENT",
        controls_pool=numeric[2:8],
        fixed_effects=[],
        cluster=[],
        sample_filters=[],
    )

