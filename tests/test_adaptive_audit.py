"""Offline closure checks with a published title and field identifiers only."""

from __future__ import annotations

import json

import pytest

from econoclast.arsenal.tools import Arsenal
from econoclast.case.audit import current_parries
from econoclast.case.grounding import artifact_ref
from econoclast.case.store import Case
from econoclast.case.tabula import tabula_data, write_tabula

TITLE = "Targeting Impact versus Deprivation"
CLOSE = ("headline", "assessment", "change")
AXES = dict(context="context", interpretation="reading", counterexample="counterexample", scope="scope")


@pytest.fixture
def tools():
    case = Case.create(paper="paper/key.txt")
    case.update_meta(audit_protocol="adaptive_v1")
    return Arsenal(case)


def load(tools):
    tools.case.path("paper/key.txt").write_text(TITLE, encoding="utf-8")
    tools.read_paper("paper/key.txt")
    tools.mark_target("target-A")


def review(tools, quote=TITLE, sources=None):
    result = tools.review_claim("qualitative", AXES, "rival", "falsifier", "limits", "single",
                                quote=quote, sources=sources)
    assert result["recorded"]


def test_unfinished_report_omits_draft_evidence_and_score(tools):
    case = tools.case
    tools.parry("abacus", "draft-check")
    case.path("out/spec_curve.png").write_bytes(b"stale-asset")
    case.emit("final", text="unreviewed-text")
    write_tabula(case)
    data = json.loads(case.path("tabula.json").read_text(encoding="utf-8"))
    assert data["audit"]["provisional"] and not data["fragility"]
    assert not data["parries"] and not data["final"]
    for ext in ("html", "md"):
        report = case.path(f"tabula.{ext}").read_text(encoding="utf-8")
        assert "Imperator stat" not in report and "unreviewed-text" not in report
        assert "data:image/png" not in report
    assert not case.verdict()


def test_missing_materials_are_disclosed_at_closure(tools):
    result = tools.pronounce_verdict(*CLOSE)
    assert {"paper_unverified", "target_missing", "claim_review_missing"} <= set(result["gaps"])
    assert tools.case.verdict()["fragility"]["limited"]


def test_quoted_review_can_be_updated_without_visiting_stations(tools):
    load(tools)
    review(tools, quote="")
    assert "claim_quote_unverified" in tools.pronounce_verdict(*CLOSE)["gaps"]
    review(tools)
    tools.read_paper("paper/key.txt", detail=True)
    assert tools.mark_target("target-A")["reused"]
    result = tools.pronounce_verdict(*CLOSE)
    assert "claim_quote_unverified" not in result["gaps"]
    assert "primary_source_missing" in result["gaps"]
    assert tools.case.verdict()["fragility"]["limited"]
    assert not any(e["kind"] == "station" for e in tools.case.events())


@pytest.mark.parametrize("path", ["paper/key.txt", "paper/paper.txt", "data/source.txt"])
def test_closure_reports_registered_sources_without_rereading_files(tools, path):
    load(tools)
    source = dict(path="data/source.txt", quote="locator-key-0000001", citation="locator", context="context")
    tools.case.path(source["path"]).write_text(source["quote"], encoding="utf-8")
    review(tools, sources=[source])
    tools.case.path(path).write_text("changed", encoding="utf-8")
    tools.pronounce_verdict(*CLOSE)
    audit = tools.case.verdict()["audit"]
    assert audit["file_verification"] == "not_performed"
    assert audit["review"]["quote"] == TITLE
    assert audit["review"]["sources"][0]["quote"] == source["quote"]
    assert audit["review"]["sources"][0]["artifact"] == {"path": source["path"], "bytes": len(source["quote"])}
    assert not audit.get("withdrawn")


def test_report_identifies_the_selected_file(tools):
    load(tools)
    review(tools)
    tools.pronounce_verdict(*CLOSE)
    assert tools.case.verdict()["audit"]["version"] == {
        "source": "key.txt", "format": "text", "location": "paper/key.txt",
    }


