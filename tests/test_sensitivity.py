"""Known-answer and quiet data for the sensitivity path shared by CLI and MCP."""

from __future__ import annotations

import json
import random

import numpy as np
import pandas as pd
import pytest

from econoclast.viae import SpecConfig, SpecCurve, run_multiverse, run_replication, viae_wounds


def _data(tmp_path, *, beta=-.75, confounding=4., seed=301):
    rng = np.random.default_rng(seed)
    n = 900
    z, v, x, noise = rng.normal(size=(4, n))
    d = z + v
    y = beta * d + confounding * z + .1 * x + noise
    data = pd.DataFrame(dict(y=y, d=d, z=z, x=x, duplicate=d, group=np.arange(n) // 10))
    path = tmp_path / "synthetic.csv"
    data.to_csv(path, index=False)
    return dict(data=str(path), treatment="d", outcome="y", controls_pool=["z", "x"])


def test_declared_reference_and_nearest_sign_change(tmp_path):
    cfg = SpecConfig(**_data(tmp_path), reference={"controls": []}, preferred_sign=1,
                     effect_unit="log points", min_effect=.6)
    path = tmp_path / "spec.yaml"
    path.write_text(cfg.to_yaml())
    result = run_replication(SpecConfig.from_yaml(path))
    curve = json.loads(json.dumps(result, allow_nan=False))["spec_curve"]
    assert curve["config"]["reference"] == {"controls": []}
    assert "data" not in curve["config"]
    s = curve["summary"]["sensitivity"]
    assert s["reference"]["coef"] == pytest.approx(1.25, abs=.2)
    assert s["negative"] == s["positive"] == s["sign_flips"] == s["threshold_flips"] == 2
    assert s["share_meeting_min_effect"] == .5
    assert s["ci95_reaches_min_effect"] == s["ci95_below_min_effect"] == 2
    flip = s["nearest_sign_flip"]
    assert flip == s["nearest_threshold_flip"]
    assert flip["changes"] == ["controls: +z"] and flip["distance"] == 1
    assert flip["coef"] == pytest.approx(-.75, abs=.1)
    assert flip["ci95"][1] < 0 and s["reference"]["ci95"][0] > 0
    assert flip["n"] == 900
    wound, = viae_wounds(result)
    assert wound.blade == "mille_viae" and "50%" in wound.title and "controls: +z" in wound.detail


def test_negative_claim_can_fall_short_without_sign_change(tmp_path):
    cfg = SpecConfig(**_data(tmp_path, beta=-1.5, confounding=1.6), preferred_sign=-1,
                     min_effect=1, effect_unit="days")
    summary = run_multiverse(cfg).summary
    s = summary["sensitivity"]
    assert s["sign_flips"] == 0 and s["nearest_sign_flip"] is None
    assert s["threshold_flips"] == 2
    assert s["nearest_threshold_flip"]["changes"] == ["controls: -z"]
    assert summary["share_significant_expected_sign"] == 1
    assert s["share_meeting_min_effect"] == .5


@pytest.mark.parametrize("beta", [0., 1.])
def test_no_automatic_wound_on_honest_null_or_stable_effect(tmp_path, beta):
    cfg = SpecConfig(**_data(tmp_path, beta=beta, confounding=0.), preferred_sign=1 if beta else 0,
                     cluster=["", "group"], sample_filters=["", "group >= 10"])
    result = run_replication(cfg)
    assert not viae_wounds(result)
    summary = result["spec_curve"]["summary"]
    s = summary["sensitivity"]
    assert s["threshold_flips"] is None and s["share_meeting_min_effect"] is None
    if beta:
        assert s["positive"] == 16 and s["sign_flips"] == 0
    else:
        assert s["ci95_includes_zero"] == 16


def test_respects_required_specifications_and_tracks_failures(tmp_path):
    spec = _data(tmp_path)
    spec["controls_pool"] = ["x"]
    config = SpecConfig(**spec, required_controls=["z"], cluster=["group"], fixed_effects=[["group"]],
                        sample_filters=["group < 70", "group > 99", "missing > 1"])
    curve = run_multiverse(config)
    assert curve.summary["n_specs_enumerated"] == curve.summary["n_specs_attempted"] == 6
    assert curve.summary["n_specs_failed"] == 4
    assert curve.summary["sign_source"] == "median"
    assert curve.summary["n_specs_run"] == 2
    for r in curve.results:
        assert "z" in r.spec["controls"] and r.spec["fe"] == ["group"]
        assert r.n == 700 and r.spec["cluster"] == "group"
    assert SpecCurve.from_dict(curve.to_dict()).failures == curve.failures


def test_missing_or_unidentified_reference_is_not_a_flip(tmp_path):
    spec = _data(tmp_path)
    spec["controls_pool"] = ["duplicate", "missing"]
    curve = run_multiverse(SpecConfig(**spec))
    assert curve.preferred is None and len(curve.failures) == 3
    assert curve.summary["sensitivity"]["sign_flips"] is None
    assert not viae_wounds({"spec_curve": curve.to_dict()})
    with pytest.raises(RuntimeError, match="missing columns"):
        run_multiverse(SpecConfig(**spec, required_controls=["never_present"]))


def test_sampling_keeps_reference_and_rng_state(tmp_path):
    cfg = SpecConfig(**_data(tmp_path), max_specs=2, cluster=["group", ""])
    state = random.getstate()
    first = run_multiverse(cfg)
    assert first.summary["sampled"] and first.summary["n_specs_enumerated"] == 8
    assert first.summary["n_specs_attempted"] == 2
    assert first.preferred in first.results
    assert first.to_dict() == run_multiverse(cfg).to_dict()
    assert random.getstate() == state


@pytest.mark.parametrize("kwargs", [
    {"min_effect": 1, "preferred_sign": 1}, {"min_effect": 1, "effect_unit": "days"},
    {"min_effect": float("nan")}, {"min_effect": -1}, {"min_effect": 0},
    {"preferred_sign": 1.2}, {"max_specs": 0}, {"estimator": "typo"},
])
def test_bad_configuration_rejected(kwargs):
    with pytest.raises(ValueError):
        SpecConfig.from_dict(dict(data="d", treatment="t", outcome="y", **kwargs))


def test_iv_structural_hc1_against_just_identified_moment(tmp_path):
    rng = np.random.default_rng(42)
    n = 800
    z, v, e = rng.standard_normal((3, n))
    d = z + v
    y = 2 * d + v + e
    path = tmp_path / "iv.csv"
    pd.DataFrame(dict(y=y, d=d, z=z)).to_csv(path, index=False)
    config = SpecConfig(data=str(path), treatment="d", outcome="y", estimator="iv", instruments=["z"])
    r = run_multiverse(config).preferred
    z -= z.mean()
    b = (z @ y) / (z @ d)
    u = y - b * d
    se = np.sqrt((n / (n - 2)) * np.sum((z * (u - u.mean())) ** 2)) / abs(z @ d)
    assert r.coef == pytest.approx(b)
    assert r.se == pytest.approx(se)
    assert abs(r.coef - 2) < .15


def test_only_reference_available_is_not_evidence_of_stability(tmp_path):
    cfg = SpecConfig(**_data(tmp_path), preferred_sign=-1, max_specs=1,
                     min_effect=.4, effect_unit="hours")
    curve = run_multiverse(cfg)
    s = curve.summary["sensitivity"]
    assert s["reference"] is not None and s["n_comparisons"] == 0
    assert s["sign_flips"] is None and s["threshold_flips"] is None


def test_reference_must_be_in_the_declared_grid(tmp_path):
    cfg = SpecConfig(**_data(tmp_path), cluster=["group"], reference={"controls": ["nobody_measured_this"]})
    with pytest.raises(ValueError, match="controls_pool; not in it: ..nobody_measured_this"):
        run_multiverse(cfg)


def test_zero_reference_and_exact_threshold_are_distinct():
    from econoclast.viae import SpecResult
    from econoclast.viae.sensitivity import sensitivity

    cfg = SpecConfig("unused", "y", "d", preferred_sign=-1, min_effect=.01, effect_unit="days")
    spec = {"controls": [], "fe": [], "cluster": "", "filter": ""}
    zero = SpecResult(0., .02, 0., 1., 40, spec)
    edge = SpecResult(-.01, .02, -.5, .617, 40, dict(spec, controls=["a"]))
    s = sensitivity(cfg, [zero, edge], zero)
    assert s["sign_flips"] is None and s["zero"] == 1
    assert s["threshold_flips"] == 1 and s["share_meeting_min_effect"] == .5
    assert s["ci95_reaches_min_effect"] == s["ci95_below_min_effect"] == 0


def test_a_promised_effect_that_is_not_there_wounds_deeply(tmp_path):
    cfg = SpecConfig(**_data(tmp_path, beta=0., confounding=0.), preferred_sign=1, cluster=["", "group"])
    wound, = viae_wounds(run_replication(cfg))
    assert wound.severity == "high" and wound.blade == "mille_viae"


@pytest.mark.parametrize("share,severity", [(.1, "high"), (.4, "medium"), (.7, "low"), (.9, None)])
def test_the_share_of_roads_sets_the_depth(share, severity):
    found = viae_wounds({"spec_curve": {"summary": {"share_significant_expected_sign": share, "n_specs_run": 40}}})
    assert [w.severity for w in found] == ([severity] if severity else [])
