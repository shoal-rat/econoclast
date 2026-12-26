"""Offline contract checks using field tokens only, with no paper or person represented."""

from __future__ import annotations

import json

import pytest

from econoclast.arsenal.tools import Arsenal
from econoclast.case.audit import investigation_schema
from econoclast.case.store import Case

TOKEN = "edition-key-0000001"
CAUSES = ("error", "selection", "manipulation")


@pytest.fixture
def arsenal():
    case = Case.create(paper="paper/key.txt")
    case.path("paper/key.txt").write_text(TOKEN, encoding="utf-8")
    tools = Arsenal(case)
    assert "version" in tools.read_paper("paper/key.txt")
    assert tools.mark_target("claim-id")["recorded"]
    return tools


def trace(tools, key):
    path, quote = f"data/{key}.txt", f"source-key-{key}-0001"
    tools.case.path(path).write_text(quote, encoding="utf-8")
    return dict(path=path, quote=quote, context="context-id", citation="citation-id")


def investigation(decision="unresolved"):
    hypotheses = {
        key: dict(prediction="prediction", test="test", support="support", against="against",
                  strength="direct" if key == decision else "weak")
        for key in CAUSES
    }
    return dict(hypotheses=hypotheses, decision=decision, act="act", attribution="role", intent="intent",
                limits="limits", change="change", rebuttal="rebuttal")


def direct(tools):
    return investigation("manipulation") | {
        f"{key}_trace": trace(tools, key) for key in ("result", "process", "intent")
    }


def record(tools, issue=None, **kwargs):
    fields = dict(quote=TOKEN, classification="confirmed_error", confidence=1, investigation=issue)
    return tools.inflict_wound("speculum", "issue-id", "high", "detail-id", **(fields | kwargs))


def close(tools):
    tools.pronounce_verdict("headline-id", "assessment-id", "change-id")
    return tools.case.verdict()


def test_each_mechanism_needs_counterevidence_before_attribution(arsenal):
    assert set(investigation_schema()["hypotheses"]) == set(CAUSES)
    for cause in CAUSES:
        issue = investigation()
        issue["hypotheses"][cause]["against"] = " "
        assert "error" in record(arsenal, issue)
        del issue["hypotheses"][cause]
        assert "error" in record(arsenal, issue)
    assert not arsenal.case.wounds()
    assert record(arsenal)["classification"] == "credible_concern"
    assert record(arsenal, quote="missing-key-0001")["classification"] == "insufficient_evidence"


def test_revisions_replace_the_score_but_preserve_the_event_log(arsenal):
    first = record(arsenal, investigation("error"))
    assert first["verified"] and first["running_score"] > 0
    latest = record(arsenal, investigation(), classification="reasonable_dispute")
    assert latest["id"] == first["id"]
    assert len([e for e in arsenal.case.events() if e["kind"] == "wound"]) == 2
    verdict = close(arsenal)
    assert verdict["audit"]["classes"] == {"reasonable_dispute": 1}
    assert len(verdict["findings"]) == 1
    assert verdict["fragility"]["score"] == latest["running_score"]


def test_direct_decision_requires_distinct_sources_and_rebuttal(arsenal):
    issue = direct(arsenal)
    for key in ("result_trace", "process_trace", "intent_trace", "rebuttal"):
        assert "error" in record(arsenal, {k: v for k, v in issue.items() if k != key})
    assert "error" in record(arsenal, issue, classification="credible_concern")
    assert "error" in record(arsenal, issue, quote="missing-key-0001")
    assert "error" in record(arsenal, issue | {"intent_trace": issue["process_trace"]})
    assert "error" in record(arsenal, issue | {"intent_trace": issue["intent_trace"] | {"quote": TOKEN}})
    issue["hypotheses"]["manipulation"]["strength"] = "strong"
    assert "error" in record(arsenal, issue)
    issue["hypotheses"]["manipulation"]["strength"] = "direct"
    paths = [issue[key + "_trace"] for key in ("result", "process", "intent")]
    # Separate passages of a single document cannot supply a second record.
    single = paths[0]["path"]
    arsenal.case.path(single).write_text("\n".join(item["quote"] for item in paths), encoding="utf-8")
    for item in paths:
        item["path"] = single
    assert "error" in record(arsenal, issue)
    assert not arsenal.case.wounds()


