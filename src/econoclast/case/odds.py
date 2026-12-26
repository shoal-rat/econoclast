"""Separate sensitivity bounds for possibly coexisting mechanisms.

For each event H, the caller provides a prior and one likelihood ratio
P(entire observed evidence | H) / P(entire observed evidence | not H).
No conversion of screening statistics or multiplication of dependent flags.
"""

from __future__ import annotations

import math
from fractions import Fraction
from itertools import product

_EVENTS = ("error", "selection", "manipulation")
_CONTEXT = ("reference_class", "evidence", "prior_source", "likelihood_source")
_SCOPE = (
    "Separate binary events may co-occur. Each interval is conditional on the "
    "reference class and supplied bounds. The endpoints need not sum to one. "
    "Sources and applicability require independent review. Odds alone cannot establish intent."
)


def _interval(pair, label: str, *, probability: bool) -> tuple[Fraction, Fraction]:
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise ValueError(f"{label} needs [lower, upper]")
    for value in pair:
        if type(value) not in (int, float) or (isinstance(value, float) and not math.isfinite(value)):
            raise ValueError(f"{label} needs two finite numbers")
    # Use the decimal values as supplied, including near probability zero or one.
    lo, hi = (Fraction(str(x)) for x in pair)
    if lo < 0 or hi < lo or (probability and hi > 1):
        raise ValueError(f"invalid bounds for {label}")
    return lo, hi


def _posterior(prior, ratio) -> list[float]:
    # The binary posterior is nondecreasing in both parameters. Evaluate corners,
    # omitting impossible evidence (prior one and likelihood ratio zero).
    values = []
    for p, lr in product(prior, ratio):
        denominator = 1 - p + p * lr
        if denominator:
            values.append(p * lr / denominator)
    if not values:
        raise ValueError("the joint evidence has zero mass under all allowed calibrations")
    return [float(min(values)), float(max(values))]


def estimate(calibration: dict | None) -> dict:
    """Compare each H with its own complement. Uncalibrated events retain [0, 1]."""
    if calibration is None:
        calibration = {}
    if not isinstance(calibration, dict):
        raise ValueError("calibration must be an object")
    if calibration.keys() - {*_CONTEXT, "priors", "joint_lr"}:
        raise ValueError("only one joint_lr per event, priors and source context are accepted")
    missing = []
    for field in _CONTEXT:
        value = calibration.get(field)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{field} must be text")
        if not value or not value.strip():
            missing.append(field)

    boxes = {}
    for field in ("priors", "joint_lr"):
        data = calibration.get(field)
        if data is None:
            data = {}
        if not isinstance(data, dict) or data.keys() - set(_EVENTS):
            raise ValueError(f"{field} accepts only {', '.join(_EVENTS)}")
        boxes[field] = {
            k: _interval(v, f"{field}.{k}", probability=field == "priors")
            for k, v in data.items() if v is not None
        }

    intervals = {key: [0.0, 1.0] for key in _EVENTS}
    calibrated = []
    if not missing:
        for name in _EVENTS:
            if name in boxes["priors"] and name in boxes["joint_lr"]:
                intervals[name] = _posterior(boxes["priors"][name], boxes["joint_lr"][name])
                calibrated.append(name)
    if missing:
        reason = "Missing calibration context: " + ", ".join(missing)
    elif not calibrated:
        reason = "No event has both a prior interval and a joint evidence likelihood ratio."
    else:
        reason = ("Each calibrated event uses one joint likelihood ratio against its own complement. "
                  "Events missing either input retain [0, 1].")
    return {"method": "bounded_bayes" if calibrated else "unidentified",
            "calibrated": calibrated, "intervals": intervals, "reason": reason, "scope": _SCOPE}
