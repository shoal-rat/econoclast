"""Regression estimators for the multiverse (statsmodels-based).

We fit each specification ourselves rather than re-running author code, so the
results are safe and reproducible. OLS (with FE dummies and cluster-robust SEs),
logit, and a manual 2SLS for IV.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from econoclast.viae.models import SpecResult


def _q(name: str) -> str:
    return f"Q({name!r})"


def fit_spec(
    df: pd.DataFrame,
    *,
    outcome: str,
    treatment: str,
    controls: list[str],
    fixed_effects: list[str],
    cluster: str,
    estimator: str = "ols",
    instruments: list[str] | None = None,
    endogenous: str = "",
    spec: dict | None = None,
) -> SpecResult | None:
    """Fit one specification; return the focal coefficient's stats (or None on failure)."""
    import statsmodels.formula.api as smf

    cols = [outcome, treatment, *controls, *fixed_effects]
    if cluster:
        cols.append(cluster)
    if estimator == "iv":
        cols += [endogenous or treatment, *(instruments or [])]
    cols = [c for c in dict.fromkeys(cols) if c]
    if set(cols) - set(df.columns) or {outcome, treatment} & set(controls + fixed_effects):
        return None
    data = df[cols].copy()
    data = data.replace([np.inf, -np.inf], np.nan).dropna()
    if len(data) < max(20, len(cols) + 5):
        return None
    controls = [c for c in controls if data[c].nunique() > 1]  # "male" among the men says nothing: drop it, as Stata does

    if cluster and data[cluster].nunique() < 2:
        return None
    try:
        if estimator == "iv":
            return _fit_iv(data, outcome, controls, fixed_effects,
                           instruments or [], endogenous or treatment, cluster, spec)
        rhs = " + ".join([_q(treatment), *[_q(c) for c in controls],
                          *[f"C({_q(fe)})" for fe in fixed_effects]]) or "1"
        formula = f"{_q(outcome)} ~ {rhs}"
        model = smf.logit(formula, data=data) if estimator == "logit" else smf.ols(formula, data=data)
        if model.exog.shape[1] >= len(data) or np.linalg.matrix_rank(model.exog) < model.exog.shape[1]:
            return None
        if cluster:
            res = model.fit(cov_type="cluster", cov_kwds={"groups": data[cluster]}, disp=0)
        else:
            res = model.fit(cov_type="HC1", disp=0)
        if estimator == "logit" and not res.mle_retvals.get("converged"):
            return None
        return _extract(res, treatment, len(data), spec)
    except Exception:  # an invalid fit is recorded in the curve's failures
        return None


def _extract(res, treatment: str, n: int, spec: dict | None) -> SpecResult | None:
    key = _q(treatment)
    if key not in res.params.index:
        # A categorical expansion or a similarly named control is not the focal coefficient.
        return None
    coef = float(res.params[key])
    se = float(res.bse[key])
    t = float(res.tvalues[key])
    p = float(res.pvalues[key])
    return SpecResult(coef=coef, se=se, t=t, p=p, n=n, spec=spec or {})


def _fit_iv(data, outcome, controls, fixed_effects, instruments,
            endogenous, cluster, spec) -> SpecResult | None:
    """One endogenous regressor. Compute HC1/cluster scores from structural residuals."""
    import statsmodels.formula.api as smf
    from scipy.stats import norm

    exog = [_q(c) for c in controls] + [f"C({_q(fe)})" for fe in fixed_effects]
    if not instruments or set(instruments) & {endogenous, outcome, *controls, *fixed_effects}:
        return None
    fs_rhs = " + ".join([_q(i) for i in instruments] + exog)
    fs = smf.ols(f"{_q(endogenous)} ~ {fs_rhs}", data=data).fit()
    if fs.df_resid <= 0 or fs.model.rank < fs.model.exog.shape[1]:
        return None
    rhs = " + ".join([_q(endogenous), *exog])
    model = smf.ols(f"{_q(outcome)} ~ {rhs}", data=data)
    focal = model.exog_names.index(_q(endogenous))
    projected = model.exog.copy()
    projected[:, focal] = fs.fittedvalues
    n, k = projected.shape
    if np.linalg.matrix_rank(projected) < k:
        return None
    inverse = np.linalg.pinv(projected)
    beta = inverse @ model.endog
    # Second-stage OLS residuals use the fitted treatment and misstate uncertainty.
    influence = inverse[focal] * (model.endog - model.exog @ beta)
    correction = n / (n - k)
    if cluster:
        groups, unique = pd.factorize(data[cluster])
        g = len(unique)
        influence = np.bincount(groups, weights=influence)
        correction = g / (g - 1) * (n - 1) / (n - k)
    se = float(np.sqrt(correction * (influence @ influence)))
    if se <= 0:
        return None
    coef = float(beta[focal])
    return SpecResult(coef=coef, se=se, t=coef / se, p=float(2 * norm.sf(abs(coef / se))),
                      n=n, spec=spec or {})