@pytest.mark.parametrize("path", [
    "paper/key.txt", "paper/paper.txt", "data/process.txt", "data/intent.txt", "out/check.txt",
])
def test_report_discloses_that_file_changes_are_not_tracked(arsenal, path):
    case = arsenal.case
    case.path("out/check.txt").write_text("output-id", encoding="utf-8")
    initial = record(arsenal, direct(arsenal), evidence_kind="computation", artifacts=["out/check.txt"])
    assert initial["verified"] and initial["classification"] == "confirmed_error"
    assert initial["probability"]["intervals"] == {cause: [0, 1] for cause in CAUSES}
    assert close(arsenal)["fragility"]["score"] > 0
    case.path(path).write_text("replacement-key", encoding="utf-8")
    verdict = close(arsenal)
    assert verdict["audit"]["file_verification"] == "not_performed"
    assert not verdict["audit"].get("withdrawn")
    finding, = verdict["findings"]
    assert finding["data"]["classification"] == initial["classification"]
    assert finding["data"]["inquiry"]["decision"] == initial["decision"]
    assert finding["data"]["manifest"] == [{"path": "out/check.txt", "bytes": len("output-id")}]
    packed = json.loads(case.path("tabula.json").read_text(encoding="utf-8"))
    assert packed["wounds"][0]["data"] == finding["data"]
    assert case.wounds()[0].data["inquiry"]["decision"] == "manipulation"


def test_conditional_bounds_record_references_when_the_issue_is_logged(arsenal):
    cal = dict(reference_class="test-only", evidence="joint-key", priors={"selection": [.2, .4]},
               joint_lr={"selection": [.5, 2]}, prior_source="data/prior.txt", likelihood_source="data/lr.txt")
    issue = investigation() | {"calibration": cal}
    trace(arsenal, "prior")
    assert "error" in record(arsenal, issue)
    trace(arsenal, "lr")
    bounds = record(arsenal, issue)["probability"]["intervals"]
    assert bounds["selection"] == pytest.approx([1 / 9, 4 / 7])
    assert bounds["manipulation"] == [0, 1]
    arsenal.case.path("data/prior.txt").unlink()
    result = close(arsenal)["findings"][0]["data"]["inquiry"]
    assert result["probability"]["intervals"] == bounds
    assert [ref["path"] for ref in result["manifest"]] == [cal["prior_source"], cal["likelihood_source"]]


def review(tools):
    return dict(track="qualitative", quote=TOKEN, sources=[trace(tools, "primary")],
                axes=dict(context="context", interpretation="reading", counterexample="counter", scope="scope"),
                alternative="rival", falsifier="check", uncertainty="limits", reconciliation="resolution",
                review_mode="parallel", reviews=[
                    dict(role="investigator", finding="A", basis="a"),
                    dict(role="challenger", finding="B", basis="b"),
                ])


def test_qualitative_review_needs_counterexample_and_separate_core_roles(arsenal):
    args = review(arsenal)
    first, second = args["reviews"]
    for invalid in (
        {"axes": args["axes"] | {"counterexample": " "}}, {"falsifier": ""},
        {"sources": [args["sources"][0] | {"quote": TOKEN}]},
        {"reviews": [first]}, {"reviews": [first, second, second]},
        {"reviews": [first, second | {"finding": " A "}, second | {"role": "other"}]},
    ):
        assert "error" in arsenal.review_claim(**(args | invalid))
    assert "claim_review_missing" in close(arsenal)["audit"]["gaps"]


@pytest.mark.parametrize("second", ["agent-1", "agent-2"])
def test_qualitative_review_checks_identity_source_and_target(arsenal, second):
    for i, who in enumerate(("agent-1", second)):
        arsenal.case.emit("spawn", id=str(i), who=who)
    assert arsenal.review_claim(**review(arsenal))["recorded"]
    audit = close(arsenal)["audit"]
    assert audit["review"]["axes"]["counterexample"] == "counter"
    assert ("parallel_review_self_reported" in audit["gaps"]) == (second == "agent-1")
    assert "reproduction_missing" not in audit["gaps"]
    assert audit["review"]["sources"][0]["artifact"]["path"] == "data/primary.txt"
    arsenal.mark_target("claim-id-2")
    changed = close(arsenal)["audit"]
    assert "claim_review_missing" in changed["gaps"] and changed["review"] is None


