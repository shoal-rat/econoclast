"""Data model for replication / specification-curve analysis."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, fields
from difflib import get_close_matches
from pathlib import Path
from typing import Any


@dataclass
class SpecConfig:
    """Describes the 'multiverse' of plausible specifications for one result.

    The agent fills this in after reading the paper and the dataset's columns.
    Econoclast then enumerates the cross-product of analytic choices, runs every
    one, and reports how fragile the headline estimate is.
    """

    data: str  # path to a .csv / .parquet / .dta
    outcome: str  # dependent variable
    treatment: str  # the focal regressor whose coefficient is the 'result'
    controls_pool: list[str] = field(default_factory=list)  # optional controls to toggle
    fixed_effects: list[list[str]] = field(default_factory=list)  # FE options (each a list of cols)
    cluster: list[str] = field(default_factory=list)  # cluster-SE options ("" = robust HC1)
    sample_filters: list[str] = field(default_factory=list)  # pandas .query strings ("" = full)
    estimator: str = "ols"  # ols | iv | logit | a .py file with fit(df, spec)
    instruments: list[str] = field(default_factory=list)  # for iv
    endogenous: str = ""  # for iv; defaults to `treatment`
    controls_mode: str = "auto"  # auto | powerset | allnone | incremental
    max_specs: int = 2000
    preferred_sign: int = 0  # +1 / -1 / 0(unknown): the paper's claimed direction

    # Optional design-specific checks (filled in only when relevant)
    running_var: str = ""  # RDD: the running/forcing variable
    cutoff: float | None = None  # RDD: the threshold
    unit: str = ""  # DiD: unit id column
    time: str = ""  # DiD: time column
    treated: str = ""  # DiD: 0/1 treated-unit indicator
    treat_time: float | None = None  # DiD: treatment onset time
    cohort: str = ""  # DiD (staggered): per-unit first-treated period column (0 = never)

    required_controls: list[str] = field(default_factory=list)
    reference: dict[str, Any] = field(default_factory=dict)
    min_effect: float | None = None  # minimum in the declared direction, in coefficient units
    effect_unit: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.preferred_sign, bool) or self.preferred_sign not in (-1, 0, 1):
            raise ValueError("preferred_sign must be -1, 0 or 1")
        if not isinstance(self.max_specs, int) or isinstance(self.max_specs, bool) or self.max_specs < 1:
            raise ValueError("max_specs must be a positive integer")
        if self.estimator not in {"ols", "iv", "logit"} and not str(self.estimator).endswith(".py"):
            raise ValueError("estimator must be ols, iv, logit or a .py file with your own fit(df, spec)")
        if self.controls_mode not in {"auto", "powerset", "allnone", "incremental"}:
            raise ValueError("invalid controls_mode")
        if not isinstance(self.effect_unit, str):
            raise ValueError("effect_unit must be a string")
        if self.min_effect is not None:
            if (isinstance(self.min_effect, bool) or not isinstance(self.min_effect, (float, int))
                    or not math.isfinite(self.min_effect) or self.min_effect <= 0):
                raise ValueError("min_effect must be finite and positive")
            if not self.preferred_sign or not self.effect_unit.strip():
                raise ValueError("min_effect needs a declared preferred_sign and effect_unit")
        if set(self.required_controls) & set(self.controls_pool):
            raise ValueError("required_controls cannot also be optional")
        if not isinstance(self.reference, dict) or self.reference.keys() - {"controls", "fe", "cluster", "filter"}:
            raise ValueError("reference accepts controls, fe, cluster, filter")

    @classmethod
    def from_yaml(cls, path: str | Path) -> SpecConfig:
        import yaml

        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(yaml.safe_load(fh) or {})

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> SpecConfig:
        for need in ("data", "outcome", "treatment"):
            if not d.get(need):
                raise ValueError(f"spec needs '{need}'")
        known = {f.name for f in fields(cls)}
        if strange := [k for k in d if k not in known]:
            hints = {k: get_close_matches(k, sorted(known), 1, 0.5) for k in strange}
            raise ValueError("spec does not know " + ", ".join(f"'{k}'" + (f" (did you mean '{h[0]}'?)" if h else "")
                                                               for k, h in hints.items()) + f". Keys: {', '.join(sorted(known))}")
        return cls(
            data=d["data"],
            outcome=d["outcome"],
            treatment=d["treatment"],
            controls_pool=list(d.get("controls_pool", [])),
            fixed_effects=[list(x) if isinstance(x, list) else [x] for x in d.get("fixed_effects", [])],
            cluster=list(d.get("cluster", [])),
            sample_filters=list(d.get("sample_filters", [])),
            estimator=d.get("estimator", "ols"),
            instruments=list(d.get("instruments", [])),
            endogenous=d.get("endogenous", ""),
            controls_mode=d.get("controls_mode", "auto"),
            max_specs=d.get("max_specs", 2000),
            preferred_sign=d.get("preferred_sign", 0),
            required_controls=list(d.get("required_controls", [])),
            reference=d.get("reference", {}),
            min_effect=d.get("min_effect"),
            effect_unit=d.get("effect_unit", ""),
            running_var=d.get("running_var", ""),
            cutoff=d.get("cutoff"),
            unit=d.get("unit", ""),
            time=d.get("time", ""),
            treated=d.get("treated", ""),
            treat_time=d.get("treat_time"),
            cohort=d.get("cohort", ""),
        )

    def to_yaml(self) -> str:
        import yaml

        return yaml.safe_dump(asdict(self), sort_keys=False)


@dataclass
class SpecResult:
    coef: float
    se: float
    t: float
    p: float
    n: int
    spec: dict[str, Any]

    @property
    def significant(self) -> bool:
        return self.p < 0.05

    @property
    def sign(self) -> int:
        return 1 if self.coef > 0 else (-1 if self.coef < 0 else 0)


@dataclass
class SpecCurve:
    results: list[SpecResult]
    summary: dict[str, Any]
    preferred: SpecResult | None = None
    failures: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "preferred": _res_dict(self.preferred) if self.preferred else None,
            "n_results": len(self.results),
            "failures": self.failures,
            "results": [_res_dict(r) for r in self.results],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> SpecCurve:
        def _r(x):
            return SpecResult(coef=x["coef"], se=x["se"], t=x.get("t", 0.0),
                              p=x["p"], n=x.get("n", 0), spec=x.get("spec", {}))
        pref = d.get("preferred")
        return cls(results=[_r(x) for x in d.get("results", [])],
                   summary=d.get("summary", {}), failures=d.get("failures", []),
                   preferred=_r(pref) if pref else None)


def _res_dict(r: SpecResult) -> dict[str, Any]:
    # Keep the precision used for sign, p-value and practical threshold decisions.
    return {"coef": r.coef, "se": r.se, "t": r.t, "p": r.p, "n": r.n, "spec": r.spec,
            "ci95": [r.coef - 1.96 * r.se, r.coef + 1.96 * r.se]}
