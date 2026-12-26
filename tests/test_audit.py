"""The Sicarius judges and the case records it: rulings, kinds of fraud, probabilities. Field tokens only."""

from __future__ import annotations

import json

import pytest

from econoclast.arsenal.tools import Arsenal
from econoclast.case.models import Wound
from econoclast.case.score import compute_fragility, read_odds, rule
from econoclast.case.store import Case
from econoclast.case.tabula import tabula_data
from econoclast.world import FRAUD_KEYS

TOKEN = "edition-key-0000001"
ODDS = {"fabrication": 0.1, "alteration": 0.85, "omission": 0.3, "copying": 0.02, "error": 0.05}
WHY = {k: f"why-{k}-token" for k in FRAUD_KEYS}


@pytest.fixture
def arsenal():
    case = Case.create(paper="paper/key.txt")
    case.path("paper/key.txt").write_text(TOKEN, encoding="utf-8")
    tools = Arsenal(case)
    assert "version" in tools.read_paper("paper/key.txt")
    assert tools.mark_target("claim-id")["recorded"]
    return tools


def record(tools, issue=None, **kwargs):
    fields = dict(quote=TOKEN, classification="confirmed_error", confidence=0.9, investigation=issue)
    return tools.inflict_wound("falsum", "issue-id", "high", "detail-id", **(fields | kwargs))


def close(tools, **kwargs):
    reasons = {"fraud_reasons": WHY} if kwargs.get("fraud_call") else {}
    result = tools.pronounce_verdict("headline-id", "assessment-id", "change-id", **(reasons | kwargs))
    assert "error" not in result, result
    return tools.case.verdict()


def test_revisions_replace_the_score_but_preserve_the_event_log(arsenal):
    first = record(arsenal, {"decision": "error"})
    assert first["verified"] and first["running_score"] > 0
    latest = arsenal.inflict_wound("falsum", "issue-id", "low", "detail-id", quote=TOKEN, confidence=0.9)
    assert latest["id"] == first["id"] and latest["running_score"] < first["running_score"]
    assert len([e for e in arsenal.case.events() if e["kind"] == "wound"]) == 2
    verdict = close(arsenal)
    assert len(verdict["findings"]) == 1
    assert verdict["fragility"]["score"] == latest["running_score"]


@pytest.mark.parametrize("act", ["fabrication", "alteration", "copying"])
def test_an_accusation_stands_on_the_judgment_alone(arsenal, act):
    hit = record(arsenal, {"act_status": act, "decision": "manipulation", "act": "rows moved"})
    assert hit["effective_confidence"] == 0.9 and "error" not in hit
    wound, = arsenal.case.wounds()
    assert wound.conduct == act
    verdict = close(arsenal)
    assert verdict["fragility"]["score"] >= 80 and verdict["fragility"]["seal"] == "fractum"
    assert verdict["ruling"]["call"] in ("fabricated", "manipulated")
    assert verdict["audit"]["priority"][0]["act"] == "rows moved"


@pytest.mark.parametrize("words,conduct", [
    ({"decision": "fabrication"}, "fabrication"), ({"decision": "fraud", "act_status": "falsification"}, "alteration"),
    ({"decision": "manipulation", "act_status": "plagiarism"}, "copying"), ({"decision": "suspected fraud"}, "suspected"),
    ({"decision": "error", "act_status": "alteration"}, ""), ({"decision": "nonsense"}, ""), (None, ""),
])
def test_plain_words_name_the_act_and_an_honest_mistake_names_none(arsenal, words, conduct):
    record(arsenal, words)
    assert arsenal.case.wounds()[0].conduct == conduct


def test_a_slip_is_wounded_without_being_called_fraud(arsenal):
    record(arsenal, {"decision": "error", "act": "a shifted row", "odds": {"error": 0.9, "alteration": 0.05}})
    verdict = close(arsenal, fraud_call="clean", fraud_odds=dict.fromkeys(FRAUD_KEYS, 0.02) | {"error": 0.9},
                    fraud_case="Replaying the bad merge reproduces the printed number.")
    assert verdict["ruling"]["call"] == "clean" and not verdict["ruling"]["acts"]
    assert verdict["fragility"]["score"] < 80
    assert verdict["ruling"]["confidence"] == 0.98


