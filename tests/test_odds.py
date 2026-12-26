"""Known-answer and held-out checks on a synthetic population with overlapping events."""

from __future__ import annotations

import random

import pytest

from econoclast.case.odds import estimate

EVENTS = ("error", "selection", "manipulation")


def _example():
    return {
        "reference_class": "Synthetic records with potentially coexisting mechanisms",
        "evidence": "Two correlated diagnostics jointly positive",
        "prior_source": "Synthetic population proportions in test_odds.py",
        "likelihood_source": "Hypothetical joint rates under each event and its complement",
        "priors": {"error": [.6, .6], "selection": [.5, .5], "manipulation": [.05, .05]},
        "joint_lr": {"error": [2, 2], "selection": [3, 3], "manipulation": [10, 10]},
    }


def test_overlapping_events_and_base_rates():
    calibration = _example()
    output = estimate(calibration)
    assert output["method"] == "bounded_bayes"
    assert output["calibrated"] == list(EVENTS)
    assert output["intervals"]["error"] == output["intervals"]["selection"] == [.75, .75]
    assert output["intervals"]["manipulation"] == pytest.approx([10 / 29] * 2)
    calibration["priors"]["manipulation"] = [.001, .001]
    assert estimate(calibration)["intervals"]["manipulation"][1] < .01


def test_partial_calibration_and_extrema():
    c = _example()
    c["priors"] = {"error": [.7, .8], "selection": [.2, .4]}
    c["joint_lr"] = {"selection": [.5, 2], "manipulation": [10, 20]}
    result = estimate(c)
    assert result["calibrated"] == ["selection"]
    assert result["intervals"]["selection"] == pytest.approx([1 / 9, 4 / 7])
    assert result["intervals"]["manipulation"] == result["intervals"]["error"] == [0, 1]


def test_neutral_or_no_evidence():
    c = _example()
    c["joint_lr"] = {key: [1, 1] for key in EVENTS}
    assert estimate(c)["intervals"] == c["priors"]
    c["joint_lr"] = {}
    assert estimate(c)["method"] == "unidentified"


def test_independent_synthetic_holdout_with_false_positives_and_false_negatives():
    # Calibrate from the known population law, before generating a fresh holdout.
    # This one toy signal has no empirically established diagnostic performance.
    priors = [.4, .3, .05]
    increments = [.12, .18, .62]
    p_flag = .02 + sum(p * d for p, d in zip(priors, increments, strict=True))
    predicted = []
    for flagged in (False, True):
        ratios = {}
        for name, p, d in zip(EVENTS, priors, increments, strict=True):
            fpr = p_flag - p * d
            tpr = fpr + d
            ratios[name] = [tpr / fpr if flagged else (1 - tpr) / (1 - fpr)] * 2
        c = dict(_example(), evidence=f"joint event = {flagged}", joint_lr=ratios,
                 priors={name: [p, p] for name, p in zip(EVENTS, priors, strict=True)})
        predicted.append(estimate(c)["intervals"])

    rng = random.Random(705)
    sizes = [0, 0]
    counts = [[0] * 3 for _ in range(2)]
    overlaps = 0
    for _ in range(100_000):
        events = [rng.random() < p for p in priors]
        overlaps += sum(events) > 1
        flag = rng.random() < .02 + sum(d for d, h in zip(increments, events, strict=True) if h)
        sizes[flag] += 1
        for i, event in enumerate(events):
            counts[flag][i] += event
    assert overlaps > 10_000
    missed, detected = counts[0][2], counts[1][2]
    assert (sizes[1] - detected) / (sum(sizes) - missed - detected) == pytest.approx(.122, abs=.005)
    assert missed / (detected + missed) == pytest.approx(.258, abs=.02)
    for flag in (0, 1):
        for i, key in enumerate(EVENTS):
            observed = counts[flag][i] / sizes[flag]
            assert observed == pytest.approx(predicted[flag][key][0], abs=.015)


@pytest.mark.parametrize("data", [None, {}, {"prior_source": ""}, {"joint_lr": {"selection": [2, 3]}}])
def test_unidentified_without_calibration(data):
    result = estimate(data)
    assert result["method"] == "unidentified" and result["calibrated"] == []
    assert result["intervals"] == {k: [0, 1] for k in EVENTS}


@pytest.mark.parametrize("bad", [
    {"p_value": .001},
    {"joint_lr": [_example()["joint_lr"]] * 2},
    {"joint_lr": {"unknown": [1, 1]}},
    {"priors": {"error": [.4, 1.1]}},
    {"priors": {"error": [1, 1]}, "joint_lr": {"error": [0, 0]}},
    *[{"joint_lr": {"selection": pair}}
      for pair in ([1], [1, 0], [-1, 1], [True, 1], [0, float("nan")], [0, float("inf")])],
])
def test_rejects_bad_calibration_and_duplicate_evidence(bad):
    with pytest.raises(ValueError):
        estimate({**_example(), **bad})


def test_near_certainty_is_not_printed_as_certainty():
    from econoclast.world import percent

    assert [percent(p) for p in (0, .0002, .004, .01, .5, .99, .997, .9998, 1)] == [
        "0%", "<0.1%", "0.4%", "1%", "50%", "99%", "99.7%", ">99.9%", "100%"]