def test_reproduction_manifest_is_not_a_witnessed_run_or_intent(arsenal):
    for path in ("code/check.py", "data/key.txt", "out/value.txt"):
        arsenal.case.path(path).write_text(path, encoding="utf-8")
    args = dict(script="code/check.py", inputs=["data/key.txt"], output="out/value.txt",
                command="command", environment="env", seed="seed")
    assert "error" in arsenal.reproduce("key", 1, -1, **(args | {"output": "data/key.txt"}))
    comparison = arsenal.reproduce("key", 1, -1, **args)
    assert comparison["verdict"] == "mismatch" and comparison["traceable"]
    assert not comparison["script_run_observed"]
    arsenal.case.path("data/key.txt").write_text("changed", encoding="utf-8")
    verdict = close(arsenal)
    assert verdict["audit"]["file_verification"] == "not_performed"
    assert not verdict["findings"] and verdict["fragility"]["score"] == 0


def test_selecting_another_source_starts_a_new_adaptive_scope(arsenal):
    arsenal.case.update_meta(audit_protocol="adaptive_v1")
    assert arsenal.review_claim(**review(arsenal))["recorded"]
    assert record(arsenal, investigation("error"))["verified"]
    arsenal.case.path("paper/other.txt").write_text(TOKEN, encoding="utf-8")
    arsenal.read_paper("paper/other.txt")
    assert "claim" not in arsenal.case.target()
    arsenal.mark_target("claim-id")
    assert arsenal.verify_quote(TOKEN)["found"]
    verdict = close(arsenal)
    assert "claim_review_missing" in verdict["audit"]["gaps"]
    assert verdict["audit"]["version"]["location"] == "paper/other.txt"
    assert verdict["audit"]["review"] is None
    assert not verdict["findings"] and verdict["fragility"]["score"] == 0


def test_mixed_review_needs_all_four_economic_axes_and_qualitative_evidence(arsenal):
    args = review(arsenal)
    args["track"] = "mixed"
    axes = dict(direction="direction", magnitude="units", identification="assumptions", policy_scope="scope")
    args["axes"].update(axes)
    for key in (*axes, "counterexample"):
        assert "error" in arsenal.review_claim(**(args | {"axes": args["axes"] | {key: ""}}))
    assert arsenal.review_claim(**args)["recorded"]
    audit = close(arsenal)["audit"]
    assert "reproduction_missing" in audit["gaps"]
    assert audit["review"]["axes"] == args["axes"]


def test_large_conditional_odds_cannot_substitute_for_an_intent_trace(arsenal):
    issue = direct(arsenal)
    del issue["intent_trace"]
    trace(arsenal, "prior")
    trace(arsenal, "lr")
    issue["calibration"] = dict(
        reference_class="test-only", evidence="joint-key", priors={"manipulation": [.99, .99]},
        joint_lr={"manipulation": [100, 100]}, prior_source="data/prior.txt", likelihood_source="data/lr.txt",
    )
    assert "error" in record(arsenal, issue)
    assert not arsenal.case.wounds()
    issue["decision"] = "unresolved"
    result = record(arsenal, issue)
    assert result["probability"]["intervals"]["manipulation"][0] > .999
    assert close(arsenal)["findings"][0]["data"]["inquiry"]["decision"] == "unresolved"


def test_direct_attribution_requires_source_version_and_changed_claim_resets_history(arsenal):
    issue = direct(arsenal)
    version = arsenal.case.meta()["paper_version"]
    arsenal.case.update_meta(paper_version=None)
    result = record(arsenal, issue, quote="", evidence_kind="computation", artifacts=["data/process.txt"])
    assert "error" in result
    arsenal.case.update_meta(paper_version=version)
    arsenal.reproduce("count", 1, 1)
    arsenal.case.emit("spawn", who="a")
    arsenal.case.emit("spawn", who="b")
    arsenal.mark_target("new")
    args = review(arsenal)
    args.update(track="quantitative", axes=dict(direction="a", magnitude="b", identification="c", policy_scope="d"))
    assert arsenal.review_claim(**args)["recorded"]
    assert {"parallel_review_self_reported", "reproduction_missing"} <= set(close(arsenal)["audit"]["gaps"])


