"""Descriptive contrasts within a declared specification grid."""

from __future__ import annotations

from typing import Any

from econoclast.viae.models import SpecConfig, SpecResult, _res_dict


def _changes(base: SpecResult, other: SpecResult) -> list[str]:
    """Count each control/FE toggle and each switch of sample or covariance option."""
    changes = []
    for key in ("controls", "fe"):
        old, new = set(base.spec[key]), set(other.spec[key])
        changes.extend(f"{key}: -{name}" for name in sorted(old - new))
        changes.extend(f"{key}: +{name}" for name in sorted(new - old))
    for key in ("filter", "cluster"):
        if base.spec[key] != other.spec[key]:
            changes.append(f"{key}: {base.spec[key]!r} -> {other.spec[key]!r}")
    return changes


def _nearest(base: SpecResult, candidates: list[SpecResult]) -> dict[str, Any] | None:
    if not candidates:
        return None
    # Ties use grid order, never effect size or p-value.
    other = min(candidates, key=lambda r: len(_changes(base, r)))
    changes = _changes(base, other)
    return {**_res_dict(other), "changes": changes, "distance": len(changes),
            "delta_coef": other.coef - base.coef}


def sensitivity(config: SpecConfig, results: list[SpecResult],
                base: SpecResult | None) -> dict[str, Any]:
    """Separate point reversals from precision, without testing dependent differences."""
    threshold = config.min_effect
    direction = config.preferred_sign
    out = {
        "positive": sum(r.sign == 1 for r in results),
        "zero": sum(r.sign == 0 for r in results),
        "negative": sum(r.sign == -1 for r in results),
        "ci95_includes_zero": sum(abs(r.coef) <= 1.96 * r.se for r in results),
        "effect_unit": config.effect_unit,
        "min_effect": threshold,
        "share_meeting_min_effect": None,
        "ci95_reaches_min_effect": None,
        "ci95_below_min_effect": None,
        "reference": _res_dict(base) if base else None,
        "n_comparisons": len(results) - 1 if base else 0,
        "sign_flips": None,
        "nearest_sign_flip": None,
        "threshold_flips": None,
        "nearest_threshold_flip": None,
    }
    if base and base.sign and len(results) > 1:
        flips = [r for r in results if r.sign == -base.sign]
        out.update(sign_flips=len(flips), nearest_sign_flip=_nearest(base, flips))
    if threshold is not None:
        def meets(r: SpecResult) -> bool:
            return direction * r.coef >= threshold

        out.update(
            share_meeting_min_effect=sum(meets(r) for r in results) / len(results),
            ci95_reaches_min_effect=sum(direction * r.coef - 1.96 * r.se >= threshold for r in results),
            ci95_below_min_effect=sum(direction * r.coef + 1.96 * r.se < threshold for r in results),
        )
        if base and len(results) > 1:
            crossing = [r for r in results if meets(r) != meets(base)]
            out.update(threshold_flips=len(crossing), nearest_threshold_flip=_nearest(base, crossing))
    return out
