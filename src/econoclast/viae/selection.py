"""Canistrum, measured: were these countries, years or firms picked because they agree?

Give the full dataset the authors could have used and the units they did use. The screen
re-estimates the headline on their sample, on everything available and on what they left
out, then draws thousands of random samples of the same size: a choice that only one draw in
a hundred beats was hardly made blindly.
"""

from __future__ import annotations

import math

import numpy as np

_SEED = 20260102


def audit_selection(df, unit: str, used: list, outcome: str, treatment: str, controls: list[str] | None = None,  # noqa: ANN001
                    time: str = "", unit_effects: bool = False, time_effects: bool = False, sign: int = 0,
                    draws: int = 4000) -> dict:
    """OLS of outcome on treatment, by sample. ``sign`` is the direction the paper claims (0: take the used sample's)."""
    import pandas as pd

    controls = [c for c in (controls or []) if c]
    need = list(dict.fromkeys([unit, outcome, treatment, *controls, *([time] if time else [])]))
    gone = [c for c in need if c not in df.columns]
    if gone:
        return {"ran": False, "reason": f"columns not found: {', '.join(gone)}"}
    names = df[unit].map(_name)
    wanted = {_name(u) for u in used}
    unknown = sorted(wanted - set(names))
    d = df[need].assign(**{unit: names}).dropna()
    kept = d[unit].isin(wanted)
    units = sorted(d[unit].unique())
    n_used = d.loc[kept, unit].nunique()
    left_out = [u for u in units if u not in wanted]
    if n_used < 3 or not left_out:
        return {"ran": False, "reason": "needs three used units and at least one left out", "unknown_units": unknown,
                "left_out": left_out}
    x = [d[c].astype(float).to_numpy() for c in (treatment, *controls)]
    if time and time_effects:
        x += list(pd.get_dummies(d[time], drop_first=True).astype(float).to_numpy().T)
    y = d[outcome].astype(float).to_numpy()
    if not unit_effects:
        x.append(np.ones(len(d)))
    x = np.column_stack(x)
    code = pd.factorize(d[unit], sort=True)[0]
    if unit_effects:
        size = np.bincount(code)
        y = y - (np.bincount(code, y) / size)[code]
        x = x - np.column_stack([(np.bincount(code, col) / size)[code] for col in x.T])
    k = x.shape[1]
    # Everything a sample's OLS needs is a sum over its units, so thousands of samples cost nothing.
    xx, xy, yy, nn = np.zeros((len(units), k, k)), np.zeros((len(units), k)), np.zeros(len(units)), np.bincount(code)
    for u in range(len(units)):
        m = code == u
        xx[u], xy[u], yy[u] = x[m].T @ x[m], x[m].T @ y[m], y[m] @ y[m]

    def fit(pick) -> dict | None:  # noqa: ANN001
        a, b, n = xx[pick].sum(0), xy[pick].sum(0), int(nn[pick].sum())
        inverse = np.linalg.pinv(a, hermitian=True)
        rank = np.linalg.matrix_rank(a, hermitian=True)
        free = n - rank - (len(pick) if unit_effects else 0)
        if free < 2 or a[0, 0] <= 1e-12:
            return None
        beta = inverse @ b
        rss = max(float(yy[pick].sum() - b @ beta), 0.0)
        se = math.sqrt(rss / free * inverse[0, 0]) if rss > 0 and inverse[0, 0] > 0 else 0.0
        return {"coef": float(beta[0]), "se": se, "t": float(beta[0] / se) if se else 0.0, "n": n, "units": len(pick)}

    index = {u: i for i, u in enumerate(units)}
    mine = np.array([index[u] for u in units if u in wanted])
    rest = np.array([index[u] for u in left_out])
    own, full, omitted = fit(mine), fit(np.arange(len(units))), fit(rest)
    if own is None or full is None:
        return {"ran": False, "reason": "the treatment does not vary enough in these samples"}
    sign = int(np.sign(sign or own["coef"] or 1))
    rng = np.random.default_rng(_SEED)
    draws = max(200, min(draws, 20000))
    lucky = [f for _ in range(draws) if (f := fit(rng.choice(len(units), len(mine), replace=False)))]
    beaten = float(np.mean([sign * f["t"] >= sign * own["t"] - 1e-12 for f in lucky])) if lucky else None
    # which omitted units hurt the claim when they come back, one at a time
    back = sorted(({"unit": u, "coef": round(f["coef"], 5), "t": round(f["t"], 2)} for u, i in zip(left_out, rest, strict=True)
                   if (f := fit(np.append(mine, i)))), key=lambda r: sign * r["t"])
    hurts = sum(sign * r["t"] < sign * own["t"] for r in back)
    tidy = {k: {a: round(b, 5) if isinstance(b, float) else b for a, b in v.items()} if v else None
            for k, v in (("used", own), ("everything_available", full), ("left_out", omitted))}
    reverses = sign * full["coef"] < 0
    fades = abs(own["t"]) > 1.96 >= sign * full["t"]
    return {"ran": True, **tidy, "unknown_units": unknown, "left_out_units": left_out[:200],
            "share_of_random_samples_at_least_as_favourable": beaten, "random_samples": len(lucky),
            "left_out_units_that_weaken_the_result": hurts, "most_damaging": back[:15],
            "sign_reverses": reverses, "significance_lost": fades,
            "suspect": bool(beaten is not None and (beaten < 0.005 or (beaten < 0.02 and (reverses or fades))))}


def _name(value) -> str:  # noqa: ANN001
    text = str(value).strip().casefold()
    return text[:-2] if text.endswith(".0") else text
