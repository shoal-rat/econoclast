"""Econoclast as an MCP server in someone's own agent session: one connection, several papers, live in the app."""

from __future__ import annotations

import asyncio
import json

from econoclast.app.api import Api
from econoclast.arsenal.server import build_server
from econoclast.case.store import Case
from econoclast.world import FRAUD_KEYS


def call(server, tool: str, **kwargs) -> dict:
    res = asyncio.run(server.call_tool(tool, kwargs))
    content = res.content if hasattr(res, "content") else res[0] if isinstance(res, tuple) else res
    return json.loads(content[0].text)


def names(server) -> set[str]:
    return {t.name for t in asyncio.run(server.list_tools())}


def test_one_connection_hunts_several_papers():
    first = Case.create(paper="attached session", note="mcp")
    first.update_meta(status="attached")
    server = build_server(str(first.root))
    opened = call(server, "open_case", paper="doi:10.0000/one", lang="zh")
    assert opened["case"] == first.id  # the empty case is used, not left behind
    assert "Think like the forger" in opened["standing_orders"] and "doi:10.0000/one" in opened["brief"]
    call(server, "proclaim", station="classis")
    call(server, "pronounce_verdict", headline="h", assessment="a", change_my_mind="c", fraud_call="suspicious",
         fraud_confidence=0.6, fraud_odds=dict.fromkeys(FRAUD_KEYS, 0.2),
         fraud_reasons=dict.fromkeys(FRAUD_KEYS, "why"), fraud_case="case")
    assert first.meta()["status"] == "done" and first.verdict()["ruling"]["call"] == "suspicious"

    second = Case.load(call(server, "open_case", paper="doi:10.0000/two")["case"])
    assert second.id != first.id and second.meta()["status"] == "attached"
    call(server, "proclaim", station="forum")
    assert [e["station"] for e in second.events() if e["kind"] == "station"] == ["forum"]
    assert len([e for e in first.events() if e["kind"] == "station"]) == 1


def test_the_app_shows_cases_opened_over_mcp():
    case = Case.create(paper="attached session", note="mcp")
    case.update_meta(status="attached")
    call(build_server(str(case.root)), "open_case", paper="doi:10.0000/one")
    row = next(c for c in Api().list_cases() if c["id"] == case.id)
    assert row["status"] == "attached" and row["paper_input"] == "doi:10.0000/one"


def test_a_case_whose_mcp_session_is_gone_can_be_taken_up_by_the_app():
    import subprocess
    import sys

    from econoclast.sicarius import reap_orphans, stop

    gone = subprocess.Popen([sys.executable, "-c", ""])
    gone.wait()
    case = Case.create(paper="p", note="mcp")
    case.update_meta(status="attached", backend_used="mcp", pid=gone.pid)
    assert case.id in reap_orphans()
    assert case.meta()["status"] == "interrupted" and case.meta()["resumable"]
    live = Case.create(paper="p", note="mcp")
    live.update_meta(status="attached", pid=1)
    assert not stop(live) and live.meta()["status"] == "aborted"  # process 1 is still there


def test_only_attached_sessions_open_cases_and_every_probability_is_asked_for():
    case = Case.create(paper="p")
    server = build_server(str(case.root))
    assert "open_case" not in names(server)
    assert {"table_forensics", "match_source", "audit_selection"} <= names(server)
    tool = next(t for t in asyncio.run(server.list_tools()) if t.name == "pronounce_verdict")
    schema = getattr(tool, "input_schema", None) or tool.inputSchema
    assert {"fraud_call", "fraud_confidence", "fraud_odds", "fraud_reasons", "fraud_case"} <= set(schema["required"])


def test_a_failing_tool_says_why_and_investigation_may_be_text():
    case = Case.create(paper="p")
    server = build_server(str(case.root))
    res = call(server, "compare_versions", earlier="nowhere.pdf", later="nothing.pdf")
    assert "nowhere.pdf" in json.dumps(res)
    wound = call(server, "inflict_wound", blade="falsum", title="t", severity="high", detail="d",
                 investigation='{"act_status": "fabrication", "decision": "manipulation"}')
    assert "error" not in wound and case.wounds()[0].conduct == "fabrication"