def test_material_concern_is_visible_even_below_a_score_band(arsenal):
    record(arsenal, investigation(), classification="credible_concern")
    v = close(arsenal)
    assert v["fragility"]["score"] < 35
    assert v["audit"]["priority"][0]["decision"] == "unresolved"
    for ext in ("html", "md", "json"):
        assert "Priority review" in arsenal.case.path("tabula." + ext).read_text()
    record(arsenal, investigation(), classification="insufficient_evidence")
    assert close(arsenal)["audit"]["priority"] == []


def test_missing_quantitative_evidence_does_not_signal_survival(arsenal):
    args = review(arsenal)
    args.update(track="quantitative", axes=dict(direction="a", magnitude="b", identification="c", policy_scope="d"))
    assert arsenal.review_claim(**args)["recorded"]
    v = close(arsenal)
    assert "reproduction_missing" in v["audit"]["gaps"]
    assert v["fragility"]["limited"] and v["fragility"]["score"] == 0
    for ext in ("html", "md"):
        report = arsenal.case.path("tabula." + ext).read_text()
        assert "Limited evidence" in report and "Imperator stat" not in report


@pytest.mark.parametrize("action", ["alteration", "fabrication", "omission"])
def test_established_operation_survives_unknown_intent_and_small_impact(arsenal, action):
    # Field-level protocol test. No case narrative, external finding or person.
    op = investigation() | {"act_status": action, "basis": "checked",
                            "result_trace": trace(arsenal, "result"), "process_trace": trace(arsenal, "process")}
    for field in ("result_trace", "process_trace", "basis", "rebuttal"):
        assert "error" in record(arsenal, {k: v for k, v in op.items() if k != field})
    assert "error" in record(arsenal, op, classification="credible_concern")
    result = arsenal.inflict_wound("bibliotheca", "id", "low", "detail", quote=TOKEN, confidence=.9,
                                    classification="confirmed_error", investigation=op)
    assert result["decision"] == "unresolved" and result["act_status"] == action
    assert set(result["probability"]["intervals"]) == set(CAUSES)
    v = close(arsenal)
    assert v["fragility"]["score"] < 15
    assert v["fragility"]["seal"] != "integrum"
    assert v["audit"]["priority"][0]["act_status"] == action
    for ext in ("md", "html"):
        report = arsenal.case.path("tabula." + ext).read_text()
        assert f"Verified {action}" in report and "Cause unresolved" in report
    assert v["audit"]["file_verification"] == "not_performed"


def test_ranked_manipulation_lead_is_not_a_confirmed_attribution(arsenal):
    item = investigation() | {"decision": "suspected_manipulation", "basis": "comparative test"}
    assert "error" in record(arsenal, item)
    item["hypotheses"]["manipulation"]["strength"] = "moderate"
    for field in ("basis", "rebuttal"):
        assert "error" in record(arsenal, {k: v for k, v in item.items() if k != field})
    assert "error" in record(arsenal, item, quote="wrong")
    assert "error" in record(arsenal, item, classification="insufficient_evidence")
    assert "error" in record(arsenal, item | {"decision": "manipulation"})
    got = arsenal.inflict_wound("speculum", "issue-id", "low", "detail", quote=TOKEN,
                                 investigation=item, classification="credible_concern")
    assert got["verified"] and got["decision"] == "suspected_manipulation"
    assert got["classification"] == "credible_concern" and not got["act_status"]
    assert got["probability"]["intervals"]["manipulation"] == [0.0, 1.0]
    report = close(arsenal)
    assert report["audit"]["priority"][0]["decision"] == "suspected_manipulation"
    assert report["fragility"]["score"] < 15
    assert "unproved" in arsenal.case.path("tabula.html").read_text()


def test_overlapping_trace_substrings_do_not_create_corroboration(arsenal):
    issue = direct(arsenal)
    process = issue["process_trace"]
    process["quote"] = "first-field-0001 overlapping-field-0002"
    arsenal.case.path(process["path"]).write_text(process["quote"] + " third-field-0003", encoding="utf-8")
    issue["intent_trace"] = {**process, "quote": "overlapping-field-0002 third-field-0003"}
    assert "non-overlapping" in record(arsenal, issue)["error"]
    assert not arsenal.case.wounds()
