"""Offline closure checks with a published title and field identifiers only."""

from __future__ import annotations

import json

import pytest

from econoclast.arsenal.tools import Arsenal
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


def test_unfinished_report_shows_what_was_found_and_no_score(tools):
    case = tools.case
    load(tools)
    tools.inflict_wound("speculum", "draft-wound", "high", "detail", quote=TITLE)
    case.path("out/spec_curve.png").write_bytes(b"stale-asset")
    write_tabula(case)
    data = json.loads(case.path("tabula.json").read_text(encoding="utf-8"))
    assert data["audit"]["provisional"] and not data["verdict"]
    for ext in ("html", "md"):
        report = case.path(f"tabula.{ext}").read_text(encoding="utf-8")
        assert "draft-wound" in report and "Imperator stat" not in report and "data:image/png" not in report
    assert not case.verdict()


def test_gaps_are_named_and_the_verdict_stands(tools):
    result = tools.pronounce_verdict(*CLOSE)
    assert {"target_missing", "reproduction_missing"} == set(result["gaps"])
    assert "limited" not in tools.case.verdict()["fragility"]


def test_a_review_keeps_its_sources(tools):
    load(tools)
    source = dict(path="data/source.txt", quote="locator-key-0000001", citation="locator", context="context")
    tools.case.path(source["path"]).write_text(source["quote"], encoding="utf-8")
    review(tools, sources=[source])
    tools.pronounce_verdict(*CLOSE)
    audit = tools.case.verdict()["audit"]
    assert audit["review"]["quote"] == TITLE and audit["review"]["sources"][0]["found"]
    assert audit["review"]["sources"][0]["artifact"] == {"path": source["path"], "bytes": len(source["quote"])}


def test_report_identifies_the_selected_file(tools):
    load(tools)
    review(tools)
    tools.pronounce_verdict(*CLOSE)
    assert tools.case.verdict()["audit"]["version"] == {
        "source": "key.txt", "format": "text", "location": "paper/key.txt",
    }


def test_another_edition_keeps_the_claim_and_a_new_claim_starts_over(tools):
    load(tools)
    case = tools.case
    tools.inflict_wound("speculum", "old", "high", "detail", quote=TITLE)
    case.path("paper/working.txt").write_text(TITLE + " draft", encoding="utf-8")
    tools.read_paper("paper/working.txt")
    assert case.target()["claim"] == "target-A"
    tools.mark_target("target-B")
    assert case.target()["claim"] == "target-B"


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


def test_records_from_before_the_adaptive_protocol_still_close():
    case = Case.create(paper="key")
    old = Arsenal(case)
    old.parry("abacus", "legacy")
    old.mark_target("new-target")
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