def test_a_ruling_needs_every_probability(arsenal):
    for odds in (None, {}, {"fabrication": 0.4}):
        res = arsenal.pronounce_verdict("h", "a", "c", fraud_call="manipulated", fraud_odds=odds)
        assert "copying" in res["error"] and not arsenal.case.verdict()
    assert "error" in arsenal.pronounce_verdict("h", "a", "c", fraud_call="dubious", fraud_odds=ODDS)
    res = arsenal.pronounce_verdict("h", "a", "c", fraud_call="manipulated", fraud_odds=ODDS,
                                    fraud_reasons=WHY | {"error": " "})
    assert res["error"].endswith("for: error") and not arsenal.case.verdict()


@pytest.mark.parametrize("lang,words", [("en", ["Manipulated", "Honest mistake", "85%"]),
                                        ("zh", ["篡改数据", "无意错误", "隐瞒或挑选结果", "85%"])])
def test_the_report_prints_each_probability(arsenal, lang, words):
    arsenal.case.update_meta(lang=lang)
    record(arsenal, {"decision": "manipulation", "act_status": "alteration", "odds": ODDS})
    verdict = close(arsenal, fraud_call="manipulated", fraud_confidence=0.85, fraud_odds=ODDS, fraud_case="case-token")
    assert {o["kind"]: o["p"] for o in verdict["ruling"]["odds"]} == ODDS
    for ext in ("html", "md"):
        report = arsenal.case.path(f"tabula.{ext}").read_text(encoding="utf-8")
        assert all(w in report for w in [*words, "case-token", *WHY.values()]), ext
    assert json.loads(arsenal.case.path("tabula.json").read_text())["ruling"]["call"] == "manipulated"
    assert arsenal.case.summary()["ruling"]["confidence"] == 0.85


def test_probabilities_are_read_as_shares_or_percentages():
    assert read_odds({"fabrication": "40%", "error": 25, "copying": 0.3, "alteration": 1, "omission": "?", "x": 1}) == {
        "fabrication": 0.4, "error": 0.25, "copying": 0.3, "alteration": 1.0}
    assert read_odds({"fabrication": float("nan"), "error": -1}) == {} and rule([]) == {}


def test_the_score_follows_the_act():
    def wound(conduct=None, blade="canistrum", severity="high", confidence=0.9):
        data = {"inquiry": {"decision": "manipulation", "act_status": conduct}} if conduct else {}
        return Wound(blade=blade, title="t", severity=severity, detail="d", confidence=confidence,
                     evidence_kind="text", quote="q", verified=True, data=data)
    assert compute_fragility([wound()])["score"] < 45
    assert compute_fragility([wound("omission")])["score"] == 45 and compute_fragility([wound("omission")])["seal"] == "fractum"
    assert compute_fragility([wound("alteration")])["score"] == 80
    assert compute_fragility([wound("alteration", confidence=0.3)])["score"] < 45


def test_missing_evidence_is_marked_and_never_blocks(arsenal):
    lost = record(arsenal, {"decision": "manipulation", "act_status": "alteration",
                            "process_trace": {"path": "data/gone.txt", "quote": "missing-key"}}, quote="not in the paper")
    assert lost["effective_confidence"] <= 0.3 and "warning" in lost
    assert not arsenal.case.wounds()[0].data["inquiry"]["traces"]["process"]["found"]
    assert close(arsenal)["fragility"]["score"] < 80  # an invented quote cannot fell anyone


def test_a_found_trace_carries_full_weight(arsenal):
    arsenal.case.path("data/log.txt").write_text("replace wage = 0 if treat == 0")
    hit = record(arsenal, {"decision": "manipulation", "act_status": "alteration", "process_trace": {
        "path": "data/log.txt", "quote": "replace wage = 0 if treat == 0", "citation": "log"}}, quote="")
    assert hit["effective_confidence"] == 0.9
    assert tabula_data(arsenal.case)["wounds"][0]["conduct"] == "alteration"
