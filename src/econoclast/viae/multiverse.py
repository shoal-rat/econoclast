"""Run a declared grid of defensible choices and audit the resulting coefficients.

See Simonsohn, Simmons & Nelson (2020) and Steegen et al. (2016). The estimates
share observations. Their proportions describe this grid, not probabilities.
"""

from __future__ import annotations

import math
import random
import statistics
from collections import Counter

import numpy as np

from econoclast.log import get_logger
from econoclast.viae.estimators import fit_spec
from econoclast.viae.io import load_table as _load
from econoclast.viae.models import SpecConfig, SpecCurve, SpecResult
from econoclast.viae.sensitivity import sensitivity

log = get_logger("replication.multiverse")


def _grid(config: SpecConfig) -> tuple[int, list[dict], dict]:
    """Index the product without materialising a potentially enormous powerset."""
    pool = list(dict.fromkeys(config.controls_pool))
    mode = config.controls_mode
    if mode == "allnone":
        options = [[], pool] if pool else [[]]
    elif mode == "incremental":
        options = [pool[:k] for k in range(len(pool) + 1)]
    elif mode == "auto" and len(pool) > 6:
        options = [[], pool] + [[c] for c in pool] + [[c for c in pool if c != drop] for drop in pool]
    else:
        options = []  # Each integer is a mask over optional controls.
    fe = list(dict.fromkeys(tuple(sorted(set(x))) for x in config.fixed_effects)) or [()]
    ref = {k: v for k, v in config.reference.items() if v is not None}
    # the paper's own choice belongs on the grid, whether or not it was listed
    clusters = list(dict.fromkeys([*(c or "" for c in config.cluster), *([ref["cluster"]] if "cluster" in ref else [])])) or [""]
    filters = list(dict.fromkeys([*(f or "" for f in config.sample_filters), *([ref["filter"]] if "filter" in ref else [])])) or [""]
    if isinstance(ref.get("fe"), list) and tuple(sorted(set(ref["fe"]))) not in fe:
        fe.append(tuple(sorted(set(ref["fe"]))))
    shape = (len(options) or 2 ** len(pool), len(fe), len(clusters), len(filters))
    count = math.prod(shape)

    controls = ref.get("controls", pool)
    ref_fe = ref.get("fe", list(fe[-1]))
    if isinstance(controls, list):  # naming the controls that are always in is no contradiction
        controls = [c for c in controls if c not in config.required_controls]
    if not isinstance(controls, list) or not isinstance(ref_fe, list) or set(controls) - set(pool):
        raise ValueError(f"reference controls must come from controls_pool; not in it: "
                         f"{sorted(set(map(str, controls)) - set(pool)) if isinstance(controls, list) else controls}")
    selected = [c for c in pool if c in controls]
    try:
        index = options.index(selected) if options else sum(1 << i for i, c in enumerate(pool) if c in selected)
        index = index * len(fe) + fe.index(tuple(sorted(set(ref_fe))))
        index = index * len(clusters) + clusters.index(ref.get("cluster", clusters[0]))
        index = index * len(filters) + filters.index(ref.get("filter", filters[0]))
    except ValueError as exc:
        raise ValueError(f"reference {ref} is not on the grid. Grid: fixed_effects {[list(x) for x in fe]}, cluster {clusters}, "
                         f"sample_filters {filters}, controls_mode {config.controls_mode}") from exc

    def decode(i: int) -> dict:
        i, sample = divmod(i, len(filters))
        i, cluster = divmod(i, len(clusters))
        i, effects = divmod(i, len(fe))
        optional = options[i] if options else [c for bit, c in enumerate(pool) if i & (1 << bit)]
        return {"controls": [*config.required_controls, *optional], "fe": list(fe[effects]),
                "cluster": clusters[cluster], "filter": filters[sample]}

    if count > config.max_specs:
        # Keep the reference inside the budget, even for huge integer ranges.
        indices = {index}
        rng = random.Random(0)
        while len(indices) < config.max_specs:
            indices.add(rng.randrange(count))
        specs = [decode(i) for i in sorted(indices)]
    else:
        specs = [decode(i) for i in range(count)]
    return count, specs, decode(index)


def run_multiverse(config: SpecConfig) -> SpecCurve:
    df = _load(config.data)
    missing = [c for c in [config.outcome, config.treatment] if c not in df.columns]
    if missing:
        raise ValueError(f"Columns not found in data: {missing}")
    count, specs, reference = _grid(config)
    results: list[SpecResult] = []
    failures = []
    filtered_cache = {"": df}
    preferred = None
    for spec in specs:
        filt = spec["filter"]
        if filt not in filtered_cache:
            try:
                filtered_cache[filt] = df.query(filt)
            except Exception:
                filtered_cache[filt] = None
        sub = filtered_cache[filt]
        if sub is None:
            reason = "invalid sample filter"
        elif len(sub) < 20:
            reason = "fewer than 20 rows after filtering"
        else:
            missing = [c for c in [*spec["controls"], *spec["fe"], spec["cluster"],
                                   *config.instruments] if c and c not in df.columns]
            if missing:
                reason = "missing columns: " + ", ".join(missing)
            else:
                r = fit_spec(sub, outcome=config.outcome, treatment=config.treatment,
                             controls=spec["controls"], fixed_effects=spec["fe"], cluster=spec["cluster"],
                             estimator=config.estimator, instruments=config.instruments,
                             endogenous=config.endogenous, spec=spec)
                if (r is not None and np.isfinite([r.coef, r.se, r.t, r.p]).all()
                        and r.se > 0 and 0 <= r.p <= 1):
                    results.append(r)
                    if spec == reference:
                        preferred = r
                    continue
                reason = "insufficient complete cases, singular design or invalid fit"
        failures.append({"spec": spec, "reason": reason, "reference": spec == reference})

    failed = dict(Counter(x["reason"] for x in failures))
    if not results:
        raise RuntimeError(f"No specification could be estimated ({len(specs)} attempted): {failed}")

    coefs = [r.coef for r in results]
    median = statistics.median(coefs)
    pref_sign = config.preferred_sign or int(np.sign(median))
    k = len(results)
    n_sig_expected = sum(r.significant and r.sign == pref_sign for r in results)
    summary = {
        "n_specs_run": k,
        "n_specs_enumerated": count,
        "n_specs_attempted": len(specs),
        "n_specs_failed": len(failures),
        "failure_counts": failed,
        "sampled": count > len(specs),
        "share_significant": sum(r.significant for r in results) / k,
        "share_significant_expected_sign": n_sig_expected / k,
        "share_same_sign_as_preferred": sum(r.sign == pref_sign for r in results) / k,
        "preferred_sign": pref_sign,
        "sign_source": "declared" if config.preferred_sign else "median",
        "median_coef": median,
        "mean_coef": statistics.fmean(coefs),
        "min_coef": min(coefs),
        "max_coef": max(coefs),
        "coef_iqr": np.percentile(coefs, [25, 75]).tolist(),
        "median_p": statistics.median([r.p for r in results]),
        "sensitivity": sensitivity(config, results, preferred),
    }
    log.info("Multiverse: %d valid estimates from %d attempts (%d available).", k, len(specs), count)
    return SpecCurve(results=results, summary=summary, preferred=preferred, failures=failures)