def test_returning_to_the_same_claim_does_not_reuse_an_old_review_or_score(tools):
    load(tools)
    review(tools)
    case = tools.case
    tools.parry("abacus", "old")
    tools.inflict_wound("speculum", "old", "high", "detail", quote=TITLE)
    tools.reproduce("old-key", 1, 2)
    tools.mark_target("target-B")
    tools.mark_target("target-A", table="other-table")
    assert "claim_review_missing" in tools.pronounce_verdict(*CLOSE)["gaps"]
    assert not current_parries(case)
    tools.parry("abacus", "current")
    tools.field_notes("field", "current-setting")
    review(tools)
    assert tools.pronounce_verdict(*CLOSE)["score"] == 0
    assert len(case.wounds()) == 1 and len(case.parries()) == 2
    assert not case.verdict()["findings"] and case.verdict()["n_parries"] == 1
    assert tabula_data(case)["field"]["setting"] == "current-setting"
    case.emit("final", text="scoped-recap")
    tools.mark_target("later-target", paper_title="later-title")
    case.emit("final", text="other-recap")
    tools.parry("abacus", "later")
    tools.reproduce("later-key", 1, 2)
    data = tabula_data(case)
    assert data["final"] == "scoped-recap"
    assert data["title"] != "later-title" and data["field"]["setting"] == "current-setting"
    assert data["target"]["table"] == "other-table"
    assert [p["note"] for p in data["parries"]] == ["current"]
    assert not data["wounds"] and not data["speculum"]


def test_missing_quantitative_data_is_disclosed_without_requiring_a_run(tools):
    load(tools)
    axes = dict(direction="direction", magnitude="units", identification="assumptions", policy_scope="scope")
    tools.review_claim("quantitative", axes, "rival", "falsifier", "data unavailable", "single", quote=TITLE)
    assert "reproduction_missing" in tools.pronounce_verdict(*CLOSE)["gaps"]
    assert tools.case.verdict()["fragility"]["limited"]


@pytest.mark.parametrize("written", [False, True])
def test_plot_export_uses_current_run_path(tools, written):
    load(tools)
    review(tools)
    case = tools.case
    path = "out/spec_curve.png"
    case.path(path).write_bytes(b"asset-key")
    manifest = [artifact_ref(case.root, path)] if written else []
    case.emit("viae", status="done", summary={}, plot_written=written, manifest=manifest)
    tools.pronounce_verdict(*CLOSE)
    assert ("data:image/png" in case.path("tabula.html").read_text()) == written
    case.path(path).write_bytes(b"replacement-key")
    write_tabula(case)
    assert ("data:image/png" in case.path("tabula.html").read_text()) == written


def test_legacy_records_do_not_opt_in_by_model_name_or_current_settings():
    case = Case.create(paper="key")
    case.update_meta(requested_model="gpt-6.3-astra", case_materials_only=True)
    old = Arsenal(case)
    old.parry("abacus", "legacy")
    old.mark_target("new-target")
    assert current_parries(case) == case.parries()
    assert "error" not in old.pronounce_verdict(*CLOSE)
    assert "protocol" not in case.verdict()["audit"]


def test_reproduction_lists_files_without_archiving_them(tools):
    load(tools)
    case = tools.case
    paths = ("code/check.py", "data/key.txt", "out/value.txt")
    for path in paths:
        case.path(path).write_text(path)
    entry = tools.reproduce("receipt", 1, 1, script=paths[0], inputs=[paths[1]],
                            output=paths[2], command="command", environment="env", seed="seed")
    assert entry["manifest"] == [{"path": p, "bytes": len(p)} for p in paths]
    assert "snapshots" not in entry
    case.path(paths[0]).write_text("changed")
    review(tools)
    tools.pronounce_verdict(*CLOSE)
    data = tabula_data(case)
    assert data["speculum"][0]["manifest"] == entry["manifest"]
    assert data["audit"]["file_verification"] == "not_performed"
    assert not data["audit"].get("withdrawn")
